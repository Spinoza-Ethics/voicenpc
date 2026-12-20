/*
    VN_fnc_markName
    Params: [target, kind]. Returns the plain name shown on the T-key mark and in
    the report: only the simple name, never a model file name or a displayName
    with adjectives ("abandoned ...").
      man      the unit's name (VN_fnc_unitName)
      vehicle  the vehicle's config displayName
      object   a classname table first, then the terrain type, else "Object"
*/

params ["_obj", "_kind"];

if (_kind == "man") exitWith { [_obj] call VN_fnc_unitName };
if (_kind == "vehicle") exitWith { getText (configFile >> "CfgVehicles" >> typeOf _obj >> "displayName") };

// Known vegetation and props, by classname. Add a line here when an object shows up badly named.
private _named = createHashMapFromArray [
    ["f_biscus", "Bush"],
    ["f_biscus_l", "Bush"]
];
private _cls = typeOf _obj;
private _known = _named getOrDefault [_cls, ""];
if (_known != "") exitWith { _known };

// Otherwise the terrain type of the object.
private _byType = [["Tree", "Tree"], ["Bush", "Bush"], ["Rock", "Rock"], ["House", "Building"], ["Building", "Building"], ["Wall", "Wall"]];
private _label = "Object";
{
    _x params ["_base", "_text"];
    if (_label == "Object" && {_obj isKindOf _base}) then { _label = _text; };
} forEach _byType;
_label
