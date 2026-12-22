"""Conversation focus: an unnamed talk keeps going to the last addressee for focus_timeout_s."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import TalkSettings  # noqa: E402
from engine import Engine  # noqa: E402
from history import PerUnitHistory  # noqa: E402

from test_engine import FakeClock, FakeLLM, FakeRecorder, FakeTranscriber  # noqa: E402
from test_engine_team import drive  # noqa: E402

ROSTER = "ROSTER: n1=John Miller;n2=Sam Carter;n3=Pete Miller"
ROSTER_REPORT = "\n".join(["YOU: Bravo 2, rifleman.", ROSTER])
UNRECOGNIZED = ("nobody", "Unrecognized.")


def make(clock=None, llm=None, talk=None):
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(),
        llm=llm or FakeLLM(),
        history=PerUnitHistory(5),
        clock=clock or FakeClock(),
        talk=talk,
        rng=random.Random(0),
    )
    return eng


def say(eng, text, context=ROSTER_REPORT):
    """One unnamed-by-the-mod talk (the mod sends no unit), answered by drive() like the mod would."""
    eng._transcriber = FakeTranscriber(text=text)
    eng.start("", "")
    eng.stop("", "", "friendly", context)
    return drive(eng)


def pairs(results):
    return [(r.status, r.unit_id) for r in results]


def test_plain_speech_after_a_named_squadmate_goes_to_that_squadmate():
    eng = make()
    assert pairs(say(eng, "Carter what do you see")) == [("need_context", "n2"), ("reply", "n2")]
    assert pairs(say(eng, "and what about the enemy")) == [("need_context", "n2"), ("reply", "n2")]


def test_a_new_name_switches_the_focus():
    eng = make()
    say(eng, "Carter what do you see")
    assert pairs(say(eng, "Pete what do you see")) == [("need_context", "n3"), ("reply", "n3")]
    assert pairs(say(eng, "and the enemy")) == [("need_context", "n3"), ("reply", "n3")]


def test_a_named_order_also_sets_the_focus():
    eng = make()
    res = say(eng, "Carter hold fire")
    assert (res[0].status, res[0].action, res[0].unit_id) == ("command", "hold_fire", "n2")
    assert pairs(say(eng, "what do you see")) == [("need_context", "n2"), ("reply", "n2")]


def test_an_unnamed_order_still_goes_to_the_squad_and_not_the_focus():
    eng = make()
    say(eng, "Carter what do you see")
    res = say(eng, "hold fire")
    assert (res[0].status, res[0].action, res[0].unit_id) == ("command", "hold_fire", "")


def test_a_lead_list_focus_is_answered_by_every_unit_named():
    eng = make()
    say(eng, "Sam and Pete, what do you see")
    assert pairs(say(eng, "anything else")) == [
        ("need_context", "n2"), ("reply", "n2"), ("need_context", "n3"), ("reply", "n3"),
    ]


def test_a_team_address_makes_the_follow_up_a_team_talk():
    llm = FakeLLM()
    eng = make(llm=llm)
    say(eng, "team how are you")
    res = say(eng, "and the weather")
    replies = [r for r in res if r.status == "reply"]
    assert replies and all(r.scope == "team" for r in replies)
    assert "TEAM TALK" in llm.calls[-1]["text"]


def test_an_ambiguous_name_keeps_the_old_focus():
    eng = make()
    say(eng, "Carter what do you see")
    assert [r.status for r in say(eng, "Miller report")] == ["ask"]
    assert pairs(say(eng, "what do you see")) == [("need_context", "n2"), ("reply", "n2")]


def test_focus_expires_after_sixty_seconds_of_silence():
    clock = FakeClock()
    eng = make(clock=clock)
    say(eng, "Carter what do you see")
    clock.advance(60.0)
    res = say(eng, "and the enemy")
    assert [(r.status, r.text) for r in res] == [UNRECOGNIZED]


def test_focus_is_still_live_just_before_sixty_seconds():
    clock = FakeClock()
    eng = make(clock=clock)
    say(eng, "Carter what do you see")
    clock.advance(59.9)
    assert pairs(say(eng, "and the enemy")) == [("need_context", "n2"), ("reply", "n2")]


def test_an_answered_talk_restarts_the_focus_timeout():
    clock = FakeClock()
    eng = make(clock=clock)
    say(eng, "Carter what do you see")
    clock.advance(50.0)
    say(eng, "and the enemy")
    clock.advance(50.0)  # 100 s after the first address, 50 s after the last answer
    assert pairs(say(eng, "anything else")) == [("need_context", "n2"), ("reply", "n2")]


def test_the_timeout_follows_the_talk_settings():
    clock = FakeClock()
    eng = make(clock=clock, talk=TalkSettings(focus_timeout_s=10.0))
    say(eng, "Carter what do you see")
    clock.advance(10.0)
    assert [(r.status, r.text) for r in say(eng, "anything else")] == [UNRECOGNIZED]


def test_with_no_focus_and_no_name_the_reply_is_unrecognized_and_nothing_reaches_the_ai():
    llm = FakeLLM()
    eng = make(llm=llm)
    assert [(r.status, r.text) for r in say(eng, "what do you see")] == [UNRECOGNIZED]
    assert llm.calls == []


def test_a_focused_unit_that_left_the_squad_is_dropped():
    eng = make()
    say(eng, "Carter what do you see")
    gone = "YOU: Bravo 2, rifleman.\nROSTER: n1=John Miller;n3=Pete Miller"
    assert [(r.status, r.text) for r in say(eng, "and the enemy", context=gone)] == [UNRECOGNIZED]
