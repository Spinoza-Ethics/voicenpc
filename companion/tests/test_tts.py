import time

import numpy as np

from tts import Speaker, SoundDevicePlayer, split_speech
from voices import VoiceBook


class FakeSynth:
    def __init__(self, fail_on=None):
        self.created = []
        self.fail_on = fail_on

    def voice_names(self):
        return {"am_adam"}

    def create(self, text, voice):
        self.created.append((text, voice))
        if self.fail_on and text == self.fail_on:
            raise RuntimeError("bad line")
        return np.full(4, 0.5, dtype="float32"), 24000


class FakePlayer:
    def __init__(self, fail_play=False):
        self.played = []
        self.stops = 0
        self.fail_play = fail_play

    def play(self, samples, rate):
        if self.fail_play:
            raise OSError("no audio device")
        self.played.append((len(samples), rate, float(samples[0])))

    def wait(self):
        return None

    def stop(self):
        self.stops += 1


def wait_for(predicate, seconds=3.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_lines_are_spoken_in_the_order_they_were_queued():
    synth, player = FakeSynth(), FakePlayer()
    speaker = Speaker(synth, VoiceBook(), player)
    gen = speaker.generation()
    speaker.say("first", "u1", "friendly", gen)
    speaker.say("second", "u1", "friendly", gen)
    assert wait_for(lambda: len(player.played) == 2)
    assert [text for text, _ in synth.created] == ["first", "second"]


def test_each_unit_speaks_with_its_own_voice():
    synth, player = FakeSynth(), FakePlayer()
    speaker = Speaker(synth, VoiceBook(), player)
    gen = speaker.generation()
    speaker.say("hi", "u1", "friendly", gen)
    speaker.say("hi", "u2", "friendly", gen)
    assert wait_for(lambda: len(player.played) == 2)
    assert synth.created[0][1] != synth.created[1][1]


def test_volume_scales_the_audio():
    player = FakePlayer()
    speaker = Speaker(FakeSynth(), VoiceBook(), player, volume=0.5)
    speaker.say("hi", "u1", "friendly", speaker.generation())
    assert wait_for(lambda: len(player.played) == 1)
    assert player.played[0][2] == 0.25


def test_a_new_press_drops_lines_from_the_earlier_talk():
    synth, player = FakeSynth(), FakePlayer()
    speaker = Speaker(synth, VoiceBook(), player)
    old = speaker.generation()
    speaker.stop()
    speaker.say("too late", "u1", "friendly", old)
    time.sleep(0.1)
    assert synth.created == []
    assert player.played == []


def test_stop_cuts_playback_and_clears_the_queue():
    player = FakePlayer()
    speaker = Speaker(FakeSynth(), VoiceBook(), player)
    speaker.stop()
    assert player.stops == 1
    assert speaker.generation() == 1


def test_a_failed_synthesis_does_not_stop_later_lines():
    synth, player = FakeSynth(fail_on="broken"), FakePlayer()
    speaker = Speaker(synth, VoiceBook(), player)
    gen = speaker.generation()
    speaker.say("broken", "u1", "friendly", gen)
    speaker.say("fine", "u1", "friendly", gen)
    assert wait_for(lambda: len(player.played) == 1)


def test_a_playback_error_does_not_stop_the_speaker():
    synth, player = FakeSynth(), FakePlayer(fail_play=True)
    speaker = Speaker(synth, VoiceBook(), player)
    gen = speaker.generation()
    speaker.say("one", "u1", "friendly", gen)
    speaker.say("two", "u1", "friendly", gen)
    assert wait_for(lambda: len(synth.created) == 2)
    assert speaker._thread is not None and speaker._thread.is_alive()


def test_empty_text_is_not_queued():
    speaker = Speaker(FakeSynth(), VoiceBook(), FakePlayer())
    speaker.say("   ", "u1", "friendly", speaker.generation())
    assert speaker._thread is None


def test_sounddevice_player_uses_the_injected_module():
    calls = []

    class FakeSd:
        def play(self, samples, samplerate):
            calls.append(("play", samplerate))

        def wait(self):
            calls.append(("wait",))

        def stop(self):
            calls.append(("stop",))

    player = SoundDevicePlayer(FakeSd())
    player.play(np.zeros(2, dtype="float32"), 24000)
    player.wait()
    player.stop()
    assert calls == [("play", 24000), ("wait",), ("stop",)]


def test_split_speech_keeps_sentences_in_order():
    assert split_speech("Hold the line. Watch the ridge.") == ["Hold the line.", "Watch the ridge."]
    long_sentence = "First clause, " + ("word " * 40).strip() + "."
    chunks = split_speech(long_sentence)
    assert len(chunks) > 1
    assert " ".join(chunks) == long_sentence


def test_a_multi_sentence_reply_is_synthesized_and_played_sentence_by_sentence():
    synth, player = FakeSynth(), FakePlayer()
    speaker = Speaker(synth, VoiceBook(), player)
    speaker.say("First sentence. Second sentence.", "u1", "friendly", speaker.generation())
    assert wait_for(lambda: len(player.played) == 2)
    assert [text for text, _ in synth.created] == ["First sentence.", "Second sentence."]
