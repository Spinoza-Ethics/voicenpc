import pytest

from config import (
    DEFAULT_MAX_HOLD_S,
    DEFAULT_SILENCE_MARGIN_DB,
    DEFAULT_SPEECH_WAIT_S,
    CaptureSettings,
    ConfigError,
    parse_config,
)

VALID = {"gemini_api_key": "real-key-123"}


def test_take_timers_have_the_planned_defaults():
    cfg = parse_config(VALID)
    assert (cfg.speech_wait_s, cfg.max_hold_s, cfg.silence_margin_db) == (3.0, 30.0, 12.0)
    assert cfg.capture_settings() == CaptureSettings()


def test_take_timers_can_be_set_and_are_passed_to_the_engine_settings():
    cfg = parse_config({**VALID, "speech_wait_s": 2.5, "max_hold_s": 20, "silence_margin_db": 9})
    assert cfg.capture_settings() == CaptureSettings(speech_wait_s=2.5, max_hold_s=20.0, silence_margin_db=9.0)


@pytest.mark.parametrize(
    "field, value",
    [
        ("speech_wait_s", 0.5),
        ("speech_wait_s", 11),
        ("max_hold_s", 4),
        ("max_hold_s", 121),
        ("silence_margin_db", 2),
        ("silence_margin_db", 31),
        ("speech_wait_s", "3"),
        ("max_hold_s", True),
    ],
)
def test_out_of_range_or_wrong_type_take_timers_are_rejected(field, value):
    with pytest.raises(ConfigError, match=field):
        parse_config({**VALID, field: value})


def test_redacted_view_shows_the_take_timers_and_no_key():
    shown = parse_config(VALID).redacted()
    assert shown["speech_wait_s"] == DEFAULT_SPEECH_WAIT_S
    assert shown["max_hold_s"] == DEFAULT_MAX_HOLD_S
    assert shown["silence_margin_db"] == DEFAULT_SILENCE_MARGIN_DB
    assert "real-key-123" not in repr(shown)
