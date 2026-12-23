import time

import numpy as np
import pytest

from audio import MicrophoneError
from config import CaptureSettings, TalkSettings
from engine import EMPTY_REPLY, GENERIC_ERROR, RESET_REPLY, Engine, EngineError
from history import PerUnitHistory
from llm import GeminiError
from profiles import fallback_profile

REPORT = "\n".join(
    [
        "YOU: Bravo 2, rifleman.",
        "TIME: 14:05 (afternoon).",
        "WEAPONS: holding MX (28 rounds in the magazine, 4 spare magazines with 120 rounds).",
        "INVENTORY: frag grenade x2.",
    ]
)


class FakeRecorder:
    def __init__(self, fail_start=None):
        self.started = 0
        self.fail_start = fail_start
        self.running = False
        self.speech_started = False
        self.stops = 0

    def start(self):
        if self.fail_start:
            raise self.fail_start
        self.started += 1
        self.running = True

    def stop(self):
        self.running = False
        self.stops += 1
        return np.ones(16000, dtype="float32")


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class FakeTranscriber:
    def __init__(self, text="hello there", exc=None):
        self.text = text
        self.exc = exc
        self.prompts = []

    def transcribe(self, samples, prompt=""):
        self.prompts.append(prompt)
        if self.exc:
            raise self.exc
        return self.text


class FakeLLM:
    def __init__(self, reply="Roger that.", exc=None, profile_exc=None):
        self.reply = reply
        self.exc = exc
        self.profile_exc = profile_exc
        self.calls = []
        self.profile_calls = []

    def generate(self, user_text, relation="friendly", context="", history=(), profile=""):
        self.calls.append(
            {
                "text": user_text,
                "relation": relation,
                "context": context,
                "history": list(history),
                "profile": profile,
            }
        )
        if self.exc:
            raise self.exc
        return self.reply

    def make_profile(self, name, relation, role):
        self.profile_calls.append((name, relation, role))
        if self.profile_exc:
            raise self.profile_exc
        return f"Life of {name}."


def wait_done(engine, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        res = engine.poll()
        if res.status != "pending":
            return res
        time.sleep(0.005)
    raise AssertionError("worker did not finish")


def make_engine(recorder=None, transcriber=None, llm=None, history=None, talk=None, clock=None, capture=None):
    return Engine(
        recorder=recorder or FakeRecorder(),
        transcriber=transcriber or FakeTranscriber(),
        llm=llm or FakeLLM(),
        history=history,
        talk=talk,
        clock=clock or time.monotonic,
        capture=capture,
    )


def test_happy_path_delivers_reply_once_with_relation():
    eng = make_engine()
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", "CTX")
    res = wait_done(eng)
    assert (res.status, res.text, res.unit, res.relation) == ("reply", "Roger that.", "Bravo 2", "friendly")
    assert eng.poll().status == "idle"


def test_relation_reaches_the_llm_and_context_is_sliced_to_the_question():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="what time is it"))
    eng.start("id1", "Opfor 1")
    eng.stop("id1", "Opfor 1", "enemy", REPORT)
    wait_done(eng)
    assert llm.calls[0]["relation"] == "enemy"
    assert llm.calls[0]["context"] == "YOU: Bravo 2, rifleman.\nTIME: 14:05 (afternoon)."


def test_casual_chat_sends_only_the_core_line():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="hi mate"))
    eng.start("id1", "Opfor 1")
    eng.stop("id1", "Opfor 1", "enemy", REPORT)
    wait_done(eng)
    assert llm.calls[0]["context"] == "YOU: Bravo 2, rifleman."


def test_no_profile_call_is_made_and_the_fallback_is_used_for_the_role():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    for _ in range(3):
        eng.start("id1", "Bravo 2")
        eng.stop("id1", "Bravo 2", "friendly", REPORT)
        wait_done(eng)
    assert llm.profile_calls == []
    assert llm.calls[-1]["profile"] == fallback_profile("soldier")


def test_civilian_gets_the_civilian_fallback():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    eng.start("id1", "Mayor")
    eng.stop("id1", "Mayor", "friendly", "YOU: Mayor of the town.")
    wait_done(eng)
    assert llm.calls[0]["profile"] == fallback_profile("civilian")
    assert llm.profile_calls == []


