/*
    VN_fnc_findTarget
    Param: talk range in metres (default 20). Returns the AI person the player
    will talk to, or objNull if nobody qualifies.

    Order:
      1. The unit under the crosshair (cursorObject), if it is a person in range.
      2. The known target under the crosshair (cursorTarget), if it is one.
      3. The in-range person closest to where the player is looking: within 30
         degrees either side of the look direction, smallest angle wins.
      4. Only if nobody is in that cone: the nearest in-range person.
    The player, dead units and incapacitated units are never chosen.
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
    if ([cursorTarget] call _eligible) then {
        _npc = cursorTarget;
    } else {
        private _people = player nearEntities ["CAManBase", _range];
        private _lookDir = getDir player;

        // 1. Closest to the look direction, within 30 degrees either side.
        private _bestAngle = 31;
        {
            if ([_x] call _eligible) then {
                private _bearing = [getPosATL player, getPosATL _x] call BIS_fnc_dirTo;
                private _diff = abs (((_bearing - _lookDir) + 540) mod 360 - 180);
                if (_diff <= 30 && {_diff < _bestAngle}) then {
                    _bestAngle = _diff;
                    _npc = _x;
                };
            };
        } forEach _people;

        // 2. Nobody in the cone: fall back to the nearest eligible person.
        if (isNull _npc) then {
            private _best = _range;
            {
                if ([_x] call _eligible && {player distance _x < _best}) then {
                    _best = player distance _x;
                    _npc = _x;
                };
            } forEach _people;
        };
    };
};

_npc
