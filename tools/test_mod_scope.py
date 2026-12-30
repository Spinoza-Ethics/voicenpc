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


def test_poll_reply_shows_the_speaker_name_for_team_results():
    poll = _read("fn_pollReply.sqf")
    assert '_who = "Team"' not in poll, "team results must show the squadmate's name, not \"Team\""
    assert re.search(r'private _who = if \(_unitName != ""\)', poll)


def test_roster_line_carries_the_unit_number():
    stop = _read("fn_pttStop.sqf")
    assert '"%1=%2=%3=%4"' in stop, "ROSTER entries must be netId=name=number=colour"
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
    assert "call VN_fnc_clearMark;" in mark, "a new press clears the old mark first"


def test_mark_snap_ranks_objects_by_distance_from_the_crosshair_ray():
    mark = _read("fn_mark.sqf")
    assert "positionCameraToWorld" in mark and "_offRay" in mark
    assert "[_near, [], { [_x] call _offRay }" in mark, "the snap sorts by distance from the ray, not the hit point"
    assert "VN_snapRadius = 5" in _read("fn_init.sqf"), "the T snap radius was lowered to 5 m"


def test_mark_colour_is_chosen_by_side_and_ai_marks_stay_blue():
    mark = _read("fn_mark.sqf")
    # Player's side blue, civilian purple, any other side red; objects and ground orange.
    assert "[0, 0.4, 1, 1]" in mark and "[0.6, 0.2, 0.9, 1]" in mark and "[1, 0, 0, 1]" in mark
    assert "side group _target == civilian" in mark
    assert "side group _target == side group player" in mark
    colour_block = mark[mark.index("VN_markDrawColor = "):mark.index('if (_kind == "man" || {_kind == "vehicle"}) then {')]
    assert "BIS_fnc_sideIsFriendly" not in colour_block, "an independent side must be red, not friendly orange"
    assert "VN_markDrawColor = " in mark
    assert '"ColorBlue"' in _read("fn_markAi.sqf")


def test_mark_stays_until_replaced_with_no_timer_and_no_fade():
    draw = _read("fn_drawMarks.sqf")
    assert "VN_markShownAt" not in draw and "time - VN_markShownAt" not in draw
    assert "fade" not in draw.lower(), "the mark is never faded"
    assert "1, 1, 0" in draw and "0.035" in draw
    assert "VN_markDrawColor" in draw and "VN_markColor" not in draw
    for name in ("fn_mark.sqf", "fn_clearMark.sqf", "fn_init.sqf"):
        source = _read(name)
        assert "sleep 8" not in source and "VN_markShownAt" not in source, f"{name} has no 8 s timer"


def test_mark_survives_death_and_is_cleared_only_by_replacement_or_clear_command():
    has = _read("fn_hasMark.sqf")
    assert "alive VN_marked" not in has, "a dead man or vehicle keeps its mark"
    draw = _read("fn_drawMarks.sqf")
    assert 'VN_markedKind in ["man", "vehicle"] && {!alive' not in draw
    assert "VN_fnc_clearMark" in _read("fn_mark.sqf")


def test_mark_label_is_the_classification_without_a_unit_count():
    draw = _read("fn_drawMarks.sqf")
    assert "VN_markCount" not in draw and "units see this" not in draw and "knowsAbout" not in draw
    assert "Marked point" in draw
    assert "VN_markedLabel" in draw


def test_marked_unit_is_reported_to_the_companion_only_for_a_squadmate():
    stop = _read("fn_pttStop.sqf")
    assert '"MARKED_UNIT: " + netId VN_marked' in stop
    assert 'VN_markedKind == "man"' in stop and "group VN_marked == group player" in stop


def test_look_at_that_watches_the_target_and_reveals_only_the_units_that_see_it():
    look = _read("fn_lookMarked.sqf")
    assert "doWatch" in look and "lookAt" not in look, "look is a persistent doWatch, not a one-shot lookAt"
    assert "checkVisibility" in look and "30" in look
    seen_branch = look[look.index("if (_x in _seenBy) then {"):look.index('[_name, "Can\'t see it."]')]
    assert "reveal [_target, 4]" in seen_branch, "reveal happens in the seen branch"
    assert "reveal" not in look[look.index("params"): look.index("{ _x doWatch _target; }")], "looking does not reveal"
    assert "Got it, I see it." in look and "Can't see it." in look
    handler = _read("fn_command.sqf")
    assert 'case "look_marked"' in handler and "spawn VN_fnc_lookMarked" in handler


