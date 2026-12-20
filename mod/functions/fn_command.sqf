/*
    VN_fnc_command
    Params: [npc, action, scope]. Runs a squad order from the companion's command
    table (companion/commands.py). The scope says who obeys:

      "team"  every living squadmate, stances included. npc is objNull.
      "unit"  the addressed NPC alone: its stance, its fire control, its follow,
              move and hold. Group orders (formation, speed, behaviour, patrol,
              retreat, dismount) are refused here; the companion sends them as "team".
      ""      legacy: group orders go to the whole group; a stance goes to the
              addressed NPC, or to every squadmate when npc is objNull.

    Orders are only taken for the player's own group. Returns "" on success, or
    a short text for the NPC to say instead of its acknowledgement when the
    order cannot be carried out.
*/

params ["_npc", "_action", ["_scope", ""]];

// Marks are the player's own map work, not a squad order: they need no squad.
private _isMarkAction = _action in ["mark_here", "mark_clear"];

private _grp = group player;
private _men = (units _grp) select { alive _x && {!isPlayer _x} };
if (!_isMarkAction && {count _men == 0}) exitWith { "No squad to order." };
if (!_isMarkAction && {!isNull _npc} && {!(_npc in _men)}) exitWith { "Not in your squad." };
if (!_isMarkAction && {_scope == "unit"} && {isNull _npc}) exitWith { "No one to give that order to." };

// Squad-wide orders (companion/commands.py GROUP_LEVEL_*): refused when addressed to one unit.
private _groupOrder = (_action select [0, 9]) == "formation" || {(_action select [0, 5]) == "speed"}
    || {(_action select [0, 9]) == "behaviour"}
    || {_action in ["patrol_marked", "secure_marked", "guard_here", "no_retreat", "retreat_ok", "leave_vehicle"]};
if (_scope == "unit" && {_groupOrder}) exitWith {
    "Group orders are for the whole team."
};

// The ones a stance order applies to.
private _addressed = if (isNull _npc) then { _men } else { [_npc] };
// The ones a move or hold order applies to: a single unit, else the whole group.
private _movers = if (_scope == "unit") then { _addressed } else { _men };

// Fire control: per unit for a unit order, else for the whole group.
private _combat = {
    params ["_mode"];
    if (_scope == "unit") then {
        { _x setUnitCombatMode _mode; } forEach _addressed;
    } else {
        _grp setCombatMode _mode;
    };
};

// Where the player was aiming when the key was released, not now: the reply
// arrives seconds later and the player may have looked away.
private _aimPos = if (isNil "VN_aimPos") then { [0, 0, 0] } else { VN_aimPos };
if (_aimPos isEqualTo [0, 0, 0]) then { _aimPos = getPosATL player; };

private _problem = "";

// True when the player has a live mark (a dead man or vehicle is not a mark; an object always is).
private _hasMark = !(isNil "VN_marked" || {isNull VN_marked} || {VN_markedKind != "object" && {!alive VN_marked}});

// Replaces the group's waypoints with one of the given type at a position.
private _setWaypoint = {
    params ["_pos", "_type"];
    while {count waypoints _grp > 0} do { deleteWaypoint ((waypoints _grp) select 0); };
    private _wp = _grp addWaypoint [_pos, 0];
    _wp setWaypointType _type;
};

switch (_action) do {
    case "hold_fire": { ["GREEN"] call _combat; };
    case "open_fire": { ["RED"] call _combat; };
    case "crouch": { { _x setUnitPos "MIDDLE"; } forEach _addressed; };
    case "stand": { { _x setUnitPos "UP"; } forEach _addressed; };
    case "prone": { { _x setUnitPos "DOWN"; } forEach _addressed; };
    case "follow_me";
    case "regroup": { { _x doFollow player; } forEach _movers; };
    case "move_here": { { _x doMove _aimPos; } forEach _movers; };
    case "move_marked": {
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            // A vehicle or building is approached, not entered: see VN_fnc_markPos.
            private _markedPos = [VN_marked] call VN_fnc_markPos;
            { _x doMove _markedPos; } forEach _movers;
        };
    };
    case "watch_marked": {
        // Watch the mark if there is one, else the point the player was aiming at.
        private _watchTo = if (_hasMark) then { VN_marked } else { _aimPos };
        { _x doWatch _watchTo; } forEach _addressed;
    };
    case "suppress_marked": {
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            // Only the squadmates who know about the mark engage it.
            private _seen = _addressed select { (_x knowsAbout VN_marked) >= 1 };
            if (count _seen == 0) then {
                _problem = "I can't see it.";
            } else {
                { _x doSuppressiveFire VN_marked; } forEach _seen;
            };
        };
    };
    case "fire_marked": {
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            private _seen = _addressed select { (_x knowsAbout VN_marked) >= 1 };
            if (count _seen == 0) then {
                _problem = "I can't see it.";
            } else {
                { _x doTarget VN_marked; _x doFire VN_marked; } forEach _seen;
            };
        };
    };
    case "patrol_marked": {
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            [[VN_marked] call VN_fnc_markPos, "CYCLE"] call _setWaypoint;
        };
    };
    case "secure_marked": {
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            [[VN_marked] call VN_fnc_markPos, "SAD"] call _setWaypoint;
        };
    };
    case "guard_here": { [_aimPos, "GUARD"] call _setWaypoint; };
    case "reload": { { _x action ["Reload", _x]; } forEach _addressed; };
    case "no_retreat": { { _x allowFleeing 0; } forEach _men; };
    case "retreat_ok": { { _x allowFleeing 0.5; } forEach _men; };
    case "leave_vehicle": {
        { if (vehicle _x != _x) then { moveOut _x; }; } forEach _men;
    };
    case "behaviour_safe": { _grp setBehaviour "SAFE"; };
    case "behaviour_aware": { _grp setBehaviour "AWARE"; };
    case "behaviour_stealth": { _grp setBehaviour "STEALTH"; };
    case "behaviour_combat": { _grp setBehaviour "COMBAT"; };
    case "mark_here";
    case "mark_clear": { _problem = [_npc, _action] call VN_fnc_markAi; };
    case "formation_column": { _grp setFormation "COLUMN"; };
    case "formation_line": { _grp setFormation "LINE"; };
    case "formation_wedge": { _grp setFormation "WEDGE"; };
    case "formation_vee": { _grp setFormation "VEE"; };
    case "formation_echelon_left": { _grp setFormation "ECH LEFT"; };
    case "formation_echelon_right": { _grp setFormation "ECH RIGHT"; };
    case "formation_stag_column": { _grp setFormation "STAG COLUMN"; };
    case "formation_file": { _grp setFormation "FILE"; };
    case "formation_diamond": { _grp setFormation "DIAMOND"; };
    case "speed_limited": { _grp setSpeedMode "LIMITED"; };
    case "speed_normal": { _grp setSpeedMode "NORMAL"; };
    case "speed_full": { _grp setSpeedMode "FULL"; };
    case "hold_position": { { doStop _x; } forEach _movers; };
    default { _problem = "Unknown order."; };
};

_problem
