import time

import numpy as np
import pytest

from audio import MicrophoneError
from config import TalkSettings
from engine import EMPTY_REPLY, GENERIC_ERROR, Engine, EngineError
from history import PerUnitHistory
from llm import GeminiError
from profiles import ProfileStore, fallback_profile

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

    def start(self):
        if self.fail_start:
            raise self.fail_start
        self.started += 1
        self.running = True

    def stop(self):
        self.running = False
        return np.ones(16000, dtype="float32")


class FakeTranscriber:
    def __init__(self, text="hello there", exc=None):
        self.text = text
        self.exc = exc

    def transcribe(self, samples):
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


def make_engine(recorder=None, transcriber=None, llm=None, history=None, talk=None, profiles=None):
    return Engine(
        recorder=recorder or FakeRecorder(),
        transcriber=transcriber or FakeTranscriber(),
        llm=llm or FakeLLM(),
        history=history,
        talk=talk,
        profiles=profiles,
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


def test_profile_is_made_once_per_unit_and_reused():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    for _ in range(3):
        eng.start("id1", "Bravo 2")
        eng.stop("id1", "Bravo 2", "friendly", REPORT)
        wait_done(eng)
    assert len(llm.profile_calls) == 1
    assert llm.calls[-1]["profile"] == "Life of Bravo 2."


def test_profile_role_comes_from_the_gear_in_the_report():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    wait_done(eng)
    assert llm.profile_calls[0] == ("Bravo 2", "friendly", "soldier")


def test_failed_profile_uses_fallback_and_is_retried_next_time():
    llm = FakeLLM(profile_exc=GeminiError("down"))
    eng = make_engine(llm=llm)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    res = wait_done(eng)
    assert res.status == "reply"
    assert llm.calls[0]["profile"] == fallback_profile("soldier")
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    wait_done(eng)
    assert len(llm.profile_calls) == 2


def test_unknown_relation_is_normalised_to_friendly():
    llm = FakeLLM()
    eng = make_engine(llm=llm)
    eng.start("id1", "x")
    eng.stop("id1", "x", "martian", "")
    assert wait_done(eng).relation == "friendly"
    assert llm.calls[0]["relation"] == "friendly"


def test_poll_is_pending_while_worker_runs():
    class SlowTranscriber(FakeTranscriber):
        def transcribe(self, samples):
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


def test_double_start_raises():
    eng = make_engine()
    eng.start("id1", "u")
    with pytest.raises(EngineError):
        eng.start("id1", "u")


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


def test_first_profile_wins_when_two_talks_race_to_make_one():
    store = ProfileStore()

    class RacingLLM(FakeLLM):
        def make_profile(self, name, relation, role):
            # Another talk to the same NPC finishes first while this one is in flight.
            store.put("id1", "Made first.")
            return super().make_profile(name, relation, role)

    llm = RacingLLM()
    eng = make_engine(llm=llm, profiles=store)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    wait_done(eng)
    assert llm.calls[0]["profile"] == "Made first."
    assert store.get("id1") == "Made first."

