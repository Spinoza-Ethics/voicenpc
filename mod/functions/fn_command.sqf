/*
    VN_fnc_command
    Params: [npc, action, scope]. Runs a squad order from the companion's command
    table (companion/commands.py). The scope says who obeys:

      "team"  every living squadmate, stances included. npc is objNull.
      "unit"  the addressed NPC alone: its stance, its fire control, its follow,
              move and hold. Group orders (formation, speed) are refused here;
              the companion sends them as "team".
      ""      legacy: group orders go to the whole group; a stance goes to the
              addressed NPC, or to every squadmate when npc is objNull.

    Orders are only taken for the player's own group. Returns "" on success, or
    a short text for the NPC to say instead of its acknowledgement when the
    order cannot be carried out.
*/

params ["_npc", "_action", ["_scope", ""]];

private _grp = group player;
private _men = (units _grp) select { alive _x && {!isPlayer _x} };
if (count _men == 0) exitWith { "No squad to order." };
if (!isNull _npc && {!(_npc in _men)}) exitWith { "Not in your squad." };
if (_scope == "unit" && {isNull _npc}) exitWith { "No one to give that order to." };

if (_scope == "unit" && {(_action select [0, 9]) == "formation" || {(_action select [0, 5]) == "speed"}}) exitWith {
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
        if (isNil "VN_marked" || {isNull VN_marked} || {VN_markedKind != "object" && {!alive VN_marked}}) then {
            _problem = "Nothing is marked.";
        } else {
            // A vehicle or building is approached, not entered: see VN_fnc_markPos.
            private _markedPos = [VN_marked] call VN_fnc_markPos;
            { _x doMove _markedPos; } forEach _movers;
        };
    };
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
