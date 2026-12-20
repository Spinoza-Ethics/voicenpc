/*
    VN_fnc_lookMarked
    Params: [units, target]. "Look at that": each unit turns its head to the target
    (a thing, or a ground point). Spawned by VN_fnc_command, so it runs over a few
    seconds without blocking the order.

    A unit sees the target when it has good visibility to it (checkVisibility >= 0.5)
    and the target is within 30 degrees of where it is looking. Only a unit that sees
    it acquires knowledge: a seen man or vehicle is revealed to that unit (reveal, so
    knowsAbout >= 1 and the T-mark count in VN_fnc_drawMarks rises). A ground point is
    never revealed; the seen units only acknowledge it. An unseen unit says so.

    Polls every 0.25 s for up to 3 s, and stops early once every unit has seen the target.
    lookAt is not reset afterwards: the unit keeps looking until its next order.
*/

params ["_units", "_target"];

private _isPoint = _target isEqualType [];
// Where the eyes of a unit must see: a man at his eyes, a vehicle or object at its centre.
private _targetASL = if (_isPoint) then {
    AGLToASL _target
} else {
    if (_target isKindOf "CAManBase") then { eyePos _target } else { getPosASL _target }
};

private _sees = {
    params ["_u"];
    // Looking at itself (the marked man is in the addressed group) is seeing it.
    if (!_isPoint && {_u == _target}) exitWith { true };
    private _from = eyePos _u;
    private _toTarget = vectorNormalized (_targetASL vectorDiff _from);
    private _angle = acos (((eyeDirection _u) vectorDotProduct _toTarget) min 1 max -1);
    _angle <= 30 && {([_u, "VIEW"] checkVisibility [_from, _targetASL]) >= 0.5}
};

{ _x lookAt _target; } forEach _units;

private _seenBy = [];
private _end = time + 3;
while { time < _end && {count _seenBy < count _units} } do {
    sleep 0.25;
    {
        if (!(_x in _seenBy) && {alive _x} && {[_x] call _sees}) then {
            _seenBy pushBack _x;
        };
    } forEach _units;
};

{
    private _name = [_x] call VN_fnc_unitName;
    if (_x in _seenBy) then {
        if (_isPoint) then {
            [_name, "Looking."] call VN_fnc_chatLine;
        } else {
            _x reveal [_target, 4];
            [_name, "Got it, I see it."] call VN_fnc_chatLine;
        };
    } else {
        [_name, "Can't see it."] call VN_fnc_chatLine;
    };
} forEach _units;
