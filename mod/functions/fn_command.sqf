/*
    VN_fnc_command
    Params: [npc, action]. Runs a squad order from the companion's command table
    (companion/commands.py) on the player's group. Group orders (fire control,
    follow, move, formation, hold) apply to the whole group; stance orders apply
    to the addressed NPC alone, or to every squadmate when npc is objNull (the
    player addressed nobody in particular).

    Orders are only taken for the player's own group. Returns "" on success, or
    a short text for the NPC to say instead of its acknowledgement when the
    order cannot be carried out.
*/

params ["_npc", "_action"];

private _grp = group player;
private _men = (units _grp) select { alive _x && {!isPlayer _x} };
if (count _men == 0) exitWith { "No squad to order." };
if (!isNull _npc && {!(_npc in _men)}) exitWith { "Not in your squad." };

// The ones a stance order applies to.
private _addressed = if (isNull _npc) then { _men } else { [_npc] };

// Where the player was aiming when the key was released, not now: the reply
// arrives seconds later and the player may have looked away.
private _aimPos = if (isNil "VN_aimPos") then { [0, 0, 0] } else { VN_aimPos };
if (_aimPos isEqualTo [0, 0, 0]) then { _aimPos = getPosATL player; };

private _problem = "";

switch (_action) do {
    case "hold_fire": { _grp setCombatMode "GREEN"; };
    case "open_fire": { _grp setCombatMode "RED"; };
    case "crouch": { { _x setUnitPos "MIDDLE"; } forEach _addressed; };
    case "stand": { { _x setUnitPos "UP"; } forEach _addressed; };
    case "prone": { { _x setUnitPos "DOWN"; } forEach _addressed; };
    case "follow_me";
    case "regroup": { { _x doFollow player; } forEach _men; };
    case "move_here": { { _x doMove _aimPos; } forEach _men; };
    case "move_marked": {
        if (isNil "VN_marked" || {isNull VN_marked} || {!alive VN_marked}) then {
            _problem = "Nothing is marked.";
        } else {
            private _markedPos = getPosATL VN_marked;
            { _x doMove _markedPos; } forEach _men;
        };
    };
    case "formation_column": { _grp setFormation "COLUMN"; };
    case "formation_line": { _grp setFormation "LINE"; };
    case "formation_wedge": { _grp setFormation "WEDGE"; };
    case "formation_vee": { _grp setFormation "VEE"; };
    case "formation_echelon_left": { _grp setFormation "ECH LEFT"; };
    case "formation_echelon_right": { _grp setFormation "ECH RIGHT"; };
    case "hold_position": { { doStop _x; } forEach _men; };
    default { _problem = "Unknown order."; };
};

_problem
