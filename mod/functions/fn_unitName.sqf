/*
    VN_fnc_unitName
    Param: unit. Returns its display name with pipes and quotes removed,
    because both are reserved by the bridge protocol and by parseSimpleArray.
*/

params ["_unit"];

private _name = name _unit;
(_name splitString "|""") joinString " "
