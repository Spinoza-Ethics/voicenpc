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

    Places: an order that goes to a place (move, go there, patrol, secure, guard,
    watch, suppress) uses the T-key mark when there is one, else the point the
    player was aiming at when the key was released (VN_aimPos). "Shoot that" needs
    something to shoot: with no mark at all it says "Nothing is marked."; a ground
    mark is a point it can fire at.

    Orders are only taken for the player's own group. Returns "" on success, or
    a short text for the NPC to say instead of its acknowledgement when the
    order cannot be carried out.

    _picked: the units named in a multi-unit order ("one and three"). When it is
    not empty it replaces npc as the addressed units (unit scope only).
*/

params ["_npc", "_action", ["_scope", ""], ["_picked", []]];

// Any new order replaces a running "shoot that" loop (VN_fnc_command's fire_marked case starts a new one).
VN_fireStamp = -1;

// Marks are the player's own map work, not a squad order: they need no squad.
private _isMarkAction = _action in ["mark_clear", "mark_here", "mark_enemy", "mark_vehicle", "mark_building"];
diag_log format ["VN command: action=%1 scope=%2 npc=%3 markers=%4", _action, _scope, _npc, count allMapMarkers];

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

// Several units named in one order ("one and three, hold fire"): only squadmates count.
_picked = _picked select { _x in _men };
// The ones a stance order applies to.
private _addressed = if (count _picked > 0) then { _picked } else { if (isNull _npc) then { _men } else { [_npc] } };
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

// True when the player has a usable mark (see VN_fnc_hasMark).
private _hasMark = call VN_fnc_hasMark;
// The marked object, or objNull for a ground mark or no mark.
private _markObj = if (_hasMark && {VN_markedKind != "ground"}) then { VN_marked } else { objNull };
// Where a place order goes: the mark's approach point, else the crosshair point.
private _placePos = if (_hasMark) then { call VN_fnc_markPos } else { _aimPos };
// Where a watch or a point-fire goes: the mark's live position, or the mark point, or the crosshair when nothing is marked.
private _pointPos = if (_hasMark) then { if (isNull _markObj) then { VN_markPos } else { getPosATL _markObj } } else { _aimPos };

// Replaces the group's waypoints with one of the given type at a position.
private _setWaypoint = {
    params ["_pos", "_type"];
    while {count waypoints _grp > 0} do { deleteWaypoint ((waypoints _grp) select 0); };
    private _wp = _grp addWaypoint [_pos, 0];
    _wp setWaypointType _type;
};

// A new order cancels the head-watch of the units it applies to (doWatch objNull); look and watch set it again.
{ _x doWatch objNull; } forEach _addressed;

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
        { _x doMove _placePos; } forEach _movers;
    };
    case "look_marked": {
        // A marked man, vehicle or object is looked at as a thing; a ground mark as a point.
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            private _lookTo = if (VN_markedKind == "ground") then { VN_markPos } else { VN_marked };
            // Spawned: the units turn and report over a few seconds, the order returns now.
            [_addressed, _lookTo] spawn VN_fnc_lookMarked;
        };
    };
    case "watch_marked": {
        // Watch the marked object, else the point (the mark, or the crosshair).
        private _watchTo = if (isNull _markObj) then { _pointPos } else { _markObj };
        { _x doWatch _watchTo; } forEach _addressed;
    };
    case "suppress_marked": {
        if (isNull _markObj) then {
            // A point (a ground mark, or the crosshair when nothing is marked): suppress it.
            { _x doSuppressiveFire _pointPos; } forEach _addressed;
        } else {
            // Only the squadmates who know about the mark engage it.
            private _seen = _addressed select { (_x knowsAbout _markObj) >= 1 };
            if (count _seen == 0) then {
                _problem = "I can't see it.";
            } else {
                { _x doSuppressiveFire _markObj; } forEach _seen;
            };
        };
    };
    case "fire_marked": {
        // "Shoot that" needs something to shoot: a marked thing, or a ground mark. The crosshair alone is not enough.
        if (!_hasMark) then {
            _problem = "Nothing is marked.";
        } else {
            if (isNull _markObj) then {
                { _x doSuppressiveFire _pointPos; } forEach _addressed;
            } else {
                // A dead man or vehicle cannot be shot at: say so instead of acknowledging a shot that never happens.
                private _dead = (_markObj isKindOf "CAManBase" || {_markObj isKindOf "AllVehicles"}) && {!alive _markObj};
                if (_dead) then {
                    _problem = "That one is down.";
                } else {
                    // Shooting is a fire order: the shooters are told to fire at will, and the mark is revealed to them first.
                    { _x reveal [_markObj, 4]; } forEach _addressed;
                    private _seen = _addressed select { (_x knowsAbout _markObj) >= 1 };
                    if (count _seen == 0) then {
                        _problem = "I can't see it.";
                    } else {
                        ["RED"] call _combat;
                        private _stamp = diag_tickTime;
                        VN_fireStamp = _stamp;
                        // Re-issued every second until the target is dead, out of sight, or a new order replaces this loop.
                        [_seen, _markObj, _stamp] spawn {
                            params ["_shooters", "_tgt", "_stamp"];
                            private _end = time + 60;
                            private _alive = {
                                params ["_t"];
                                !isNull _t && {!(_t isKindOf "AllVehicles" || {_t isKindOf "CAManBase"}) || {alive _t}}
                            };
                            while {VN_fireStamp == _stamp && {[_tgt] call _alive} && {time < _end}} do {
                                private _inSight = _shooters select {
                                    alive _x && {([_x, "VIEW"] checkVisibility [eyePos _x, eyePos _tgt]) >= 0.5}
                                };
                                if (count _inSight == 0) exitWith {};
                                { _x doTarget _tgt; _x doFire _tgt; } forEach _inSight;
                                sleep 1;
                            };
                        };
                    };
                };
            };
        };
    };
    case "patrol_marked": { [_placePos, "CYCLE"] call _setWaypoint; };
    case "secure_marked": { [_placePos, "SAD"] call _setWaypoint; };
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
    case "mark_clear": {
        // Clears the voice-made map markers and the T-key mark.
        call VN_fnc_clearMark;
        _problem = [_npc, _action] call VN_fnc_markAi;
    };
    case "mark_here": {
        // A voice mark at the point the player was aiming at when the key was released.
        _problem = [_npc, "mark_at", _aimPos] call VN_fnc_markAi;
    };
    // Voice marks with a type word: the same mark, with the type said in chat and sent to the squad.
    case "mark_enemy": { _problem = [_npc, "mark_at", _aimPos, "Enemy"] call VN_fnc_markAi; };
    case "mark_vehicle": { _problem = [_npc, "mark_at", _aimPos, "Vehicle"] call VN_fnc_markAi; };
    case "mark_building": { _problem = [_npc, "mark_at", _aimPos, "Building"] call VN_fnc_markAi; };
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
    // Team colour is per unit: a named unit, a multi-select, or the whole squad ("everyone red").
    case "team_main": { { _x assignTeam "MAIN"; } forEach _movers; };
    case "team_red": { { _x assignTeam "RED"; } forEach _movers; };
    case "team_green": { { _x assignTeam "GREEN"; } forEach _movers; };
    case "team_blue": { { _x assignTeam "BLUE"; } forEach _movers; };
    case "team_yellow": { { _x assignTeam "YELLOW"; } forEach _movers; };
    case "team_clear": { { unassignTeam _x; } forEach _movers; };
    default { _problem = "Unknown order."; };
};

_problem
