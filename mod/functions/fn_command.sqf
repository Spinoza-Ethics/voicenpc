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

    Places: the crosshair is not context for any order. An order that goes to a place
    or a thing (move here, go there, patrol, secure, guard, watch that, suppress,
    shoot, look at that, mark here) uses the T-key mark only. With nothing T-marked it
    refuses with "Press Shift+T to mark something, then speak." and nothing moves. A ground
    mark is a point. Watch directions ("watch north", "watch my six") ignore the mark
    and use their own bearing (VN_bodyDir / VN_lookDir, set at key release).

    Orders are only taken for the player's own group. Returns "" on success, or
    a short text for the NPC to say instead of its acknowledgement when the
    order cannot be carried out.

    _picked: the units named in a multi-unit order ("one and three"). When it is
    not empty it replaces npc as the addressed units (unit scope only).
*/

params ["_npc", "_action", ["_scope", ""], ["_picked", []]];

// Any new order replaces a running "shoot that" / "target that" loop and a held weapon switch.
VN_fireStamp = -1;
VN_targetStamp = -1;
VN_weaponStamp = -1;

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

// Team colours need a name or "everyone": an unnamed "assign red" would otherwise colour the whole squad.
if (_scope == "" && {isNull _npc} && {(_action select [0, 5]) == "team_"}) exitWith {
    "Say a squadmate's name, or everyone."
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

private _problem = "";

// True when the player has a usable T-key mark (see VN_fnc_hasMark).
private _hasMark = call VN_fnc_hasMark;
// The marked object, or objNull for a ground mark or no mark.
private _markObj = if (_hasMark && {VN_markedKind != "ground"}) then { VN_marked } else { objNull };
// Where a place order goes: the mark's approach point (VN_fnc_markPos). [0,0,0] when there is no mark.
private _placePos = if (_hasMark) then { call VN_fnc_markPos } else { [0, 0, 0] };
// Where a watch, a point-fire or a voice mark goes: the mark's live position, or the mark point. [0,0,0] when there is no mark.
private _pointPos = if (_hasMark) then { if (isNull _markObj) then { VN_markPos } else { getPosATL _markObj } } else { [0, 0, 0] };

// Orders that need a point or a thing: they act on the T mark only. Refused with no mark, before anything moves.
private _needsMark = _action in [
    "move_here", "move_marked", "move_radio", "look_marked", "watch_marked", "suppress_marked", "fire_marked", "target_marked",
    "patrol_marked", "secure_marked", "guard_here", "mark_here", "mark_enemy", "mark_vehicle", "mark_building"
];
if (_needsMark && {!_hasMark}) exitWith { "Press Shift+T to mark something, then speak." };

// Watch directions (companion/commands.py watch_*). Compass bearings are absolute; the
// relative ones use the facing captured at key release (fn_pttStop). Wrapped to 0..359.
private _body = if (isNil "VN_bodyDir") then { getDir player } else { VN_bodyDir };
private _look = if (isNil "VN_lookDir") then { getDir player } else { VN_lookDir };
private _wrap = { ((_this mod 360) + 360) mod 360 };
private _bearings = createHashMapFromArray [
    ["watch_north", 0], ["watch_north_east", 45], ["watch_east", 90], ["watch_south_east", 135],
    ["watch_south", 180], ["watch_south_west", 225], ["watch_west", 270], ["watch_north_west", 315],
    ["watch_behind", _body + 180], ["watch_left", _body - 90], ["watch_right", _body + 90],
    ["watch_facing", _look]
];
{ _bearings set [_x, (_bearings get _x) call _wrap]; } forEach keys _bearings;
// A point 100 m from the unit along a bearing, at about head height above its feet.
private _watchAt = {
    params ["_unit", "_b"];
    private _p = getPosATL _unit;
    [(_p select 0) + 100 * sin _b, (_p select 1) + 100 * cos _b, (_p select 2) + 1.5]
};
// Body turn for a watch more than 60 degrees off the unit's facing. Only stopped units on foot are turned
// (setDir resets velocity); a moving unit keeps its body and turns only its head. The group's formation
// heading follows, so the AI does not turn back toward formation direction.
private _turnBodyTo = {
    params ["_b"];
    private _turned = 0;
    {
        private _diff = abs (((_b - getDir _x) + 540) mod 360 - 180);
        if (_diff > 60 && {speed _x < 1} && {vehicle _x == _x}) then {
            _x setDir _b;
            _turned = _turned + 1;
        };
    } forEach _addressed;
    if (_turned > 0) then { _grp setFormDir _b; };
};

// Replaces the group's waypoints with one of the given type at a position.
private _setWaypoint = {
    params ["_pos", "_type"];
    while {count waypoints _grp > 0} do { deleteWaypoint ((waypoints _grp) select 0); };
    private _wp = _grp addWaypoint [_pos, 0];
    _wp setWaypointType _type;
};

// Weapon switches: each unit switches on its own. Empty target = the unit has no such weapon,
// so it keeps what it holds and the reason is noted. selectWeapon "" is never called.
// Arma's AI often drops a selected weapon back to its primary on the next AI tick (secondary
// weapons especially), and a multi-muzzle weapon needs its muzzle name. So the selection is
// checked and re-applied for a few seconds, until a new order bumps VN_weaponStamp.
private _switched = 0;
private _switchReason = "";
private _switchTo = {
    params ["_unit", "_target", "_missing"];
    if (_target == "") exitWith {
        if (_switchReason == "") then { _switchReason = _missing; };
    };
    private _muzzle = _target;
    private _muzzles = getArray (configFile >> "CfgWeapons" >> _target >> "muzzles");
    if (count _muzzles > 1) then { _muzzle = _muzzles select 0; };
    _unit selectWeapon _muzzle;
    _switched = _switched + 1;
    private _stamp = VN_weaponStamp;
    [_unit, _target, _muzzle, _stamp] spawn {
        params ["_unit", "_target", "_muzzle", "_stamp"];
        private _end = time + 30;
        while {VN_weaponStamp == _stamp && {alive _unit} && {time < _end}} do {
            if (currentWeapon _unit != _target) then { _unit selectWeapon _muzzle; };
            sleep 0.25;
        };
    };
};

// Squad equipment (fn_equip.sqf): per unit, like the weapon switches. Each unit's reason is kept,
// and the reason is only said when no unit in the affected group could change.
private _equipped = 0;
private _equipReason = "";
private _equip = {
    params ["_mode"];
    {
        private _r = [_x, _mode] call VN_fnc_equip;
        if (_r == "") then { _equipped = _equipped + 1; } else { if (_equipReason == "") then { _equipReason = _r; }; };
    } forEach _movers;
    if (_equipped == 0) then { _problem = _equipReason; };
};

// Only a new watch, "look at that" or "eyes front" ends a held watch. Movement, stance, fire, equipment,
// speed, formation, team colour and weapon orders all keep it: a unit that is told to walk keeps looking
// the same way while it walks.
private _isWatch = (_action select [0, 6]) == "watch_";
private _cancelsWatch = _isWatch || {_action in ["look_marked", "fire_marked", "target_marked", "suppress_marked"]};
if (_cancelsWatch) then {
    // Any new watch ends a held direction watch (the loop checks VN_watchStamp).
    VN_watchStamp = -1;
    // Watch and look orders act on the addressed units.
    private _watchScope = _addressed;
    { _x doWatch objNull; _x lookAt objNull; } forEach _watchScope;
};

switch (_action) do {
    case "hold_fire": { ["GREEN"] call _combat; };
    case "open_fire": { ["RED"] call _combat; };
    case "crouch": { { _x setUnitPos "MIDDLE"; } forEach _addressed; };
    case "stand": { { _x setUnitPos "UP"; } forEach _addressed; };
    case "prone": { { _x setUnitPos "DOWN"; } forEach _addressed; };
    case "follow_me";
    case "regroup": { { _x doFollow player; } forEach _movers; };
    case "move_here": { { _x doMove _placePos; } forEach _movers; };
    case "move_marked": {
        { _x doMove _placePos; } forEach _movers;
    };
    // Radio move: the units get the callout (commandMove), unlike the silent doMove above.
    case "move_radio": { { _x commandMove _placePos; } forEach _movers; };
    // Flank and advance offsets are taken from the player's position and facing, 50 m to the side or 40 m ahead/behind.
    case "flank_left": { private _p = player getRelPos [50, -90]; { _x doMove _p; } forEach _movers; };
    case "flank_right": { private _p = player getRelPos [50, 90]; { _x doMove _p; } forEach _movers; };
    case "advance": { private _p = player getRelPos [40, 0]; { _x doMove _p; } forEach _movers; };
    case "flank_ask": { _problem = "Flank left or right?"; };
    case "stay_back": { private _p = player getRelPos [40, 180]; { _x doMove _p; } forEach _movers; };
    case "look_marked": {
        // A marked man, vehicle or object is looked at as a thing; a ground mark as a point.
        private _lookTo = if (VN_markedKind == "ground") then { VN_markPos } else { VN_marked };
        // Spawned: the units turn and report over a few seconds, the order returns now.
        [_addressed, _lookTo] spawn VN_fnc_lookMarked;
    };
    case "watch_marked": {
        // Watch the marked object (doWatch: the unit keeps the object in view). A ground mark is a point:
        // lookAt on a point only turns the head, it reveals nothing.
        { if (isNull _markObj) then { _x lookAt _pointPos } else { _x doWatch _markObj }; } forEach _addressed;
    };
    // Head-watch toward a bearing. Each unit looks at its own point 100 m away on that bearing.
    // doWatch on a position is the persistent watch (it holds until doWatch objNull); lookAt alone is
    // a single glance that the AI drops within seconds. A large turn also turns the body first.
    case "watch_north";
    case "watch_north_east";
    case "watch_east";
    case "watch_south_east";
    case "watch_south";
    case "watch_south_west";
    case "watch_west";
    case "watch_north_west";
    case "watch_behind";
    case "watch_left";
    case "watch_right";
    case "watch_facing": {
        private _b = _bearings get _action;
        [_b] call _turnBodyTo;
        { private _p = [_x, _b] call _watchAt; _x doWatch _p; _x lookAt _p; } forEach _addressed;
        // Held: the units are re-aimed every second, so they keep looking that way until the next
        // watch, "look at that" or "eyes front" (the stamp is reset in the cancel block above).
        private _stamp = diag_tickTime;
        VN_watchStamp = _stamp;
        [_addressed, _b, _stamp, _watchAt] spawn {
            params ["_units", "_b", "_stamp", "_watchAt"];
            private _end = time + 3600;
            while {VN_watchStamp == _stamp && {time < _end}} do {
                sleep 1;
                if (VN_watchStamp != _stamp) exitWith {};
                private _live = _units select { alive _x };
                if (count _live == 0) exitWith {};
                { private _p = [_x, _b] call _watchAt; _x doWatch _p; _x lookAt _p; } forEach _live;
            };
        };
    };
    // The watch was cancelled at the top of this file; nothing more to do.
    case "watch_cancel": {};
    // "Target that": lock on to the marked thing (or point), ready to fight, without firing on its own.
    case "target_marked": {
        if (isNull _markObj) then {
            // A ground mark: every addressed unit watches the point and readies its weapon.
            { _x setBehaviour "COMBAT"; _x doWatch _pointPos; } forEach _addressed;
            private _stamp = diag_tickTime;
            VN_targetStamp = _stamp;
            [_addressed, _pointPos, _stamp] spawn {
                params ["_units", "_point", "_stamp"];
                private _end = time + 120;
                while {VN_targetStamp == _stamp && {time < _end}} do {
                    { if (alive _x) then { _x setBehaviour "COMBAT"; _x doWatch _point; }; } forEach _units;
                    sleep 1;
                };
            };
        } else {
            private _dead = (_markObj isKindOf "CAManBase" || {_markObj isKindOf "AllVehicles"}) && {!alive _markObj};
            if (_dead) then {
                _problem = "That one is down.";
            } else {
                { _x reveal [_markObj, 4]; } forEach _addressed;
                { _x setBehaviour "COMBAT"; _x doTarget _markObj; _x doWatch _markObj; } forEach _addressed;
                private _stamp = diag_tickTime;
                VN_targetStamp = _stamp;
                // Keep the lock on: the AI drops a target when a new order or its own AI tick interferes.
                [_addressed, _markObj, _stamp] spawn {
                    params ["_units", "_tgt", "_stamp"];
                    private _end = time + 120;
                    while {VN_targetStamp == _stamp && {time < _end} && {!isNull _tgt}} do {
                        private _alive = !(_tgt isKindOf "CAManBase" || {_tgt isKindOf "AllVehicles"}) || {alive _tgt};
                        if (!_alive) exitWith {};
                        { if (alive _x) then { _x doTarget _tgt; _x doWatch _tgt; }; } forEach _units;
                        sleep 1;
                    };
                };
            };
        };
    };
    case "suppress_marked": {
        if (isNull _markObj) then {
            // A ground mark: suppress the point.
            { _x doSuppressiveFire _pointPos; } forEach _addressed;
        } else {
            // Only the squadmates who know about the mark engage it.
            private _seen = _addressed select { (_x knowsAbout _markObj) >= 1 };
            if (count _seen == 0) then {
                _problem = if (_scope == "team") then { "We can't see it." } else { "I can't see it." };
            } else {
                { _x doSuppressiveFire _markObj; } forEach _seen;
            };
        };
    };
    case "fire_marked": {
        // "Shoot that" needs the T mark: a marked thing, or a ground mark.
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
                    _problem = if (_scope == "team") then { "We can't see it." } else { "I can't see it." };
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
    case "patrol_marked": { [_placePos, "CYCLE"] call _setWaypoint; };
    case "secure_marked": { [_placePos, "SAD"] call _setWaypoint; };
    case "guard_here": { [_placePos, "GUARD"] call _setWaypoint; };
    case "reload": { { _x action ["Reload", _x]; } forEach _addressed; };
    case "switch_weapon": {
        // Toggle: holding the rifle with a launcher carried -> the launcher; anything else -> the rifle.
        VN_weaponStamp = diag_tickTime;
        {
            private _prim = primaryWeapon _x;
            private _sec = secondaryWeapon _x;
            private _cur = currentWeapon _x;
            private _holdsRifle = _cur == _prim && {_prim != ""};
            private _target = if (_holdsRifle) then { _sec } else { _prim };
            [_x, _target, if (_holdsRifle) then { "No launcher." } else { "No rifle." }] call _switchTo;
        } forEach _movers;
        if (_switched == 0) then { _problem = _switchReason; };
    };
    case "switch_primary": {
        VN_weaponStamp = diag_tickTime;
        { [_x, primaryWeapon _x, "No rifle."] call _switchTo; } forEach _movers;
        if (_switched == 0) then { _problem = _switchReason; };
    };
    case "switch_secondary": {
        VN_weaponStamp = diag_tickTime;
        { [_x, secondaryWeapon _x, "No launcher."] call _switchTo; } forEach _movers;
        if (_switched == 0) then { _problem = _switchReason; };
    };
    case "switch_handgun": {
        VN_weaponStamp = diag_tickTime;
        { [_x, handgunWeapon _x, "No pistol."] call _switchTo; } forEach _movers;
        if (_switched == 0) then { _problem = _switchReason; };
    };
    case "lasers_on": { ["laser"] call _equip; };
    case "lasers_off": { ["laser_off"] call _equip; };
    case "lights_on": { ["light"] call _equip; };
    case "lights_off": { ["light_off"] call _equip; };
    case "silencers_on": { ["muzzle"] call _equip; };
    case "silencers_off": { ["muzzle_off"] call _equip; };
    case "put_away_kit": { ["away"] call _equip; };
    case "no_retreat": { { _x allowFleeing 0; } forEach _men; };
    case "retreat_ok": { { _x allowFleeing 0.5; } forEach _men; };
    case "leave_vehicle": {
        { if (vehicle _x != _x) then { moveOut _x; }; } forEach _men;
    };
    case "behaviour_safe": { _grp setBehaviour "SAFE"; };
    case "behaviour_aware": { _grp setBehaviour "AWARE"; };
    case "behaviour_stealth": { _grp setBehaviour "STEALTH"; };
    case "behaviour_combat": { _grp setBehaviour "COMBAT"; };
    case "behaviour_careless": { _grp setBehaviour "CARELESS"; };
    case "mount_vehicle": {
        // The nearest vehicle within 60 m that can still move. Units are told to get in as cargo.
        private _near = (nearestObjects [player, ["LandVehicle", "Air", "Ship"], 60]) select { alive _x && {canMove _x} };
        if (count _near == 0) then {
            _problem = "No vehicle close enough to get in.";
        } else {
            private _veh = _near select 0;
            { _x assignAsCargo _veh; _x orderGetIn true; } forEach _movers;
        };
    };
    case "mark_clear": {
        // Clears the voice-made map markers and the T-key mark.
        call VN_fnc_clearMark;
        _problem = [_npc, _action] call VN_fnc_markAi;
    };
    case "mark_here": {
        // A voice mark at the T mark's current position (a moving man or vehicle is marked where it is now).
        _problem = [_npc, "mark_at", _pointPos] call VN_fnc_markAi;
    };
    // Voice marks with a type word: the same mark, with the type said in chat and sent to the squad.
    case "mark_enemy": { _problem = [_npc, "mark_at", _pointPos, "Enemy"] call VN_fnc_markAi; };
    case "mark_vehicle": { _problem = [_npc, "mark_at", _pointPos, "Vehicle"] call VN_fnc_markAi; };
    case "mark_building": { _problem = [_npc, "mark_at", _pointPos, "Building"] call VN_fnc_markAi; };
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
    case "team_main": { { _x assignTeam "MAIN"; } forEach _addressed; };
    case "team_red": { { _x assignTeam "RED"; } forEach _addressed; };
    case "team_green": { { _x assignTeam "GREEN"; } forEach _addressed; };
    case "team_blue": { { _x assignTeam "BLUE"; } forEach _addressed; };
    case "team_yellow": { { _x assignTeam "YELLOW"; } forEach _addressed; };
    case "team_clear": { { unassignTeam _x; } forEach _addressed; };
    default { _problem = "Unknown order."; };
};

_problem
