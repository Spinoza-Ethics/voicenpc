/*
    VN_fnc_markName
    Params: [target, kind]. Returns the classification shown on the T-key mark and
    in the situation report. No names, model file names or displayNames.
      man      "Enemy", "Civilian" or "Friendly", by side against the player
      vehicle  the general kind from isKindOf: Truck, Car, Tank, Helicopter, Plane,
               Ship, or "Vehicle" for anything else
      object   "Object"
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
    // Truck before Car: a truck is a car in the config tree.
    private _kinds = ["Truck", "Car", "Tank", "Helicopter", "Plane", "Ship"];
    private _found = _kinds select { _obj isKindOf _x };
    if (count _found > 0) then { _found select 0 } else { "Vehicle" }
};

"Object"