def test_unknown_relation_is_normalised_to_friendly():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    eng.start("id1", "x")
    eng.stop("id1", "x", "martian", "")
    assert wait_done(eng).relation == "friendly"
    assert llm.calls[0]["relation"] == "friendly"


def test_poll_is_pending_while_worker_runs():
    class SlowTranscriber(FakeTranscriber):
        def transcribe(self, samples, prompt=""):
            time.sleep(0.1)
            return "slow"

    eng = make_engine(transcriber=SlowTranscriber())
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    assert eng.poll().status == "pending"
    assert wait_done(eng).status == "reply"


def test_empty_transcript_gives_didnt_catch_that_and_skips_llm():
    llm = FakeLLM()
    eng = make_engine(transcriber=FakeTranscriber(text="   "), llm=llm)
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    res = wait_done(eng)
    assert res.status == "empty"
    assert res.text == EMPTY_REPLY
    assert llm.calls == []


def test_gemini_error_becomes_error_result_not_exception():
    eng = make_engine(llm=FakeLLM(exc=GeminiError("Gemini returned HTTP 500: boom")))
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    res = wait_done(eng)
    assert res.status == "error"
    assert "HTTP 500" in res.text


def test_unexpected_exception_is_contained_as_generic_error():
    eng = make_engine(llm=FakeLLM(exc=RuntimeError("kaboom")))
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    res = wait_done(eng)
    assert res.status == "error"
    assert res.text == GENERIC_ERROR


def test_transcription_failure_is_error_result():
    eng = make_engine(transcriber=FakeTranscriber(exc=RuntimeError("no model")))
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    assert wait_done(eng).status == "error"


def test_stop_without_start_raises():
    with pytest.raises(EngineError):
        make_engine().stop("id1", "u", "friendly", "")


def test_second_start_replaces_a_stale_take_instead_of_refusing():
    rec = FakeRecorder()
    transcriber = FakeTranscriber()
    eng = make_engine(recorder=rec, transcriber=transcriber)
    eng.start("id1", "u")
    eng.start("id2", "v")  # the first take was never stopped
    assert rec.stops == 1, "the stale take's samples are discarded"
    assert eng.recording is True
    eng.stop("id2", "v", "friendly", "")
    res = wait_done(eng)
    assert res.status == "reply"
    assert res.unit_id == "id2"
    assert len(transcriber.prompts) == 1, "only the second take is transcribed"
    assert eng.poll().status == "idle"


def test_microphone_failure_on_start_leaves_engine_idle():
    eng = make_engine(recorder=FakeRecorder(fail_start=MicrophoneError("no device")))
    with pytest.raises(MicrophoneError):
        eng.start("id1", "u")
    assert eng.recording is False
    with pytest.raises(EngineError):
        eng.stop("id1", "u", "friendly", "")


def test_recorder_failure_on_stop_reports_an_error_instead_of_hanging_polls():
    class BrokenStopRecorder(FakeRecorder):
        def stop(self):
            raise RuntimeError("device unplugged")

    eng = make_engine(recorder=BrokenStopRecorder())
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    res = wait_done(eng)
    assert res.status == "error"
    assert eng.poll().status == "idle"


def test_history_is_kept_per_unit_and_capped_at_five():
    llm = FakeLLM()
    eng = make_engine(llm=llm, history=PerUnitHistory(5))
    for _ in range(7):
        eng.start("id-a", "Alpha")
        eng.stop("id-a", "Alpha", "friendly", "")
        wait_done(eng)
    assert len(llm.calls[-1]["history"]) == 5
    eng.start("id-b", "Bravo")
    eng.stop("id-b", "Bravo", "friendly", "")
    wait_done(eng)
    assert llm.calls[-1]["history"] == []


def test_failed_turns_are_not_added_to_history():
    h = PerUnitHistory(5)
    eng = make_engine(llm=FakeLLM(exc=GeminiError("down")), history=h)
    eng.start("id1", "u")
    eng.stop("id1", "u", "friendly", "")
    wait_done(eng)
    assert h.turns("id1") == []


def test_talk_settings_are_exposed_for_the_mod():
    eng = make_engine(talk=TalkSettings(key=33, key_name="F", range_m=30))
    assert eng.talk_settings() == TalkSettings(33, "F", 30)


