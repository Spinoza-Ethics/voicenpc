"""Push-to-talk state machine and reply queue.

Flow:
  start(unit_id, name)                       -> begin recording
  stop(unit_id, name, relation, context)     -> stop recording, transcribe + Gemini in a worker thread
  poll()                                     -> "pending" while work runs, then the results

Before any AI call the transcript is routed (see address.py):
  1. A squadmate was named, or a unit number, or the team was addressed.
      - Named or numbered: that squadmate is the addressee, at any distance.
        A list ("Jones and Davis", "2, 3") addresses each of them: orders go to all,
        and talk is answered by each one in turn.
        Two with the same name: status "ask".

     - Team: a short order goes to the team (one to two squadmates acknowledge,
       or nobody). Anything else is team conversation: one or two squadmates answer.
     - Every named, numbered or team address (orders too) becomes the focus.
  2. Is it a short spoken order ("hold fire", "follow me")? Status "command",
     handled by the mod, no AI call.
  3. Unnamed plain speech goes to the focus while it is live (focus_timeout_s, 60 s,
     restarted by each answered talk). Ambiguous names do not change it.
  4. Is anyone addressed at all? If not, status "nobody" ("Unrecognized.").
  5. An addressee other than the one the mod picked has no situation report yet:
     status "need_context", and the talk waits for provide_context().

Take timers (checked in poll(), which the mod calls while the key is held):
  - No speech within speech_wait_s of the press: the take is discarded, the
    recording ends and status "empty" tells the player to press again. A later
    stop() for that take is a no-op ("ok").
  - Speech started and held for max_hold_s: status "cap" tells the mod to end
    the take as a normal stop, so the take is processed, not discarded.

A talk can deliver several results: every result but the last has more=True, and
the talk counts as finished once its last result is queued. Every failure becomes
a user-visible result (status "empty" or "error") rather than an exception, so
the SQF side can always show something in chat.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from dataclasses import dataclass, replace
from typing import Any, Callable

from address import KIND_TEAM, KIND_UNIT, resolve_address
from audio import MicrophoneError
from commands import MARK_PLACE_ACTIONS, Command, is_direction_watch, is_group_level, resolve as resolve_command, resolve_mark_delete, resolve_team_order
from config import CaptureSettings, TalkSettings
from context_slices import role_from_context, select_context
from history import PerUnitHistory
from llm import GeminiClient, GeminiError
from phrases import PHRASES
from profiles import fallback_profile
from prompts import normalize_relation
from roster import KIND_AMBIGUOUS, RosterEntry, parse_marked_unit, parse_roster, strip_roster
from stt import Transcriber
from team import MODE_CHAT, MODE_ORDER, pick_speakers
from transcript_fix import correct, whisper_prompt

log = logging.getLogger("companion.engine")

EMPTY_REPLY = PHRASES.replies["empty_reply"]
RESET_REPLY = PHRASES.replies["reset_reply"]
GENERIC_ERROR = PHRASES.replies["generic_error"]
NOBODY_REPLY = PHRASES.replies["nobody_reply"]
# Labels always sent in a team talk, whatever the words: every squadmate's situation
# includes the squad.
TEAM_LABELS = frozenset({"SQUAD"})

STATUS_IDLE = "idle"
STATUS_PENDING = "pending"
STATUS_REPLY = "reply"
STATUS_EMPTY = "empty"
STATUS_ERROR = "error"
STATUS_COMMAND = "command"
STATUS_ASK = "ask"
STATUS_NOBODY = "nobody"
STATUS_NEED_CONTEXT = "need_context"
# The take hit max_hold_s while speech was held: the mod must end it with a normal stop.
STATUS_CAP = "cap"

# Action of a voice mark to delete; unit_id then holds its number.
ACTION_MARK_DELETE = "mark_delete"
# Orders that run for any relation of the unit in range (the player's own map work, not a squad order).
RELATION_FREE_ACTIONS = frozenset({"mark_clear", ACTION_MARK_DELETE}) | MARK_PLACE_ACTIONS

SCOPE_UNIT = "unit"
SCOPE_TEAM = "team"


class EngineError(RuntimeError):
    """Invalid state transition, e.g. stop() without start()."""


@dataclass(frozen=True)
class Result:
    status: str
    text: str = ""
    unit: str = ""
    relation: str = "friendly"
    action: str = ""
    unit_id: str = ""
    scope: str = ""  # "" legacy (group or looked-at unit), "unit" or "team"
    more: bool = False  # another result of the same talk follows


@dataclass(frozen=True)
class _Focus:
    """Who the last talk or order was addressed to. Unnamed talk follows it until it expires.

    `entries` is one unit or a lead list (every one of them answers); `team` means the whole squad.
    `last_at` is the clock time of the last address or answered talk.
    """

    entries: tuple[RosterEntry, ...]
    team: bool
    last_at: float


@dataclass(frozen=True)
class _Job:
    unit_id: str
    name: str
    relation: str
    context: str


@dataclass(frozen=True)
class _Talk:
    """A question put to one or more squadmates, answered in order.

    `known` holds the situation report of each squadmate that already has one.
    `speakers` are still to answer; the first one is the one being waited for
    when the talk is awaiting context.
    """

    transcript: str
    speakers: tuple[RosterEntry, ...]
    known: dict[str, _Job]
    team: bool = False
    said: tuple[tuple[str, str], ...] = ()  # (name, reply) of the speakers so far


class Engine:
    def __init__(
        self,
        recorder: Any,
        transcriber: Transcriber,
        llm: GeminiClient,
        history: PerUnitHistory | None = None,
        clock: Callable[[], float] = time.monotonic,
        talk: TalkSettings | None = None,
        capture: CaptureSettings | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self._recorder = recorder
        self._transcriber = transcriber
        self._llm = llm
        self._history = history or PerUnitHistory(5)
        self._clock = clock
        self._talk = talk or TalkSettings()
        self._capture = capture or CaptureSettings()
        self._rng = rng or random.Random()
        self._lock = threading.Lock()
        self._recording = False
        self._unit_id = ""
        self._unit_name = ""
        self._started_at = 0.0
        self._speech_at: float | None = None
        self._cap_reached = False
        self._auto_ended = False  # the engine ended the take itself; the mod's stop is a no-op
        self._jobs = 0
        self._awaiting: _Talk | None = None
        self._results: deque[Result] = deque()
        self._focus: _Focus | None = None

    # -- commands from SQF -------------------------------------------------

    def talk_settings(self) -> TalkSettings:
        return self._talk

    def start(self, unit_id: str = "", name: str = "") -> None:
        # The mod sends /start only when it has no open take, so an open take here was never
        # stopped (lost key-up, failed /stop). Refusing would lock the player out: replace it.
        with self._lock:
            stale = self._recording
            if stale:
                self._recording = False
                self._speech_at = None
                self._cap_reached = False
                if self._awaiting is not None:
                    # Same bookkeeping as stop(): the parked talk is dropped with its take.
                    self._awaiting = None
                    self._jobs -= 1
            self._unit_id = unit_id
            self._unit_name = name
        if stale:
            log.warning("replacing a stale take: the previous take was never stopped")
            try:
                self._recorder.stop()  # the orphaned samples are not wanted
            except Exception as exc:  # noqa: BLE001 - the old take is dropped either way
                log.error("recording failed to stop on replace: %s", exc)
        try:
            self._recorder.start()
        except MicrophoneError:
            with self._lock:
                self._unit_id = ""
                self._unit_name = ""
            raise
        with self._lock:
            self._recording = True
            self._started_at = self._clock()
            self._speech_at = None
            self._cap_reached = False
            self._auto_ended = False

    def stop(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        with self._lock:
            if not self._recording:
                if self._auto_ended:
                    # The take already ended with its own "empty" result (no speech in time).
                    self._auto_ended = False
                    return
                raise EngineError("not recording")
            self._recording = False
            self._speech_at = None
            self._cap_reached = False
            job = _Job(
                unit_id=unit_id or self._unit_id,
                name=name or self._unit_name,
                relation=normalize_relation(relation),
                context=context,
            )
            if self._awaiting is not None:
                # The last talk never got its context (the mod gave up); forget it.
                self._awaiting = None
                self._jobs -= 1
            self._jobs += 1
        try:
            samples = self._recorder.stop()
        except Exception as exc:  # noqa: BLE001 - the mic can fail mid-recording
            log.error("recording failed to stop: %s", exc)
            self._emit(Result(STATUS_ERROR, PHRASES.replies["recording_failed"], job.name, job.relation, unit_id=job.unit_id), final=True)
            return
        worker = threading.Thread(target=self._process, args=(samples, job), daemon=True)
        worker.start()

    def provide_context(
        self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = ""
    ) -> None:
        """The situation report of the squadmate the talk is waiting for. Resumes the talk."""
        with self._lock:
            waiting = self._awaiting
            if waiting is None or waiting.speakers[0].unit_id != unit_id:
                raise EngineError("no talk is waiting for that unit's context")
            self._awaiting = None
        head = waiting.speakers[0]
        job = _Job(
            unit_id=unit_id,
            name=name or head.name,
            relation=normalize_relation(relation),
            context=strip_roster(context),
        )
        talk = replace(waiting, known={**waiting.known, unit_id: job})
        threading.Thread(target=self._guarded_talk, args=(talk, job), daemon=True).start()

    def poll(self) -> Result:
        self._watch_take()
        with self._lock:
            if self._results:
                return self._results.popleft()
            if self._recording and self._cap_reached:
                return Result(STATUS_CAP)
            if self._jobs > 0:
                return Result(STATUS_PENDING)
            return Result(STATUS_IDLE)

    @property
    def recording(self) -> bool:
        with self._lock:
            return self._recording

    def _watch_take(self) -> None:
        """Enforce the take's timers: reset when no speech comes, flag the cap when speech runs long."""
        now = self._clock()
        with self._lock:
            if not self._recording or self._cap_reached:
                return
            if self._speech_at is None:
                if self._recorder.speech_started:
                    self._speech_at = now
                elif now - self._started_at >= self._capture.speech_wait_s:
                    self._reset_take()
                    return
            if self._speech_at is not None and now - self._speech_at >= self._capture.max_hold_s:
                log.info("Take reached the %.0f s cap; ending it", self._capture.max_hold_s)
                self._cap_reached = True

    def _reset_take(self) -> None:
        """No speech in time: drop the take and tell the player. Caller holds the lock."""
        log.info("Didn't hear any speech after %.1f s; resetting", self._capture.speech_wait_s)
        try:
            self._recorder.stop()  # the samples are not wanted
        except Exception as exc:  # noqa: BLE001 - the take is over either way
            log.error("recording failed to stop on reset: %s", exc)
        self._recording = False
        self._speech_at = None
        self._auto_ended = True
        self._results.append(Result(STATUS_EMPTY, RESET_REPLY, self._unit_name, "friendly", unit_id=self._unit_id))

    # -- worker ------------------------------------------------------------

    def _emit(self, result: Result, final: bool) -> None:
        """Queue one result of a talk. The talk's count is released with its final result."""
        with self._lock:
            self._results.append(replace(result, more=not final))
            if final:
                self._jobs -= 1

    def _process(self, samples: Any, job: _Job) -> None:
        try:
            self._pipeline(samples, job)
        except Exception:  # noqa: BLE001 - never let the worker die silently
            log.exception("unexpected failure in reply pipeline")
            self._emit(Result(STATUS_ERROR, GENERIC_ERROR, job.name, job.relation, unit_id=job.unit_id), final=True)

    def _guarded_talk(self, talk: _Talk, job: _Job) -> None:
        try:
            self._run_talk(talk)
        except Exception:  # noqa: BLE001
            log.exception("unexpected failure in reply pipeline")
            self._emit(Result(STATUS_ERROR, GENERIC_ERROR, job.name, job.relation, unit_id=job.unit_id), final=True)

    def _pipeline(self, samples: Any, job: _Job) -> None:
        t0 = self._clock()
        names = [entry.name for entry in parse_roster(job.context)]
        try:
            transcript = self._transcriber.transcribe(samples, prompt=whisper_prompt(names)).strip()
        except Exception as exc:  # noqa: BLE001
            log.error("transcription failed: %s", exc)
            self._emit(Result(STATUS_ERROR, PHRASES.replies["transcription_failed"], job.name, job.relation, unit_id=job.unit_id), final=True)
            return
        t_stt = self._clock() - t0

        if not transcript:
            log.info("Didn't hear any words. Hold the key while you speak.")
            self._emit(Result(STATUS_EMPTY, EMPTY_REPLY, job.name, job.relation, unit_id=job.unit_id), final=True)
            return
        corrected = correct(transcript, names)
        if corrected != transcript:
            log.info("Heard %r, read as %r", transcript, corrected)
            transcript = corrected
        log.info("You said: %s", transcript)
        self._route(transcript, job, t_stt)

    def _route(self, transcript: str, job: _Job, t_stt: float) -> None:
        """Work out who was addressed and whether it was an order, then answer."""
        roster = parse_roster(job.context)
        marked_unit_id = parse_marked_unit(job.context)
        job = replace(job, context=strip_roster(job.context))

        # "delete mark number two" must not be read as unit two: the mark check comes before the address check.
        # Deleting a mark needs no squad and no relation check (see RELATION_FREE_ACTIONS).
        mark_no = resolve_mark_delete(transcript)
        if mark_no is not None:
            log.info("Delete voice mark %d", mark_no)
            self._emit(Result(STATUS_COMMAND, "", job.name, job.relation, ACTION_MARK_DELETE, str(mark_no)), final=True)
            return

        address = resolve_address(transcript, roster, marked_unit_id)

        if address.kind == KIND_AMBIGUOUS:
            # The question is from the NPC system, not from whoever the player looks at:
            # no unit is named, so the mod shows it under the "Voicenpc" tag.
            self._emit(
                Result(STATUS_ASK, PHRASES.replies["which_unit"].format(phrase=address.phrase.title()), "", job.relation, unit_id=""),
                final=True,
            )
            return

        if address.kind == KIND_UNIT:
            entry = address.entries[0]
            self._set_focus(address.entries)
            command = resolve_command(address.remove_from(transcript))
            if command and is_group_level(command.action):
                # Formations and speed are squad-wide in the game: a named order still moves everyone.
                log.info("Squad order named to %s: %s", entry.name, command.action)
                self._team_order(command, roster, job)
                return
            if command:
                # Several units named ("one and three, hold fire"): every one obeys, one acknowledgement.
                ids = ",".join(item.unit_id for item in address.entries)
                log.info("Order for %s: %s", ", ".join(item.name for item in address.entries), command.action)
                self._emit(
                    Result(STATUS_COMMAND, command.ack, entry.name, "friendly", command.action, ids, SCOPE_UNIT),
                    final=True,
                )
                return
            self._talk_to(transcript, tuple(address.entries), job, t_stt)
            return

        if address.kind == KIND_TEAM:
            self._set_focus(team=True)
            command = resolve_team_order(address.remove_from(transcript))
            if command:
                self._team_order(command, roster, job)
                return
            self._team_talk(transcript, roster, job, t_stt)
            return

        command = resolve_command(transcript)
        # Map-mark orders are the player's own work: they run whatever the relation of the unit in range.
        if command and (job.relation == "friendly" or command.action in RELATION_FREE_ACTIONS):
            if is_direction_watch(command.action):
                # "watch north" with no name: the whole team turns its head (see commands.is_direction_watch).
                self._team_order(command, roster, job)
                return
            log.info("Order for %s: %s", job.name or "the squad", command.action)
            self._emit(
                Result(STATUS_COMMAND, command.ack, job.name, job.relation, command.action, job.unit_id),
                final=True,
            )
            return

        # Plain speech with no name: it goes to the last addressee while their focus is live.
        focus = self._live_focus(roster)
        if focus is not None:
            if focus.team:
                self._team_talk(transcript, roster, job, t_stt)
            else:
                self._talk_to(transcript, focus.entries, job, t_stt)
            return
        if not job.unit_id:
            log.info('No squadmate was named. Start with a name, e.g. "Miller, hold fire".')
            self._emit(Result(STATUS_NOBODY, NOBODY_REPLY, job.name, job.relation), final=True)
            return
        self._talk_to(transcript, (RosterEntry(job.unit_id, job.name),), job, t_stt)

    # -- focus: who an unnamed talk goes to -----------------------------------

    def _set_focus(self, entries: tuple[RosterEntry, ...] | list[RosterEntry] = (), team: bool = False) -> None:
        """Make this unit (or lead list, or the team) the focus, starting its timeout now."""
        with self._lock:
            self._focus = _Focus(tuple(entries), team, self._clock())

    def _touch_focus(self) -> None:
        """An answered talk restarts the focus timeout."""
        with self._lock:
            if self._focus is not None:
                self._focus = replace(self._focus, last_at=self._clock())

    def _live_focus(self, roster: list[RosterEntry]) -> _Focus | None:
        """The focus if it has not expired and its unit is still in the squad. Otherwise clears it."""
        with self._lock:
            focus = self._focus
            if focus is None:
                return None
            expired = self._clock() - focus.last_at >= self._talk.focus_timeout_s
            gone = (
                not focus.team
                and bool(roster)
                and not any(entry.unit_id in {item.unit_id for item in roster} for entry in focus.entries)
            )
            if expired or gone:
                self._focus = None
                return None
            return focus

    def _team_talk(self, transcript: str, roster: list[RosterEntry], job: _Job, t_stt: float) -> None:
        """Team conversation: one or two squadmates answer for the squad."""
        squad = self._squad(roster, job)
        if not squad:
            self._emit(Result(STATUS_NOBODY, NOBODY_REPLY, job.name, job.relation), final=True)
            return
        speakers = tuple(pick_speakers(squad, MODE_CHAT, self._rng))
        self._talk_to(transcript, speakers, job, t_stt, team=True)


    def _squad(self, roster: list[RosterEntry], job: _Job) -> list[RosterEntry]:
        """Everyone who can speak for the team. An older mod sends no roster: the unit in talk range stands in."""
        if roster:
            return roster
        if job.unit_id:
            return [RosterEntry(job.unit_id, job.name)]
        return []

    def _team_order(self, command: Command, roster: list[RosterEntry], job: _Job) -> None:
        """An order to the whole team. Every squadmate obeys; zero to two of them acknowledge."""
        log.info("Order for the team: %s", command.action)
        speakers = pick_speakers(self._squad(roster, job), MODE_ORDER, self._rng)
        if not speakers:
            self._emit(Result(STATUS_COMMAND, "", "", "friendly", command.action, "", SCOPE_TEAM), final=True)
            return
        for index, speaker in enumerate(speakers):
            self._emit(
                Result(
                    STATUS_COMMAND, command.ack, speaker.name, "friendly", command.action, speaker.unit_id, SCOPE_TEAM
                ),
                final=index == len(speakers) - 1,
            )

    def _talk_to(
        self, transcript: str, speakers: tuple[RosterEntry, ...], job: _Job, t_stt: float, team: bool = False
    ) -> None:
        known = {job.unit_id: job} if job.unit_id else {}
        talk = _Talk(transcript=transcript, speakers=speakers, known=known, team=team)
        self._run_talk(talk, t_stt)

    def _run_talk(self, talk: _Talk, t_stt: float = 0.0) -> None:
        """Answer each speaker in turn. Stops early (awaiting context) when a speaker has no report yet."""
        said = list(talk.said)
        while talk.speakers:
            head = talk.speakers[0]
            known = talk.known.get(head.unit_id)
            if known is None:
                self._ask_context(replace(talk, said=tuple(said)), head)
                return
            rest = talk.speakers[1:]
            result = self._answer(talk.transcript, known, t_stt, team=talk.team, said=tuple(said))
            self._touch_focus()
            self._emit(result, final=not rest)
            if result.status == STATUS_REPLY:
                # A failed answer is not something the next squadmate should build on.
                said.append((known.name, result.text))
            talk = replace(talk, speakers=rest)

    def _ask_context(self, talk: _Talk, head: RosterEntry) -> None:
        """Park the talk and ask the mod for the report of its next speaker."""
        with self._lock:
            if self._awaiting is not None:
                self._jobs -= 1  # a talk we are replacing was still open
            self._awaiting = talk
            # The talk goes on after the mod answers, so more is set.
            self._results.append(Result(STATUS_NEED_CONTEXT, "", head.name, "friendly", unit_id=head.unit_id, more=True))

    def _answer(
        self, transcript: str, job: _Job, t_stt: float, team: bool = False, said: tuple[tuple[str, str], ...] = ()
    ) -> Result:
        t1 = self._clock()
        # A team talk is shown as "Team" by the mod; the speaker's name is kept in unit.
        scope = SCOPE_TEAM if team else ""
        try:
            role = role_from_context(job.context)
            # The NPC's background is the fixed fallback for its role: no extra model call.
            profile = fallback_profile(role)
            with self._lock:
                past = self._history.turns(job.unit_id)
            picked = select_context(job.context, transcript, TEAM_LABELS if team else frozenset())
            message = transcript
            if team:
                message += f"\n{_team_note()}"
            if said:
                message += f"\n{_chat_note(said)}"
            reply = self._llm.generate(
                message,
                relation=job.relation,
                context=picked,
                history=past,
                profile=profile,
            )
        except GeminiError as exc:
            log.error("%s", exc)
            return Result(STATUS_ERROR, PHRASES.replies["ai_error"].format(error=exc), job.name, job.relation, unit_id=job.unit_id, scope=scope)
        t_llm = self._clock() - t1

        # The reply is spoken as is. The NPC cannot place map marks: those come only from the command table.
        text = reply.strip()
        with self._lock:
            self._history.add(job.unit_id, transcript, text)
        log.info("%s (%s): %s  (speech %.1fs, AI %.1fs)", job.name or "AI", job.relation, text, t_stt, t_llm)
        return Result(STATUS_REPLY, text, job.name, job.relation, unit_id=job.unit_id, scope=scope)



def _team_note() -> str:
    """Tells the model it speaks for the whole squad, so it uses "we" rather than "I"."""
    return PHRASES.prompts.team_note


def _chat_note(said: tuple[tuple[str, str], ...]) -> str:
    """What the squadmates already said in this team talk, for the next one to build on."""
    lines = " / ".join(f'{name}: "{reply}"' for name, reply in said)
    return PHRASES.prompts.team_chat_note.format(lines=lines)
