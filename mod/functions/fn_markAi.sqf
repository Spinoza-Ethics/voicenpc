/*
    VN_fnc_markAi
    Params: [npc, action, at, label]. Runs the AI-made map marks:
      "mark_clear"  delete every AI marker
      "mark_at"     place a numbered local marker at the position "at", and say its
                    label (Enemy, Truck, ...) in chat. Used by VN_fnc_markRef, which has
                    already checked the target exists and is in sight.

    Marker names are "vn_mark_<n>" and labels are "Mark <n>". The number is never
    stored: it is read from the map. The next number is the highest one already
    on the map plus one, so numbers are not reused below the top. A marker is
    local to the player, so only the player's map shows it.

    Returns "" on success, or a short line for the NPC to say instead of its
    acknowledgement. Never builds names or labels from transcript text.
*/

params ["_npc", "_action", ["_at", []], ["_label", ""]];

// The number after "vn_mark_", or 0 if the name is not an AI marker.
private _markerNumber = {
    params ["_name"];
    if ((_name select [0, 8]) != "vn_mark_") exitWith { 0 };
    private _n = parseNumber (_name select [8, count _name - 8]);
    if (_n > 0 && {_n == floor _n}) then { _n } else { 0 }
};

private _live = allMapMarkers select { (_x select [0, 8]) == "vn_mark_" };

if (_action == "mark_clear") exitWith {
    diag_log format ["VN mark_clear: %1 AI markers on the map (%2 markers in all)", count _live, count allMapMarkers];
    { deleteMarkerLocal _x; } forEach _live;
    ""
};

// Limit: refuse rather than delete a marker the player did not ask to remove.
if (count _live >= 20) exitWith { "Marker limit reached. Say clear the marks." };
if (count _at != 3) exitWith { "Nothing to mark." };

private _pos = _at;
private _top = 0;
{ _top = _top max ([_x] call _markerNumber); } forEach _live;
private _n = _top + 1;

private _marker = createMarkerLocal ["vn_mark_" + str _n, _pos];
_marker setMarkerTypeLocal "hd_dot";
_marker setMarkerColorLocal "ColorBlue";
_marker setMarkerShapeLocal "ICON";
_marker setMarkerTextLocal ("Mark " + str _n);

if (_label == "") then {
    ["Voicenpc", format ["Mark %1 placed, grid %2.", _n, mapGridPosition _pos]] call VN_fnc_chatLine;
} else {
    ["Voicenpc", format ["Mark %1 placed on %2, grid %3.", _n, _label, mapGridPosition _pos]] call VN_fnc_chatLine;
};

""
