/*
    VN_fnc_markName
    Params: [target, kind].     Returns the classification shown on the T-key mark and in the situation report.
    Men get a side classification; vehicles get their config display name, else a kind
    word; buildings and other things get a kind word. No model file names.

      man      "Enemy", "Civilian" or "Friendly", by side against the player
    vehicle  the config displayName when there is one (e.g. "Offroad"), else the
             general kind from isKindOf: Truck, Car, Tank, Helicopter, Plane,
             Ship, or "Vehicle" for anything else
      object   "Building" for a building or house, else "Object"
    The side test for a man is the same one that colours the mark (VN_fnc_mark).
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
    // Truck before Car: a truck is a car in the config tree.
    private _kinds = ["Truck", "Car", "Tank", "Helicopter", "Plane", "Ship"];
    private _found = _kinds select { _obj isKindOf _x };
    if (count _found > 0) then { _found select 0 } else { "Vehicle" }
};

// Terrain houses from nearestTerrainObjects are "House"; both count as buildings.
if (_obj isKindOf "Building" || {_obj isKindOf "House"}) exitWith { "Building" };
"Object"
