/*
    VN_fnc_drawMarks
    Runs every frame from the Draw3D handler registered in VN_fnc_init. Draws the
    T-key mark (VN_markColor, orange) over the marked thing, for 5 s after it was
    placed. The mark itself stays in VN_marked / VN_markPos after the fade, so AI
    replies and orders still use it.

    Label: "<name> (<n>)", where n is the number of living squadmates who know about
    the mark (knowsAbout > 0), refreshed every 0.5 s. A ground mark reads "Marked point"
    with no count.

    A marked man or vehicle that dies or is deleted clears the mark. An object
    clears when it is deleted. A ground mark never clears by itself.
*/

if (VN_markedKind == "") exitWith {};
if (VN_markedKind != "ground" && {isNull VN_marked}) exitWith { VN_markedKind = ""; };
if (VN_markedKind in ["man", "vehicle"] && {!alive VN_marked}) exitWith { VN_markedKind = ""; VN_marked = objNull; };
if (time - VN_markShownAt > 5) exitWith {};

private _pos = if (VN_markedKind == "ground") then {
    VN_markPos vectorAdd [0, 0, 0.5]
} else {
    if (VN_markedKind == "man") then {
        (ASLToAGL (eyePos VN_marked)) vectorAdd [0, 0, 0.6]
    } else {
        private _top = ((boundingBoxReal VN_marked) select 1) select 2;
        (getPosATL VN_marked) vectorAdd [0, 0, (_top max 1) + 0.6]
    }
};

private _text = "Marked point";
if (VN_markedKind != "ground") then {
    if (time - VN_markCountAt >= 0.5) then {
        VN_markCountAt = time;
        VN_markCount = count ((units group player) select {
            alive _x && {!isPlayer _x} && {(_x knowsAbout VN_marked) > 0}
        });
    };
    _text = format ["%1 (%2)", VN_markedLabel, VN_markCount];
};

drawIcon3D [
    "\A3\ui_f\data\map\markers\military\dot_CA.paa", VN_markColor, _pos, 0.5, 0.5, 0, _text, 2, 0.0175, "PuristaMedium"
];
