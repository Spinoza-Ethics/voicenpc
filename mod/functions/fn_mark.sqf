/*
    VN_fnc_mark
    Mark key pressed. Places a new mark on what the player is looking at, replacing
    any old one. There is no toggle-off: pressing the key again re-places the mark.

    Target, in order:
      1. The thing under the crosshair (cursorObject), if it is a valid target.
      2. Else the nearest valid object within VN_snapRadius of the crosshair's hit point
         (a man, vehicle, building or terrain object).
      3. Else a ground mark at the hit point.

    Never marked: the player, other players, the player's own vehicle. A dead vehicle
    is not marked. There is no fallback to enemies further away: the crosshair decides.

    Stored: VN_marked (objNull for ground), VN_markPos, VN_markedKind ("man",
    "vehicle", "object" or "ground"), VN_markedLabel (classification, VN_fnc_markName),
    VN_markShownAt, VN_markDrawColor. Men and vehicles are "revealed" to the squad so
    they show up in squadmates' reports. The mark is drawn for 8 s (VN_fnc_drawMarks).
    8 s after the press a timer erases it (VN_fnc_clearMark): orders and replies that
    come later no longer see the mark.

    Colour (VN_markDrawColor), by side against the player's side: blue for the player's
    side, purple for civilians, red for any other side. Objects and ground marks: orange.
*/

private _markable = {
    params ["_u"];
    !isNull _u
    && {!isPlayer _u}
    && {_u != player}
    && {_u != vehicle player}
    && {!(_u isKindOf "AllVehicles") || {alive _u}}
};

private _hitPos = screenToWorld [0.5, 0.5];
private _target = objNull;
if ([cursorObject] call _markable) then {
    _target = cursorObject;
} else {
    private _near = (nearestObjects [_hitPos, ["Thing", "Man", "AllVehicles", "Building"], VN_snapRadius])
        + (nearestTerrainObjects [_hitPos, ["TREE", "SMALL TREE", "BUSH", "ROCK", "HOUSE", "WALL"], VN_snapRadius, false]);
    _near = _near select { [_x] call _markable };
    if (count _near > 0) then {
        _near = [_near, [], { _hitPos distance _x }, "ASCEND"] call BIS_fnc_sortBy;
        _target = _near select 0;
    };
};

private _kind = "ground";
if (!isNull _target) then {
    _kind = if (_target isKindOf "CAManBase") then {
        "man"
    } else {
        if (_target isKindOf "AllVehicles") then { "vehicle" } else { "object" }
    };
};
private _pos = if (isNull _target) then { _hitPos } else { getPosATL _target };
private _label = if (_kind == "ground") then { "Marked point" } else { [_target, _kind] call VN_fnc_markName };

VN_marked = _target;
VN_markPos = _pos;
VN_markedKind = _kind;
VN_markedLabel = _label;
VN_markShownAt = time;
VN_markCountAt = -1000;

// Erase the mark after 8 s. The timer only clears a mark whose stamp is still the
// one it was started with, so an older timer cannot erase a newer press.
[VN_markShownAt] spawn {
    params ["_stamp"];
    sleep 8;
    if (VN_markShownAt == _stamp) then { call VN_fnc_clearMark; };
};

// Side colour, judged against the player's side (not BIS_fnc_sideIsFriendly: an
// independent side is red, not friendly-orange).
VN_markDrawColor = if (_kind == "ground" || {_kind == "object"}) then {
    [1, 0.5, 0, 1]
} else {
    if (side group _target == civilian) then {
        [0.6, 0.2, 0.9, 1]
    } else {
        if (side group _target == side group player) then { [0, 0.4, 1, 1] } else { [1, 0, 0, 1] }
    }
};

if (_kind == "man" || {_kind == "vehicle"}) then {
    private _listeners = (units group player) select { alive _x && {!isPlayer _x} };
    {
        if (!isPlayer _x && {alive _x} && {!(_x in _listeners)}
            && {[side group player, side group _x] call BIS_fnc_sideIsFriendly}) then {
            _listeners pushBack _x;
        };
    } forEach (player nearEntities ["CAManBase", 300]);
    { _x reveal [_target, 4]; } forEach _listeners;
};

if (_kind == "ground") then {
    systemChat format ["voicenpc: marked a point, grid %1.", mapGridPosition _pos];
} else {
    systemChat format ["voicenpc: marked %1, grid %2.", _label, mapGridPosition _pos];
};