def test_shoot_that_reveals_the_mark_fires_red_and_reissues_until_stopped():
    handler = _read("fn_command.sqf")
    fire = handler[handler.index('case "fire_marked"'):handler.index('case "patrol_marked"')]
    assert "reveal [_markObj, 4]" in fire and '["RED"] call _combat' in fire
    assert "{ _x doTarget _tgt; _x doFire _tgt; } forEach _inSight;" in fire
    assert "sleep 1" in fire and "VN_fireStamp == _stamp" in fire, "the loop stops when a new order replaces it"
    assert "VN_fireStamp = -1;" in handler, "any new order cancels a running shoot loop"
    assert "checkVisibility" in fire, "the loop stops when the target is out of sight"
    assert '"That one is down."' in fire, "a dead marked target is refused, not acknowledged"


def test_only_a_watch_or_look_order_ends_the_head_watch_and_clear_the_marks_clears_the_t_mark():
    handler = _read("fn_command.sqf")
    assert "_x doWatch objNull; _x lookAt objNull;" in handler
    cancel = handler[handler.index("private _cancelsWatch"):handler.index("switch (_action)")]
    assert '"look_marked"' in cancel and "_isWatch" in cancel
    for action in ('"follow_me"', '"regroup"', '"move_here"', '"hold_position"', '"hold_fire"', '"open_fire"', '"crouch"', '"reload"', '"formation_line"', '"speed_full"'):
        assert action not in cancel, f"{action} must keep the watch"
    mark_clear = handler[handler.index('case "mark_clear"'):handler.index('case "formation_column"')]
    assert "call VN_fnc_clearMark;" in mark_clear and "VN_fnc_markAi" in mark_clear


def test_a_held_watch_reissues_do_watch_each_second():
    handler = _read("fn_command.sqf")
    assert "_x doWatch _p; _x lookAt _p;" in handler
    loop = handler[handler.index("[_addressed, _b, _stamp, _watchAt] spawn"):handler.index("// The watch was cancelled")]
    assert "sleep 1;" in loop and "doWatch _p" in loop, "the held watch must re-aim with doWatch every second"


def test_team_colour_is_in_the_roster_and_flank_without_a_side_asks():
    stop = _read("fn_pttStop.sqf")
    assert "assignedTeam _x" in stop and '"%1=%2=%3=%4"' in stop
    handler = _read("fn_command.sqf")
    assert 'case "flank_ask": { _problem = "Flank left or right?"; };' in handler


def test_marked_names_never_come_from_a_model_file():
    names = _read("fn_markName.sqf")
    assert "getModelInfo" not in names and "splitString" not in names
    assert '"Object"' in names and '"Building"' in names
    assert '"House"' in names, "terrain houses are buildings too"


def test_labels_are_classifications_and_vehicles_use_their_config_display_name():
    names = _read("fn_markName.sqf")
    kinds = _read("fn_vehicleKind.sqf")
    for label in ('"Enemy"', '"Civilian"', '"Friendly"'):
        assert label in names, f"fn_markName.sqf must return {label}"
    for label in ('"Truck"', '"Car"', '"Tank"', '"Helicopter"', '"Plane"', '"Ship"'):
        assert label in kinds, f"fn_vehicleKind.sqf must return {label}"
    assert "f_biscus" not in names and "Bush" not in names, "the classname table was removed"
    body = names[names.index("params"):]
    assert "VN_fnc_unitName" not in body
    assert 'getText (configOf _obj >> "displayName")' in body, "a vehicle is named by its config displayName"
    assert "VN_fnc_vehicleKind" in body, "the kind word comes from the shared function"
    assert body.index('"displayName"') < body.index("VN_fnc_vehicleKind"), "the display name is tried before the kind word"
    assert kinds.index('"Truck"') < kinds.index('"Car"'), "Truck is a Car in the config tree: test it first"


