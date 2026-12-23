"""Speech-to-text: NVIDIA Parakeet TDT 0.6B v2 (English) through onnx-asr and ONNX Runtime.

The Transcriber protocol keeps the engine independent of the model so tests can inject
a fake. The model loads on first use (or at start-up via preload()), not at import time.

Parakeet output is normalized to what the order and address matching expects: lower-case
words, no punctuation, numbers as words ("2" -> "two"). Parakeet takes no initial prompt,
so squad names are fixed afterwards by transcript_fix.correct().
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Protocol

MODEL_NAME = "nemo-parakeet-tdt-0.6b-v2"
QUANTIZATION = "fp16"  # the int8 export transcribed the same test phrases clearly worse
SAMPLE_RATE = 16000


class Transcriber(Protocol):
    def transcribe(self, samples: Any) -> str: ...


class ParakeetTranscriber:
    def __init__(self, model_dir: Path, model: Any | None = None) -> None:
        self._model_dir = model_dir
        self._model = model

    def _load(self) -> Any:
        if self._model is None:
            try:
                import onnx_asr  # type: ignore[import-not-found]
            except ImportError as exc:
                # Show the real cause: a missing dependency inside onnx-asr shows up here too.
                raise RuntimeError(f"speech engine could not load: {exc}") from exc
            self._model = onnx_asr.load_model(
                MODEL_NAME,
                path=str(self._model_dir),
                quantization=QUANTIZATION,
                providers=["CPUExecutionProvider"],
            )
        return self._model

    def preload(self) -> None:
        """Load the model now, so the first press is not slow."""
        self._load()

    def transcribe(self, samples: Any) -> str:
        """Speech to text for 16 kHz mono float32 samples. Returns normalized words, or "" for silence."""
        if len(samples) == 0:
            return ""
        return normalize_transcript(str(self._load().recognize(samples, sample_rate=SAMPLE_RATE)))


_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_NOT_WORD = re.compile(r"[^a-z' ]+")
_DIGITS = re.compile(r"\b\d+\b")


def number_words(value: int) -> str:
    """0 to 99 as English words ("twenty one"). Larger values stay as digits."""
    if value < 20:
        return _ONES[value]
    if value < 100:
        tens, ones = divmod(value, 10)
        return _TENS[tens] if ones == 0 else f"{_TENS[tens]} {_ONES[ones]}"
    return str(value)


def normalize_transcript(text: str) -> str:
    """Lower-case words, no punctuation, numbers as words. Apostrophes stay ("I'm")."""
    lowered = text.lower().replace("-", " ")
    lowered = _DIGITS.sub(lambda m: number_words(int(m.group(0))), lowered)
    cleaned = _NOT_WORD.sub(" ", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()
