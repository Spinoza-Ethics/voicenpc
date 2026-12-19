import json
import threading
import urllib.request

import pytest

from engine import EngineError, Result
from server import format_result, make_server, sanitize


class FakeEngine:
    def __init__(self):
        self.started = []
        self.stopped = []
        self.next_poll = Result("idle")
        self.fail = None

    def start(self, unit=""):
        if self.fail:
            raise self.fail
        self.started.append(unit)

    def stop(self, unit="", distance=""):
        self.stopped.append((unit, distance))

    def poll(self):
        return self.next_poll


@pytest.fixture
def server():
    eng = FakeEngine()
    srv = make_server("127.0.0.1", 0, eng)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base, eng
    srv.shutdown()
    srv.server_close()


def call(base, path, body=b"", method="POST"):
    req = urllib.request.Request(base + path, data=body if method == "POST" else None, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.read().decode()


def test_health(server):
    base, _ = server
    assert call(base, "/health", method="GET") == "ok"


def test_start_and_stop_forward_unit_and_distance(server):
    base, eng = server
    assert call(base, "/start", b"Bravo 2") == "ok"
    assert call(base, "/stop", b"Bravo 2|14.5") == "ok"
    assert eng.started == ["Bravo 2"]
    assert eng.stopped == [("Bravo 2", "14.5")]


def test_engine_error_is_reported_in_body_with_prefix(server):
    base, eng = server
    eng.fail = EngineError("already recording")
    assert call(base, "/start", b"u") == "error|already recording"


def test_microphone_failure_is_reported_plainly(server):
    from audio import MicrophoneError

    base, eng = server
    eng.fail = MicrophoneError("could not open microphone: no device")
    reply = call(base, "/start", b"u")
    assert reply.startswith("error|") and "microphone" in reply.lower()


def test_poll_returns_parseable_simple_array(server):
    base, eng = server
    eng.next_poll = Result("reply", 'He said "copy", over.\nNow.')
    raw = call(base, "/poll")
    status, text = json.loads(raw)
    assert status == "reply"
    assert '"' not in text and "\n" not in text
    assert "copy" in text


def test_unknown_route_is_404(server):
    base, _ = server
    with pytest.raises(urllib.error.HTTPError) as info:
        call(base, "/nope")
    assert info.value.code == 404


def test_server_refuses_non_loopback_bind():
    with pytest.raises(ValueError):
        make_server("0.0.0.0", 0, FakeEngine())


def test_second_server_on_same_port_fails():
    # Windows lets two sockets share a port with SO_REUSEADDR; two companions
    # would then both answer and the player gets the wrong one.
    first = make_server("127.0.0.1", 0, FakeEngine())
    try:
        with pytest.raises(OSError):
            make_server("127.0.0.1", first.server_address[1], FakeEngine())
    finally:
        first.server_close()


def test_sanitize_truncates_long_text():
    assert len(sanitize("x" * 5000)) == 1500


def test_format_result_is_compact_json():
    assert format_result(Result("empty", "Didn't catch that.")) == '["empty","Didn\'t catch that."]'