def test_marked_detail_line_is_sent_and_matches_the_companion_trigger():
    context = _read("fn_buildContext.sqf")
    assert "MARKED DETAIL:" in context
    detail = context[context.index("MARKED DETAIL:"):]
    assert "[ref" not in detail[: detail.index("\n")], "the detail line never carries a ref tag"
    triggers = (Path(__file__).resolve().parent.parent / "companion" / "voice.toml").read_text(encoding="utf-8")
    assert '"MARKED DETAIL"' in triggers, "voice.toml [context.triggers] must have the MARKED DETAIL key"


def test_marked_object_asset_name_is_stored_by_mark_and_cleared_with_the_mark():
    mark = _read("fn_mark.sqf")
    assert 'if (_kind == "object"' in mark, "the asset name is looked up for object marks only"
    assert "VN_markedAsset = _asset;" in mark
    assert "getModelInfo" in mark and "typeOf" in mark
    assert 'VN_markedAsset = "";' in _read("fn_clearMark.sqf")
    assert 'VN_markedAsset = "";' in _read("fn_init.sqf")


def test_marked_asset_line_is_sent_for_objects_only_and_says_unknown_when_missing():
    context = _read("fn_buildContext.sqf")
    assert "MARKED ASSET: unknown." in context
    assert "MARKED ASSET: the marked object's asset name is " in context
    assert 'if (VN_markedAsset == "") then' in context


def test_general_marked_line_uses_the_kind_word_not_the_display_name():
    context = _read("fn_buildContext.sqf")
    general = context[context.index('"MARKED: the player marked a %1 (%2)'):context.index("private _mCrew")]
    assert "VN_fnc_vehicleKind" in general and "VN_markedLabel" not in general
    assert "crewed by" not in general, "crew moved to the DETAIL line"


def test_situation_report_states_sides_factions_ownership_and_unknowns():
    context = _read("fn_buildContext.sqf")
    assert "side %1, faction %2" in context
    assert "sideEmpty" in context and "sideUnknown" in context, "empty and unknown sides are never defaulted to Enemy"
    assert "weapon unknown" in context and "weapon not identified" in context
    assert "crew %1%2, owner %3" in context
    assert "count (crew _v)" in context, "vehicle lines keep the crew count"


def test_situation_report_has_count_lines_and_truncation_notes():
    context = _read("fn_buildContext.sqf")
    assert '"ENEMY: %1 known to you within 1500 m' in context
    assert '"CIVILIANS: %1 seen within 300 m' in context
    assert '"SQUAD: %1 other squadmates alive' in context
    assert '"VEHICLE: %1 within 500 m' in context
    assert "more entities within %2 m are not listed" in context
    assert "Count rule: men inside vehicles are counted once" in context


def test_situation_report_has_weapons_for_other_units_and_casualties():
    context = _read("fn_buildContext.sqf")
    assert "private _weaponText" in context
    assert "[player] call _weaponText" in context
    assert "[_sm] call _weaponText" in context
    assert "[_ax] call _weaponText" in context
    assert '"CASUALTIES: none within 500 m."' in context
    assert "destroyed %1 (%2)" in context and "dead %1 soldier%2" in context


def test_situation_report_has_detailed_weather_and_terrain():
    context = _read("fn_buildContext.sqf")
    for word in ("gusts", "lightnings", "Visibility", "Date day", "surfaceType", "surfaceNormal", "slope", "Buildings and structures within 150 m", "Nearest named places", "LOW GROUND"):
        assert word in context, word


def test_situation_report_only_asks_for_arma_location_types():
    context = _read("fn_buildContext.sqf")
    call = context[context.index("nearestLocations"):context.index(";", context.index("nearestLocations"))]
    assert "NameRock" not in call and "NameForest" not in call, (
        "NameRock and NameForest are not CfgLocationTypes in Arma 3 and make the game log config warnings"
    )
    for valid in ("NameCity", "NameCityCapital", "NameVillage", "NameLocal", "Hill", "NameMarine"):
        assert f'"{valid}"' in call, valid


