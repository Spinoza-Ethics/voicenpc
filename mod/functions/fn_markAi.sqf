/*
    VN_fnc_markAi
    Params: [npc, action, at]. Runs the AI-made map marks:
      "mark_clear"  delete every AI marker
      "mark_at"     place a numbered local marker at the position "at" (an NPC-resolved
                    mark, see VN_fnc_markRef). The target was already checked there, so
                    no sight test is made here.

    Marker names are "vn_mark_<n>" and labels are "Mark <n>". The number is never
    stored: it is read from the map. The next number is the highest one already
    on the map plus one, so numbers are not reused below the top. A marker is
    local to the player, so only the player's map shows it.

    Returns "" on success, or a short line for the NPC to say instead of its
    acknowledgement. Never builds names or labels from transcript text.
*/

params ["_npc", "_action", ["_at", []]];

// The number after "vn_mark_", or 0 if the name is not an AI marker.
private _markerNumber = {
    params ["_name"];
    if ((_name select [0, 8]) != "vn_mark_") exitWith { 0 };
    private _n = parseNumber (_name select [8]);
    if (_n > 0 && {_n == floor _n}) then { _n } else { 0 }
};

private _live = allMapMarkers select { (_x select [0, 8]) == "vn_mark_" };

if (_action == "mark_clear") exitWith {
    { deleteMarkerLocal _x; } forEach _live;
    ""
};

// Limit: refuse rather than delete a marker the player did not ask to remove.
if (count _live >= 20) exitWith { "Marker limit reached. Say clear the marks." };

private _pos = [];
if (_action == "mark_at") then {
    _pos = _at;
} else {
    // What to mark: the marked thing if there is one, else the point the player was aiming at.
    private _hasMark = call VN_fnc_hasMark;
    private _markObj = if (_hasMark && {VN_markedKind != "ground"}) then { VN_marked } else { objNull };
    _pos = if (!_hasMark) then { VN_aimPos } else { if (isNull _markObj) then { VN_markPos } else { getPosATL _markObj } };
    if (_pos isEqualTo [0, 0, 0]) then { _pos = getPosATL player; };

    // An enemy object is marked only when a squadmate has seen it (knowsAbout >= 1).
    private _needsSight = !isNull _markObj && {[side group player, side _markObj] call BIS_fnc_sideIsEnemy};
    private _sighted = if (_needsSight) then {
        (units group player) select { alive _x && {!isPlayer _x} && {(_x knowsAbout _markObj) >= 1} }
    } else {
        []
    };
    if (_needsSight && {count _sighted == 0}) exitWith { "I can't see it." };
};

private _top = 0;
{ _top = _top max ([_x] call _markerNumber); } forEach _live;
private _n = _top + 1;

private _marker = createMarkerLocal ["vn_mark_" + str _n, _pos];
_marker setMarkerTypeLocal "hd_dot";
_marker setMarkerColorLocal "ColorBlue";
_marker setMarkerShapeLocal "ICON";
_marker setMarkerTextLocal ("Mark " + str _n);

["Voicenpc", format ["Mark %1 placed, grid %2.", _n, mapGridPosition _pos]] call VN_fnc_chatLine;

""
