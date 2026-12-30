import json
import threading
import urllib.request

import pytest

from config import TalkSettings
from engine import EngineError, Result
from server import MAX_BODY_BYTES, format_result, make_server, sanitize


class FakeEngine:
    def __init__(self):
        self.started = []
        self.sessions = []
        self.stopped = []
        self.contexts = []
        self.next_poll = Result("idle")
        self.fail = None

    def start(self, unit_id="", name="", session=""):
        if self.fail:
            raise self.fail
        self.started.append((unit_id, name))
        self.sessions.append(session)

    def stop(self, unit_id="", name="", relation="", context=""):
        self.stopped.append((unit_id, name, relation, context))

    def poll(self):
        return self.next_poll

    def provide_context(self, unit_id="", name="", relation="", context=""):
        if self.fail:
            raise self.fail
        self.contexts.append((unit_id, name, relation, context))

    def talk_settings(self):
        return TalkSettings()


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


def test_start_forwards_unit_id_and_name(server):
    base, eng = server
    assert call(base, "/start", b"id1|Bravo 2") == "ok"
    assert eng.started == [("id1", "Bravo 2")]
    assert eng.sessions == [""]


def test_start_forwards_the_mission_session_id(server):
    base, eng = server
    assert call(base, "/start", b"||run-2") == "ok"
    assert eng.started == [("", "")]
    assert eng.sessions == ["run-2"]


def test_stop_forwards_relation_and_context_even_with_pipes_and_newlines(server):
    base, eng = server
    assert call(base, "/stop", b"id1|Bravo 2|enemy|Time 14:05\na|b") == "ok"
    assert eng.stopped == [("id1", "Bravo 2", "enemy", "Time 14:05\na|b")]


def test_large_situation_report_is_accepted_intact(server):
    base, eng = server
    context = "x" * 9000
    assert call(base, "/stop", f"id1|Bravo|friendly|{context}".encode()) == "ok"
    assert eng.stopped[0][3] == context
    assert MAX_BODY_BYTES >= 16384


def test_config_route_returns_talk_key_range_and_mark_key(server):
    base, _ = server
    assert json.loads(call(base, "/config")) == [58, "Caps Lock", 20, 20, "Shift+T", 1]


def test_engine_error_is_reported_in_body_with_prefix(server):
    base, eng = server
    eng.fail = EngineError("already recording")
    assert call(base, "/start", b"id|u") == "error|already recording"


def test_microphone_failure_is_reported_plainly(server):
    from audio import MicrophoneError

    base, eng = server
    eng.fail = MicrophoneError("could not open microphone: no device")
    reply = call(base, "/start", b"id|u")
    assert reply.startswith("error|") and "microphone" in reply.lower()


def test_poll_returns_parseable_eight_item_array(server):
    base, eng = server
    eng.next_poll = Result("reply", 'He said "copy", over.\nNow.', unit="Miller", relation="enemy", unit_id="n1")
    status, text, relation, unit, action, unit_id, scope, more = json.loads(call(base, "/poll"))
    assert (status, relation, unit, action, unit_id, scope, more) == ("reply", "enemy", "Miller", "", "n1", "", "0")
    assert '"' not in text and "\n" not in text
    assert "copy" in text


def test_poll_carries_the_order_for_the_mod(server):
    base, eng = server
    eng.next_poll = Result("command", "Holding fire.", "Miller", "friendly", "hold_fire", "n1", scope="unit")
    assert json.loads(call(base, "/poll")) == [
        "command", "Holding fire.", "friendly", "Miller", "hold_fire", "n1", "unit", "0"
    ]


def test_poll_carries_the_scope_and_whether_more_results_follow(server):
    base, eng = server
    eng.next_poll = Result("command", "Copy.", "Miller", "friendly", "follow_me", "n1", scope="team", more=True)
    assert json.loads(call(base, "/poll"))[6:] == ["team", "1"]


def test_context_route_forwards_the_named_units_report(server):
    base, eng = server
    assert call(base, "/context", b"n2|Sam Carter|friendly|YOU: Carter\nTIME: 1|2") == "ok"
    assert eng.contexts == [("n2", "Sam Carter", "friendly", "YOU: Carter\nTIME: 1|2")]


def test_context_nobody_asked_for_is_reported_as_an_error(server):
    base, eng = server
    eng.fail = EngineError("no talk is waiting for that unit's context")
    assert call(base, "/context", b"n2|Sam|friendly|x").startswith("error|")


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


def test_sanitize_keeps_replies_ascii_and_free_of_backslashes():
    # SQF's parseSimpleArray does not decode JSON escapes, so \u2014 or a
    # doubled backslash would show up literally in game.
    assert sanitize("it\u2014fine \\ ok") == "it?fine / ok"


def test_format_result_is_compact_json_with_relation():
    assert format_result(Result("empty", "Didn't catch that.", relation="friendly")) == (
        '["empty","Didn\'t catch that.","friendly","","","","","0"]'
    )


def test_format_result_has_no_json_escapes_for_non_ascii(server):
    assert format_result(Result("reply", "a\u2014b")) == '["reply","a?b","friendly","","","","","0"]'


def test_malformed_content_length_still_gets_a_reply(server):
    import http.client

    base, eng = server
    port = int(base.rsplit(":", 1)[1])
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.putrequest("POST", "/poll")
    conn.putheader("Content-Length", "abc")
    conn.endheaders()
    assert conn.getresponse().status == 200
