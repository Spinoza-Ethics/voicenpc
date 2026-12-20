/*
    VN_fnc_mark
    Mark key pressed. Marks what the player is looking at: a person, a vehicle
    (empty or crewed, the vehicle itself), a building or a static object. Failing
    that, the person under the crosshair, else the nearest enemy person or crewed
    enemy vehicle within 150 m. The player, other players, the player's own
    vehicle and dead men or vehicles are never marked. Pressing the key on the
    marked thing again clears the mark.

    The mark is stored in VN_marked, with VN_markedKind ("man", "vehicle" or
    "object") and VN_markedLabel, and drawn by VN_fnc_drawMarks. Men and vehicles
    are "revealed" to the squad so they show up in squadmates' reports.
*/

private _markable = {
    params ["_u"];
    !isNull _u
    && {!isPlayer _u}
    && {_u != player}
    && {_u != vehicle player}
    && {!(_u isKindOf "AllVehicles") || {alive _u}}
};

private _target = objNull;
if ([cursorObject] call _markable) then {
    _target = cursorObject;
} else {
    if ([cursorTarget] call _markable && {cursorTarget isKindOf "CAManBase"}) then {
        _target = cursorTarget;
    } else {
        private _best = 150;
        {
            if ([_x] call _markable
                && {[side group player, side _x] call BIS_fnc_sideIsEnemy}
                && {(_x isKindOf "CAManBase") || {count crew _x > 0}}
                && {player distance _x < _best}) then {
                _best = player distance _x;
                _target = _x;
            };
        } forEach (player nearEntities [["CAManBase", "LandVehicle", "Air", "Ship"], 150]);
    };
};

if (isNull _target) exitWith {
    systemChat "voicenpc: nothing to mark.";
};

if (!isNil "VN_marked" && {_target == VN_marked}) exitWith {
    VN_marked = objNull;
    systemChat "voicenpc: mark cleared.";
};

private _kind = if (_target isKindOf "CAManBase") then {
    "man"
} else {
    if (_target isKindOf "AllVehicles") then { "vehicle" } else { "object" }
};

// Display name, else the model's name, else a plain word.
private _name = getText (configFile >> "CfgVehicles" >> typeOf _target >> "displayName");
if (_name == "") then {
    private _model = (getModelInfo _target) param [0, ""];
    private _parts = _model splitString "\/";
    // The file name without its extension: "crate.p3d" becomes "crate".
    _name = ((_parts select (count _parts - 1)) splitString ".") param [0, ""];
};
if (_name == "") then { _name = "object"; };

VN_marked = _target;
VN_markedKind = _kind;
VN_markedLabel = _name;

if (_kind != "object") then {
    private _listeners = (units group player) select { alive _x && {!isPlayer _x} };
    {
        if (!isPlayer _x && {alive _x} && {!(_x in _listeners)}
            && {[side group player, side group _x] call BIS_fnc_sideIsFriendly}) then {
            _listeners pushBack _x;
        };
    } forEach (player nearEntities ["CAManBase", 300]);
    { _x reveal [_target, 4]; } forEach _listeners;
};

systemChat format ["voicenpc: marked %1 (%2), grid %3.", VN_markedLabel, str side _target, mapGridPosition _target];
