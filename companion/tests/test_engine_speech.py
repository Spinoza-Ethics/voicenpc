import threading
import time

from engine import Engine
from llm import GeminiError
from test_engine import REPORT, FakeClock, FakeLLM, FakeRecorder, FakeTranscriber


class FakeSpeech:
    def __init__(self):
        self.gen = 0
        self.said = []
        self.stops = 0

    def generation(self):
        return self.gen

    def say(self, text, unit_id, relation, generation):
        self.said.append((text, unit_id, relation, generation))

    def stop(self):
        self.stops += 1
        self.gen += 1


def make(text="hello there", llm=None, speech=None):
    speech = speech or FakeSpeech()
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(text=text),
        llm=llm or FakeLLM(),
        clock=FakeClock(),
        speech=speech,
    )
    return eng, speech


def run(eng, seconds=5.0):
    """Collect results until the talk is finished."""
    out = []
    deadline = time.time() + seconds
    while time.time() < deadline:
        result = eng.poll()
        if result.status == "pending":
            time.sleep(0.01)
            continue
        if result.status == "idle":
            break
        out.append(result)
    return out


def talk(eng, text_unit="id1", name="Bravo 2", context=REPORT):
    eng.start(text_unit, name)
    eng.stop(text_unit, name, "friendly", context)
    return run(eng)


def test_a_squadmate_reply_is_spoken_by_that_squadmate():
    eng, speech = make(llm=FakeLLM(reply="Roger that."))
    results = talk(eng)
    assert [r.status for r in results] == ["reply"]
    assert speech.said == [("Roger that.", "id1", "friendly", 1)]


def test_an_order_acknowledgement_is_spoken_by_the_squadmate_who_obeys():
    eng, speech = make(text="hold fire")
    results = talk(eng)
    assert results[0].status == "command"
    if results[0].text:
        assert speech.said == [(results[0].text, "id1", "friendly", 1)]
    else:
        assert speech.said == []


def test_system_notes_are_never_spoken():
    eng, speech = make(text="hello there")
    eng.start("", "")
    eng.stop("", "", "friendly", REPORT)
    results = run(eng)
    assert [r.status for r in results] == ["nobody"]
    assert speech.said == []


def test_an_empty_transcript_is_not_spoken():
    eng, speech = make(text="   ")
    results = talk(eng)
    assert [r.status for r in results] == ["empty"]
    assert speech.said == []


def test_a_failed_ai_answer_is_text_only():
    eng, speech = make(llm=FakeLLM(exc=GeminiError("quota")))
    results = talk(eng)
    assert [r.status for r in results] == ["error"]
    assert speech.said == []


def test_every_press_cuts_the_speech_of_the_last_one():
    eng, speech = make()
    talk(eng)
    talk(eng)
    assert speech.stops == 2


def test_each_talk_is_spoken_under_its_own_press_generation():
    eng, speech = make(llm=FakeLLM(reply="Yes."))
    talk(eng)
    talk(eng)
    assert [item[3] for item in speech.said] == [1, 2]


class GatedLLM(FakeLLM):
    """Blocks the first answer until released, so a new press can overtake it."""

    def __init__(self):
        super().__init__()
        self.first_started = threading.Event()
        self.first_finished = threading.Event()
        self.release_first = threading.Event()

    def generate(self, user_text, relation="friendly", context="", history=(), profile=""):
        self.calls.append({"text": user_text, "relation": relation, "context": context, "history": list(history), "profile": profile})
        if user_text.startswith("first"):
            self.first_started.set()
            self.release_first.wait(2)
            self.first_finished.set()
            return "old reply"
        return "new reply"


def wait_until(predicate, seconds=2.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def test_a_new_press_during_processing_drops_the_old_answer_and_answers_the_new_one():
    llm = GatedLLM()
    eng, speech = make(text="first", llm=llm)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    assert llm.first_started.wait(2)

    eng._transcriber = FakeTranscriber(text="second")
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    llm.release_first.set()
    assert llm.first_finished.wait(2)

    results = run(eng)
    assert [(r.status, r.text) for r in results] == [("reply", "new reply")]
    assert speech.said == [("new reply", "id1", "friendly", 2)]


def test_a_new_press_clears_a_reply_queued_from_the_old_talk():
    llm = FakeLLM(reply="old reply")
    eng, speech = make(llm=llm)
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    assert wait_until(lambda: len(eng._results) == 1)

    llm.reply = "new reply"
    eng._transcriber = FakeTranscriber(text="second")
    eng.start("id1", "Bravo 2")
    eng.stop("id1", "Bravo 2", "friendly", REPORT)
    results = run(eng)
    assert [(r.status, r.text) for r in results] == [("reply", "new reply")]
    assert [item for item in speech.said if item[3] == 2] == [("new reply", "id1", "friendly", 2)]

