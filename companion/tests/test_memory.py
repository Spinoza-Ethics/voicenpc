import time

import numpy as np

from engine import Engine
from history import PerUnitHistory
from memory import BATCH, FACT_CHARS, MAX_CHARS, MAX_FACTS, Exchange, SquadMemory, parse_facts, render_exchanges
from test_engine import REPORT, FakeClock, FakeLLM, FakeRecorder, FakeTranscriber, wait_done


def exchange(n):
    return Exchange(speaker="Jones", said=f"question {n}", reply=f"answer {n}")


# -- parsing -------------------------------------------------------------------------

def test_parse_takes_bullet_lines_and_ignores_none_and_prose():
    text = "- Jones: from Chicago\nsome preamble\n- Jones: has a brother\nNONE"
    assert parse_facts(text) == ["Jones: from Chicago", "Jones: has a brother"]


def test_parse_none_gives_no_facts():
    assert parse_facts("NONE") == []


def test_parse_keeps_at_most_three_facts_and_cuts_long_ones():
    text = "\n".join(f"- fact {n}" for n in range(6)) + "\n- " + "x" * 300
    facts = parse_facts(text)
    assert len(facts) == 3
    assert all(len(f) <= FACT_CHARS for f in parse_facts("- " + "y" * 300))


def test_render_lists_each_exchange_once():
    rendered = render_exchanges([exchange(1), exchange(2)])
    assert rendered.count("\n") == 1
    assert 'player said "question 2"' in rendered


# -- batching and caps ------------------------------------------------------------------

def test_a_batch_is_returned_only_when_full():
    memory = SquadMemory(batch=BATCH)
    results = [memory.add("Jones", f"q{n}", f"a{n}") for n in range(BATCH)]
    assert results[:-1] == [[]] * (BATCH - 1)
    assert len(results[-1]) == BATCH


def test_the_batch_is_cleared_after_it_is_returned():
    memory = SquadMemory(batch=2)
    memory.add("Jones", "q", "a")
    memory.add("Jones", "q", "a")
    assert memory.add("Jones", "q", "a") == []


def test_facts_are_not_repeated():
    memory = SquadMemory()
    memory.merge(["Jones: from Chicago"])
    memory.merge(["Jones: from Chicago"])
    assert memory.facts() == ["Jones: from Chicago"]


def test_the_oldest_facts_are_dropped_past_the_count_cap():
    memory = SquadMemory()
    memory.merge([f"fact {n}" for n in range(MAX_FACTS + 5)])
    facts = memory.facts()
    assert len(facts) == MAX_FACTS
    assert facts[-1] == f"fact {MAX_FACTS + 4}"


def test_the_oldest_facts_are_dropped_past_the_size_cap():
    memory = SquadMemory()
    memory.merge(["z" * FACT_CHARS for _ in range(MAX_FACTS)])
    memory.merge(["newest fact"])
    assert sum(len(f) for f in memory.facts()) <= MAX_CHARS
    assert memory.facts()[-1] == "newest fact"


def test_as_text_is_empty_until_there_are_facts():
    memory = SquadMemory()
    assert memory.as_text() == ""
    memory.merge(["Jones: from Chicago", "Miller: knows the bridge"])
    assert memory.as_text() == "MEMORY: Jones: from Chicago | Miller: knows the bridge"


def test_clear_forgets_facts_and_pending_exchanges():
    memory = SquadMemory(batch=4)
    memory.merge(["Jones: from Chicago"])
    memory.add("Jones", "q", "a")
    memory.clear()
    assert memory.facts() == []
    assert memory.add("Jones", "q", "a") == []  # the old pending exchange was dropped too


# -- the engine: facts reach the next question ---------------------------------------------

class RecordingLLM:
    def __init__(self):
        self.contexts = []
        self.condensed = 0

    def generate(self, user_text, relation="friendly", context="", history=(), profile=""):
        self.contexts.append(context)
        return "Copy."

    def summarize_memory(self, existing, batch):
        self.condensed += 1
        return ["Jones: from Chicago"]


