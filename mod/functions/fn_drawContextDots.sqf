/*
    VN_fnc_drawContextDots
    Runs every frame from the Draw3D handler registered in VN_fnc_init, before
    VN_fnc_drawMarks. Draws a small green dot over every entity in the last
    situation report (enemies, civilians, vehicles, squadmates and the marked area)
    and over every entity in the current T-mark awareness area. This shows the player
    which things the squad's context knows about. Dots follow the live objects and
    disappear when an object dies or is deleted. Cleared/replaced by the next talk
    or mark; not cleared by "clear the marks" except the marked-area dots.
*/

if (isNil "VN_contextDots") exitWith {};

private _dots = +VN_contextDots;
if (!isNil "VN_areaDots" && {call VN_fnc_hasMark}) then {
    { _dots pushBack _x; } forEach VN_areaDots;
};
if (count _dots == 0) exitWith {};

private _seen = [];
{
    if (!isNull _x && {alive _x} && {!(_x in _seen)}) then {
        _seen pushBack _x;
        private _pos = if (_x isKindOf "CAManBase") then {
            (ASLToAGL (eyePos _x)) vectorAdd [0, 0, 0.6]
        } else {
            private _top = 1;
            private _bb = boundingBoxReal _x;
            if (_bb isEqualType [] && {count _bb >= 2} && {(_bb select 1) isEqualType []} && {count (_bb select 1) >= 3} && {((_bb select 1) select 2) isEqualType 0}) then {
                _top = (((_bb select 1) select 2) max 1);
            };
            (getPosATL _x) vectorAdd [0, 0, _top + 0.6]
        };
        drawIcon3D [
            "\A3\ui_f\data\map\markers\military\dot_CA.paa", [0, 1, 0, 1], _pos,
            0.55, 0.55, 0, "", 0, 0, "PuristaMedium"
        ];
    };
} forEach _dots;
