"""Local AI model files: where they live, how they download, and what state they are in.

Both models sit in RequiredAiModels\\ next to companion.exe (or next to companion\\main.py
when run from source):

  RequiredAiModels\\Parakeet STT\\   speech to text (Parakeet TDT 0.6B v2, fp16)
  RequiredAiModels\\KOKORO TTS\\     voice (Kokoro v1.0 model and voices)

The zip ships no model files. A file is ready only when it exists with the exact size
in the manifest below. Downloads go to "<name>.part" and are renamed when complete, so
an interrupted download is never mistaken for a ready file; it restarts on the next run.
"""

from __future__ import annotations

import os
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

HF_PARAKEET = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v2-onnx/resolve/main/"
KOKORO_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

FOLDER_ROOT = "RequiredAiModels"
PARAKEET_FOLDER = "Parakeet STT"
KOKORO_FOLDER = "KOKORO TTS"

PARAKEET_LABEL = "Speech to text (Parakeet v2)"
KOKORO_LABEL = "Voice (Kokoro)"

STATE_MISSING = "Not downloaded"
STATE_DOWNLOADING = "Downloading"
STATE_DOWNLOADED = "Downloaded"
STATE_LOADING = "Loading"
STATE_READY = "Ready"
STATE_OFF = "Off"
STATE_FAILED = "Failed"

CHUNK_BYTES = 1 << 20
TIMEOUT_S = 60


class ModelError(RuntimeError):
    """A model could not be downloaded or loaded. The message is shown to the player as is."""


@dataclass(frozen=True)
class ModelFile:
    name: str
    size: int  # exact bytes; any other size is treated as not ready
    url: str


PARAKEET_FILES: tuple[ModelFile, ...] = (
    ModelFile("config.json", 221, HF_PARAKEET + "config.json"),
    ModelFile("vocab.txt", 9384, HF_PARAKEET + "vocab.txt"),
    ModelFile("nemo128.onnx", 138778, HF_PARAKEET + "nemo128.onnx"),
    ModelFile("decoder_joint-model.fp16.onnx", 35792060, HF_PARAKEET + "decoder_joint-model.fp16.onnx"),
    ModelFile("encoder-model.fp16.onnx", 1393389769, HF_PARAKEET + "encoder-model.fp16.onnx"),
)

KOKORO_FILES: tuple[ModelFile, ...] = (
    ModelFile("kokoro-v1.0.onnx", 325532387, KOKORO_RELEASE + "kokoro-v1.0.onnx"),
    ModelFile("voices-v1.0.bin", 28214398, KOKORO_RELEASE + "voices-v1.0.bin"),
)

Opener = Callable[..., Any]
Progress = Callable[[int, int], None]


def model_folders(base: Path) -> tuple[Path, Path]:
    """(Parakeet folder, Kokoro folder) under the program folder `base`."""
    root = base / FOLDER_ROOT
    return root / PARAKEET_FOLDER, root / KOKORO_FOLDER


def is_ready(folder: Path, files: tuple[ModelFile, ...]) -> bool:
    return all((folder / f.name).is_file() and (folder / f.name).stat().st_size == f.size for f in files)


def download_file(item: ModelFile, dest: Path, progress: Progress, opener: Opener = urllib.request.urlopen) -> None:
    """Fetch one file into `dest`, reporting (bytes so far, total bytes). Raises ModelError."""
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    done = 0
    try:
        with opener(item.url, timeout=TIMEOUT_S) as response, open(part, "wb") as out:
            while True:
                chunk = response.read(CHUNK_BYTES)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                progress(done, item.size)
        if done != item.size:
            raise ModelError(f"{item.name} arrived with {done} bytes, expected {item.size}")
        os.replace(part, dest)
    except OSError as exc:
        _discard(part)
        raise ModelError(f"could not download {item.name}: {exc}") from exc
    except ModelError:
        _discard(part)
        raise


def _discard(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def ensure_files(
    folder: Path,
    files: tuple[ModelFile, ...],
    progress: Progress,
    opener: Opener = urllib.request.urlopen,
) -> None:
    """Download whatever is missing or the wrong size. `progress` gets (bytes so far, total) for the whole set."""
    folder.mkdir(parents=True, exist_ok=True)
    total = sum(f.size for f in files)
    finished = 0
    for item in files:
        dest = folder / item.name
        if dest.is_file() and dest.stat().st_size == item.size:
            finished += item.size
            continue
        base = finished

        def on_bytes(got: int, _size: int, base: int = base) -> None:
            progress(base + got, total)

        download_file(item, dest, on_bytes, opener)
        finished += item.size


@dataclass
class ModelStatus:
    """What the player sees for one model. `percent` is meaningful while downloading."""

    label: str
    folder: Path
    state: str = STATE_MISSING
    percent: int = 0
    detail: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def line(self) -> str:
        if self.state == STATE_DOWNLOADING:
            state = f"{STATE_DOWNLOADING} {self.percent}%"
        elif self.state == STATE_FAILED:
            state = f"{STATE_FAILED}: {self.detail}"
        elif self.state == STATE_OFF and self.detail:
            state = f"{STATE_OFF} ({self.detail})"
        else:
            state = self.state
        return f"{self.label:<30} {state}   [{self.folder}]"
