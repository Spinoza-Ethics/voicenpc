import json

import pytest

from history import Turn
from llm import (
    ADVICE_HARD_CHARS,
    ADVICE_MAX_OUTPUT_TOKENS,
    HARD_REPLY_CHARS,
    MAX_OUTPUT_TOKENS,
    GeminiClient,
    GeminiError,
    check_key,
    fit_reply,
)

from prompts import BASE_RULES, system_instruction

KEY = "AIzaSECRETKEY1234"


def ok_body(text: str) -> bytes:
    return json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode()


class Recorder:
    """Transport double that records the request and returns a canned response."""

    def __init__(self, status=200, body=None, raise_exc=None):
        self.status = status
        self.body = body if body is not None else ok_body("Copy that.")
        self.raise_exc = raise_exc
        self.calls = []

    def __call__(self, url, headers, body, timeout):
        self.calls.append((url, headers, json.loads(body), timeout))
        if self.raise_exc:
            raise self.raise_exc
        return self.status, self.body


def make(transport):
    return GeminiClient(KEY, "gemini-2.0-flash", transport=transport)


def test_success_returns_reply_text():
    t = Recorder()
    assert make(t).generate("Where are we?", relation="friendly", context="Grid 0123") == "Copy that."


def test_key_is_sent_in_header_not_url():
    t = Recorder()
    make(t).generate("hi")
    url, headers, _, _ = t.calls[0]
    assert KEY not in url
    assert headers["x-goog-api-key"] == KEY


def test_system_instruction_comes_from_the_relation_persona():
    t = Recorder()
    make(t).generate("hi", relation="enemy")
    text = t.calls[0][2]["systemInstruction"]["parts"][0]["text"]
    assert text == system_instruction("enemy")
    assert BASE_RULES in text


def test_request_includes_history_and_situation_block():
    t = Recorder()
    history = [Turn("first", "reply one"), Turn("second", "reply two")]
    make(t).generate("now", relation="friendly", context="TIME 14:05\nGrid 0123", history=history)
    texts = [c["parts"][0]["text"] for c in t.calls[0][2]["contents"]]
    assert texts[:4] == ["first", "reply one", "second", "reply two"]
    assert texts[-1].startswith("SITUATION:\nTIME 14:05")
    assert texts[-1].endswith("PLAYER SAYS: now")


def test_missing_context_is_marked_unknown():
    t = Recorder()
    make(t).generate("hi")
    assert "SITUATION:\nunknown" in t.calls[0][2]["contents"][-1]["parts"][0]["text"]


def test_advice_question_uses_the_advice_rules_and_bigger_budget():
    t = Recorder(body=ok_body("Fire team one, hold the ditch. Fire team two, move north east to the treeline."))
    make(t).generate("what should we do?", relation="friendly", context="ENEMY: x")
    body = t.calls[0][2]
    assert body["systemInstruction"]["parts"][0]["text"] == system_instruction("friendly", advice=True)
    assert body["generationConfig"]["maxOutputTokens"] == ADVICE_MAX_OUTPUT_TOKENS
    assert "Direction discipline" in body["systemInstruction"]["parts"][0]["text"]


def test_plain_question_keeps_the_short_reply_rules():
    t = Recorder()
    make(t).generate("what's the time", relation="friendly", context="TIME: 14:05")
    body = t.calls[0][2]
    assert body["systemInstruction"]["parts"][0]["text"] == system_instruction("friendly")
    assert body["generationConfig"]["maxOutputTokens"] == MAX_OUTPUT_TOKENS


def test_advice_is_only_for_friendly_squadmates():
    t = Recorder()
    make(t).generate("what should we do?", relation="enemy")
    assert t.calls[0][2]["systemInstruction"]["parts"][0]["text"] == system_instruction("enemy")


def test_chat_note_from_another_squadmate_does_not_trigger_advice():
    t = Recorder()
    make(t).generate("what's the time\nTEAM CHAT SO FAR: Miller: I would recommend cover.", relation="friendly")
    assert t.calls[0][2]["generationConfig"]["maxOutputTokens"] == MAX_OUTPUT_TOKENS


def test_advice_reply_allows_a_short_plan_but_stays_whole_sentences():
    long_plan = "Fire team one, suppress the treeline at 300 meters north. " * 8
    t = Recorder(body=ok_body(long_plan))
    reply = make(t).generate("what's the best approach?", relation="friendly")
    assert len(reply) <= ADVICE_HARD_CHARS
    assert reply.endswith(".")


def test_fit_reply_keeps_short_text_and_cuts_long_text_at_a_sentence():
    assert fit_reply("Copy that.") == "Copy that."
    cut = fit_reply("One sentence here. " + "word " * 100, 40, 80)
    assert cut == "One sentence here."



