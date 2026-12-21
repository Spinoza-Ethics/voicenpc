"""Speech-to-text via whisper.cpp (pywhispercpp).

The Transcriber protocol keeps the engine independent of whisper so tests can
inject a fake. The whisper model is loaded on first use, not at import time.
"""

from __future__ import annotations

import re
from typing import Any, Protocol

from config import DEFAULT_WHISPER_MODEL


class Transcriber(Protocol):
    def transcribe(self, samples: Any, prompt: str = "") -> str: ...


# Beam search keeps more candidate words open than greedy decoding, which
# recovers squad names and order words better. Beam size 5 is the whisper.cpp
# default for beam search; 1 means greedy.
DECODE_BEAM_SIZE = 5
SAMPLING_GREEDY = 0
SAMPLING_BEAM_SEARCH = 1


class WhisperTranscriber:
    def __init__(self, model_name: str = DEFAULT_WHISPER_MODEL, model: Any | None = None) -> None:
        self._model_name = model_name
        self._model = model

    def _load(self) -> Any:
        if self._model is None:
            try:
                from pywhispercpp.model import Model  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError("pywhispercpp is not installed (pip install pywhispercpp)") from exc
            # redirect_whispercpp_logs_to=None silences whisper.cpp's native log spam.
            self._model = Model(
                self._model_name,
                params_sampling_strategy=SAMPLING_BEAM_SEARCH,
                beam_search={"beam_size": DECODE_BEAM_SIZE, "patience": -1.0},
                print_progress=False,
                print_realtime=False,
                redirect_whispercpp_logs_to=None,
            )
        return self._model

    def preload(self) -> None:
        """Load (and on first run, download) the model now instead of on first use."""
        self._load()

    def transcribe(self, samples: Any, prompt: str = "") -> str:
        """Speech to text. `prompt` is whisper's initial prompt: names and words it should expect."""
        if len(samples) == 0:
            return ""
        options = {"initial_prompt": prompt} if prompt else {}
        segments = self._load().transcribe(samples, **options)
        text = " ".join(seg.text.strip() for seg in segments)
        return strip_non_speech(text)


# whisper emits tags such as [BLANK_AUDIO], [MUSIC] or (silence) for non-speech.
_NON_SPEECH = re.compile(r"\[[^\]]*\]|\([^)]*\)")


def strip_non_speech(text: str) -> str:
    return re.sub(r"\s+", " ", _NON_SPEECH.sub(" ", text)).strip()