def test_new_mark_functions_are_registered_in_the_config():
    config = (MOD / "config.cpp").read_text()
    for name in ("vehicleKind", "objectFamily", "markName"):
        assert f"class {name} {{}};" in config, f"{name} must be registered in CfgFunctions"
    assert _read("fn_vehicleKind.sqf") and _read("fn_objectFamily.sqf")


def test_situation_report_uses_classifications_not_display_names():
    context = _read("fn_buildContext.sqf")
    assert "typeOf _t >> \"displayName\"" not in context
    assert "typeOf _x >> \"displayName\"" not in context
    assert "str side _t" not in context and "str side _m" not in context
    assert "VN_fnc_markName" in context and "_sideClass" in context


def test_report_carries_no_reference_tags_and_no_mark_table():
    context = _read("fn_buildContext.sqf")
    assert "[ref" not in context, "the report never tags targets for a reply to name"
    assert "VN_markRefs" not in context and "_newRef" not in context
    assert "MARKED: the player marked" in context, "the MARKED line keeps its wording"


def test_no_reply_can_place_a_map_mark():
    assert not (FUNCTIONS / "fn_markRef.sqf").exists(), "fn_markRef.sqf is removed with the LLM mark path"
    poll = _read("fn_pollReply.sqf")
    assert "mark_ref" not in poll and "VN_fnc_markRef" not in poll
    assert "VN_fnc_markRef" not in (MOD / "config.cpp").read_text()


def test_mark_ai_places_at_a_given_position_and_keeps_the_cap():
    mark_ai = _read("fn_markAi.sqf")
    assert '"mark_at"' in mark_ai and "_at" in mark_ai
    assert "count VN_aiMarks >= 20" in mark_ai and "Marker limit reached. Say clear the marks." in mark_ai


def test_mark_here_is_a_mark_at_the_t_mark_and_needs_no_squad():
    handler = _read("fn_command.sqf")
    assert 'private _isMarkAction = _action in ["mark_clear", "mark_here", "mark_enemy", "mark_vehicle", "mark_building"];' in handler
    mark_here = handler[handler.index('case "mark_here"'):handler.index('case "formation_column"')]
    assert '[_npc, "mark_at", _pointPos] call VN_fnc_markAi' in mark_here, "mark here uses the T mark's position"
    assert "_aimPos" not in handler, "the crosshair point is not used by any order"


def test_orders_that_need_a_place_or_a_thing_refuse_without_the_t_mark():
    handler = _read("fn_command.sqf")
    assert "Press Shift+T to mark something, then speak." in handler
    needs = handler[handler.index("private _needsMark"):handler.index("if (_needsMark && {!_hasMark})")]
    for action in ("move_here", "move_marked", "watch_marked", "suppress_marked", "fire_marked", "guard_here", "mark_here"):
        assert f'"{action}"' in needs, action
    assert '"Nothing is marked."' not in handler
    assert "_placePos = if (_hasMark) then { call VN_fnc_markPos }" in handler
    assert 'case "move_marked": {\n        { _x doMove _placePos; } forEach _movers;' in handler
    assert 'case "suppress_marked": {\n        if (isNull _markObj) then {' in handler
    assert "Press Shift+T to mark something" in handler and "_needsMark" in handler


def test_start_of_talk_does_not_pick_a_unit_by_crosshair_or_range():
    ptt = _read("fn_pttStart.sqf")
    assert "Talking to" not in ptt
    assert "findTarget" not in ptt and "VN_talkRange" not in ptt
    assert "Listening..." in ptt
    assert "No squadmate alive to talk to." in ptt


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


def test_ai_marks_are_kept_in_a_list_numbered_from_the_top_and_capped():
    mark_ai = _read("fn_markAi.sqf")
    assert '"vn_mark_"' in mark_ai, "AI markers must use the vn_mark_ prefix"
    assert "VN_aiMarks pushBack" in mark_ai, "a mark is recorded when it is made"
    assert "VN_aiMarks - _found" in mark_ai, "a deleted mark is removed from the record"
    assert "_top max" in mark_ai, "the next number is the highest one in the list plus one"
    assert "count VN_aiMarks >= 20" in mark_ai and "Marker limit reached. Say clear the marks." in mark_ai
    assert "deleteMarkerLocal" in mark_ai and "createMarkerLocal" in mark_ai
    assert '"hd_dot"' in mark_ai and '"ColorBlue"' in mark_ai


