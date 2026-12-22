/*
    VN_fnc_markName
    Params: [target, kind].     Returns the classification shown on the T-key mark and in the situation report.
    Men get a side classification; vehicles get their config display name, else the kind
    word from VN_fnc_vehicleKind; buildings and other things get "Building" or "Object".
    No model file names.

      man      "Enemy", "Civilian" or "Friendly", by side against the player
      vehicle  the config displayName when there is one (e.g. "Offroad"), else the
               general kind from VN_fnc_vehicleKind: Truck, Car, Tank, Helicopter,
               Plane, Ship, or "Vehicle"
      object   "Building" for a building or house, else "Object"
    The label never carries a model or asset name: that is VN_markedAsset, sent only on the
    MARKED ASSET line (fn_buildContext.sqf).
    The side test for a man is the same one that colours the mark (VN_fnc_mark).
    The T-mark's MARKED line in the situation report uses VN_fnc_vehicleKind directly,
    so it never carries the displayName (fn_buildContext.sqf).
*/

params ["_obj", "_kind"];

if (_kind == "man") exitWith {
    private _side = side group _obj;
    if (_side == civilian) exitWith { "Civilian" };
    if (_side == side group player) exitWith { "Friendly" };
    "Enemy"
};

if (_kind == "vehicle") exitWith {
    // The vehicle's own display name (e.g. "Offroad", "Hunter") when the config has one.
    private _own = getText (configOf _obj >> "displayName");
    if (_own != "") exitWith { _own };
    [_obj] call VN_fnc_vehicleKind
};

// Terrain houses from nearestTerrainObjects are "House"; both count as buildings.
if (_obj isKindOf "Building" || {_obj isKindOf "House"}) exitWith { "Building" };
"Object"
