import pytest

from config import ConfigError, parse_config


def test_speech_defaults_speak_replies_at_full_volume():
    cfg = parse_config({"gemini_api_key": "k"})
    assert cfg.speak_replies is True
    assert cfg.tts_volume == 1.0


def test_speech_settings_are_read_and_validated():
    cfg = parse_config({"gemini_api_key": "k", "speak_replies": False, "tts_volume": 0.5})
    assert cfg.speak_replies is False
    assert cfg.tts_volume == 0.5
    with pytest.raises(ConfigError, match="speak_replies"):
        parse_config({"gemini_api_key": "k", "speak_replies": "yes"})
    with pytest.raises(ConfigError, match="tts_volume"):
        parse_config({"gemini_api_key": "k", "tts_volume": 3})


def test_an_old_whisper_model_key_is_ignored_with_one_warning(caplog):
    with caplog.at_level("WARNING", logger="companion.config"):
        cfg = parse_config({"gemini_api_key": "k", "whisper_model": "base.en"})
    assert not hasattr(cfg, "whisper_model")
    assert any("whisper_model" in record.message for record in caplog.records)