def test_clear_the_marks_empties_the_list_and_delete_refuses_a_missing_number():
    mark_ai = _read("fn_markAi.sqf")
    clear = mark_ai[mark_ai.index('if (_action == "mark_clear")'):mark_ai.index('if (_action == "mark_delete")')]
    assert "deleteMarkerLocal (_x select 1)" in clear and "VN_aiMarks = [];" in clear
    assert 'format ["No mark %1.", _arg]' in mark_ai
    poll = _read("fn_pollReply.sqf")
    assert re.search(r'if \(_action == "mark_delete"\) then \{\s*(?://[^\n]*\n\s*)?_problem = \[objNull, _action, \[\], _unitId\] call VN_fnc_markAi;', poll)



def test_marks_and_ai_marks_are_routed_through_the_command_handler_without_a_squad():
    handler = _read("fn_command.sqf")
    assert "_isMarkAction" in handler, "mark actions must not need a squad"
    assert "VN_fnc_markAi" in handler


def test_chat_helper_wraps_and_tags_every_line():
    chat = _read("fn_chatLine.sqf")
    assert "_maxLen = 90" in chat
    assert '"%1: %2"' in chat
    assert 'remoteExec ["systemChat", 0]' in chat, "chat must reach every player"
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


def test_poll_reply_splits_a_multi_unit_order_into_the_addressed_units():
    poll = _read("fn_pollReply.sqf")
    assert 'splitString ","' in poll and "objectFromNetId _x" in poll
    assert "VN_fnc_command\" call" not in poll
    assert "[_target, _action, _scope, _picked] call VN_fnc_command" in poll
    # A command function that failed to compile returns nil: the result must be guarded.
    assert 'isNil "_res"' in poll


def test_command_takes_the_picked_units_and_only_squadmates_count():
    handler = _read("fn_command.sqf")
    assert "_picked" in handler and "_picked select { _x in _men }" in handler
    assert "_addressed = if (count _picked > 0)" in handler


def test_every_team_colour_action_assigns_or_clears_per_unit():
    handler = _read("fn_command.sqf")
    assert 'case "team_red": { { _x assignTeam "RED"; } forEach _addressed; };' in handler
    assert 'case "team_clear": { { unassignTeam _x; } forEach _addressed; };' in handler
    for colour in ("MAIN", "GREEN", "BLUE", "YELLOW"):
        assert f'assignTeam "{colour}"' in handler
    team_lines = [line for line in handler.splitlines() if line.strip().startswith('case "team_')]
    assert len(team_lines) == 6
    for line in team_lines:
        assert "_movers" not in line, f"team colour must use _addressed: {line.strip()}"


def test_unnamed_team_colour_is_refused_before_any_unit_changes():
    handler = _read("fn_command.sqf")
    assert "Say a squadmate's name, or everyone." in handler
    refusal = handler.index("Say a squadmate's name, or everyone.")
    assert handler.index('(_action select [0, 5]) == "team_"') < refusal
    assert refusal < handler.index("switch (_action) do {"), "the refusal must run before the switch"
    assert '_scope == "" && {isNull _npc}' in handler


def test_a_successful_order_is_silent_and_only_refusals_show_a_notice():
    poll = _read("fn_pollReply.sqf")
    command = poll[poll.index('case "command": {'):poll.index('case "nobody": {')]
    assert "chatLine" not in command, "a successful order must not post an acknowledgement"
    assert "[_problem, 4] call VN_fnc_toast" in command
    assert "_text" not in command, "the acknowledgement text is not shown"


