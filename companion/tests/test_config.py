import json

import pytest

from config import DEFAULT_PORT, ConfigError, TalkSettings, load_config, parse_config

GOOD = {"gemini_api_key": "AIzaSECRETKEY1234", "gemini_model": "gemini-2.0-flash", "port": 9000}


def test_valid_config_builds_config_with_defaults():
    cfg = parse_config({"gemini_api_key": "k"})
    assert cfg.gemini_api_key == "k"
    assert cfg.port == DEFAULT_PORT
    assert cfg.ptt_mode == "hold"
    assert cfg.max_history_turns == 5


def test_explicit_values_are_kept():
    cfg = parse_config(GOOD)
    assert cfg.port == 9000
    assert cfg.gemini_model == "gemini-2.0-flash"


@pytest.mark.parametrize("key", [None, "", "   ", 123])
def test_missing_or_blank_key_is_rejected_with_clear_message(key):
    data = dict(GOOD, gemini_api_key=key)
    with pytest.raises(ConfigError, match="gemini_api_key"):
        parse_config(data)


def test_missing_key_field_is_rejected():
    with pytest.raises(ConfigError, match="gemini_api_key"):
        parse_config({"port": 9000})


def test_placeholder_key_is_rejected():
    with pytest.raises(ConfigError, match="placeholder"):
        parse_config(dict(GOOD, gemini_api_key=" PASTE-YOUR-GEMINI-KEY-HERE "))


def test_load_config_error_names_the_file(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"gemini_api_key": "PASTE-YOUR-GEMINI-KEY-HERE"}), encoding="utf-8")
    with pytest.raises(ConfigError, match="config.json") as exc:
        load_config(p)
    assert str(p) in str(exc.value)


@pytest.mark.parametrize("port", [0, 70000, "8765", True, 1.5])
def test_bad_port_is_rejected(port):
    with pytest.raises(ConfigError, match="port"):
        parse_config(dict(GOOD, port=port))


def test_bad_ptt_mode_is_rejected():
    with pytest.raises(ConfigError, match="ptt_mode"):
        parse_config(dict(GOOD, ptt_mode="toggle"))


def test_root_must_be_object():
    with pytest.raises(ConfigError, match="object"):
        parse_config(["not", "an", "object"])


def test_redacted_hides_key_but_keeps_tail():
    cfg = parse_config(GOOD)
    shown = json.dumps(cfg.redacted())
    assert "AIzaSECRETKEY1234" not in shown
    assert "1234" in shown


def test_load_config_reads_file(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps(GOOD), encoding="utf-8")
    assert load_config(p).port == 9000


def test_load_config_missing_file_mentions_example(tmp_path):
    with pytest.raises(ConfigError, match="config.example.json"):
        load_config(tmp_path / "nope.json")


def test_load_config_invalid_json(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_config(p)


# -- talk key and range -------------------------------------------------------


def test_talk_defaults_are_caps_lock_and_20_metres():
    cfg = parse_config({"gemini_api_key": "k"})
    assert cfg.talk_settings() == TalkSettings(key=58, key_name="Caps Lock", range_m=20)


def test_talk_settings_come_from_the_file():
    cfg = parse_config(dict(GOOD, ptt_key=33, ptt_key_name="F", talk_range_m=30))
    assert cfg.talk_settings() == TalkSettings(key=33, key_name="F", range_m=30)


@pytest.mark.parametrize("key", [0, 256, "33", True, 1.5])
def test_bad_ptt_key_is_rejected(key):
    with pytest.raises(ConfigError, match="ptt_key"):
        parse_config(dict(GOOD, ptt_key=key))


@pytest.mark.parametrize("name", ["", "   ", 5])
def test_bad_ptt_key_name_is_rejected(name):
    with pytest.raises(ConfigError, match="ptt_key_name"):
        parse_config(dict(GOOD, ptt_key_name=name))


@pytest.mark.parametrize("value", [1, 201, "20", True])
def test_bad_talk_range_is_rejected(value):
    with pytest.raises(ConfigError, match="talk_range_m"):
        parse_config(dict(GOOD, talk_range_m=value))


def test_old_persona_field_is_ignored():
    cfg = parse_config(dict(GOOD, persona="be a pirate"))
    assert not hasattr(cfg, "persona")


def test_focus_timeout_defaults_to_sixty_seconds():
    cfg = parse_config(GOOD)
    assert cfg.focus_timeout_s == 60.0
    assert cfg.talk_settings().focus_timeout_s == 60.0
    assert parse_config(GOOD).redacted()["focus_timeout_s"] == 60.0


def test_focus_timeout_can_be_set_and_reaches_the_engine_settings():
    cfg = parse_config(dict(GOOD, focus_timeout_s=30))
    assert cfg.talk_settings().focus_timeout_s == 30.0


@pytest.mark.parametrize("value", [4, 601, "60", True])
def test_bad_focus_timeout_is_rejected(value):
    with pytest.raises(ConfigError, match="focus_timeout_s"):
        parse_config(dict(GOOD, focus_timeout_s=value))


def test_redacted_shows_talk_settings_but_no_persona():
    shown = parse_config(GOOD).redacted()
    assert shown["ptt_key_name"] == "Caps Lock"
    assert shown["talk_range_m"] == 20
    assert "persona" not in shown


# -- mark key -------------------------------------------------------------------


def test_mark_key_defaults_to_shift_t():
    cfg = parse_config({"gemini_api_key": "k"})
    settings = cfg.talk_settings()
    assert (settings.mark_key, settings.mark_key_name, settings.mark_key_shift) == (20, "Shift+T", True)


def test_mark_key_comes_from_the_file():
    settings = parse_config(dict(GOOD, mark_key=47, mark_key_name="V", mark_key_shift=False)).talk_settings()
    assert (settings.mark_key, settings.mark_key_name, settings.mark_key_shift) == (47, "V", False)


@pytest.mark.parametrize("key", [0, 256, "20", True])
def test_bad_mark_key_is_rejected(key):
    with pytest.raises(ConfigError, match="mark_key"):
        parse_config(dict(GOOD, mark_key=key))


@pytest.mark.parametrize("value", ["yes", 1, None])
def test_bad_mark_key_shift_is_rejected(value):
    with pytest.raises(ConfigError, match="mark_key_shift"):
        parse_config(dict(GOOD, mark_key_shift=value))


def test_mark_key_may_not_be_the_talk_key():
    with pytest.raises(ConfigError, match="mark_key"):
        parse_config(dict(GOOD, ptt_key=33, mark_key=33))


def test_default_mark_key_moves_aside_when_the_talk_key_is_already_t():
    settings = parse_config(dict(GOOD, ptt_key=20, ptt_key_name="T")).talk_settings()
    assert (settings.key, settings.mark_key, settings.mark_key_name, settings.mark_key_shift) == (20, 21, "Y", False)
