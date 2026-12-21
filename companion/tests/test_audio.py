import numpy as np
import pytest

from audio import BLOCK_SECONDS, CALIBRATION_S, MIN_RMS, MicrophoneError, Recorder, SpeechOnset, block_rms

CALIBRATION_BLOCKS = round(CALIBRATION_S / BLOCK_SECONDS)


def block(level, frames=800):
    return np.full((frames, 1), level, dtype="float32")


class FakeStream:
    def __init__(self, callback):
        self.callback = callback
        self.started = False
        self.closed = False

    def start(self):
        self.started = True

    def stop(self):
        self.started = False

    def close(self):
        self.closed = True


class FakeSounddevice:
    def __init__(self, fail=None):
        self.fail = fail
        self.streams: list[FakeStream] = []
        self.kwargs: list[dict] = []

    def InputStream(self, **kwargs):  # noqa: N802 - mirrors sounddevice's name
        if self.fail:
            raise self.fail
        self.kwargs.append(kwargs)
        stream = FakeStream(kwargs["callback"])
        self.streams.append(stream)
        return stream


# -- pure speech onset ---------------------------------------------------------


def test_block_rms_of_silence_and_of_full_scale():
    assert block_rms(np.zeros(800, dtype="float32")) == 0.0
    assert block_rms(np.ones(800, dtype="float32")) == pytest.approx(1.0)
    assert block_rms(np.zeros(0, dtype="float32")) == 0.0


def test_calibration_blocks_never_start_speech():
    onset = SpeechOnset(calibration_blocks=CALIBRATION_BLOCKS, margin_db=12)
    for _ in range(CALIBRATION_BLOCKS):
        assert onset.feed(0.9) is False  # loud during calibration: it sets the floor, it is not speech


def test_speech_starts_at_the_first_block_above_floor_plus_margin():
    onset = SpeechOnset(calibration_blocks=CALIBRATION_BLOCKS, margin_db=12)
    for _ in range(CALIBRATION_BLOCKS):
        onset.feed(0.01)
    assert onset.threshold == pytest.approx(0.01 * 10 ** (12 / 20))
    assert onset.feed(0.02) is False  # below the threshold (about 0.040)
    assert onset.feed(0.05) is True
    assert onset.started is True


def test_once_started_speech_stays_started():
    onset = SpeechOnset(calibration_blocks=2, margin_db=12)
    onset.feed(0.001)
    onset.feed(0.001)
    onset.feed(0.5)
    assert onset.feed(0.0) is True


def test_floor_is_the_quietest_calibration_block_so_a_word_in_the_window_does_not_raise_it():
    onset = SpeechOnset(calibration_blocks=3, margin_db=12)
    for level in (0.4, 0.002, 0.3):  # speech early in the window, one quiet block
        onset.feed(level)
    assert onset.threshold == pytest.approx(0.002 * 10 ** (12 / 20))


def test_threshold_never_drops_below_the_absolute_minimum_on_digital_silence():
    onset = SpeechOnset(calibration_blocks=2, margin_db=12)
    onset.feed(0.0)
    onset.feed(0.0)
    assert onset.threshold == MIN_RMS
    assert onset.feed(MIN_RMS / 2) is False
    assert onset.feed(MIN_RMS) is True


def test_zero_calibration_blocks_is_rejected():
    with pytest.raises(ValueError):
        SpeechOnset(calibration_blocks=0, margin_db=12)


# -- the persistent stream ------------------------------------------------------


def test_the_stream_is_opened_once_and_reused_across_takes():
    sd = FakeSounddevice()
    rec = Recorder(sd_module=sd)
    rec.open()
    rec.start()
    rec.stop()
    rec.start()
    rec.stop()
    assert len(sd.streams) == 1
    assert sd.streams[0].started and not sd.streams[0].closed


def test_a_press_before_open_opens_the_stream_itself():
    sd = FakeSounddevice()
    rec = Recorder(sd_module=sd)
    rec.start()
    assert rec.open_stream and rec.recording


def test_blocks_are_ignored_until_a_press_arms_buffering():
    sd = FakeSounddevice()
    rec = Recorder(sd_module=sd)
    rec.open()
    sd.streams[0].callback(block(0.5), 800, None, None)
    rec.start()
    sd.streams[0].callback(block(0.5), 800, None, None)
    assert len(rec.stop()) == 800, "only the block after the press is kept"


def test_the_take_is_the_concatenated_blocks_and_speech_is_reported():
    sd = FakeSounddevice()
    rec = Recorder(sd_module=sd, silence_margin_db=12)
    rec.start()
    cb = sd.streams[0].callback
    for _ in range(CALIBRATION_BLOCKS):
        cb(block(0.001), 800, None, None)
    assert rec.speech_started is False
    cb(block(0.3), 800, None, None)
    assert rec.speech_started is True
    samples = rec.stop()
    assert samples.dtype == np.float32
    assert len(samples) == 800 * (CALIBRATION_BLOCKS + 1)
    assert rec.speech_started is False and rec.recording is False


def test_stop_without_start_returns_nothing():
    rec = Recorder(sd_module=FakeSounddevice())
    assert len(rec.stop()) == 0


def test_the_stream_is_configured_for_16khz_mono_with_50ms_blocks():
    sd = FakeSounddevice()
    Recorder(sample_rate=16000, sd_module=sd).open()
    kwargs = sd.kwargs[0]
    assert (kwargs["samplerate"], kwargs["channels"], kwargs["blocksize"]) == (16000, 1, 800)


def test_a_microphone_that_will_not_open_raises_microphone_error():
    rec = Recorder(sd_module=FakeSounddevice(fail=RuntimeError("no device")))
    with pytest.raises(MicrophoneError):
        rec.start()
    assert rec.recording is False


def test_close_stops_and_closes_the_stream():
    sd = FakeSounddevice()
    rec = Recorder(sd_module=sd)
    rec.open()
    rec.close()
    assert sd.streams[0].closed and not sd.streams[0].started
    assert rec.open_stream is False
