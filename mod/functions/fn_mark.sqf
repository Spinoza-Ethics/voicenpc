/*
    VN_fnc_mark
    Mark key pressed. Marks the person under the crosshair (or the crew of the
    vehicle under it), else the nearest enemy person within 150 m. Pressing the
    key on the marked unit again clears the mark. The mark is stored in
    VN_marked, drawn by VN_fnc_drawMarks, and the player's squad (and friendly
    AI within 300 m) are told about the unit with "reveal", so it shows up in
    their own reports.
*/

private _isMan = {
    params ["_u"];
    !isNull _u && {_u isKindOf "CAManBase"} && {alive _u} && {!isPlayer _u}
};

private _target = objNull;
private _seen = cursorObject;
if (!isNull _seen && {!(_seen isKindOf "CAManBase")} && {_seen isKindOf "AllVehicles"}) then {
    _seen = effectiveCommander _seen;
};

if ([_seen] call _isMan) then {
    _target = _seen;
} else {
    if ([cursorTarget] call _isMan) then {
        _target = cursorTarget;
    } else {
        private _best = 150;
        {
            if ([_x] call _isMan
                && {[side group player, side group _x] call BIS_fnc_sideIsEnemy}
                && {player distance _x < _best}) then {
                _best = player distance _x;
                _target = _x;
            };
        } forEach (player nearEntities ["CAManBase", 150]);
    };
};

if (isNull _target) exitWith {
    systemChat "voicenpc: nothing to mark.";
};

if (!isNil "VN_marked" && {_target == VN_marked}) exitWith {
    VN_marked = objNull;
    systemChat "voicenpc: mark cleared.";
};

VN_marked = _target;
VN_markedLabel = getText (configFile >> "CfgVehicles" >> typeOf _target >> "displayName");

private _listeners = (units group player) select { alive _x && {!isPlayer _x} };
{
    if (!isPlayer _x && {alive _x} && {!(_x in _listeners)}
        && {[side group player, side group _x] call BIS_fnc_sideIsFriendly}) then {
        _listeners pushBack _x;
    };
} forEach (player nearEntities ["CAManBase", 300]);
{ _x reveal [_target, 4]; } forEach _listeners;

systemChat format ["voicenpc: marked %1 (%2), grid %3.", VN_markedLabel, str side _target, mapGridPosition _target];
