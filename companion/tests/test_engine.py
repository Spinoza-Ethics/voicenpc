import time

import pytest

from audio import MicrophoneError
from engine import EMPTY_REPLY, GENERIC_ERROR, Engine, EngineError
from history import History
from llm import GeminiError

import numpy as np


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
    def __init__(self, reply="Roger that.", exc=None):
        self.reply = reply
        self.exc = exc
        self.calls = []

    def generate(self, user_text, unit="", distance="", history=()):
        self.calls.append({"text": user_text, "unit": unit, "distance": distance, "history": list(history)})
        if self.exc:
            raise self.exc
        return self.reply


def wait_done(engine, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        res = engine.poll()
        if res.status != "pending":
            return res
        time.sleep(0.005)
    raise AssertionError("worker did not finish")


def make_engine(recorder=None, transcriber=None, llm=None, history=None):
    return Engine(
        recorder=recorder or FakeRecorder(),
        transcriber=transcriber or FakeTranscriber(),
        llm=llm or FakeLLM(),
        history=history,
    )


def test_happy_path_delivers_reply_once():
    eng = make_engine()
    eng.start("Bravo 2")
    eng.stop("Bravo 2", "15")
    res = wait_done(eng)
    assert (res.status, res.text, res.unit) == ("reply", "Roger that.", "Bravo 2")
    assert eng.poll().status == "idle"


def test_poll_is_pending_while_worker_runs():
    class SlowTranscriber(FakeTranscriber):
        def transcribe(self, samples):
            time.sleep(0.1)
            return "slow"

    eng = make_engine(transcriber=SlowTranscriber())
    eng.start("u")
    eng.stop("u", "1")
    assert eng.poll().status == "pending"
    assert wait_done(eng).status == "reply"


def test_empty_transcript_gives_didnt_catch_that_and_skips_llm():
    llm = FakeLLM()
    eng = make_engine(transcriber=FakeTranscriber(text="   "), llm=llm)
    eng.start("u")
    eng.stop("u", "1")
    res = wait_done(eng)
    assert res.status == "empty"
    assert res.text == EMPTY_REPLY
    assert llm.calls == []


def test_gemini_error_becomes_error_result_not_exception():
    eng = make_engine(llm=FakeLLM(exc=GeminiError("Gemini returned HTTP 500: boom")))
    eng.start("u")
    eng.stop("u", "1")
    res = wait_done(eng)
    assert res.status == "error"
    assert "HTTP 500" in res.text


def test_unexpected_exception_is_contained_as_generic_error():
    eng = make_engine(llm=FakeLLM(exc=RuntimeError("kaboom")))
    eng.start("u")
    eng.stop("u", "1")
    res = wait_done(eng)
    assert res.status == "error"
    assert res.text == GENERIC_ERROR


def test_transcription_failure_is_error_result():
    eng = make_engine(transcriber=FakeTranscriber(exc=RuntimeError("no model")))
    eng.start("u")
    eng.stop("u", "1")
    assert wait_done(eng).status == "error"


def test_stop_without_start_raises():
    with pytest.raises(EngineError):
        make_engine().stop("u", "1")


def test_double_start_raises():
    eng = make_engine()
    eng.start("u")
    with pytest.raises(EngineError):
        eng.start("u")


def test_microphone_failure_on_start_leaves_engine_idle():
    eng = make_engine(recorder=FakeRecorder(fail_start=MicrophoneError("no device")))
    with pytest.raises(MicrophoneError):
        eng.start("u")
    assert eng.recording is False
    with pytest.raises(EngineError):
        eng.stop("u", "1")


def test_history_feeds_later_turns_and_is_capped_at_five():
    llm = FakeLLM()
    eng = make_engine(llm=llm, history=History(5))
    for i in range(7):
        eng.start("u")
        eng.stop("u", "1")
        wait_done(eng)
    assert len(llm.calls[-1]["history"]) == 5
    assert llm.calls[-1]["history"][-1].user == "hello there"


def test_failed_turns_are_not_added_to_history():
    llm = FakeLLM(exc=GeminiError("down"))
    h = History(5)
    eng = make_engine(llm=llm, history=h)
    eng.start("u")
    eng.stop("u", "1")
    wait_done(eng)
    assert len(h) == 0