def test_listening_and_unrecognised_speech_use_the_on_screen_notice():
    assert "VN_fnc_toast" in _read("fn_pttStart.sqf") and "Listening..." in _read("fn_pttStart.sqf")
    assert "chatLine" not in _read("fn_pttStart.sqf").split("Listening...")[1].split("\n")[0]
    assert "VN_fnc_toast" in _read("fn_pttStop.sqf")
    watch = _read("fn_pttWatch.sqf")
    assert watch.count("VN_fnc_toast") >= 2, "the take end and the notice both clear the listening text"
    poll = _read("fn_pollReply.sqf")
    nobody = poll[poll.index('case "nobody": {'):poll.index('case "reply";')]
    assert "VN_fnc_toast" in nobody and "chatLine" not in nobody
    assert "VN_fnc_toast" in _read("fn_toast.sqf") and "cutText" in _read("fn_toast.sqf")


def test_toast_is_registered_in_the_config():
    assert "class toast {};" in (MOD / "config.cpp").read_text()


def test_the_situation_report_says_the_units_team_colour():
    context = _read("fn_buildContext.sqf")
    assert 'assignedTeam _npc' in context and '"TEAM: ' in context


def test_voice_marks_are_shared_with_the_squad_and_nearby_players():
    mark_ai = _read("fn_markAi.sqf")
    assert "[_at, _n, _arg] call VN_fnc_markShare;" in mark_ai
    share = _read("fn_markShare.sqf")
    assert "VN_shareRadius = 300" in share
    assert "group _x == group player" in share and "distance2D _pos <= VN_shareRadius" in share
    assert 'remoteExec ["VN_fnc_markReceive", _recipients]' in share
    for word in ("grid", "nearestLocation", "getTerrainHeightASL", "built-up", "wooded", "open"):
        assert word in share, f"shared details must include {word}"
    receive = _read("fn_markReceive.sqf")
    assert "VN_sharedMarks" in receive and "createMarkerLocal" in receive
    assert "VN_aiMarks pushBack" not in receive, "received copies are not counted against the sender's cap"


def test_clear_the_marks_also_removes_received_copies():
    mark_ai = _read("fn_markAi.sqf")
    clear = mark_ai[mark_ai.index('if (_action == "mark_clear")'):mark_ai.index('if (_action == "mark_delete")')]
    assert "VN_sharedMarks" in clear


def test_weapon_switches_select_the_weapon_per_unit_and_never_select_an_empty_one():
    handler = _read("fn_command.sqf")
    for action in ("switch_weapon", "switch_primary", "switch_secondary", "switch_handgun"):
        assert f'case "{action}"' in handler, action
    assert "_unit selectWeapon _muzzle" in handler
    assert '_target == ""' in handler, "an empty weapon is never selected"
    assert "primaryWeapon _x" in handler and "secondaryWeapon _x" in handler and "handgunWeapon _x" in handler
    assert "currentWeapon _x" in handler, "the toggle reads the unit's own current weapon"
    assert '"No launcher."' in handler and '"No rifle."' in handler and '"No pistol."' in handler
    assert "_problem = _switchReason" in handler, "a switch reports only when no unit could switch"
    # Shared logic lives in one closure, not four copies.
    assert handler.count("_unit selectWeapon _muzzle") == 2, "initial select plus the re-apply loop"


def test_weapon_switches_use_the_muzzle_and_hold_the_choice_against_the_ai():
    handler = _read("fn_command.sqf")
    switch = handler[handler.index("private _switchTo"):handler.index("// Squad equipment")]
    assert "getArray (configFile >> \"CfgWeapons\" >> _target >> \"muzzles\")" in switch
    assert "count _muzzles > 1" in switch and "_muzzles select 0" in switch
    assert "VN_weaponStamp == _stamp" in switch and "sleep 0.25" in switch
    assert "currentWeapon _unit != _target" in switch
    assert "VN_weaponStamp = -1;" in handler, "a new order stops a held weapon switch"
    for action in ("switch_weapon", "switch_primary", "switch_secondary", "switch_handgun"):
        block = handler[handler.index(f'case "{action}":'):]
        block = block[: block.index("};")]
        assert "VN_weaponStamp = diag_tickTime;" in block, f"{action} must stamp its hold loop"


def test_weapon_switch_is_not_a_group_order_so_a_named_unit_only_switches_itself():
    handler = _read("fn_command.sqf")
    group_line = handler[handler.index("private _groupOrder"):handler.index("if (_scope == \"unit\" && {_groupOrder})")]
    for action in ("switch_weapon", "switch_primary", "switch_secondary", "switch_handgun"):
        assert f'"{action}"' not in group_line, action


