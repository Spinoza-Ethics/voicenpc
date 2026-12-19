"""Localhost HTTP bridge between the DLL and the engine.

Routes (all POST, bodies are plain text):
  /start   body: unit name             -> "ok" | "error|<message>"
  /stop    body: "unit|distance"       -> "ok" | "error|<message>"
  /poll    body: ignored               -> ["<status>","<text>"]
  /health  GET                         -> "ok"

Replies are sanitised so SQF's parseSimpleArray can read them: double quotes
become single quotes and line breaks become spaces.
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
MAX_BODY_BYTES = 4096


def sanitize(text: str) -> str:
    cleaned = text.replace('"', "'").replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return cleaned[:MAX_REPLY_CHARS]


def format_result(result: Result) -> str:
    return json.dumps([result.status, sanitize(result.text)], separators=(",", ":"))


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
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                length = MAX_BODY_BYTES
            return self.rfile.read(length).decode("utf-8", errors="replace").strip()

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(200, "ok")
            else:
                self._send(404, "error|not found")

        def do_POST(self) -> None:  # noqa: N802
            body = self._body()
            try:
                if self.path == "/start":
                    log.debug("start request from %s", body or "?")
                    engine.start(unit=body.replace("|", "/"))
                    self._send(200, "ok")
                elif self.path == "/stop":
                    log.debug("stop request: %s", body)
                    unit, _, distance = body.partition("|")
                    engine.stop(unit=unit.replace("|", "/"), distance=distance.replace("|", "/"))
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
