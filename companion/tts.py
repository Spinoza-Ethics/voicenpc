"""Text to speech: Kokoro (kokoro-onnx, ONNX Runtime) and a speaker that plays lines in order.

The speaker has one worker thread. Lines are synthesized and played one after another.
Every line carries the speech generation it was queued in. A new push-to-talk press calls
stop(), which bumps the generation, clears the queue, and cuts the current playback, so
lines from an earlier talk are never played over a new one.
"""

from __future__ import annotations

import logging
import re
import threading
from collections import deque
from pathlib import Path
from typing import Any, Protocol

from voices import VoiceBook

log = logging.getLogger("companion.tts")

SPEED = 1.0
LANG = "en-us"
# Long replies are synthesized sentence by sentence so playback can start on the first
# sentence instead of waiting for the whole line. Very long sentences are split at clauses.
MAX_CHUNK_CHARS = 80
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_CLAUSE_BREAK = re.compile(r"(?<=[,;:])\s+")


def split_speech(text: str) -> list[str]:
    """Split a reply into short spoken chunks, keeping the words and punctuation in order."""
    text = " ".join(text.split())
    if not text:
        return []
    chunks: list[str] = []
    for sentence in _SENTENCE_BREAK.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) <= MAX_CHUNK_CHARS:
            chunks.append(sentence)
            continue
        for clause in (part.strip() for part in _CLAUSE_BREAK.split(sentence)):
            if not clause:
                continue
            if len(clause) <= MAX_CHUNK_CHARS:
                chunks.append(clause)
                continue
            current = ""
            for word in clause.split():
                if current and len(current) + 1 + len(word) > MAX_CHUNK_CHARS:
                    chunks.append(current)
                    current = word
                else:
                    current = word if not current else f"{current} {word}"
            if current:
                chunks.append(current)
    return chunks


class Synthesizer(Protocol):
    def voice_names(self) -> set[str]: ...

    def create(self, text: str, voice: str) -> tuple[Any, int]: ...


class KokoroSynth:
    """Kokoro model wrapper. Loads on first use so import stays cheap; load() is called at start-up."""

    def __init__(self, model_path: Path, voices_path: Path, kokoro: Any | None = None) -> None:
        self._model_path = model_path
        self._voices_path = voices_path
        self._kokoro = kokoro

    def load(self) -> None:
        if self._kokoro is None:
            from kokoro_onnx import Kokoro  # type: ignore[import-not-found]

            self._kokoro = Kokoro(str(self._model_path), str(self._voices_path))

    def _model(self) -> Any:
        self.load()
        if self._kokoro is None:
            raise RuntimeError("the Kokoro model is not loaded")
        return self._kokoro

    def voice_names(self) -> set[str]:
        return set(self._model().get_voices())

    def create(self, text: str, voice: str) -> tuple[Any, int]:
        samples, rate = self._model().create(text, voice=voice, speed=SPEED, lang=LANG)
        return samples, int(rate)


class Player(Protocol):
    def play(self, samples: Any, rate: int) -> None: ...

    def wait(self) -> None: ...

    def stop(self) -> None: ...


class SoundDevicePlayer:
    """Plays through the default output device. sounddevice is imported when first used."""

    def __init__(self, sd_module: Any | None = None) -> None:
        self._sd = sd_module

    def _module(self) -> Any:
        if self._sd is None:
            import sounddevice  # type: ignore[import-not-found]

            self._sd = sounddevice
        return self._sd

    def play(self, samples: Any, rate: int) -> None:
        self._module().play(samples, samplerate=rate)

    def wait(self) -> None:
        self._module().wait()

    def stop(self) -> None:
        self._module().stop()


class Speaker:
    """Queues squadmate lines and speaks them one at a time on a worker thread."""

    def __init__(self, synth: Synthesizer, voices: VoiceBook, player: Player, volume: float = 1.0) -> None:
        self._synth = synth
        self._voices = voices
        self._player = player
        self._volume = volume
        self._cond = threading.Condition()
        self._play_lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._queue: deque[tuple[str, str, int]] = deque()
        self._generation = 0
        self._thread: threading.Thread | None = None

    def generation(self) -> int:
        with self._cond:
            return self._generation

    def say(self, text: str, unit_id: str, relation: str, generation: int) -> None:
        """Queue a line for this unit. Dropped at once if a press has happened since `generation`."""
        text = text.strip()
        if not text:
            return
        voice = self._voices.voice_for(unit_id, relation)
        with self._cond:
            if generation != self._generation:
                return
            self._queue.append((text, voice, generation))
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="voice-speaker", daemon=True)
                self._thread.start()
            self._cond.notify()

    def stop(self) -> None:
        """A new talk begins: forget queued lines and cut the one playing."""
        with self._cond:
            self._generation += 1
            self._queue.clear()
            self._cond.notify()
        with self._play_lock:
            self._player.stop()

    def _create(self, text: str, voice: str) -> tuple[Any, int]:
        with self._synth_lock:
            return self._synth.create(text, voice)

    def _create_async(self, text: str, voice: str) -> tuple[threading.Thread, dict[str, Any]]:
        """Synthesize the next chunk on a helper thread while the current one plays."""
        result: dict[str, Any] = {}

        def work() -> None:
            try:
                result["value"] = self._create(text, voice)
            except Exception as exc:  # noqa: BLE001 - reported to the speaker worker
                result["error"] = exc

        thread = threading.Thread(target=work, name="voice-synth-next", daemon=True)
        thread.start()
        return thread, result

    def _run(self) -> None:
        while True:
            with self._cond:
                while not self._queue:
                    self._cond.wait()
                text, voice, generation = self._queue.popleft()
            chunks = split_speech(text)
            if not chunks:
                continue
            try:
                samples, rate = self._create(chunks[0], voice)
            except Exception:  # noqa: BLE001 - one bad line must not stop the speaker
                log.exception("could not synthesize a line")
                continue
            next_job: tuple[threading.Thread, dict[str, Any]] | None = None
            for index, chunk in enumerate(chunks):
                if generation != self.generation():
                    break
                # Start the next chunk while this one plays, so short gaps stay short.
                if index + 1 < len(chunks):
                    next_job = self._create_async(chunks[index + 1], voice)
                played = False
                with self._play_lock:
                    if generation != self.generation():
                        break
                    log.info("Speaking (%s): %s", voice, chunk)
                    try:
                        self._player.play(_scaled(samples, self._volume), rate)
                        played = True
                    except Exception:  # noqa: BLE001 - no audio device must not kill the speaker
                        log.exception("could not play a line")
                if not played:
                    break
                try:
                    self._player.wait()
                except Exception:  # noqa: BLE001
                    log.exception("playback ended with an error")
                    break
                if next_job is not None:
                    thread, result = next_job
                    next_job = None
                    thread.join()
                    if "error" in result:
                        log.error("could not synthesize a line: %s", result["error"])
                        break
                    samples, rate = result["value"]


def _scaled(samples: Any, volume: float) -> Any:
    if volume == 1.0:
        return samples
    return samples * volume
