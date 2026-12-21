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


def _companion_module(name):
    import importlib
    import sys

    companion = str(MOD.parent / "companion")
    if companion not in sys.path:
        sys.path.insert(0, companion)
    return importlib.import_module(name)


def test_every_spoken_order_has_a_case_in_the_command_handler():
    commands = _companion_module("commands")
    handler = (MOD / "functions" / "fn_command.sqf").read_text()
    cases = set(re.findall(r'case\s+"(\w+)"', handler))
    missing = sorted({c.action for c in commands.COMMANDS} - cases)
    assert not missing, f"fn_command.sqf has no case for: {missing}"


def test_poll_reply_handles_every_status_the_engine_can_send():
    engine = _companion_module("engine")
    poll = (MOD / "functions" / "fn_pollReply.sqf").read_text()
    handled = set(re.findall(r'case\s+"(\w+)"', poll))
    sent = {
        engine.STATUS_PENDING, engine.STATUS_REPLY, engine.STATUS_EMPTY, engine.STATUS_ERROR,
        engine.STATUS_COMMAND, engine.STATUS_ASK, engine.STATUS_NOBODY, engine.STATUS_NEED_CONTEXT,
    }
    assert not sent - handled, f"fn_pollReply.sqf ignores statuses: {sorted(sent - handled)}"


def test_init_registers_the_mark_key_and_the_draw_handler():
    init = (MOD / "functions" / "fn_init.sqf").read_text()
    assert "VN_fnc_mark" in init and "VN_markKeys" in init
    assert re.search(r'addMissionEventHandler\s*\[\s*"Draw3D"', init)


def test_the_dll_forwards_the_context_command():
    dll = (MOD.parent / "dll" / "vocal_bridge.cpp").read_text()
    assert 'cmd == "context"' in dll


def test_squad_gets_the_default_laser_loop_and_equipment_records_its_state():
    init = (MOD / "functions" / "fn_init.sqf").read_text()
    assert re.search(r'\[_x,\s*"default"\]\s*call\s+VN_fnc_equip', init), "fn_init must apply the default kit"
    assert "isNil {_x getVariable \"VN_kit\"}" in init, "the default loop must skip units with a VN_kit flag"
    assert "!isPlayer _x" in init, "the default loop must not equip the player"
    assert 'setBehaviour "AWARE"' in init and 'disableAI "COVER"' in init and 'disableAI "SUPPRESSION"' in init
    assert 'setSpeaker "NoVoice"' in init, "the one-time setup must mute spoken AI lines"
    assert "IRLaserOn" not in init, "the start state has no IR beams"
    assert '"VN_combat"' in init, "the combat setup must run once per unit"
    equip = (MOD / "functions" / "fn_equip.sqf").read_text()
    assert '"VN_kit"' in equip and '"away"' in equip and '"manual"' in equip
    assert 'enableIRLasers false' in equip and 'enableGunLights "ForceOff"' in equip, "the default kit must turn beams and light off"