def test_target_that_locks_on_to_the_mark_and_prepares_without_firing():
    handler = _read("fn_command.sqf")
    assert 'case "target_marked"' in handler
    assert '"target_marked"' in handler[handler.index("private _needsMark"):handler.index("if (_needsMark && {!_hasMark})")]
    block = handler[handler.index('case "target_marked"'):handler.index('case "suppress_marked"')]
    assert "reveal [_markObj, 4]" in block
    assert "setBehaviour \"COMBAT\"" in block
    assert "doTarget _markObj; _x doWatch _markObj" in block
    assert "VN_targetStamp == _stamp" in block and "sleep 1" in block
    assert '"That one is down."' in block
    assert "doFire" not in block, "targeting locks on and prepares; it does not open fire"
    assert "VN_targetStamp = -1;" in handler, "a new order stops a held target lock"
    voice = (Path(__file__).resolve().parent.parent / "companion" / "voice.toml").read_text(encoding="utf-8")
    assert 'action = "target_marked"' in voice


def test_a_marked_person_or_vehicle_is_never_classified_as_a_vehicle_by_is_kind_of():
    context = _read("fn_buildContext.sqf")
    assert "private _isVehicle" in context
    assert '(_o isKindOf "LandVehicle") || {_o isKindOf "Air"} || {_o isKindOf "Ship"}' in context
    # The old branch treated every man as a vehicle because Man inherits from AllVehicles.
    assert 'if (_ax isKindOf "AllVehicles") then {' not in context
    assert 'if (_et isKindOf "AllVehicles") then {' not in context
    assert 'if (_t isKindOf "AllVehicles") then {' not in context
    assert 'if (_d isKindOf "AllVehicles") then {' not in context
    assert "if ([_ax] call _isVehicle) then {" in context
    assert "if ([_t] call _isVehicle) then {" in context
    assert "if ([_d] call _isVehicle) then {" in context
    assert "crew member in a " in context and "already counted in the men total" in context


def test_type_marks_pass_their_label_and_the_config_allows_the_receive_function():

    handler = _read("fn_command.sqf")
    for label in ("Enemy", "Vehicle", "Building"):
        assert f'"{label}"] call VN_fnc_markAi' in handler
    config = _read("../config.cpp")
    assert "class CfgRemoteExec" in config and "class VN_fnc_markReceive" in config
    assert "class markShare {};" in config and "class markReceive {};" in config


def test_watch_directions_capture_facing_at_release_and_use_one_bearing_map():
    stop = _read("fn_pttStop.sqf")
    assert "VN_bodyDir = getDir player;" in stop
    assert "VN_lookDir = [player, positionCameraToWorld [0, 0, 100]] call BIS_fnc_dirTo;" in stop
    assert "VN_aimPos" not in stop and "screenToWorld" not in stop, "the crosshair hit point is not used"
    handler = _read("fn_command.sqf")
    assert '["watch_north", 0]' in handler and '["watch_behind", _body + 180]' in handler
    assert '["watch_left", _body - 90]' in handler and '["watch_right", _body + 90]' in handler
    assert "100 * sin _b" in handler and "100 * cos _b" in handler
    watch = handler[handler.index('case "watch_north";'):handler.index('case "watch_cancel"')]
    assert "lookAt" in watch and "doWatch _p" in watch, "the watch is persistent doWatch plus lookAt"
    assert "[_b] call _turnBodyTo;" in watch, "a large turn turns the body first"
    body = handler[handler.index("private _turnBodyTo"):handler.index("// Replaces the group's waypoints")]
    assert "speed _x < 1" in body and "setDir _b" in body and "_grp setFormDir _b" in body
    assert "watch_marked" not in watch, "direction watches ignore the T mark"


def test_mark_pressed_on_the_same_target_or_ground_spot_clears_it():
    mark = _read("fn_mark.sqf")
    assert "_sameTarget" in mark
    assert "_hitPos distance2D VN_markPos <= VN_snapRadius" in mark
    assert "_target == VN_marked" in mark
    assert mark.index("if (_sameTarget) exitWith") < mark.index("VN_marked = _target;"), (
        "the same-target toggle must clear before storing a new mark"
    )
    assert 'systemChat "voicenpc: mark cleared.";' in mark