def test_a_profile_is_never_requested_even_when_the_llm_would_fail_it():
    llm = FakeLLM(profile_exc=GeminiError("down"))
    eng = make_engine(llm=llm)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    assert wait_done(eng).status == "reply"
    assert llm.profile_calls == []
    assert llm.calls[0]["profile"] == fallback_profile("soldier")


# -- take timers: reset after 3 s with no speech, cap at 30 s of speech ----------


def make_timed_engine(recorder=None, transcriber=None, llm=None, capture=None):
    clock = FakeClock()
    rec = recorder or FakeRecorder()
    eng = make_engine(recorder=rec, transcriber=transcriber, llm=llm, clock=clock, capture=capture)
    return eng, rec, clock


def test_no_speech_within_three_seconds_resets_the_take_with_a_retry_message():
    eng, rec, clock = make_timed_engine()
    eng.start("id1", "Bravo 2")
    clock.advance(2.9)
    assert eng.poll().status == "idle"
    assert eng.recording
    clock.advance(0.2)
    res = eng.poll()
    assert (res.status, res.text) == ("empty", RESET_REPLY)
    assert eng.recording is False
    assert rec.stops == 1, "the buffered samples are discarded"


def test_after_a_reset_the_mods_stop_is_a_no_op_and_nothing_is_transcribed():
    llm = FakeLLM()
    transcriber = FakeTranscriber()
    eng, rec, clock = make_timed_engine(llm=llm, transcriber=transcriber)
    eng.start("id1", "Bravo 2")
    clock.advance(3.1)
    assert eng.poll().status == "empty"
    eng.stop("id1", "Bravo 2", "friendly", REPORT)  # no error, no second result
    assert eng.poll().status == "idle"
    assert llm.calls == [] and transcriber.prompts == []


def test_the_reset_clears_so_the_player_can_press_again():
    llm = FakeLLM()
    eng, rec, clock = make_timed_engine(llm=llm)
    eng.start("id1", "Bravo 2")
    clock.advance(3.1)
    eng.poll()
    eng.start("id1", "Bravo 2")
    assert eng.recording
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    assert wait_done(eng).status == "reply"
    assert len(llm.calls) == 1


def test_a_stop_with_no_take_and_no_reset_still_raises():
    eng, rec, clock = make_timed_engine()
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", "")
    with pytest.raises(EngineError):
        eng.stop("id1", "Bravo 2", "friendly", "")
    wait_done(eng)


def test_speech_within_the_wait_keeps_the_take_open_past_three_seconds():
    eng, rec, clock = make_timed_engine()
    eng.start("id1", "Bravo 2")
    clock.advance(1.0)
    rec.speech_started = True
    eng.poll()
    clock.advance(10.0)
    assert eng.poll().status == "idle"
    assert eng.recording


def test_speech_then_thirty_seconds_flags_the_cap_for_the_mod_to_stop():
    eng, rec, clock = make_timed_engine()
    eng.start("id1", "Bravo 2")
    rec.speech_started = True
    eng.poll()
    clock.advance(29.9)
    assert eng.poll().status == "idle"
    clock.advance(0.2)
    assert eng.poll().status == "cap"
    assert eng.poll().status == "cap", "the cap repeats until the mod stops the take"
    assert eng.recording


def test_the_take_is_processed_at_the_cap_when_the_mod_stops_it():
    llm = FakeLLM(reply="Copy, long story.")
    eng, rec, clock = make_timed_engine(llm=llm)
    eng.start("id1", "Bravo 2")
    rec.speech_started = True
    eng.poll()
    clock.advance(31.0)
    assert eng.poll().status == "cap"
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    res = wait_done(eng)
    assert (res.status, res.text) == ("reply", "Copy, long story.")
    assert len(llm.calls) == 1


def test_the_cap_and_the_wait_follow_the_capture_settings():
    eng, rec, clock = make_timed_engine(capture=CaptureSettings(speech_wait_s=1.0, max_hold_s=5.0))
    eng.start("id1", "Bravo 2")
    clock.advance(1.1)
    assert eng.poll().status == "empty"
    eng.start("id1", "Bravo 2")
    rec.speech_started = True
    eng.poll()
    clock.advance(5.1)
    assert eng.poll().status == "cap"


