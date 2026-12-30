"""Integration tests for vocal_bridge_x64.dll, loaded via ctypes.

Arma calls RVExtension(char* output, int outputSize, const char* function);
ctypes reproduces that call. Run dll\build.bat first; tests skip otherwise.
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
DLL = HERE.parent / "build" / "vocal_bridge_x64.dll"
COMPANION = HERE.parent.parent / "companion" / "main.py"

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="DLL is Windows-only")


def load():
    import ctypes

    if not DLL.exists():
        pytest.skip("DLL not built; run dll\\build.bat")
    lib = ctypes.WinDLL(str(DLL))
    fn = lib.RVExtension
    fn.restype = None
    fn.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p]
    return lib, fn


def call(fn, command, size=10240):
    import ctypes

    buf = ctypes.create_string_buffer(size)
    fn(buf, size, command.encode("utf-8"))
    return buf.value.decode("utf-8")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def port(monkeypatch):
    p = free_port()
    monkeypatch.setenv("VN_PORT", str(p))
    return p


@pytest.fixture
def companion(port):
    proc = subprocess.Popen(
        [sys.executable, str(COMPANION), "--echo", "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    else:
        proc.kill()
        raise AssertionError("echo companion did not start")
    yield proc
    proc.terminate()
    proc.wait(timeout=5)


def test_companion_down_returns_error_string_and_does_not_crash(port):
    _, fn = load()
    assert call(fn, "poll") == "error|companion unreachable"
    assert call(fn, "start|Bravo 2") == "error|companion unreachable"


def test_round_trip_through_echo_companion(companion):
    _, fn = load()
    assert call(fn, "start|id1|Bravo 2") == "ok"
    assert call(fn, "stop|id1|Bravo 2|enemy|Time 14:05") == "ok"
    assert call(fn, "poll") == '["reply","echo from Bravo 2 (enemy) ctx 10 chars","enemy","Bravo 2","","","","0"]'
    assert call(fn, "poll") == '["idle","","friendly","","","","","0"]'


def test_config_returns_talk_key_range_and_mark_key(companion):
    _, fn = load()
    assert call(fn, "config") == '[58,"Caps Lock",20,20,"Shift+T",1]'


def test_context_is_forwarded_to_the_companion(companion):
    # The echo companion has no talk waiting, so it answers with its own error;
    # an "unknown command" here would mean the DLL did not forward the route.
    _, fn = load()
    assert call(fn, "context|n2|Sam Carter|friendly|YOU: x") == "error|no talk is waiting for that unit's context"


def test_large_situation_report_passes_through_intact(companion):
    _, fn = load()
    context = "x" * 8000
    assert call(fn, f"start|id1|Bravo|") == "ok"
    assert call(fn, f"stop|id1|Bravo|friendly|{context}", size=16384) == "ok"
    assert call(fn, "poll", size=16384) == '["reply","echo from Bravo (friendly) ctx 8000 chars","friendly","Bravo","","","","0"]'



def test_unknown_command_is_rejected_without_contacting_companion(port):
    _, fn = load()
    assert call(fn, "shutdown") == "error|unknown command"


def test_output_is_truncated_and_nul_terminated(port):
    _, fn = load()
    assert call(fn, "poll", size=5) == "erro"


def test_version_export(port):
    import ctypes

    lib, _ = load()
    lib.RVExtensionVersion.restype = None
    lib.RVExtensionVersion.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p]
    buf = ctypes.create_string_buffer(64)
    lib.RVExtensionVersion(buf, 64, None)
    assert buf.value.startswith(b"voicenpc bridge")
