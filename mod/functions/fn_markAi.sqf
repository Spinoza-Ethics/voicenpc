/*
    VN_fnc_markAi
    Params: [npc, action, at, arg]. Runs the voice-made map marks:
      "mark_clear"   delete every voice mark, and any stray vn_mark_ marker on the map
      "mark_delete"  delete the mark numbered "arg" (a string); "No mark N." if there is none
      "mark_at"      place a numbered local marker at the position "at". "arg" is an optional
                     label (Enemy, Vehicle, Building) said in chat. Used by VN_fnc_markRef (the NPC's
                     [MARK:ref]) and by the voice placements ("mark here", "mark enemy", ...).
                     The new mark is also sent to the squad and nearby players (VN_fnc_markShare).

    Marks are kept in VN_aiMarks, a list of [number, marker name] pairs: a pair is added when
    a marker is made and removed when it is deleted. The map is not scanned to find them;
    the scan in "mark_clear" only catches stray vn_mark_ names left by an earlier run.
    Marker names are "vn_mark_<n>" and labels are "Mark <n>". A marker is local to the player.

    The next number is the highest number in the list plus one, so deleting the top mark
    lets its number be used again. The list holds at most 20 marks.

    Returns "" on success, or a short line for the NPC to say instead of its
    acknowledgement. Never builds names or labels from transcript text.
*/

params ["_npc", "_action", ["_at", []], ["_arg", ""]];

if (isNil "VN_aiMarks") then { VN_aiMarks = []; };

if (_action == "mark_clear") exitWith {
    diag_log format ["VN mark_clear: %1 voice marks in the list (%2 markers in all)", count VN_aiMarks, count allMapMarkers];
    { deleteMarkerLocal (_x select 1); } forEach VN_aiMarks;
    { if ((_x select [0, 8]) == "vn_mark_") then { deleteMarkerLocal _x; }; } forEach allMapMarkers;
    // Copies of other players' marks that this player received (VN_fnc_markReceive).
    if (!isNil "VN_sharedMarks") then { { deleteMarkerLocal _x; } forEach VN_sharedMarks; VN_sharedMarks = []; };
    VN_aiMarks = [];
    ""
};

if (_action == "mark_delete") exitWith {
    private _n = parseNumber str _arg;
    private _found = VN_aiMarks select { (_x select 0) == _n };
    private _problem = "";
    if (count _found == 0) then {
        _problem = format ["No mark %1.", _arg];
    } else {
        deleteMarkerLocal ((_found select 0) select 1);
        VN_aiMarks = VN_aiMarks - _found;
        ["Voicenpc", format ["Mark %1 removed.", _n]] call VN_fnc_chatLine;
    };
    _problem
};

// Limit: refuse rather than delete a mark the player did not ask to remove.
if (count VN_aiMarks >= 20) exitWith { "Marker limit reached. Say clear the marks." };
if (count _at != 3) exitWith { "Nothing to mark." };

private _top = 0;
{ _top = _top max (_x select 0); } forEach VN_aiMarks;
private _n = _top + 1;
private _name = "vn_mark_" + str _n;

// A stray marker with the same name would be in the way: remove it before making the new one.
deleteMarkerLocal _name;
private _marker = createMarkerLocal [_name, _at];
_marker setMarkerTypeLocal "hd_dot";
_marker setMarkerColorLocal "ColorBlue";
_marker setMarkerShapeLocal "ICON";
_marker setMarkerTextLocal ("Mark " + str _n);
VN_aiMarks pushBack [_n, _name];

if (_arg == "") then {
    ["Voicenpc", format ["Mark %1 placed, grid %2.", _n, mapGridPosition _at]] call VN_fnc_chatLine;
} else {
    ["Voicenpc", format ["Mark %1 placed on %2, grid %3.", _n, _arg, mapGridPosition _at]] call VN_fnc_chatLine;
};

[_at, _n, _arg] call VN_fnc_markShare;

""
