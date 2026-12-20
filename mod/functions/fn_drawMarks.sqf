/*
    VN_fnc_drawMarks
    Runs every frame from the Draw3D handler registered in VN_fnc_init. Draws a
    blue dot (VN_markColor) with the name over VN_marked while it is alive. A person's icon
    sits at the eyes; a vehicle or object's icon sits just above its top. When a
    marked person or vehicle dies or is deleted, the mark is cleared. Objects
    stay marked until the player clears them.
*/

if (isNil "VN_marked" || {isNull VN_marked}) exitWith {};
if (VN_markedKind != "object" && {!alive VN_marked}) exitWith { VN_marked = objNull; };

private _pos = if (VN_markedKind == "man") then {
    (ASLToAGL (eyePos VN_marked)) vectorAdd [0, 0, 0.6]
} else {
    private _top = ((boundingBoxReal VN_marked) select 1) select 2;
    (getPosATL VN_marked) vectorAdd [0, 0, (_top max 1) + 0.6]
};

drawIcon3D [
    "\A3\ui_f\data\map\markers\military\dot_CA.paa", VN_markColor, _pos, 1, 1, 0,
    VN_markedLabel, 2, 0.035, "PuristaMedium"
];
