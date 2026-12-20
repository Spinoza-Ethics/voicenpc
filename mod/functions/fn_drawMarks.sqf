/*
    VN_fnc_drawMarks
    Runs every frame from the Draw3D handler registered in VN_fnc_init. Draws the
    T-key mark over the marked thing in VN_markDrawColor (side colour, see VN_fnc_mark),
    for 15 s after it was placed, then it is removed at once. The mark
    itself stays in VN_marked / VN_markPos after it is hidden, so AI replies and orders
    still use it.

    Label for a man or vehicle: "<name>: <count>", where the count is the living
    squadmates (not the player) who see it (knowsAbout >= 1):
      "1 unit sees this." / "N units see this." / "No units see this."
    refreshed every 0.5 s. An object reads its name only. A ground mark reads
    "Marked point" with no count.

    A marked man or vehicle that dies or is deleted clears the mark. An object
    clears when it is deleted. A ground mark never clears by itself.
*/

if (VN_markedKind == "") exitWith {};
if (VN_markedKind != "ground" && {isNull VN_marked}) exitWith { VN_markedKind = ""; };
if (VN_markedKind in ["man", "vehicle"] && {!alive VN_marked}) exitWith { VN_markedKind = ""; VN_marked = objNull; };
if (time - VN_markShownAt > 15) exitWith {};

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
    if (VN_markedKind == "object") then {
        _text = VN_markedLabel;
    } else {
        if (time - VN_markCountAt >= 0.5) then {
            VN_markCountAt = time;
            VN_markCount = count ((units group player) select {
                alive _x && {!isPlayer _x} && {(_x knowsAbout VN_marked) >= 1}
            });
        };
        private _countText = switch (true) do {
            case (VN_markCount == 0): { "No units see this." };
            case (VN_markCount == 1): { "1 unit sees this." };
            default { format ["%1 units see this.", VN_markCount] };
        };
        _text = format ["%1: %2", VN_markedLabel, _countText];
    };
};

drawIcon3D [
    "\A3\ui_f\data\map\markers\military\dot_CA.paa", VN_markDrawColor, _pos, 1, 1, 0, _text, 2, 0.035, "PuristaMedium"
];