def test_speech_onset_time_is_measured_from_when_the_recorder_reports_it():
    eng, rec, clock = make_timed_engine()
    eng.start("id1", "Bravo 2")
    clock.advance(2.5)
    rec.speech_started = True
    eng.poll()  # speech seen at 2.5 s
    clock.advance(2.0)  # 4.5 s in total, but 2.0 s of it is speech
    assert eng.poll().status == "idle"


def test_the_prompt_for_whisper_lists_the_squad_when_there_is_a_roster():
    transcriber = FakeTranscriber(text="hold fire")
    eng = make_engine(transcriber=transcriber)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT + "\nROSTER: n1=John Miller;n2=Sam Carter")
    wait_done(eng)
    assert transcriber.prompts[0].startswith("Squad: John, Miller, Sam, Carter.")
    assert "Orders:" in transcriber.prompts[0]



# -- squad orders, name addressing ---------------------------------------------

ROSTER_REPORT = REPORT + "\nROSTER: n1=John Miller;n2=Sam Carter;n3=Pete Miller"
MILLER_REPORT = "\n".join(
    [
        "NAME: John Miller",
        "YOU: your name is John Miller. Rifleman.",
        "WEAPONS: holding MX (28 rounds in the magazine, 4 spare magazines with 120 rounds).",
    ]
)


def talk(eng, said_by_unit="id1", name="Bravo 2", relation="friendly", context=ROSTER_REPORT):
    eng.start(said_by_unit, name)
    eng.stop(said_by_unit, name, relation, context)
    return wait_done(eng)


def test_a_spoken_order_is_answered_locally_without_calling_the_ai():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="hold fire"))
    res = talk(eng)
    assert (res.status, res.action, res.text, res.unit, res.unit_id) == (
        "command", "hold_fire", "Holding fire.", "Bravo 2", "id1"
    )
    assert llm.calls == [] and llm.profile_calls == []


def test_orders_are_only_taken_from_friendlies():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="hold fire"))
    res = talk(eng, relation="enemy")
    assert res.status == "reply"
    assert len(llm.calls) == 1


def test_the_roster_line_never_reaches_the_ai():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="you hear that full report"))
    talk(eng)
    assert "ROSTER" not in llm.calls[0]["context"]
    assert "Sam Carter" not in llm.calls[0]["context"]


def test_saying_the_name_of_the_unit_already_addressed_just_answers():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Carter what time is it"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter")
    assert res.status == "reply"
    assert llm.calls[0]["context"].startswith("YOU:")


def test_naming_another_squadmate_asks_the_mod_for_that_units_context():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Carter what do you see"))
    res = talk(eng, said_by_unit="n1", name="John Miller")
    assert (res.status, res.unit, res.unit_id) == ("need_context", "Sam Carter", "n2")
    assert llm.calls == []
    assert eng.poll().status == "pending"


def test_the_named_units_context_completes_the_talk_as_that_unit():
    llm = FakeLLM()
    history = PerUnitHistory(5)
    eng = make_engine(llm=llm, history=history, transcriber=FakeTranscriber(text="Carter what do you see"))
    talk(eng, said_by_unit="n1", name="John Miller")
    eng.provide_context("n2", "Sam Carter", "friendly", "YOU: Carter.\nENEMY: none known to you.")
    res = wait_done(eng)
    assert (res.status, res.unit, res.unit_id) == ("reply", "Sam Carter", "n2")
    assert llm.calls[0]["context"] == "YOU: Carter.\nENEMY: none known to you."
    assert llm.profile_calls == [] and llm.calls[0]["profile"] == fallback_profile("civilian")
    assert len(history.turns("n2")) == 1 and history.turns("n1") == []
    assert eng.poll().status == "idle"


def test_naming_a_squadmate_while_no_one_is_in_range_still_works():
    eng = make_engine(transcriber=FakeTranscriber(text="Sam where are you"))
    res = talk(eng, said_by_unit="", name="")
    assert (res.status, res.unit_id) == ("need_context", "n2")