def test_mark_key_is_shift_t_by_default_and_survives_a_bad_hit_point():
    init = _read("fn_init.sqf")
    assert 'VN_markName = "Shift+T";' in init
    assert "VN_markShift = true;" in init
    assert 'params ["_display", "_key", "_shift"];' in init
    assert "!VN_markShift || {_shift}" in init
    sync = _read("fn_syncConfig.sqf")
    assert '["_markShift", 1]' in sync and "VN_markShift" in sync
    mark = _read("fn_mark.sqf")
    assert "screenToWorld [0.5, 0.5]" in mark and "_hitPos isEqualType []" in mark, "a bad hit point must not error"
    assert "getModelInfo" in mark and "_info isEqualType []" in mark
    draw = _read("fn_drawMarks.sqf")
    assert "boundingBoxReal VN_marked" in draw and "_bb isEqualType []" in draw


def test_marked_area_report_lists_everything_within_a_large_radius():
    init = _read("fn_init.sqf")
    assert "VN_markAwareRadius = 75" in init
    context = _read("fn_buildContext.sqf")
    area = context[context.index("--- Everything around the thing"):context.index("// --- Enemies this NPC knows about")]
    assert "MARKED AREA:" in area
    assert "nearestObjects [_areaPos" in area
    assert '"Man", "AllVehicles"' in area and "VN_markAwareRadius" in area
    assert "knowsAbout" not in area, "the marked area must not depend on what the NPC has spotted"
    assert "enemies, %2 friendlies, %3 civilians and %4 vehicles" in area


def test_green_context_dots_cover_the_last_report_and_the_marked_area():
    draw = _read("fn_drawContextDots.sqf")
    assert "VN_contextDots" in draw and "VN_areaDots" in draw
    assert "drawIcon3D" in draw and "[0, 1, 0, 1]" in draw and "dot_CA.paa" in draw
    context = _read("fn_buildContext.sqf")
    assert "VN_contextDots = _seen;" in context
    for call in ("[_x] call _see;", "[_t] call _see;", "[_c] call _see;"):
        assert call in context, f"fn_buildContext must record {call} for the context dots"
    assert "VN_areaDots = [objNull] call VN_fnc_contextArea;" in _read("fn_mark.sqf")
    assert "VN_areaDots = [];" in _read("fn_clearMark.sqf")
    area = _read("fn_contextArea.sqf")
    assert "nearestObjects [_areaPos" in area and '"Man", "AllVehicles"' in area
    assert "VN_markAwareRadius" in area
    init = _read("fn_init.sqf")
    assert "VN_fnc_drawContextDots" in init and "VN_contextDots = [];" in init
    assert "VN_contextDots = [];" in _read("fn_pttStart.sqf")
    assert "class drawContextDots {};" in _read("../config.cpp")


def test_a_new_press_cancels_the_old_poll_and_takes_over():
    start = _read("fn_pttStart.sqf")
    assert "Still waiting for the last reply." not in start
    assert "VN_pollToken = VN_pollToken + 1;" in start
    assert "VN_polling = false;" in start
    poll = _read("fn_pollReply.sqf")
    assert "VN_pollToken = VN_pollToken + 1;" in poll
    assert "private _token = VN_pollToken;" in poll
    assert "_token == VN_pollToken" in poll
    assert poll.count("_token == VN_pollToken") >= 4, "loop, post-sleep, post-poll and final checks"
    assert "VN_polling = false;" in poll
    stop = _read("fn_pttStop.sqf")
    assert "_takeToken != VN_pollToken" in stop, "an old stop must not fire after a newer press"


def test_each_mission_sends_a_new_session_id_to_reset_ai_memory():
    init = _read("fn_init.sqf")
    assert "VN_sessionId = format [" in init
    assert 'random 1000000000' in init
    start = _read("fn_pttStart.sqf")
    assert '("start|||" + VN_sessionId)' in start, "start carries the mission session as the third field"




