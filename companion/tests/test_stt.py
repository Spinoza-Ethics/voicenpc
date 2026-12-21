import numpy as np

from stt import WhisperTranscriber, strip_non_speech


class FakeSegment:
    def __init__(self, text):
        self.text = text


class FakeModel:
    def __init__(self, texts):
        self.texts = texts

    def transcribe(self, samples):
        return [FakeSegment(t) for t in self.texts]


def test_blank_audio_tag_becomes_empty_transcript():
    t = WhisperTranscriber(model=FakeModel([" [BLANK_AUDIO] "]))
    assert t.transcribe(np.ones(16000, dtype="float32")) == ""


def test_speech_segments_are_joined():
    t = WhisperTranscriber(model=FakeModel([" Move to ", "the church. "]))
    assert t.transcribe(np.ones(16000, dtype="float32")) == "Move to the church."


def test_non_speech_tags_are_removed_but_speech_kept():
    assert strip_non_speech("[MUSIC] Hold fire (silence) now") == "Hold fire now"


def test_empty_samples_skip_the_model():
    t = WhisperTranscriber(model=FakeModel(["should not be used"]))
    assert t.transcribe(np.zeros(0, dtype="float32")) == ""


def test_squad_prompt_is_passed_to_whisper():
    seen = {}

    class RecordingModel(FakeModel):
        def transcribe(self, samples, **params):
            seen.update(params)
            return super().transcribe(samples)

    t = WhisperTranscriber(model=RecordingModel(["hold fire"]))
    assert t.transcribe(np.ones(16000, dtype="float32"), prompt="Squad: Miller.") == "hold fire"
    assert seen == {"initial_prompt": "Squad: Miller."}


def test_no_prompt_means_no_prompt_argument():
    seen = {}

    class RecordingModel(FakeModel):
        def transcribe(self, samples, **params):
            seen.update(params)
            return super().transcribe(samples)

    WhisperTranscriber(model=RecordingModel(["hi"])).transcribe(np.ones(16000, dtype="float32"))
    assert seen == {}


def test_default_model_is_base_english():
    assert WhisperTranscriber().__dict__["_model_name"] == "base.en"


def test_the_model_is_loaded_with_beam_search_of_size_five(monkeypatch):
    import sys
    import types

    created = {}

    class RecordingModel:
        def __init__(self, name, **kwargs):
            created["name"] = name
            created["kwargs"] = kwargs

    fake_pkg = types.ModuleType("pywhispercpp")
    fake_model = types.ModuleType("pywhispercpp.model")
    fake_model.Model = RecordingModel
    monkeypatch.setitem(sys.modules, "pywhispercpp", fake_pkg)
    monkeypatch.setitem(sys.modules, "pywhispercpp.model", fake_model)

    WhisperTranscriber("base.en").preload()
    assert created["name"] == "base.en"
    assert created["kwargs"]["params_sampling_strategy"] == 1
    assert created["kwargs"]["beam_search"] == {"beam_size": 5, "patience": -1.0}

