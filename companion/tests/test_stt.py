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
