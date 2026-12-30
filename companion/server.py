"""Localhost HTTP bridge between the DLL and the engine.

Routes (all POST with plain-text bodies, except /health):
  /config  body: ignored                          -> [dik,"key name",range_m,mark_dik,"mark key name",mark_shift]
  /start   body: "id|name|session"                -> "ok" | "error|<message>"
           (session is optional; a new session id clears the AI memory)
  /stop    body: "id|name|relation|context"       -> "ok" | "error|<message>"
  /context body: "id|name|relation|context"       -> "ok" | "error|<message>"
           (the report of a named squadmate, sent after a poll said "need_context")
  /poll    body: ignored                          -> ["<status>","<text>","<relation>","<unit>","<action>","<unit id>"]
  /health  GET                                    -> "ok"

Only the first three '|' separate fields; the situation report may contain
pipes. Replies are sanitised so SQF's parseSimpleArray can read them: double
quotes become single quotes and line breaks become spaces.
"""

from __future__ import annotations

import json
import logging
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from audio import MicrophoneError
from engine import EngineError, Result

log = logging.getLogger("companion.server")

MAX_REPLY_CHARS = 1500
MAX_BODY_BYTES = 16384  # situation reports are up to ~8 KB of text


def sanitize(text: str) -> str:
    """Make text safe for SQF: printable ASCII only, no quotes or backslashes."""
    out = []
    for ch in text.replace('"', "'").replace("\\", "/"):
        if ch.isspace():
            out.append(" ")
        elif " " < ch <= "~":
            out.append(ch)
        else:
            out.append("?")
    return "".join(out)[:MAX_REPLY_CHARS]


def format_result(result: Result) -> str:
    # Built by hand, not json.dumps: JSON escapes such as \u2014 would reach SQF unchanged.
    # "more" is "1" while another result of the same talk follows; SQF reads it as a string.
    more = "1" if result.more else "0"
    return (
        f'["{sanitize(result.status)}","{sanitize(result.text)}","{sanitize(result.relation)}",'
        f'"{sanitize(result.unit)}","{sanitize(result.action)}","{sanitize(result.unit_id)}",'
        f'"{sanitize(result.scope)}","{more}"]'
    )


def format_config(engine: Any) -> str:
    settings = engine.talk_settings()
    return json.dumps(
        [
            settings.key,
            sanitize(settings.key_name),
            settings.range_m,
            settings.mark_key,
            sanitize(settings.mark_key_name),
            1 if settings.mark_key_shift else 0,
        ],
        separators=(",", ":"),
    )


def _split_fields(body: str, count: int) -> list[str]:
    parts = body.split("|", count - 1)
    return parts + [""] * (count - len(parts))


def make_handler(engine: Any) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # route to our logger, no bodies
            log.debug("%s %s", self.command, self.path)

        def _send(self, code: int, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> str:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            length = max(0, min(length, MAX_BODY_BYTES))
            return self.rfile.read(length).decode("utf-8", errors="replace").strip()

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(200, "ok")
            else:
                self._send(404, "error|not found")

        def do_POST(self) -> None:  # noqa: N802
            body = self._body()
            try:
                if self.path == "/config":
                    self._send(200, format_config(engine))
                elif self.path == "/start":
                    unit_id, name, session = _split_fields(body, 3)
                    log.debug("start request from %s (session %s)", name or "?", session or "-")
                    if session:
                        engine.start(unit_id=unit_id, name=name.replace("|", "/"), session=session)
                    else:
                        engine.start(unit_id=unit_id, name=name.replace("|", "/"))
                    self._send(200, "ok")
                elif self.path == "/stop":
                    unit_id, name, relation, context = _split_fields(body, 4)
                    log.debug("stop request from %s (%s)", name or "?", relation)
                    engine.stop(
                        unit_id=unit_id,
                        name=name.replace("|", "/"),
                        relation=relation,
                        context=context,
                    )
                    self._send(200, "ok")
                elif self.path == "/context":
                    unit_id, name, relation, context = _split_fields(body, 4)
                    log.debug("context for %s (%s)", name or "?", relation)
                    engine.provide_context(
                        unit_id=unit_id,
                        name=name.replace("|", "/"),
                        relation=relation,
                        context=context,
                    )
                    self._send(200, "ok")
                elif self.path == "/poll":
                    self._send(200, format_result(engine.poll()))
                else:
                    self._send(404, "error|not found")
            except EngineError as exc:
                self._send(200, f"error|{sanitize(str(exc))}")
            except MicrophoneError as exc:
                log.error("Microphone problem: %s", exc)
                self._send(200, "error|Microphone problem. Check your mic is plugged in and allowed in Windows privacy settings.")
            except Exception:  # noqa: BLE001
                log.exception("request failed: %s", self.path)
                self._send(500, "error|companion internal error")

    return Handler


class ExclusiveServer(ThreadingHTTPServer):
    """Owns its port outright, so a second companion fails to start instead of
    silently sharing the port (Windows allows that with SO_REUSEADDR)."""

    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_server(host: str, port: int, engine: Any) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise ValueError("the companion must only bind to 127.0.0.1")
    return ExclusiveServer((host, port), make_handler(engine))
