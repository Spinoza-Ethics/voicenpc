import json

import pytest

from history import Turn
from llm import GeminiClient, GeminiError, check_key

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
    return GeminiClient(KEY, "gemini-2.0-flash", "Be brief.", transport=transport)


def test_success_returns_reply_text():
    t = Recorder()
    assert make(t).generate("Where are we?", unit="Bravo", distance="12") == "Copy that."


def test_key_is_sent_in_header_not_url():
    t = Recorder()
    make(t).generate("hi")
    url, headers, _, _ = t.calls[0]
    assert KEY not in url
    assert headers["x-goog-api-key"] == KEY


def test_request_includes_persona_history_and_context():
    t = Recorder()
    history = [Turn("first", "reply one"), Turn("second", "reply two")]
    make(t).generate("now", unit="Bravo 2", distance="30", history=history)
    body = t.calls[0][2]
    assert body["systemInstruction"]["parts"][0]["text"] == "Be brief."
    texts = [c["parts"][0]["text"] for c in body["contents"]]
    assert texts[:4] == ["first", "reply one", "second", "reply two"]
    assert "Bravo 2" in texts[-1] and "30 m" in texts[-1] and texts[-1].endswith("now")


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
        GeminiClient("", "m", "p", transport=Recorder())
