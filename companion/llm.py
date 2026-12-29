"""Gemini REST client.

Uses only the standard library. The HTTP transport is injectable so tests can
mock it without network access. The API key is sent in a header, never in the
URL, and is scrubbed from any error text.
"""

from __future__ import annotations

import http.client
import json
import re
import threading
import urllib.parse
from typing import Callable, Sequence

from history import Turn
from context_slices import is_advice
from memory import Exchange, parse_facts, render_exchanges
from phrases import PHRASES
from prompts import normalize_relation, system_instruction

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
TIMEOUT_SECONDS = 30
# Speech length: aim for TARGET chars, never more than HARD. ~4 chars per token,
# so 120 tokens is about 480 chars and the character limits bite first.
TARGET_REPLY_CHARS = PHRASES.reply_target_chars
HARD_REPLY_CHARS = PHRASES.reply_hard_chars
MAX_OUTPUT_TOKENS = 120
# Tactical advice (ADVICE_RULES) gets room for a short plan, still spoken-length.
ADVICE_TARGET_CHARS = PHRASES.advice_target_chars
ADVICE_HARD_CHARS = PHRASES.advice_hard_chars
ADVICE_MAX_OUTPUT_TOKENS = 200
TEMPERATURE = 0.6
PROFILE_MAX_TOKENS = 90
MEMORY_MAX_TOKENS = 120  # squad memory: at most three short fact lines
PROFILE_RULES = PHRASES.prompts.profile_rules

_SENTENCE_END = re.compile(r"[.!?](?=\s|$)")


def fit_reply(text: str, target: int = TARGET_REPLY_CHARS, hard: int = HARD_REPLY_CHARS) -> str:
    """Shorten a reply to a finished sentence, never cutting mid-word.

    Prefers the last sentence end within `target`, then the last one within `hard`,
    then the last word boundary within the hard limit.
    """
    text = " ".join(text.split())
    if len(text) <= target:
        return text
    ends = [m.end() for m in _SENTENCE_END.finditer(text)]
    for limit in (target, hard):
        fitting = [e for e in ends if e <= limit]
        if fitting:
            return text[: fitting[-1]]
    window = text[:hard]
    cut = window.rfind(" ")
    return window[:cut] if cut > 0 else window


# (url, headers, body) -> (status_code, response_bytes)
Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes]]
# (url, headers, timeout) -> (status_code, response_bytes)
GetTransport = Callable[[str, dict[str, str], float], tuple[int, bytes]]


class GeminiError(RuntimeError):
    """Any failure talking to Gemini. Message is safe to show in game."""


class _ConnectionPool:
    """Small keep-alive HTTPS pool so turns do not pay a TLS handshake every time."""

    def __init__(self, keep: int = 4) -> None:
        self._keep = keep
        self._lock = threading.Lock()
        self._idle: list[tuple[tuple[str, int, float], http.client.HTTPSConnection]] = []

    def take(self, key: tuple[str, int, float]) -> tuple[http.client.HTTPSConnection, bool]:
        with self._lock:
            for index in range(len(self._idle) - 1, -1, -1):
                if self._idle[index][0] == key:
                    return self._idle.pop(index)[1], True
        host, port, timeout = key
        return http.client.HTTPSConnection(host, port=port, timeout=timeout), False

    def give(self, key: tuple[str, int, float], conn: http.client.HTTPSConnection) -> None:
        with self._lock:
            self._idle.append((key, conn))
            while len(self._idle) > self._keep:
                _, old = self._idle.pop(0)
                self._close(old)

    @staticmethod
    def _close(conn: http.client.HTTPSConnection) -> None:
        try:
            conn.close()
        except Exception:  # noqa: BLE001 - closing an already dead socket is harmless
            pass

    def discard(self, conn: http.client.HTTPSConnection) -> None:
        self._close(conn)


_POOL = _ConnectionPool()


