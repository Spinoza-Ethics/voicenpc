from llm import HARD_REPLY_CHARS, TARGET_REPLY_CHARS, fit_reply


def test_short_reply_is_untouched():
    assert fit_reply("Copy that, moving now.") == "Copy that, moving now."


def test_long_reply_is_cut_at_a_sentence_end_not_mid_word():
    text = ("Enemy squad at grid 0123. " * 30).strip()  # ~750 chars
    out = fit_reply(text)
    assert len(out) <= TARGET_REPLY_CHARS
    assert out.endswith("0123.")


def test_prefers_the_last_sentence_end_within_target():
    text = "First sentence here. " + "x" * (TARGET_REPLY_CHARS - 40) + ". " + "y" * 300 + "."
    out = fit_reply(text)
    assert out.endswith("x" * (TARGET_REPLY_CHARS - 40) + ".")


def test_uses_the_buffer_when_no_sentence_ends_before_target():
    text = "A" * (TARGET_REPLY_CHARS - 10) + ". Then more words here and " + "b" * 200
    out = fit_reply(text)
    assert out == "A" * (TARGET_REPLY_CHARS - 10) + "."


def test_without_any_sentence_end_cuts_on_a_word_boundary():
    text = " ".join(["word"] * 300)  # no punctuation at all
    out = fit_reply(text)
    assert len(out) <= HARD_REPLY_CHARS
    assert out.endswith("word")


def test_never_exceeds_the_hard_buffer():
    out = fit_reply("Hi there. " * 200)
    assert len(out) <= HARD_REPLY_CHARS


def test_limits_match_the_agreed_numbers():
    assert TARGET_REPLY_CHARS == 100
    assert HARD_REPLY_CHARS == 140
