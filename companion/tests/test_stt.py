from __future__ import annotations

import sys
import types
from pathlib import Path

import numpy as np
import pytest

from stt import ParakeetTranscriber, normalize_transcript, number_words


class FakeModel:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls: list[tuple[int, int]] = []

    def recognize(self, samples, sample_rate):
        self.calls.append((len(samples), sample_rate))
        return self.text


def test_transcript_is_normalized_for_order_matching():
    model = FakeModel("Miller, hold fire.")
    t = ParakeetTranscriber(Path("unused"), model=model)
    assert t.transcribe(np.ones(16000, dtype="float32")) == "miller hold fire"


def test_audio_is_passed_at_16_khz():
    model = FakeModel("hold fire")
    ParakeetTranscriber(Path("unused"), model=model).transcribe(np.ones(8000, dtype="float32"))
    assert model.calls == [(8000, 16000)]


def test_empty_audio_is_never_sent_to_the_model():
    model = FakeModel("should not be used")
    assert ParakeetTranscriber(Path("unused"), model=model).transcribe(np.zeros(0, dtype="float32")) == ""
    assert model.calls == []


def test_digits_become_words_so_unit_numbers_match():
    assert normalize_transcript("2 Follow Me") == "two follow me"
    assert normalize_transcript("mark 21") == "mark twenty one"


def test_apostrophes_are_kept_and_punctuation_removed():
    assert normalize_transcript("Where I'm looking, is it clear?") == "where i'm looking is it clear"


def test_hyphens_and_spacing_are_collapsed():
    assert normalize_transcript("  Put-away   the map ") == "put away the map"


@pytest.mark.parametrize("value, words", [(0, "zero"), (13, "thirteen"), (40, "forty"), (99, "ninety nine"), (120, "120")])
def test_number_words(value, words):
    assert number_words(value) == words


def test_a_failed_import_reports_the_real_cause(monkeypatch):
    monkeypatch.setitem(sys.modules, "onnx_asr", None)
    with pytest.raises(RuntimeError, match="speech engine could not load"):
        ParakeetTranscriber(Path("unused")).preload()


def test_model_loads_from_the_local_folder_with_fp16_on_cpu(monkeypatch, tmp_path):
    seen = {}

    def load_model(name, **kwargs):
        seen["name"] = name
        seen.update(kwargs)
        return FakeModel("")

    fake = types.ModuleType("onnx_asr")
    fake.load_model = load_model
    monkeypatch.setitem(sys.modules, "onnx_asr", fake)
    ParakeetTranscriber(tmp_path).preload()
    assert seen["name"] == "nemo-parakeet-tdt-0.6b-v2"
    assert seen["path"] == str(tmp_path)
    assert seen["quantization"] == "fp16"
    assert seen["providers"] == ["CPUExecutionProvider"]
