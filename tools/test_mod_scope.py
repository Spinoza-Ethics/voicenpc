"""The mod must understand every scope and multi-result field the companion sends.

SQF is not unit-testable here, so these checks read the source for the contract:
the companion's scopes and the "more" flag must be handled by the mod.
"""

import re
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent / "mod"
FUNCTIONS = MOD / "functions"


def _read(name):
    return (FUNCTIONS / name).read_text()


def test_command_handler_takes_a_scope_and_handles_unit_and_team():
    handler = _read("fn_command.sqf")
    assert re.search(r"params\s*\[[^\]]*\[\"_scope\"", handler), "fn_command.sqf must take a scope parameter"
    assert '_scope == "unit"' in handler
    assert "Group orders are for the whole team." in handler
    assert '"speed"' in handler
    assert "setUnitCombatMode" in handler


def test_poll_reply_reads_scope_and_more_and_runs_the_order_once():
    poll = _read("fn_pollReply.sqf")
    assert re.search(r'\["_scope", ""\]', poll), "fn_pollReply.sqf must read the scope field"
    assert re.search(r'\["_more", "0"\]', poll), "fn_pollReply.sqf must read the more field"
    assert "_ran" in poll, "the squad order must run once, on the first command result"
    assert "_more" in poll and "_last" in poll
    # A team order passes no addressee, so it reaches the whole squad.
    assert re.search(r'_scope == "team"\)\s*then\s*\{\s*objNull', poll)


def test_poll_reply_labels_team_results_as_team():
    poll = _read("fn_pollReply.sqf")
    assert re.search(r'if \(_scope == "team"\) then \{ _who = "Team"; \};', poll), (
        "fn_pollReply.sqf must show team results as \"Team\""
    )


def test_roster_line_carries_the_unit_number():
    stop = _read("fn_pttStop.sqf")
    assert '"%1=%2=%3"' in stop, "ROSTER entries must be netId=name=number"
    assert "units group player" in stop


def test_mark_records_the_kind_of_thing_marked():
    mark = _read("fn_mark.sqf")
    assert 'VN_markedKind = _kind' in mark
    assert "CAManBase" in mark and "AllVehicles" in mark
    # Only men and vehicles are revealed to the squad; a building or a ground point is not a unit to reveal.
    assert re.search(r'if \(_kind == "man" \|\| \{_kind == "vehicle"\}\) then', mark)


def test_mark_snaps_to_objects_near_the_crosshair_and_has_no_enemy_fallback():
    mark = _read("fn_mark.sqf")
    assert "VN_snapRadius" in mark and "nearestObjects" in mark and "nearestTerrainObjects" in mark
    assert "150" not in mark, "the 150 m nearest-enemy fallback was removed"
    assert '"ground"' in mark, "empty ground is marked as a ground mark"
    assert "VN_markShownAt = time" in mark


def test_mark_colour_is_orange_and_ai_marks_stay_blue():
    init = _read("fn_init.sqf")
    assert "VN_markColor = [1, 0.5, 0, 1]" in init
    assert '"ColorBlue"' in _read("fn_markAi.sqf")


def test_mark_draw_is_half_size_and_fades_after_five_seconds():
    draw = _read("fn_drawMarks.sqf")
    assert "0.5, 0.5, 0" in draw and "0.0175" in draw
    assert "time - VN_markShownAt > 5" in draw
    assert "knowsAbout" in draw and "Marked point" in draw


def test_marked_names_never_come_from_a_model_file():
    names = _read("fn_markName.sqf")
    assert "getModelInfo" not in names and "splitString" not in names
    assert '"Object"' in names


def test_place_orders_fall_back_to_the_crosshair_but_shoot_that_needs_a_mark():
    handler = _read("fn_command.sqf")
    assert "_placePos = if (_hasMark) then { call VN_fnc_markPos } else { _aimPos }" in handler
    assert 'case "move_marked": {\n        { _x doMove _placePos; } forEach _movers;' in handler
    assert 'case "suppress_marked": {\n        if (isNull _markObj) then {' in handler
    fire = handler[handler.index('case "fire_marked"'):handler.index('case "patrol_marked"')]
    assert '_problem = "Nothing is marked.";' in fire, "shoot that refuses with no mark at all"


def test_start_of_talk_does_not_name_the_looked_at_unit():
    ptt = _read("fn_pttStart.sqf")
    assert "Talking to" not in ptt
    assert '"Listening."' in ptt


def test_ask_results_are_tagged_voicenpc_not_the_addressee():
    poll = _read("fn_pollReply.sqf")
    assert re.search(r'case "ask": \{[\s\S]*?\["Voicenpc", _text\] call VN_fnc_chatLine;', poll)


def test_draw_and_context_handle_every_kind():
    draw = _read("fn_drawMarks.sqf")
    assert 'VN_markedKind == "man"' in draw
    assert "boundingBoxReal" in draw
    context = _read("fn_buildContext.sqf")
    assert 'VN_markedKind == "vehicle"' in context
    assert "MARKED: the player marked a" in context


def test_move_marked_approaches_objects_rather_than_entering_them():
    markpos = _read("fn_markPos.sqf")
    assert "BIS_fnc_dirTo" in markpos and "CAManBase" in markpos
    assert "VN_fnc_markPos" in _read("fn_command.sqf")


def test_ai_marks_are_numbered_from_the_map_and_capped():
    mark_ai = _read("fn_markAi.sqf")
    assert '"vn_mark_"' in mark_ai, "AI markers must use the vn_mark_ prefix"
    assert "_top max" in mark_ai, "the next number is the highest one on the map plus one"
    assert ">= 20" in mark_ai and "Marker limit reached. Say clear the marks." in mark_ai
    assert "deleteMarkerLocal" in mark_ai and "createMarkerLocal" in mark_ai
    assert '"hd_dot"' in mark_ai and '"ColorBlue"' in mark_ai


def test_marks_and_ai_marks_are_routed_through_the_command_handler_without_a_squad():
    handler = _read("fn_command.sqf")
    assert "_isMarkAction" in handler, "mark actions must not need a squad"
    assert "VN_fnc_markAi" in handler


def test_chat_helper_wraps_and_tags_every_line():
    chat = _read("fn_chatLine.sqf")
    assert "_maxLen = 90" in chat
    assert '"[%1] %2"' in chat
    assert '"    "' in chat, "continuation lines are indented under their tag"


def test_chat_lines_go_through_the_helper_not_raw_systemchat():
    for name in ("fn_pollReply.sqf", "fn_pttStart.sqf", "fn_syncConfig.sqf", "fn_notifyError.sqf"):
        source = _read(name)
        assert 'systemChat "voicenpc' not in source, f"{name} still prints an untagged line"
        assert 'format ["%1: %2"' not in source, f"{name} still uses the old Name: text form"
        assert "VN_fnc_chatLine" in source, f"{name} must use VN_fnc_chatLine"


def test_buildcontext_lists_enemy_vehicles_only_when_the_npc_knows_them():
    context = _read("fn_buildContext.sqf")
    vehicle_block = context[context.index("// --- Vehicles nearby"):context.index("// --- The player ---")]
    assert "BIS_fnc_sideIsFriendly" in vehicle_block
    assert "knowsAbout _x" in vehicle_block, "an unseen enemy vehicle must not reach the report"
    assert "crew %3" in vehicle_block