def test_an_order_with_a_name_goes_to_that_squadmate_without_context():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Miller hold fire"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=REPORT + "\nROSTER: n1=Miller;n2=Sam Carter")
    assert (res.status, res.action, res.unit, res.unit_id) == ("command", "hold_fire", "Miller", "n1")
    assert llm.calls == []


def test_an_ambiguous_name_with_the_marked_unit_among_the_matches_goes_to_that_unit():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Miller report"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=ROSTER_REPORT + "\nMARKED_UNIT: n3")
    assert (res.status, res.unit_id) == ("need_context", "n3")
    assert llm.calls == []


def test_two_squadmates_with_the_same_name_make_the_npc_ask_which():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Miller report"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter")
    assert (res.status, res.text, res.unit, res.unit_id) == ("ask", "Which Miller?", "", "")
    assert llm.calls == []
    assert eng.poll().status == "idle"


def test_the_question_is_system_tagged_even_when_the_looked_at_unit_is_one_of_the_candidates():
    eng = make_engine(transcriber=FakeTranscriber(text="Miller report"))
    res = talk(eng, said_by_unit="n1", name="John Miller")
    assert (res.status, res.unit, res.unit_id) == ("ask", "", "")


def test_a_named_squadmate_while_looking_at_another_unit_is_answered_as_the_named_one():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Miller what do you see"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=REPORT + "\nROSTER: n1=Miller;n2=Sam Carter")
    assert (res.status, res.unit, res.unit_id) == ("need_context", "Miller", "n1")
    eng.provide_context("n1", "Miller", "friendly", REPORT)
    res = wait_done(eng)
    assert (res.status, res.unit, res.unit_id) == ("reply", "Miller", "n1")


def test_an_unnamed_order_still_goes_to_the_looked_at_unit():
    eng = make_engine(transcriber=FakeTranscriber(text="hold fire"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter")
    assert (res.status, res.action, res.unit, res.unit_id) == ("command", "hold_fire", "Sam Carter", "n2")


def test_with_no_target_and_no_name_there_is_no_one_to_talk_to():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="what do you see"))
    res = talk(eng, said_by_unit="", name="")
    assert (res.status, res.text) == ("nobody", "Unrecognized.")
    assert llm.calls == []


def test_an_unaddressed_order_goes_to_the_squad():
    eng = make_engine(transcriber=FakeTranscriber(text="follow me"))
    res = talk(eng, said_by_unit="", name="")
    assert (res.status, res.action, res.unit_id) == ("command", "follow_me", "")


def test_context_that_nobody_asked_for_is_rejected():
    with pytest.raises(EngineError):
        make_engine().provide_context("n2", "Sam Carter", "friendly", "YOU: x")


def test_a_new_talk_drops_a_talk_still_waiting_for_context():
    eng = make_engine(transcriber=FakeTranscriber(text="Carter what do you see"))
    talk(eng, said_by_unit="n1", name="John Miller")
    eng._transcriber = FakeTranscriber(text="John hello")
    res = talk(eng, said_by_unit="n1", name="John Miller")
    assert res.status == "reply"
    assert eng.poll().status == "idle"


def test_a_misheard_squadmate_name_is_corrected_before_routing():
    transcriber = FakeTranscriber(text="Millar hold fire")
    eng = make_engine(llm=FakeLLM(), transcriber=transcriber)
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=REPORT + "\nROSTER: n1=Miller;n2=Sam Carter")
    assert (res.status, res.action, res.unit, res.unit_id) == ("command", "hold_fire", "Miller", "n1")


def test_without_a_roster_whisper_gets_no_prompt_and_nothing_is_corrected():

    transcriber = FakeTranscriber(text="Millar hold fire")
    eng = make_engine(transcriber=transcriber)
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=REPORT)
    assert transcriber.prompts == [""]
    assert (res.status, res.action) == ("command", "hold_fire")


# -- map marks come only from the command table, never from the NPC's reply ----------

MARK_REPORT = "\n".join(
    [
        "YOU: Bravo 2, rifleman.",
        "VEHICLE: Truck (Enemy), crew 2, north east, 300 m.",
        "MARKED: the player marked Enemy, spotted by you.",
    ]
)


