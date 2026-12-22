"""Engine behaviour for unit-addressed and team-addressed talks."""

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import Engine  # noqa: E402
from history import PerUnitHistory  # noqa: E402
from llm import GeminiError  # noqa: E402

from test_engine import FakeLLM, FakeRecorder, FakeTranscriber  # noqa: E402

ROSTER_LINE = "ROSTER: n1=John Miller=1;n2=Sam Carter=2;n3=Ana Lopez=3"
REPORT = "\n".join(["NAME: John Miller", "YOU: your name is John Miller. Rifleman.", "SQUAD: Sam Carter, rifleman.", ROSTER_LINE])


def make(text, seed=0, llm=None):
    llm = llm or FakeLLM()
    eng = Engine(
        recorder=FakeRecorder(),
        transcriber=FakeTranscriber(text=text),
        llm=llm,
        history=PerUnitHistory(5),
        rng=random.Random(seed),
    )
    return eng, llm


def drive(eng, timeout=3.0):
    """Poll until the talk's final result, answering every need_context like the mod would."""
    out = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = eng.poll()
        if r.status == "pending":
            time.sleep(0.005)
            continue
        if r.status == "idle":
            break
        if r.status == "need_context":
            eng.provide_context(r.unit_id, r.unit, "friendly", f"YOU: {r.unit}.\nSQUAD: two others with you.")
            out.append(r)
            continue
        out.append(r)
        if not r.more:
            break
    else:
        raise AssertionError("talk did not finish")
    return out


def say(text, seed=0, llm=None, unit="n1", name="John Miller", context=REPORT):
    eng, llm = make(text, seed, llm)
    eng.start(unit, name)
    eng.stop(unit, name, "friendly", context)
    return drive(eng), eng, llm


def test_a_numbered_unit_order_goes_to_that_unit_only():
    results, _, llm = say("unit 2 hold position")
    assert len(results) == 1
    r = results[0]
    assert (r.status, r.action, r.unit_id, r.scope, r.more) == ("command", "hold_position", "n2", "unit", False)
    assert llm.calls == []


def test_a_named_order_is_scoped_to_that_unit():
    results, _, _ = say("Miller hold position")
    assert [(r.unit_id, r.scope) for r in results] == [("n1", "unit")]


def test_a_named_formation_forms_the_whole_squad_not_just_that_unit():
    for text, action in [("Miller column", "formation_column"), ("Miller, stag column", "formation_stag_column")]:
        results, eng, llm = say(text)
        assert results and all(r.status == "command" and r.scope == "team" and r.action == action for r in results)
        assert all(r.more for r in results[:-1]) and not results[-1].more
        assert eng.poll().status == "idle"
        assert llm.calls == []


def test_a_named_speed_change_applies_to_the_whole_squad():
    results, _, llm = say("Miller, full speed")
    assert results and all(r.scope == "team" and r.action == "speed_full" for r in results)
    assert llm.calls == []


def test_team_order_gets_zero_to_two_acknowledgements_and_always_ends():
    counts = set()
    for seed in range(40):
        results, eng, llm = say("team follow me", seed=seed)
        assert all(r.status == "command" and r.scope == "team" and r.action == "follow_me" for r in results)
        assert all(r.more for r in results[:-1]) and not results[-1].more
        assert len(results) <= 2
        assert eng.poll().status == "idle"
        assert llm.calls == []
        counts.add(sum(1 for r in results if r.text))
    assert counts == {0, 1, 2}


def test_team_order_with_no_acknowledgement_still_sends_a_command_with_no_text():
    for seed in range(200):
        results, _, _ = say("team hold fire", seed=seed)
        if len(results) == 1 and results[0].text == "":
            assert (results[0].status, results[0].scope, results[0].action) == ("command", "team", "hold_fire")
            assert results[0].more is False
            return
    raise AssertionError("no seed gave the silent team order")


def test_team_chat_is_answered_by_one_or_two_different_squadmates():
    seen = set()
    for seed in range(30):
        results, eng, llm = say("team how are you holding up", seed=seed)
        replies = [r for r in results if r.status != "need_context"]
        assert 1 <= len(replies) <= 2
        assert all(r.status == "reply" and r.scope == "team" for r in replies)
        names = [r.unit for r in replies]
        assert len(set(names)) == len(names)
        assert all(r.unit_id in {"n1", "n2", "n3"} for r in replies)
        assert [r.more for r in replies] == ([True, False] if len(replies) == 2 else [False])
        assert eng.poll().status == "idle"
        seen.add(len(replies))
    assert seen == {1, 2}


def test_second_speaker_is_told_what_the_first_said_and_not_to_repeat_it():
    for seed in range(60):
        results, _, llm = say("team how are you holding up", seed=seed)
        replies = [r for r in results if r.status == "reply"]
        if len(replies) == 2:
            second_prompt = llm.calls[-1]["text"]
            assert "TEAM CHAT SO FAR" in second_prompt
            assert replies[0].text in second_prompt
            assert "do not repeat" in second_prompt.lower()
            assert llm.calls[0]["text"].startswith("team how are you holding up")
            return
    raise AssertionError("no seed gave two speakers")


def test_team_talk_tells_the_model_to_speak_as_the_squad():
    _, _, llm = say("team how are you holding up", seed=0)
    first_prompt = llm.calls[0]["text"]
    assert 'Speak as "we", "us" or "our". Do not say "I".' in first_prompt
    assert first_prompt.startswith("team how are you holding up\n")


def test_named_squadmate_talk_does_not_get_the_team_note():
    _, _, llm = say("Miller, how are you holding up", seed=0)
    assert llm.calls
    assert all("TEAM TALK" not in call["text"] for call in llm.calls)


