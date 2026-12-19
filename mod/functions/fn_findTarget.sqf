/*
    VN_fnc_findTarget
    Param: talk range in metres (default 20). Returns the AI person the player
    will talk to, or objNull if nobody qualifies.

    Order: the unit under the crosshair if it is in range; otherwise the nearest
    in-range AI person on foot or in a vehicle. The player, dead units and
    incapacitated units are never chosen.
*/

params [["_range", 20]];

private _npc = objNull;

private _eligible = {
    params ["_u"];
    !isNull _u
        && {_u isKindOf "CAManBase"}
        && {!isPlayer _u}
        && {alive _u}
        && {lifeState _u != "INCAPACITATED"}
        && {player distance _u <= _range}
};

if ([cursorObject] call _eligible) then {
    _npc = cursorObject;
} else {
    private _best = _range;
    {
        if ([_x] call _eligible && {player distance _x < _best}) then {
            _best = player distance _x;
            _npc = _x;
        };
    } forEach (player nearEntities ["CAManBase", _range]);
};

_npc