def test_a_new_session_starts_with_no_history_and_no_memory():
    llm = FakeLLM(reply="Copy.")
    memory = SquadMemory()
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(text="where are you from"),
        llm=llm,
        history=PerUnitHistory(5),
        memory=memory,
        clock=FakeClock(),
    )
    eng.start("id1", "Jones", session="run-1")
    eng.stop("id1", "Jones", "friendly", REPORT)
    wait_done(eng)
    assert llm.calls[-1]["history"] == []

    memory.merge(["Jones: from Chicago"])
    eng.start("id1", "Jones", session="run-1")
    eng.stop("id1", "Jones", "friendly", REPORT)
    wait_done(eng)
    assert len(llm.calls[-1]["history"]) == 1
    assert "MEMORY: Jones: from Chicago" in llm.calls[-1]["context"]

    eng.start("id1", "Jones", session="run-2")
    eng.stop("id1", "Jones", "friendly", REPORT)
    wait_done(eng)
    assert llm.calls[-1]["history"] == []
    assert "MEMORY:" not in llm.calls[-1]["context"]


class GatedCondenseLLM(FakeLLM):
    def __init__(self):
        super().__init__(reply="Copy.")
        import threading

        self.started = threading.Event()
        self.release = threading.Event()
        self.finished = threading.Event()

    def summarize_memory(self, existing, batch):
        self.started.set()
        self.release.wait(2)
        self.finished.set()
        return ["Jones: from Chicago"]


def test_a_new_session_drops_a_memory_condense_from_the_old_session():
    llm = GatedCondenseLLM()
    memory = SquadMemory()
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(text="where are you from"),
        llm=llm,
        memory=memory,
        clock=FakeClock(),
    )
    for _ in range(BATCH):
        eng.start("id1", "Jones", session="run-1")
        eng.stop("id1", "Jones", "friendly", REPORT)
        wait_done(eng)
    assert llm.started.wait(2)

    eng.start("id1", "Jones", session="run-2")
    llm.release.set()
    assert llm.finished.wait(2)
    time.sleep(0.05)
    assert memory.facts() == []


def test_a_new_session_discards_a_recording_left_open_by_the_old_session():
    recorder = FakeRecorder()
    eng = Engine(
        recorder=recorder,
        transcriber=FakeTranscriber(),
        llm=FakeLLM(),
        clock=FakeClock(),
    )
    eng.start("id1", "Jones", session="run-1")
    eng.start("id1", "Jones", session="run-2")
    assert eng.recording
    assert recorder.stops == 1


def test_facts_from_earlier_talks_reach_the_next_question():
    llm = RecordingLLM()
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(text="where are you from"),
        llm=llm,
        clock=FakeClock(),
    )
    for _ in range(BATCH):
        eng.start("id1", "Jones")
        eng.stop("id1", "Jones", "friendly", REPORT)
        _drain(eng)
    deadline = time.time() + 3
    while not eng._memory.facts() and time.time() < deadline:
        time.sleep(0.01)
    assert llm.condensed == 1

    eng.start("id2", "Miller")
    eng.stop("id2", "Miller", "friendly", REPORT)
    _drain(eng)
    assert "MEMORY: Jones: from Chicago" in llm.contexts[-1]


def _drain(eng):
    end = time.time() + 5
    while time.time() < end:
        result = eng.poll()
        if result.status == "idle":
            return
        time.sleep(0.01)


def test_the_model_call_condenses_a_batch_into_facts_and_sends_the_exchanges():
    import json

    from llm import GeminiClient

    sent = {}

    def transport(url, headers, body, timeout):
        sent["body"] = json.loads(body)
        reply = {"candidates": [{"content": {"parts": [{"text": "- Jones: from Chicago"}]}}]}
        return 200, json.dumps(reply).encode("utf-8")

    client = GeminiClient("key", "model", transport=transport)
    facts = client.summarize_memory(["Miller: knows the bridge"], [exchange(1)])
    assert facts == ["Jones: from Chicago"]
    prompt = sent["body"]["contents"][0]["parts"][0]["text"]
    assert "Miller: knows the bridge" in prompt and "question 1" in prompt
