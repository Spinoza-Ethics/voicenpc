import io
from pathlib import Path

import pytest

from models import (
    KOKORO_FILES,
    PARAKEET_FILES,
    STATE_DOWNLOADED,
    ModelError,
    ModelFile,
    ModelStatus,
    ensure_files,
    is_ready,
    model_folders,
)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(payloads):
    """Returns a urlopen stand-in that serves bytes by URL suffix."""

    def opener(url, timeout=0):
        for suffix, data in payloads.items():
            if url.endswith(suffix):
                return FakeResponse(data)
        raise OSError(f"no fake for {url}")

    return opener


def test_manifest_has_the_two_model_folders_and_exact_sizes():
    assert [f.name for f in PARAKEET_FILES] == [
        "config.json",
        "vocab.txt",
        "nemo128.onnx",
        "decoder_joint-model.fp16.onnx",
        "encoder-model.fp16.onnx",
    ]
    assert [f.name for f in KOKORO_FILES] == ["kokoro-v1.0.onnx", "voices-v1.0.bin"]
    assert all(f.size > 0 for f in PARAKEET_FILES + KOKORO_FILES)


def test_model_folders_sit_under_required_ai_models(tmp_path):
    parakeet, kokoro = model_folders(tmp_path)
    assert parakeet == tmp_path / "RequiredAiModels" / "Parakeet STT"
    assert kokoro == tmp_path / "RequiredAiModels" / "KOKORO TTS"


def test_a_file_is_ready_only_with_the_exact_size(tmp_path):
    files = (ModelFile("a.bin", 4, "x"),)
    (tmp_path / "a.bin").write_bytes(b"abcd")
    assert is_ready(tmp_path, files)
    (tmp_path / "a.bin").write_bytes(b"abc")
    assert not is_ready(tmp_path, files)


def test_missing_files_are_downloaded_and_renamed_only_when_complete(tmp_path):
    files = (ModelFile("a.bin", 4, "https://h/a.bin"), ModelFile("b.bin", 2, "https://h/b.bin"))
    ensure_files(tmp_path, files, lambda done, total: None, fake_opener({"a.bin": b"abcd", "b.bin": b"xy"}))
    assert (tmp_path / "a.bin").read_bytes() == b"abcd"
    assert (tmp_path / "b.bin").read_bytes() == b"xy"
    assert not list(tmp_path.glob("*.part"))


def test_ready_files_are_not_downloaded_again(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"abcd")
    files = (ModelFile("a.bin", 4, "https://h/a.bin"),)

    def must_not_open(url, timeout=0):
        raise AssertionError("should not download")

    ensure_files(tmp_path, files, lambda done, total: None, must_not_open)


def test_progress_covers_the_whole_set(tmp_path):
    files = (ModelFile("a.bin", 4, "https://h/a.bin"), ModelFile("b.bin", 4, "https://h/b.bin"))
    seen = []
    ensure_files(tmp_path, files, lambda done, total: seen.append((done, total)), fake_opener({"a.bin": b"abcd", "b.bin": b"efgh"}))
    assert seen[-1] == (8, 8)
    assert all(total == 8 for _, total in seen)


def test_a_short_download_is_an_error_and_leaves_no_partial_file(tmp_path):
    files = (ModelFile("a.bin", 4, "https://h/a.bin"),)
    with pytest.raises(ModelError, match="expected 4"):
        ensure_files(tmp_path, files, lambda done, total: None, fake_opener({"a.bin": b"ab"}))
    assert not (tmp_path / "a.bin").exists()
    assert not list(tmp_path.glob("*.part"))


def test_a_network_failure_is_a_model_error_naming_the_file(tmp_path):
    files = (ModelFile("a.bin", 4, "https://h/a.bin"),)
    with pytest.raises(ModelError, match="could not download a.bin"):
        ensure_files(tmp_path, files, lambda done, total: None, fake_opener({}))


def test_status_lines_show_state_progress_and_folder(tmp_path):
    status = ModelStatus("Voice (Kokoro)", tmp_path)
    assert status.line().startswith("Voice (Kokoro)")
    assert "Not downloaded" in status.line()
    status.state = "Downloading"
    status.percent = 45
    assert "Downloading 45%" in status.line()
    status.state = STATE_DOWNLOADED
    assert "Downloaded" in status.line()
    status.state = "Failed"
    status.detail = "no internet"
    assert "Failed: no internet" in status.line()
    assert str(tmp_path) in status.line()
