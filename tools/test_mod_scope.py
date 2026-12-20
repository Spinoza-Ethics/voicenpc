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
    # Only men and vehicles are revealed to the squad; a building is not a unit to reveal.
    assert re.search(r'if \(_kind != "object"\) then', mark)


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
