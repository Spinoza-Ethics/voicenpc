/*
    VN_fnc_vehicleKind
    Params: [vehicle]. Returns the general kind word for a vehicle from isKindOf:
    Truck, Car, Tank, Helicopter, Plane, Ship, or "Vehicle" for anything else.
    Truck is tested before Car: a truck is a car in the config tree.
    Never returns the config displayName (that is VN_fnc_markName's job).
*/

params ["_obj"];

private _found = ["Truck", "Car", "Tank", "Helicopter", "Plane", "Ship"] select { _obj isKindOf _x };
if (count _found > 0) then { _found select 0 } else { "Vehicle" }