def test_who_is_that_with_an_npc_reply_naming_a_target_places_no_mark():
    eng = make_engine(llm=FakeLLM(reply="Truck over there. [MARK:E7]"), transcriber=FakeTranscriber(text="who is that"))
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", MARK_REPORT)
    res = wait_done(eng)
    assert res.status == "reply"
    assert res.action == "", "the NPC's reply never places a mark"


def test_mark_that_with_no_name_and_no_mark_in_the_reply_is_a_command_for_the_mod():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="mark that"))
    eng.start("", "")
    eng.stop("", "", "friendly", MARK_REPORT)
    res = wait_done(eng)
    assert (res.status, res.action) == ("command", "mark_here")
    assert llm.calls == []


def test_talk_with_no_name_and_no_order_asks_for_a_name_and_sends_nothing_to_the_ai():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="who is that"))
    eng.start("", "")
    eng.stop("", "", "friendly", MARK_REPORT)
    res = wait_done(eng)
    assert (res.status, res.text) == ("nobody", "Unrecognized.")
    assert llm.calls == []


def test_the_npc_reply_is_kept_as_spoken_text_in_history():
    history = PerUnitHistory(5)
    eng = make_engine(llm=FakeLLM(reply="Truck there."), transcriber=FakeTranscriber(text="who is that"), history=history)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", MARK_REPORT)
    wait_done(eng)
    assert "Truck there." in repr(history.turns("id1"))


# -- section 1 and 4: mark orders for any relation, several units in one order ---------

NUMBERED_ROSTER = REPORT + "\nROSTER: n1=John Miller=1;n2=Sam Carter=2;n3=Pete Miller=3"


def test_clear_the_marks_runs_for_a_hostile_unit_in_range():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="clear the marks"))
    res = talk(eng, relation="enemy")
    assert (res.status, res.action, res.text) == ("command", "mark_clear", "Marks cleared.")
    assert llm.calls == []


def test_other_orders_still_do_not_run_for_a_hostile_unit():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="hold fire"))
    res = talk(eng, relation="enemy")
    assert res.status == "reply"
    assert len(llm.calls) == 1


def test_a_lead_list_order_names_every_unit_with_one_acknowledgement():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="one and three, hold fire"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=NUMBERED_ROSTER)
    assert (res.status, res.action, res.unit_id, res.scope) == ("command", "hold_fire", "n1,n3", "unit")
    assert res.text == "Holding fire."
    assert llm.calls == []
    assert eng.poll().status == "idle", "one command result, nothing else queued"


def test_a_named_weapon_switch_goes_to_that_unit_only():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Miller switch weapons"))
    res = talk(eng, said_by_unit="n2", name="Sam Carter", context=REPORT + "\nROSTER: n1=Miller;n2=Sam Carter")
    assert (res.status, res.action, res.unit, res.unit_id, res.scope) == (
        "command", "switch_weapon", "Miller", "n1", "unit",
    )
    assert llm.calls == []


def test_mark_here_runs_with_no_unit_in_range():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="mark here"))
    eng.start("", "")
    eng.stop("", "", "friendly", "")
    res = wait_done(eng)
    assert (res.status, res.action) == ("command", "mark_here")
    assert llm.calls == []


def test_mark_here_runs_for_a_hostile_unit_in_range():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="mark here"))
    res = talk(eng, relation="enemy")
    assert (res.status, res.action) == ("command", "mark_here")
    assert llm.calls == []


def test_delete_mark_sends_the_number_in_unit_id_with_no_unit_in_range():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="delete mark two"))
    eng.start("", "")
    eng.stop("", "", "friendly", "")
    res = wait_done(eng)
    assert (res.status, res.action, res.unit_id) == ("command", "mark_delete", "2")
    assert llm.calls == []


def test_delete_mark_number_is_not_read_as_unit_two():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="delete mark number two"))
    res = talk(eng, context=NUMBERED_ROSTER)
    assert (res.status, res.action, res.unit_id) == ("command", "mark_delete", "2")
    assert llm.calls == []


def test_a_lead_list_talk_goes_to_the_first_unit_named():
    llm = FakeLLM()
    eng = make_engine(llm=llm, transcriber=FakeTranscriber(text="Sam and Pete, what do you see"))
    res = talk(eng, said_by_unit="n1", name="John Miller", context=NUMBERED_ROSTER)
    assert (res.status, res.unit_id) == ("need_context", "n2")
