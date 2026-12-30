"""Config loading and validation for the companion.

The Gemini key lives in config.json for MVP only. It must never be logged;
use Config.redacted() for anything that gets printed.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger("companion.config")

DEFAULT_PORT = 8765
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_SPEAK_REPLIES = True  # squadmates speak their replies and order acknowledgements
DEFAULT_TTS_VOLUME = 1.0
MAX_TTS_VOLUME = 2.0
DEFAULT_TALK_KEY = 58  # DirectInput code for Caps Lock
DEFAULT_TALK_KEY_NAME = "Caps Lock"
DEFAULT_TALK_RANGE_M = 20
DEFAULT_MARK_KEY = 20  # DirectInput code for T
DEFAULT_MARK_KEY_NAME = "Shift+T"
DEFAULT_MARK_KEY_SHIFT = True  # the mark key only fires with Shift held (Shift+T)
FALLBACK_MARK_KEY = 21  # DirectInput code for Y, used when the talk key is already T
FALLBACK_MARK_KEY_NAME = "Y"
VALID_PTT_MODES = ("hold",)
PLACEHOLDER_KEY = "PASTE-YOUR-GEMINI-KEY-HERE"
DEFAULT_SPEECH_WAIT_S = 3.0  # a press with no speech this long is reset
DEFAULT_MAX_HOLD_S = 30.0  # longest take once speech has started; the take is processed at the cap
DEFAULT_SILENCE_MARGIN_DB = 12.0  # speech must be this far above the noise floor
DEFAULT_FOCUS_TIMEOUT_S = 60.0  # an unnamed talk keeps going to the last addressee for this long


class ConfigError(ValueError):
    """Raised when config.json is missing, malformed, or incomplete."""


@dataclass(frozen=True)
class TalkSettings:
    """What the game needs to know about push-to-talk and marking: keys and distance."""

    key: int = DEFAULT_TALK_KEY
    key_name: str = DEFAULT_TALK_KEY_NAME
    range_m: int = DEFAULT_TALK_RANGE_M
    mark_key: int = DEFAULT_MARK_KEY
    mark_key_name: str = DEFAULT_MARK_KEY_NAME
    mark_key_shift: bool = DEFAULT_MARK_KEY_SHIFT
    focus_timeout_s: float = DEFAULT_FOCUS_TIMEOUT_S  # companion only; not sent to the mod


@dataclass(frozen=True)
class CaptureSettings:
    """How a push-to-talk take starts and ends: see Engine and audio.Recorder."""

    speech_wait_s: float = DEFAULT_SPEECH_WAIT_S
    max_hold_s: float = DEFAULT_MAX_HOLD_S
    silence_margin_db: float = DEFAULT_SILENCE_MARGIN_DB


@dataclass(frozen=True)
class Config:
    gemini_api_key: str
    gemini_model: str = DEFAULT_MODEL
    port: int = DEFAULT_PORT
    ptt_mode: str = "hold"
    max_history_turns: int = 5
    sample_rate: int = 16000
    speak_replies: bool = DEFAULT_SPEAK_REPLIES
    tts_volume: float = DEFAULT_TTS_VOLUME
    ptt_key: int = DEFAULT_TALK_KEY
    ptt_key_name: str = DEFAULT_TALK_KEY_NAME
    talk_range_m: int = DEFAULT_TALK_RANGE_M
    mark_key: int = DEFAULT_MARK_KEY
    mark_key_name: str = DEFAULT_MARK_KEY_NAME
    mark_key_shift: bool = DEFAULT_MARK_KEY_SHIFT
    speech_wait_s: float = DEFAULT_SPEECH_WAIT_S
    max_hold_s: float = DEFAULT_MAX_HOLD_S
    silence_margin_db: float = DEFAULT_SILENCE_MARGIN_DB
    focus_timeout_s: float = DEFAULT_FOCUS_TIMEOUT_S
    extra: dict[str, Any] = field(default_factory=dict, compare=False)

    def talk_settings(self) -> TalkSettings:
        return TalkSettings(
            key=self.ptt_key,
            key_name=self.ptt_key_name,
            range_m=self.talk_range_m,
            mark_key=self.mark_key,
            mark_key_name=self.mark_key_name,
            mark_key_shift=self.mark_key_shift,
            focus_timeout_s=self.focus_timeout_s,
        )

    def capture_settings(self) -> CaptureSettings:
        return CaptureSettings(
            speech_wait_s=self.speech_wait_s,
            max_hold_s=self.max_hold_s,
            silence_margin_db=self.silence_margin_db,
        )

    def redacted(self) -> dict[str, Any]:
        """Config as a dict safe to print: the API key is masked."""
        return {
            "gemini_api_key": _mask(self.gemini_api_key),
            "gemini_model": self.gemini_model,
            "port": self.port,
            "ptt_mode": self.ptt_mode,
            "ptt_key_name": self.ptt_key_name,
            "mark_key_name": self.mark_key_name,
            "mark_key_shift": self.mark_key_shift,
            "talk_range_m": self.talk_range_m,
            "speak_replies": self.speak_replies,
            "tts_volume": self.tts_volume,
            "speech_wait_s": self.speech_wait_s,
            "max_hold_s": self.max_hold_s,
            "silence_margin_db": self.silence_margin_db,
            "focus_timeout_s": self.focus_timeout_s,
        }


def _mask(secret: str) -> str:
    if len(secret) <= 4:
        return "****"
    return "*" * (len(secret) - 4) + secret[-4:]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_config(data: Any) -> Config:
    """Validate a decoded JSON object and build a Config.

    Raises ConfigError with a message that names the offending field.
    Unknown fields (such as the old "persona") are ignored.
    """
    if not isinstance(data, dict):
        raise ConfigError("config root must be a JSON object")

    key = data.get("gemini_api_key")
    if not isinstance(key, str) or not key.strip():
        raise ConfigError(
            "gemini_api_key is missing or empty in config.json; "
            "add your Gemini API key before starting the companion"
        )
    if key.strip() == PLACEHOLDER_KEY:
        raise ConfigError(
            f"gemini_api_key is still the placeholder {PLACEHOLDER_KEY}; "
            "replace it with your Gemini API key"
        )

    model = data.get("gemini_model", DEFAULT_MODEL)
    if not isinstance(model, str) or not model.strip():
        raise ConfigError("gemini_model must be a non-empty string")

    port = data.get("port", DEFAULT_PORT)
    if not _is_int(port) or not 1 <= port <= 65535:
        raise ConfigError("port must be an integer between 1 and 65535")

    ptt_mode = data.get("ptt_mode", "hold")
    if ptt_mode not in VALID_PTT_MODES:
        raise ConfigError(f"ptt_mode must be one of {', '.join(VALID_PTT_MODES)}")

    ptt_key = data.get("ptt_key", DEFAULT_TALK_KEY)
    if not _is_int(ptt_key) or not 1 <= ptt_key <= 255:
        raise ConfigError("ptt_key must be an integer between 1 and 255 (a DirectInput key code)")

    ptt_key_name = data.get("ptt_key_name", DEFAULT_TALK_KEY_NAME)
    if not isinstance(ptt_key_name, str) or not ptt_key_name.strip():
        raise ConfigError("ptt_key_name must be a non-empty string")

    talk_range_m = data.get("talk_range_m", DEFAULT_TALK_RANGE_M)
    if not _is_int(talk_range_m) or not 2 <= talk_range_m <= 200:
        raise ConfigError("talk_range_m must be an integer between 2 and 200 metres")

    mark_key = data.get("mark_key", DEFAULT_MARK_KEY)
    if not _is_int(mark_key) or not 1 <= mark_key <= 255:
        raise ConfigError("mark_key must be an integer between 1 and 255 (a DirectInput key code)")

    mark_key_name = data.get("mark_key_name", DEFAULT_MARK_KEY_NAME)
    if not isinstance(mark_key_name, str) or not mark_key_name.strip():
        raise ConfigError("mark_key_name must be a non-empty string")
    mark_key_shift = data.get("mark_key_shift", DEFAULT_MARK_KEY_SHIFT)
    if not isinstance(mark_key_shift, bool):
        raise ConfigError("mark_key_shift must be true or false")
    if mark_key == ptt_key:
        if "mark_key" in data:
            raise ConfigError("mark_key must differ from ptt_key (the mark key and the talk key are the same)")
        # Upgrading with the talk key set to T: move the default mark key out of the way.
        mark_key, mark_key_name = FALLBACK_MARK_KEY, FALLBACK_MARK_KEY_NAME
        mark_key_shift = False

    if "whisper_model" in data:
        log.warning("whisper_model in config.json is no longer used; speech runs on Parakeet. You can delete it.")

    speak_replies = data.get("speak_replies", DEFAULT_SPEAK_REPLIES)
    if not isinstance(speak_replies, bool):
        raise ConfigError("speak_replies must be true or false")

    tts_volume = _number(data, "tts_volume", DEFAULT_TTS_VOLUME)
    if not 0 <= tts_volume <= MAX_TTS_VOLUME:
        raise ConfigError(f"tts_volume must be between 0 and {MAX_TTS_VOLUME:g}")

    speech_wait_s = _number(data, "speech_wait_s", DEFAULT_SPEECH_WAIT_S)
    if not 1 <= speech_wait_s <= 10:
        raise ConfigError("speech_wait_s must be between 1 and 10 seconds")

    max_hold_s = _number(data, "max_hold_s", DEFAULT_MAX_HOLD_S)
    if not 5 <= max_hold_s <= 120:
        raise ConfigError("max_hold_s must be between 5 and 120 seconds")

    silence_margin_db = _number(data, "silence_margin_db", DEFAULT_SILENCE_MARGIN_DB)
    if not 3 <= silence_margin_db <= 30:
        raise ConfigError("silence_margin_db must be between 3 and 30 dB")

    focus_timeout_s = _number(data, "focus_timeout_s", DEFAULT_FOCUS_TIMEOUT_S)
    if not 5 <= focus_timeout_s <= 600:
        raise ConfigError("focus_timeout_s must be between 5 and 600 seconds")

    return Config(
        gemini_api_key=key.strip(),
        gemini_model=model.strip(),
        port=port,
        ptt_mode=ptt_mode,
        speak_replies=speak_replies,
        tts_volume=float(tts_volume),
        ptt_key=ptt_key,
        ptt_key_name=ptt_key_name.strip(),
        talk_range_m=talk_range_m,
        mark_key=mark_key,
        mark_key_name=mark_key_name.strip(),
        mark_key_shift=mark_key_shift,
        speech_wait_s=float(speech_wait_s),
        max_hold_s=float(max_hold_s),
        silence_margin_db=float(silence_margin_db),
        focus_timeout_s=float(focus_timeout_s),
    )


def _number(data: dict[str, Any], field_name: str, default: float) -> float:
    """A JSON number (int or float, not bool), or the default when the field is absent."""
    value = data.get(field_name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{field_name} must be a number")
    return value


def load_config(path: str | Path) -> Config:
    """Read and validate config.json at path."""
    p = Path(path)
    if not p.is_file():
        raise ConfigError(
            f"config file not found: {p}; copy config.example.json to config.json"
        )
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config.json is not valid JSON: {exc.msg} (line {exc.lineno})") from exc
    try:
        return parse_config(data)
    except ConfigError as exc:
        raise ConfigError(f"{exc} (in {p})") from exc
