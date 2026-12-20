/*
    VN_fnc_command
    Params: [npc, action]. Runs a squad order from the companion's command table
    (companion/commands.py) on the addressed NPC's group, or on the NPC alone
    for stance orders. Returns "" on success, or a short text for the NPC to
    say instead of its acknowledgement when the order cannot be carried out.
*/

params ["_npc", "_action"];

private _grp = group _npc;
private _men = if (isNull _grp) then { [] } else { (units _grp) select { alive _x && {!isPlayer _x} } };
if (count _men == 0) exitWith { "No squad to order." };

private _aimPos = screenToWorld [0.5, 0.5];
if (_aimPos isEqualTo [0, 0, 0]) then { _aimPos = getPosATL player; };

private _problem = "";

switch (_action) do {
    case "hold_fire": { _grp setCombatMode "GREEN"; };
    case "open_fire": { _grp setCombatMode "RED"; };
    case "crouch": { _npc setUnitPos "MIDDLE"; };
    case "stand": { _npc setUnitPos "UP"; };
    case "prone": { _npc setUnitPos "DOWN"; };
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
