"""Push-to-talk state machine and reply queue.

Flow:
  start(unit_id, name)                       -> begin recording
  stop(unit_id, name, relation, context)     -> stop recording, transcribe + Gemini in a worker thread
  poll()                                     -> "pending" while work runs, then the reply once

Results are delivered exactly once. Every failure becomes a user-visible
result (status "empty" or "error") rather than an exception, so the SQF side
can always show something in chat.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable

from audio import MicrophoneError
from config import TalkSettings
from context_slices import role_from_context, select_context
from history import PerUnitHistory
from llm import GeminiClient, GeminiError
from profiles import ProfileStore, fallback_profile
from prompts import normalize_relation
from stt import Transcriber

log = logging.getLogger("companion.engine")

EMPTY_REPLY = "Didn't catch that."
GENERIC_ERROR = "AI unavailable right now."

STATUS_IDLE = "idle"
STATUS_PENDING = "pending"
STATUS_REPLY = "reply"
STATUS_EMPTY = "empty"
STATUS_ERROR = "error"


class EngineError(RuntimeError):
    """Invalid state transition, e.g. stop() without start()."""


@dataclass(frozen=True)
class Result:
    status: str
    text: str = ""
    unit: str = ""
    relation: str = "friendly"


@dataclass(frozen=True)
class _Job:
    unit_id: str
    name: str
    relation: str
    context: str


class Engine:
    def __init__(
        self,
        recorder: Any,
        transcriber: Transcriber,
        llm: GeminiClient,
        history: PerUnitHistory | None = None,
        clock: Callable[[], float] = time.monotonic,
        talk: TalkSettings | None = None,
        profiles: ProfileStore | None = None,
    ) -> None:
        self._recorder = recorder
        self._transcriber = transcriber
        self._llm = llm
        self._history = history or PerUnitHistory(5)
        self._profiles = profiles or ProfileStore()
        self._clock = clock
        self._talk = talk or TalkSettings()
        self._lock = threading.Lock()
        self._recording = False
        self._unit_id = ""
        self._unit_name = ""
        self._jobs = 0
        self._results: deque[Result] = deque()

    # -- commands from SQF -------------------------------------------------

    def talk_settings(self) -> TalkSettings:
        return self._talk

    def start(self, unit_id: str = "", name: str = "") -> None:
        with self._lock:
            if self._recording:
                raise EngineError("already recording")
            self._unit_id = unit_id
            self._unit_name = name
        try:
            self._recorder.start()
        except MicrophoneError:
            with self._lock:
                self._unit_id = ""
                self._unit_name = ""
            raise
        with self._lock:
            self._recording = True

    def stop(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        with self._lock:
            if not self._recording:
                raise EngineError("not recording")
            self._recording = False
            job = _Job(
                unit_id=unit_id or self._unit_id,
                name=name or self._unit_name,
                relation=normalize_relation(relation),
                context=context,
            )
            self._jobs += 1
        try:
            samples = self._recorder.stop()
        except Exception as exc:  # noqa: BLE001 - the mic can fail mid-recording
            log.error("recording failed to stop: %s", exc)
            with self._lock:
                self._results.append(Result(STATUS_ERROR, "Recording failed. Try again.", job.name, job.relation))
                self._jobs -= 1
            return
        worker = threading.Thread(target=self._process, args=(samples, job), daemon=True)
        worker.start()

    def poll(self) -> Result:
        with self._lock:
            if self._results:
                return self._results.popleft()
            if self._jobs > 0:
                return Result(STATUS_PENDING)
            return Result(STATUS_IDLE)

    @property
    def recording(self) -> bool:
        with self._lock:
            return self._recording

    # -- worker ------------------------------------------------------------

    def _process(self, samples: Any, job: _Job) -> None:
        result: Result
        try:
            result = self._run_pipeline(samples, job)
        except Exception:  # noqa: BLE001 - never let the worker die silently
            log.exception("unexpected failure in reply pipeline")
            result = Result(STATUS_ERROR, GENERIC_ERROR, job.name, job.relation)
        with self._lock:
            self._results.append(result)
            self._jobs -= 1

    def _profile_for(self, job: _Job, role: str) -> str:
        """The NPC's made-up life: made once per unit and reused for the session.

        If the profile call fails, a fallback is used for this talk and nothing is
        stored, so the next talk tries again.
        """
        with self._lock:
            cached = self._profiles.get(job.unit_id)
        if cached is not None:
            return cached
        try:
            profile = self._llm.make_profile(job.name or "a stranger", job.relation, role)
        except Exception as exc:  # noqa: BLE001 - a missing profile must not block the talk
            log.warning("profile not made, using a fallback: %s", exc)
            return fallback_profile(role)
        with self._lock:
            # A talk that raced us may have stored one already; the first one wins.
            existing = self._profiles.get(job.unit_id)
            if existing is not None:
                return existing
            self._profiles.put(job.unit_id, profile)
        return profile

    def _run_pipeline(self, samples: Any, job: _Job) -> Result:
        t0 = self._clock()
        try:
            transcript = self._transcriber.transcribe(samples).strip()
        except Exception as exc:  # noqa: BLE001
            log.error("transcription failed: %s", exc)
            return Result(STATUS_ERROR, "Transcription failed.", job.name, job.relation)
        t_stt = self._clock() - t0

        if not transcript:
            log.info("Didn't hear any words. Hold the key while you speak.")
            return Result(STATUS_EMPTY, EMPTY_REPLY, job.name, job.relation)
        log.info("You said: %s", transcript)

        t1 = self._clock()
        try:
            role = role_from_context(job.context)
            profile = self._profile_for(job, role)
            with self._lock:
                past = self._history.turns(job.unit_id)
            reply = self._llm.generate(
                transcript,
                relation=job.relation,
                context=select_context(job.context, transcript),
                history=past,
                profile=profile,
            )
        except GeminiError as exc:
            log.error("%s", exc)
            return Result(STATUS_ERROR, f"AI error: {exc}", job.name, job.relation)
        t_llm = self._clock() - t1

        with self._lock:
            self._history.add(job.unit_id, transcript, reply)
        log.info("%s (%s): %s  (speech %.1fs, AI %.1fs)", job.name or "AI", job.relation, reply, t_stt, t_llm)
        return Result(STATUS_REPLY, reply, job.name, job.relation)
