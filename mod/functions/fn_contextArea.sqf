/*
    VN_fnc_contextArea
    Param: npc (objNull when not tied to a speaker).
    Returns alive men and vehicles within VN_markAwareRadius of the current T mark,
    nearest first. Used by VN_fnc_mark for the green context dots on a marked area.
    Excludes the player, the marked object, and (when an npc is given) that NPC and
    its vehicle, matching the MARKED AREA lines in VN_fnc_buildContext.

    Always call with one argument, e.g. [objNull] call VN_fnc_contextArea.
*/

params ["_npc"];

if (!(call VN_fnc_hasMark)) exitWith { [] };

private _areaPos = if (VN_markedKind == "ground") then { VN_markPos } else { getPosATL VN_marked };
private _excludeVeh = if (isNull _npc) then { objNull } else { vehicle _npc };
private _near = (nearestObjects [_areaPos, ["Man", "AllVehicles"], VN_markAwareRadius]) select {
    alive _x
    && {_x != player}
    && {_x != _npc}
    && {_x != _excludeVeh}
    && {VN_markedKind == "ground" || {_x != VN_marked}}
};
private _pairs = [];
{ _pairs pushBack [(_areaPos distance _x), _x]; } forEach _near;
_pairs = [_pairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
_pairs apply { _x select 1 }
