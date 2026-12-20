/*
    VN_fnc_drawMarks
    Runs every frame from the Draw3D handler registered in VN_fnc_init. Draws a
    red circle with the unit type over VN_marked while it is alive. When the
    marked unit dies or is deleted, the mark is cleared.
*/

if (isNil "VN_marked" || {isNull VN_marked}) exitWith {};
if (!alive VN_marked) exitWith { VN_marked = objNull; };

private _pos = (ASLToAGL (eyePos VN_marked)) vectorAdd [0, 0, 0.6];
drawIcon3D [
    "\A3\ui_f\data\map\markers\military\dot_CA.paa", [1, 0, 0, 1], _pos, 1, 1, 0,
    getText (configFile >> "CfgVehicles" >> typeOf VN_marked >> "displayName"), 2, 0.035, "PuristaMedium"
];
