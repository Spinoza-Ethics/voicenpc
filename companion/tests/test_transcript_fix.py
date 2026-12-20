from transcript_fix import correct, whisper_prompt

SQUAD = ["Miller", "Sam Carter"]


def test_a_misheard_squad_name_is_replaced_by_the_roster_name():
    assert correct("Millar hold fire", SQUAD) == "Miller hold fire"


def test_a_correct_word_is_unchanged():
    assert correct("Miller hold fire", SQUAD) == "Miller hold fire"
    assert correct("Sam follow me", SQUAD) == "Sam follow me"


def test_no_squad_names_means_no_correction():
    assert correct("Millar hold fire", []) == "Millar hold fire"


def test_a_misheard_order_word_is_corrected():
    assert correct("Miller hold crouchh", SQUAD) == "Miller hold crouch"


def test_ordinary_speech_is_never_rewritten():
    text = "they are over there, the line is three hundred metres"
    assert correct(text, SQUAD) == text


def test_short_names_are_not_rewritten_from_common_words():
    assert correct("the same line", ["Sam"]) == "the same line"


def test_punctuation_and_case_are_kept():
    assert correct("Millar, hold fire!", SQUAD) == "Miller, hold fire!"


def test_prompt_lists_names_and_order_phrases():
    prompt = whisper_prompt(SQUAD)
    assert "Miller" in prompt and "Carter" in prompt
    assert "hold" in prompt and "follow" in prompt


def test_prompt_is_empty_without_names_and_bounded_in_size():
    assert whisper_prompt([]) == ""
    assert len(whisper_prompt(SQUAD)) <= 600
