"""Push-to-talk microphone capture (16 kHz mono) via sounddevice.

sounddevice is imported lazily so the rest of the companion (and its tests)
work on machines without audio drivers.
"""

from __future__ import annotations

import threading
from typing import Any


class MicrophoneError(RuntimeError):
    """No usable input device or the stream failed to open."""


class Recorder:
    def __init__(self, sample_rate: int = 16000, sd_module: Any | None = None) -> None:
        self._rate = sample_rate
        self._sd = sd_module
        self._stream: Any | None = None
        self._chunks: list[Any] = []
        self._lock = threading.Lock()

    def _sounddevice(self) -> Any:
        if self._sd is None:
            try:
                import sounddevice  # type: ignore[import-not-found]
            except ImportError as exc:
                raise MicrophoneError("sounddevice is not installed (pip install sounddevice)") from exc
            self._sd = sounddevice
        return self._sd

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        with self._lock:
            if self._stream is not None:
                return
            sd = self._sounddevice()
            self._chunks = []

            def callback(indata: Any, frames: int, time: Any, status: Any) -> None:  # noqa: ARG001
                with self._lock:
                    self._chunks.append(indata.copy())

            try:
                stream = sd.InputStream(samplerate=self._rate, channels=1, dtype="float32", callback=callback)
                stream.start()
            except Exception as exc:  # sounddevice raises PortAudioError and friends
                raise MicrophoneError(f"could not open microphone: {exc}") from exc
            self._stream = stream

    def stop(self) -> Any:
        """Stop capture and return the samples as a 1-D float32 array."""
        import numpy as np  # local import: numpy ships with sounddevice

        with self._lock:
            stream = self._stream
            self._stream = None
        if stream is None:
            return np.zeros(0, dtype="float32")
        stream.stop()
        stream.close()
        with self._lock:
            chunks = self._chunks
            self._chunks = []
        if not chunks:
            return np.zeros(0, dtype="float32")
        return np.concatenate(chunks, axis=0).reshape(-1).astype("float32")
