"""Every mod\\functions\\fn_*.sqf must be registered in CfgFunctions.

An unregistered function leaves VN_fnc_<name> nil, and `call nil` in SQF
fails silently: the key handler fires but nothing happens.
"""

import re
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent / "mod"


def test_every_function_file_is_registered():
    config = (MOD / "config.cpp").read_text()
    registered = set(re.findall(r"class\s+(\w+)\s*(?:\{|$)", config, re.MULTILINE))
    files = {p.stem[len("fn_"):] for p in (MOD / "functions").glob("fn_*.sqf")}
    missing = sorted(files - registered)
    assert not missing, f"not registered in mod/config.cpp CfgFunctions: {missing}"


def test_every_called_function_has_a_file():
    files = {p.stem[len("fn_"):] for p in (MOD / "functions").glob("fn_*.sqf")}
    called = set()
    for p in (MOD / "functions").glob("*.sqf"):
        called |= set(re.findall(r"VN_fnc_(\w+)", p.read_text()))
    missing = sorted(called - files)
    assert not missing, f"VN_fnc_ used but no fn_<name>.sqf: {missing}"


def test_init_starts_the_config_sync_loop():
    init = (MOD / "functions" / "fn_init.sqf").read_text()
    assert re.search(r"spawn\s+VN_fnc_syncConfig", init), "fn_init must start VN_fnc_syncConfig"

