"""Config loading and validation for the companion.

The Gemini key lives in config.json for MVP only. It must never be logged;
use Config.redacted() for anything that gets printed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_PORT = 8765
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_PERSONA = (
    "You are a calm, concise AI squadmate in an Arma 3 squad. "
    "Reply in one or two short sentences, in character, as if over the radio."
)
VALID_PTT_MODES = ("hold",)
PLACEHOLDER_KEY = "PASTE-YOUR-GEMINI-KEY-HERE"


class ConfigError(ValueError):
    """Raised when config.json is missing, malformed, or incomplete."""


@dataclass(frozen=True)
class Config:
    gemini_api_key: str
    gemini_model: str = DEFAULT_MODEL
    port: int = DEFAULT_PORT
    ptt_mode: str = "hold"
    persona: str = DEFAULT_PERSONA
    max_history_turns: int = 5
    sample_rate: int = 16000
    whisper_model: str = "base.en"
    extra: dict[str, Any] = field(default_factory=dict, compare=False)

    def redacted(self) -> dict[str, Any]:
        """Config as a dict safe to print: the API key is masked."""
        data = {
            "gemini_api_key": _mask(self.gemini_api_key),
            "gemini_model": self.gemini_model,
            "port": self.port,
            "ptt_mode": self.ptt_mode,
            "persona": self.persona,
            "whisper_model": self.whisper_model,
        }
        return data


def _mask(secret: str) -> str:
    if len(secret) <= 4:
        return "****"
    return "*" * (len(secret) - 4) + secret[-4:]


def parse_config(data: Any) -> Config:
    """Validate a decoded JSON object and build a Config.

    Raises ConfigError with a message that names the offending field.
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
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ConfigError("port must be an integer between 1 and 65535")

    ptt_mode = data.get("ptt_mode", "hold")
    if ptt_mode not in VALID_PTT_MODES:
        raise ConfigError(f"ptt_mode must be one of {', '.join(VALID_PTT_MODES)}")

    persona = data.get("persona", DEFAULT_PERSONA)
    if not isinstance(persona, str) or not persona.strip():
        raise ConfigError("persona must be a non-empty string")

    whisper_model = data.get("whisper_model", "base.en")
    if not isinstance(whisper_model, str) or not whisper_model.strip():
        raise ConfigError("whisper_model must be a non-empty string")

    return Config(
        gemini_api_key=key.strip(),
        gemini_model=model.strip(),
        port=port,
        ptt_mode=ptt_mode,
        persona=persona.strip(),
        whisper_model=whisper_model.strip(),
    )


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
