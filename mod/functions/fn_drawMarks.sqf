/*
    VN_fnc_drawMarks
    Runs every frame from the Draw3D handler registered in VN_fnc_init. Draws the
    T-key mark over the marked thing in VN_markDrawColor (side colour, see VN_fnc_mark),
    until the mark is replaced by a new T press or cleared by "clear the marks".

    Label: the classification (VN_markedLabel: Enemy, Civilian, Friendly, Truck, Building...).
    A ground mark reads "Marked point". No count of the units who see the mark.

    A marked man, vehicle or object keeps its mark when it dies or is deleted: the
    mark is drawn at its last known position (a deleted object has no position, so
    its mark is dropped).
*/

if (VN_markedKind == "") exitWith {};
if (VN_markedKind != "ground" && {isNull VN_marked}) exitWith { VN_markedKind = ""; };

private _pos = if (VN_markedKind == "ground") then {
    VN_markPos vectorAdd [0, 0, 0.5]
} else {
    if (VN_markedKind == "man") then {
        (ASLToAGL (eyePos VN_marked)) vectorAdd [0, 0, 0.6]
    } else {
        // Some terrain objects have no usable bounding box: fall back to the object's position.
        private _top = 1;
        private _bb = boundingBoxReal VN_marked;
        if (_bb isEqualType [] && {count _bb >= 2} && {(_bb select 1) isEqualType []} && {count (_bb select 1) >= 3} && {((_bb select 1) select 2) isEqualType 0}) then {
            _top = (((_bb select 1) select 2) max 1);
        };
        (getPosATL VN_marked) vectorAdd [0, 0, _top + 0.6]
    }
};

private _text = if (VN_markedKind == "ground") then { "Marked point" } else { VN_markedLabel };

drawIcon3D [
    "\A3\ui_f\data\map\markers\military\dot_CA.paa", VN_markDrawColor, _pos, 1, 1, 0, _text, 2, 0.035, "PuristaMedium"
];
