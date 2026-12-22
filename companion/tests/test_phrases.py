"""voice.toml: the loader accepts good edits and names the entry that is wrong."""

import re
import tomllib
from pathlib import Path

import pytest

from commands import COMMANDS, MARK_PLACE_ACTIONS
from phrases import PHRASES, REPLY_PLACEHOLDERS, PhraseFileError, load_phrases, parse_phrases, phrase_file_path
from profiles import fallback_profile


def _data() -> dict:
    return tomllib.loads(phrase_file_path().read_text(encoding="utf-8"))


def _with_command(**fields) -> dict:
    data = _data()
    data["command"].append({"action": "test_order", "ack": "Ok.", "phrases": ["test order"], **fields})
    return data


def test_the_shipped_phrase_file_loads_and_has_the_orders():
    assert len(PHRASES.commands) == len(COMMANDS)
    assert any(command.action == "hold_fire" for command in COMMANDS)


def test_the_four_voice_mark_actions_are_placed_marks():
    assert MARK_PLACE_ACTIONS == {"mark_here", "mark_enemy", "mark_vehicle", "mark_building"}


def test_a_new_command_is_loaded_with_its_phrases():
    phrases = parse_phrases(_with_command())
    added = [entry for entry in phrases.commands if entry.action == "test_order"]
    assert len(added) == 1
    assert added[0].phrases == ("test order",)
    assert added[0].exact == ()
    assert added[0].ack == "Ok."


def test_phrases_are_lower_cased_and_spaces_are_tidied():
    phrases = parse_phrases(_with_command(phrases=["  Test   ORDER "]))
    assert [e for e in phrases.commands if e.action == "test_order"][0].phrases == ("test order",)


def test_exact_only_makes_every_phrase_exact():
    phrases = parse_phrases(_with_command(phrases=["a", "b"], exact_only=True))
    entry = [e for e in phrases.commands if e.action == "test_order"][0]
    assert entry.exact == ("a", "b")


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"phrases": ["watch my 6"]}, "Write numbers as words"),
        ({"phrases": ["hold fire!"]}, "characters other than a-z"),
        ({"phrases": []}, "at least one phrase"),
        ({"phrases": ["ok"], "exact": ["nope"]}, "exact lists"),
        ({"phrase": ["typo"]}, "unknown field"),
        ({"ack": ""}, "ack must be"),
        ({"mark_place": "yes"}, "mark_place must be true or false"),
    ],
)
def test_a_bad_command_entry_is_refused_with_the_reason(fields, message):
    with pytest.raises(PhraseFileError, match=message):
        parse_phrases(_with_command(**fields))


def test_an_action_name_must_be_lower_case_letters_and_underscores():
    data = _data()
    data["command"].append({"action": "Hold Fire", "ack": "x", "phrases": ["x"]})
    with pytest.raises(PhraseFileError, match="action must be"):
        parse_phrases(data)


def test_a_duplicate_action_is_refused():
    data = _data()
    data["command"].append({"action": "hold_fire", "ack": "x", "phrases": ["x"]})
    with pytest.raises(PhraseFileError, match="listed twice"):
        parse_phrases(data)


def test_a_misspelled_section_is_refused():
    data = _data()
    data["setings"] = {}
    with pytest.raises(PhraseFileError, match="unknown field"):
        parse_phrases(data)


def test_a_missing_file_says_where_it_must_be(tmp_path: Path):
    with pytest.raises(PhraseFileError, match="not found"):
        load_phrases(tmp_path / "voice.toml")


def test_invalid_toml_names_the_file(tmp_path: Path):
    bad = tmp_path / "voice.toml"
    bad.write_text("[[command]\naction = ", encoding="utf-8")
    with pytest.raises(PhraseFileError, match="not valid TOML"):
        load_phrases(bad)


def test_the_shipped_file_has_every_prompt_and_reply():
    assert set(PHRASES.replies) == set(REPLY_PLACEHOLDERS)
    assert set(PHRASES.prompts.personas) == {"friendly", "enemy", "civilian"}
    assert PHRASES.prompts.base_rules.startswith("You are a person standing in an Arma 3 world")
    assert PHRASES.prompts.advice_rules.startswith("You are a squad member on the player's side")


