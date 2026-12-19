import json

import pytest

from config import DEFAULT_PORT, ConfigError, load_config, parse_config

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
