/*
    VN_fnc_markPos
    No params. Returns the position a squad member walks to for "move to the mark",
    for the current mark (VN_marked, VN_markedKind, VN_markPos).
      ground    the point the player marked.
      man       the man's live position, walked to directly.
      vehicle, object   approached, not entered: the spot 5 m short of it, on the
                side the player stands, so the squad stops next to it rather than inside it.
    Only call this when VN_fnc_hasMark is true.
*/

private _live = !isNull VN_marked && {VN_markedKind != "ground"};
private _pos = if (_live) then { getPosATL VN_marked } else { VN_markPos };
if (!_live || {VN_markedKind == "man"} || {VN_marked isKindOf "CAManBase"}) exitWith { _pos };

private _dir = [_pos, getPosATL player] call BIS_fnc_dirTo;
_pos vectorAdd [5 * sin _dir, 5 * cos _dir, 0]