def test_the_shipped_replies_use_exactly_their_declared_placeholders():
    for key, text in PHRASES.replies.items():
        found = set(re.findall(r"\{([a-z_]+)\}", text))
        assert found == set(REPLY_PLACEHOLDERS[key]), key
        text.format(**{name: "x" for name in found})  # must not raise at reply time


def _with_reply(key: str, text: str) -> dict:
    data = _data()
    data["replies"][key] = text
    return data


@pytest.mark.parametrize(
    "key, text, message",
    [
        ("empty_reply", "", "non-empty text"),
        ("which_unit", "Which {name}?", "placeholders must be"),
        ("empty_reply", "Didn't catch {that}.", "placeholders must be"),
        ("ai_error", "AI error: {error}}", "stray brace"),
    ],
)
def test_a_bad_reply_is_refused_with_the_key_named(key, text, message):
    with pytest.raises(PhraseFileError, match=message):
        parse_phrases(_with_reply(key, text))


def test_a_missing_reply_is_refused():
    data = _data()
    del data["replies"]["nobody_reply"]
    with pytest.raises(PhraseFileError, match="nobody_reply"):
        parse_phrases(data)


def test_an_unknown_reply_key_is_refused():
    data = _with_reply("made_up_reply", "Hi.")
    with pytest.raises(PhraseFileError, match="made_up_reply"):
        parse_phrases(data)


def test_a_missing_persona_is_refused():
    data = _data()
    del data["prompts"]["personas"]["civilian"]
    with pytest.raises(PhraseFileError, match="civilian"):
        parse_phrases(data)


def test_empty_prompt_text_is_refused():
    data = _data()
    data["prompts"]["advice_rules"] = "   "
    with pytest.raises(PhraseFileError, match="advice_rules must be non-empty"):
        parse_phrases(data)


def test_the_shipped_file_has_both_fallback_profiles():
    assert set(PHRASES.profiles) == {"soldier", "civilian"}
    assert all(text.strip() for text in PHRASES.profiles.values())
    assert fallback_profile("soldier") == PHRASES.profiles["soldier"]
    assert fallback_profile("civilian") == PHRASES.profiles["civilian"]


def test_a_missing_or_unknown_fallback_profile_is_refused():
    data = _data()
    del data["profiles"]["civilian"]
    with pytest.raises(PhraseFileError, match="civilian"):
        parse_phrases(data)
    data = _data()
    data["profiles"]["wizard"] = "Casts spells."
    with pytest.raises(PhraseFileError, match="wizard"):
        parse_phrases(data)


def test_the_shipped_reply_limits_are_whole_numbers_with_target_at_most_hard():
    assert PHRASES.reply_target_chars <= PHRASES.reply_hard_chars
    assert PHRASES.advice_target_chars <= PHRASES.advice_hard_chars


def test_the_prompt_numbers_match_the_reply_limits():
    assert f"{PHRASES.reply_target_chars} characters" in PHRASES.prompts.base_rules
    assert f"{PHRASES.advice_target_chars} characters" in PHRASES.prompts.advice_rules


@pytest.mark.parametrize(
    "key, value, message",
    [
        ("reply_target_chars", "240", "whole number of characters"),
        ("reply_hard_chars", 0, "whole number of characters"),
        ("advice_hard_chars", True, "whole number of characters"),
        ("reply_target_chars", 400, "is larger than reply_hard_chars"),
        ("advice_target_chars", 600, "is larger than advice_hard_chars"),
    ],
)
def test_a_bad_reply_limit_is_refused(key, value, message):
    data = _data()
    data["settings"][key] = value
    with pytest.raises(PhraseFileError, match=message):
        parse_phrases(data)


def test_a_code_filled_prompt_with_the_wrong_placeholder_is_refused():
    data = _data()
    data["prompts"]["profile_request"] = "Invent a life for {name}."
    with pytest.raises(PhraseFileError, match="profile_request: placeholders must be"):
        parse_phrases(data)


def test_a_stray_brace_in_a_code_filled_prompt_is_refused():
    data = _data()
    data["prompts"]["situation_frame"] = "SITUATION:\n{situation}}\n\nPLAYER SAYS: {user_text}"
    with pytest.raises(PhraseFileError, match="stray brace"):
        parse_phrases(data)