def _http_call(method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> tuple[int, bytes]:
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ""
    port = parsed.port or 443
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    key = (host, port, timeout)
    for attempt in (0, 1):
        conn, reused = _POOL.take(key)
        try:
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            status = resp.status
            if resp.will_close:
                _POOL.discard(conn)
            else:
                _POOL.give(key, conn)
            return status, raw
        except TimeoutError as exc:
            _POOL.discard(conn)
            raise GeminiError(PHRASES.replies["gemini_timeout"]) from exc
        except (OSError, http.client.HTTPException) as exc:
            _POOL.discard(conn)
            if reused and attempt == 0:
                continue  # the server closed the idle keep-alive connection: retry once fresh
            raise GeminiError(PHRASES.replies["gemini_unreachable"]) from exc
    raise GeminiError(PHRASES.replies["gemini_unreachable"])


def _default_transport(url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, bytes]:
    return _http_call("POST", url, headers, body, timeout)


def _default_get(url: str, headers: dict[str, str], timeout: float) -> tuple[int, bytes]:
    return _http_call("GET", url, headers, None, timeout)


def describe_http_error(status: int, raw: bytes, model: str) -> str:
    """Turn a Gemini HTTP failure into a short message a player can act on."""
    detail = _error_detail(raw)
    text = raw.decode("utf-8", errors="replace")
    if status in (400, 401, 403) and ("API_KEY_INVALID" in text or "API key not valid" in detail):
        return PHRASES.replies["gemini_key_invalid"]
    if status == 403:
        return PHRASES.replies["gemini_key_refused"].format(detail=detail)
    if status == 404:
        return PHRASES.replies["gemini_model_missing"].format(model=model)
    if status == 429:
        return PHRASES.replies["gemini_rate_limited"]
    if status >= 500:
        return PHRASES.replies["gemini_server_error"]
    return PHRASES.replies["gemini_http_error"].format(status=status, detail=detail)


def check_key(api_key: str, model: str, get: GetTransport | None = None, timeout: float = 15) -> None:
    """Raise GeminiError unless the key works and can use the model. Costs nothing."""
    status, raw = (get or _default_get)(f"{API_BASE}/{model}", {"x-goog-api-key": api_key}, timeout)
    if status != 200:
        raise GeminiError(describe_http_error(status, raw, model).replace(api_key, "[REDACTED]"))


class GeminiClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        transport: Transport | None = None,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        if not api_key:
            raise GeminiError("Gemini API key is empty")
        self._api_key = api_key
        self._model = model
        self._transport = transport or _default_transport
        self._timeout = timeout

    @property
    def url(self) -> str:
        return f"{API_BASE}/{self._model}:generateContent"

    def build_body(
        self,
        user_text: str,
        relation: str,
        context: str,
        history: Sequence[Turn],
        profile: str = "",
        advice: bool = False,
    ) -> dict:
        contents: list[dict] = []
        for turn in history:
            contents.append({"role": "user", "parts": [{"text": turn.user}]})
            contents.append({"role": "model", "parts": [{"text": turn.assistant}]})
        situation = context.strip() or "unknown"
        message = PHRASES.prompts.situation_frame.format(situation=situation, user_text=user_text)
        contents.append({"role": "user", "parts": [{"text": message}]})
        max_tokens = ADVICE_MAX_OUTPUT_TOKENS if advice else MAX_OUTPUT_TOKENS
        return {
            "systemInstruction": {"parts": [{"text": system_instruction(relation, profile, advice)}]},
            "contents": contents,
            "generationConfig": {"temperature": TEMPERATURE, "maxOutputTokens": max_tokens},
        }

    def generate(
        self,
        user_text: str,
        relation: str = "friendly",
        context: str = "",
        history: Sequence[Turn] = (),
        profile: str = "",
    ) -> str:
        # Only the first line is the player's words; later lines are other squadmates' replies.
        first_line = user_text.split("\n", 1)[0]
        advice = normalize_relation(relation) == "friendly" and is_advice(first_line)
        body = self.build_body(user_text, relation, context, history, profile, advice=advice)
        if advice:
            return fit_reply(self._post(body), ADVICE_TARGET_CHARS, ADVICE_HARD_CHARS)
        return fit_reply(self._post(body))

    def make_profile(self, name: str, relation: str, role: str) -> str:
        """Ask the model for a short made-up life for one NPC. Raises GeminiError on failure."""
        prompt = PHRASES.prompts.profile_request.format(name=name, relation=relation, role=role)
        body = {
            "systemInstruction": {"parts": [{"text": PROFILE_RULES}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.9, "maxOutputTokens": PROFILE_MAX_TOKENS},
        }
        text = " ".join(self._post(body).split())
        if not text:
            raise GeminiError("Gemini returned an empty profile")
        return fit_reply(text)

    def summarize_memory(self, existing: Sequence[str], batch: Sequence[Exchange]) -> list[str]:
        """Condense a batch of exchanges into a few short facts. Raises GeminiError on failure."""
        prompt = PHRASES.prompts.memory_request.format(
            existing=" | ".join(existing) or "none",
            exchanges=render_exchanges(batch),
        )
        body = {
            "systemInstruction": {"parts": [{"text": PHRASES.prompts.memory_rules}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": MEMORY_MAX_TOKENS},
        }
        return parse_facts(self._post(body))

    def _post(self, body: dict) -> str:
        """Send one generateContent request and return the reply text, unshortened."""
        payload = json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._api_key}
        status, raw = self._transport(self.url, headers, payload, self._timeout)
        if status != 200:
            raise GeminiError(self._scrub(describe_http_error(status, raw, self._model)))
        try:
            data = json.loads(raw.decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise GeminiError(PHRASES.replies["gemini_bad_shape"]) from exc
        if not text:
            raise GeminiError(PHRASES.replies["gemini_empty_reply"])
        return text

    def _scrub(self, text: str) -> str:
        return text.replace(self._api_key, "[REDACTED]") if self._api_key else text


def _error_detail(raw: bytes) -> str:
    try:
        return json.loads(raw.decode("utf-8"))["error"]["message"]
    except Exception:  # noqa: BLE001 - any malformed error body is just noise
        return "no details"