def test_team_talk_uses_the_squad_slice_of_the_situation():
    llm = FakeLLM()
    say("team how are you holding up", seed=0, llm=llm)
    assert "SQUAD:" in llm.calls[0]["context"]


def test_team_talk_with_a_squadmate_needing_context_asks_the_mod_for_it():
    for seed in range(60):
        eng, llm = make("team status report", seed)
        eng.start("n1", "John Miller")
        eng.stop("n1", "John Miller", "friendly", REPORT)
        seen = drive(eng)
        if any(r.status == "need_context" for r in seen):
            assert all(r.unit_id != "n1" for r in seen if r.status == "need_context")
            assert seen[-1].status == "reply" and not seen[-1].more
            return
    raise AssertionError("no seed asked a squadmate for context")


def test_squad_with_no_roster_falls_back_to_the_unit_in_range():
    llm = FakeLLM()
    results, _, _ = say("team how are you", seed=0, llm=llm, context="YOU: Bravo 2, rifleman.")
    assert [r.unit_id for r in results] == ["n1"]
    assert len(llm.calls) == 1


def test_team_talk_with_nobody_at_all_says_no_one_to_talk_to():
    results, _, llm = say("team how are you", context="YOU: Bravo 2, rifleman.", unit="", name="")
    assert [r.status for r in results] == ["nobody"]
    assert llm.calls == []


def test_unaddressed_orders_keep_the_legacy_result_with_no_scope():
    results, _, _ = say("crouch", unit="n1")
    assert [(r.status, r.scope, r.more) for r in results] == [("command", "", False)]


def test_a_named_squadmate_reply_is_not_team_scoped_and_keeps_its_name():
    results, _, _ = say("Miller how are you", unit="n2", name="Sam Carter")
    replies = [r for r in results if r.status == "reply"]
    assert [(r.unit, r.unit_id, r.scope) for r in replies] == [("John Miller", "n1", "")]


def test_a_team_talk_reply_keeps_the_speakers_real_name_in_unit():
    results, _, _ = say("team how are you holding up", seed=0)
    replies = [r for r in results if r.status == "reply"]
    assert replies and all(r.scope == "team" and r.unit in {"John Miller", "Sam Carter", "Ana Lopez"} for r in replies)


def test_a_failed_answer_is_not_passed_to_the_next_speaker_as_chat():
    class FirstFailsLLM(FakeLLM):
        def generate(self, user_text, **kwargs):
            if not self.calls:
                self.calls.append({"text": user_text})
                raise GeminiError("down")
            return super().generate(user_text, **kwargs)

    llm = FirstFailsLLM()
    for seed in range(60):
        llm.calls.clear()
        results, _, _ = say("team how are you holding up", seed=seed, llm=llm)
        replies = [r for r in results if r.status != "need_context"]
        if len(replies) == 2 and replies[0].status == "error":
            assert "TEAM CHAT SO FAR" not in llm.calls[-1]["text"]
            return
    raise AssertionError("no seed gave an error followed by a second speaker")


def test_a_need_context_result_says_the_talk_continues():
    seen = []
    for seed in range(60):
        eng, _ = make("team status report", seed)
        eng.start("n1", "John Miller")
        eng.stop("n1", "John Miller", "friendly", REPORT)
        seen = [r for r in drive(eng) if r.status == "need_context"]
        if seen:
            break
    assert seen and all(r.more for r in seen)


def test_a_team_equipment_order_goes_to_the_team_with_no_ai_call():
    results, eng, llm = say("team lasers on")
    assert results and all(r.status == "command" and r.scope == "team" and r.action == "lasers_on" for r in results)
    assert eng.poll().status == "idle"
    assert llm.calls == []


def test_a_named_equipment_order_is_scoped_to_that_unit():
    results, _, llm = say("Miller, put away silencers")
    assert [(r.status, r.action, r.unit_id, r.scope) for r in results] == [("command", "put_away_kit", "n1", "unit")]
    assert llm.calls == []


def test_an_unnamed_equipment_order_is_answered_without_the_ai():
    results, _, llm = say("lights on")
    assert [(r.status, r.action) for r in results] == [("command", "lights_on")]
    assert llm.calls == []



def test_a_named_watch_direction_goes_to_that_unit_only():
    results, _, llm = say("Miller, watch north")
    assert [(r.unit_id, r.scope, r.action) for r in results if r.status == "command"] == [
        ("n1", "unit", "watch_north"),
    ]
    assert llm.calls == []


def test_an_unnamed_watch_direction_goes_to_the_whole_team():
    results, eng, llm = say("watch north east")
    assert results and all(r.status == "command" and r.scope == "team" and r.action == "watch_north_east" for r in results)
    assert eng.poll().status == "idle"
    assert llm.calls == []


def test_a_named_list_of_squadmates_all_reply_to_talk():
    results, _, llm = say("Miller and Ana, how you doing today", seed=0)
    replies = [r for r in results if r.status == "reply"]
    assert [r.unit_id for r in replies] == ["n1", "n3"]
    assert [r.more for r in replies] == [True, False]
    assert all(r.scope == "" for r in replies)


def test_a_unit_number_list_colours_every_listed_unit_in_one_order():
    results, eng, llm = say("2, 3 assign team blue", seed=0)
    assert [(r.status, r.action, r.unit_id, r.scope) for r in results] == [
        ("command", "team_blue", "n2,n3", "unit"),
    ]
    assert eng.poll().status == "idle"
    assert llm.calls == []


def test_a_number_list_with_should_colours_the_listed_units():
    results, _, _ = say("2, 3 should assign team red", seed=0)
    assert [(r.status, r.action, r.unit_id, r.scope) for r in results] == [
        ("command", "team_red", "n2,n3", "unit"),
    ]
