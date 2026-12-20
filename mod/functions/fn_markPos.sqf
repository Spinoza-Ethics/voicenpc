/*
    VN_fnc_markPos
    Param: the marked object. Returns the position a squad member walks to for
    "move to the mark". A person is walked to directly. A vehicle or building
    (or any other object) is approached: the spot 5 m short of it, on the side
    the player stands, so the squad stops next to it rather than inside it.
*/

params ["_obj"];

private _pos = getPosATL _obj;
if (_obj isKindOf "CAManBase") exitWith { _pos };

private _dir = [_pos, getPosATL player] call BIS_fnc_dirTo;
_pos vectorAdd [5 * sin _dir, 5 * cos _dir, 0]
