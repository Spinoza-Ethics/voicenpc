"""Push-to-talk microphone capture (16 kHz mono) via sounddevice.

The input stream is opened once (Recorder.open, at companion start) and kept
open. A press only arms buffering: the callback then keeps the blocks and watches
their loudness. Speech starts at the first block louder than the noise floor
plus a margin. The floor is the quietest block of the first CALIBRATION_S of
each take, so a quiet room gets a low threshold and a noisy one a higher one.

sounddevice is imported lazily so the rest of the companion (and its tests)
work on machines without audio drivers.
"""

from __future__ import annotations

import threading
from typing import Any

BLOCK_SECONDS = 0.05  # one callback block: 50 ms
CALIBRATION_S = 0.3  # the noise floor comes from the first part of each take
MIN_RMS = 0.005  # about -46 dBFS: never trigger on digital silence or a near-silent mic


class MicrophoneError(RuntimeError):
    """No usable input device or the stream failed to open."""


def block_rms(samples: Any) -> float:
    """Root-mean-square level of one block of float samples."""
    import numpy as np  # local import: numpy ships with sounddevice

    if len(samples) == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(np.asarray(samples, dtype="float32")))))


class SpeechOnset:
    """Decides, block by block, when speech starts. Pure logic, no audio device.

    feed() takes the RMS of each block in order. The first CALIBRATION blocks set
    the threshold: the quietest of them times 10^(margin/20), never below MIN_RMS.
    After that the first block at or over the threshold marks the start of speech.
    """

    def __init__(self, calibration_blocks: int, margin_db: float) -> None:
        if calibration_blocks < 1:
            raise ValueError("calibration_blocks must be at least 1")
        self._calibration_blocks = calibration_blocks
        self._margin = 10 ** (margin_db / 20)
        self._calibration: list[float] = []
        self.threshold: float | None = None
        self.started = False

    def feed(self, rms: float) -> bool:
        """Feed one block's RMS. Returns True once speech has started."""
        if self.started:
            return True
        if self.threshold is None:
            self._calibration.append(rms)
            if len(self._calibration) >= self._calibration_blocks:
                floor = min(self._calibration)
                self.threshold = max(floor * self._margin, MIN_RMS)
            return False
        if rms >= self.threshold:
            self.started = True
        return self.started


class Recorder:
    def __init__(
        self,
        sample_rate: int = 16000,
        sd_module: Any | None = None,
        silence_margin_db: float = 12.0,
    ) -> None:
        self._rate = sample_rate
        self._sd = sd_module
        self._margin_db = silence_margin_db
        self._stream: Any | None = None
        self._armed = False
        self._chunks: list[Any] = []
        self._onset: SpeechOnset | None = None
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
    def block_frames(self) -> int:
        return max(1, int(self._rate * BLOCK_SECONDS))

    @property
    def open_stream(self) -> bool:
        return self._stream is not None

    @property
    def recording(self) -> bool:
        with self._lock:
            return self._armed

    @property
    def speech_started(self) -> bool:
        with self._lock:
            return self._onset is not None and self._onset.started

    def open(self) -> None:
        """Open the microphone stream and keep it open. Safe to call again."""
        with self._lock:
            if self._stream is not None:
                return
        sd = self._sounddevice()

        def callback(indata: Any, frames: int, time: Any, status: Any) -> None:  # noqa: ARG001
            self._on_block(indata)

        try:
            stream = sd.InputStream(
                samplerate=self._rate,
                channels=1,
                dtype="float32",
                blocksize=self.block_frames,
                callback=callback,
            )
            stream.start()
        except Exception as exc:  # sounddevice raises PortAudioError and friends
            raise MicrophoneError(f"could not open microphone: {exc}") from exc
        with self._lock:
            self._stream = stream

    def close(self) -> None:
        with self._lock:
            stream = self._stream
            self._stream = None
            self._armed = False
        if stream is not None:
            stream.stop()
            stream.close()

    def start(self) -> None:
        """Arm buffering for a new take. Opens the stream first if it is not open yet."""
        self.open()
        with self._lock:
            self._chunks = []
            self._onset = SpeechOnset(
                calibration_blocks=max(1, round(CALIBRATION_S / BLOCK_SECONDS)),
                margin_db=self._margin_db,
            )
            self._armed = True

    def stop(self) -> Any:
        """Disarm and return the take's samples as a 1-D float32 array. The stream stays open."""
        import numpy as np  # local import: numpy ships with sounddevice

        with self._lock:
            self._armed = False
            chunks = self._chunks
            self._chunks = []
            self._onset = None
        if not chunks:
            return np.zeros(0, dtype="float32")
        return np.concatenate(chunks, axis=0).reshape(-1).astype("float32")

    def _on_block(self, indata: Any) -> None:
        """Runs on the audio thread for every block, armed or not."""
        with self._lock:
            if not self._armed or self._onset is None:
                return
            self._chunks.append(indata.copy())
            onset = self._onset
        onset.feed(block_rms(indata.reshape(-1)))