def test_generation_is_capped_and_mildly_creative():
    t = Recorder()
    make(t).generate("hi")
    config = t.calls[0][2]["generationConfig"]
    assert config["maxOutputTokens"] == MAX_OUTPUT_TOKENS
    assert config["temperature"] == 0.6


def test_http_error_raises_and_scrubs_key_from_message():
    body = json.dumps({"error": {"message": f"something odd {KEY}"}}).encode()
    with pytest.raises(GeminiError) as info:
        make(Recorder(status=418, body=body)).generate("hi")
    assert "HTTP 418" in str(info.value)
    assert KEY not in str(info.value)


INVALID_KEY_BODY = json.dumps({
    "error": {
        "code": 400,
        "message": "API key not valid. Please pass a valid API key.",
        "status": "INVALID_ARGUMENT",
        "details": [{"reason": "API_KEY_INVALID"}],
    }
}).encode()


@pytest.mark.parametrize(
    "status, body, expected",
    [
        (400, INVALID_KEY_BODY, "API key is not valid"),
        (404, json.dumps({"error": {"message": "model gone"}}).encode(), "gemini_model"),
        (429, b"{}", "Too many requests"),
        (503, b"{}", "Gemini is having problems"),
    ],
)
def test_common_http_errors_get_plain_messages(status, body, expected):
    with pytest.raises(GeminiError, match=expected):
        make(Recorder(status=status, body=body)).generate("hi")


class GetRecorder:
    def __init__(self, status=200, body=b"{}"):
        self.status, self.body, self.calls = status, body, []

    def __call__(self, url, headers, timeout):
        self.calls.append((url, headers))
        return self.status, self.body


def test_check_key_accepts_working_key_and_sends_it_in_header():
    get = GetRecorder()
    check_key(KEY, "gemini-x", get=get)
    url, headers = get.calls[0]
    assert url.endswith("/gemini-x") and KEY not in url
    assert headers["x-goog-api-key"] == KEY


def test_check_key_rejects_bad_key_with_plain_message():
    with pytest.raises(GeminiError, match="API key is not valid"):
        check_key(KEY, "gemini-x", get=GetRecorder(400, INVALID_KEY_BODY))


def test_network_error_surfaces_as_gemini_error():
    with pytest.raises(GeminiError, match="timed out"):
        make(Recorder(raise_exc=GeminiError("Gemini request timed out"))).generate("hi")


def test_malformed_response_raises():
    with pytest.raises(GeminiError, match="unexpected shape"):
        make(Recorder(body=b'{"nope": 1}')).generate("hi")


def test_empty_reply_raises():
    with pytest.raises(GeminiError, match="empty reply"):
        make(Recorder(body=ok_body("   "))).generate("hi")


def test_empty_api_key_rejected():
    with pytest.raises(GeminiError):
        GeminiClient("", "m", transport=Recorder())


def test_profile_is_passed_into_the_system_instruction():
    t = Recorder()
    make(t).generate("hi", relation="friendly", profile="Has a dog named Rex.")
    text = t.calls[0][2]["systemInstruction"]["parts"][0]["text"]
    assert "Has a dog named Rex." in text


def test_make_profile_asks_for_a_short_made_up_life():
    t = Recorder(body=ok_body("  Grew up on a dairy farm.\n Hates early mornings.  "))
    text = make(t).make_profile("Miller", "friendly", "soldier")
    assert text == "Grew up on a dairy farm. Hates early mornings."
    body = t.calls[0][2]
    prompt = body["contents"][-1]["parts"][0]["text"]
    assert "Miller" in prompt and "soldier" in prompt
    assert body["generationConfig"]["maxOutputTokens"] <= 200


def test_make_profile_raises_on_failure_so_caller_can_fall_back():
    t = Recorder(status=500, body=b'{"error": {"message": "boom"}}')
    with pytest.raises(GeminiError):
        make(t).make_profile("Miller", "friendly", "soldier")


def test_make_profile_rejects_empty_text():
    t = Recorder(body=ok_body("   "))
    with pytest.raises(GeminiError):
        make(t).make_profile("Miller", "friendly", "soldier")


def test_profile_is_cut_at_a_sentence_end_not_mid_word():
    long = " ".join(["The farm was quiet and the winters were long."] * 40)
    t = Recorder(body=ok_body(long))
    text = make(t).make_profile("Miller", "friendly", "soldier")
    assert len(text) <= HARD_REPLY_CHARS
    assert text.endswith(".")


def test_make_profile_asks_for_two_or_three_short_sentences_without_hobbies():
    t = Recorder(body=ok_body("Lives alone. Wants a quiet posting. Calm under fire."))
    make(t).make_profile("Miller", "friendly", "soldier")
    prompt = t.calls[0][2]["contents"][0]["parts"][0]["text"]
    assert "two or three short sentences" in prompt
    assert "hobby" not in prompt.lower()
