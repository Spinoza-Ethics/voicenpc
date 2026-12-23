from voices import POOLS, VoiceBook


def test_the_same_unit_always_gets_the_same_voice():
    book = VoiceBook()
    first = book.voice_for("unit-1", "friendly")
    assert book.voice_for("unit-1", "friendly") == first


def test_squadmates_get_different_voices_in_order():
    book = VoiceBook()
    voices = [book.voice_for(f"unit-{n}", "friendly") for n in range(3)]
    assert voices == list(POOLS["friendly"][:3])


def test_enemies_and_civilians_use_their_own_pools():
    book = VoiceBook()
    assert book.voice_for("e1", "enemy") in POOLS["enemy"]
    assert book.voice_for("c1", "civilian") in POOLS["civilian"]
    assert book.voice_for("f1", "friendly") in POOLS["friendly"]


def test_an_exhausted_pool_repeats_voices():
    book = VoiceBook()
    size = len(POOLS["friendly"])
    voices = [book.voice_for(f"u{n}", "friendly") for n in range(size + 1)]
    assert voices[size] == voices[0]


def test_unknown_relation_uses_the_squad_pool():
    assert VoiceBook().voice_for("x", "martian") in POOLS["friendly"]


def test_voices_missing_from_the_model_are_dropped():
    book = VoiceBook(available={"am_adam"})
    assert book.voice_for("u1", "friendly") == "am_adam"
    assert book.voice_for("u2", "enemy") == "am_adam"
