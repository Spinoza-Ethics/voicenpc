/*
    VN_fnc_markReceive
    Params: [from, n, details, pos]. Runs on each player a voice mark was sent to
    (remoteExec from VN_fnc_markShare). Makes a local copy of the mark, labelled
    "Mark N (from)", and says it in chat with the details.

    The copy is local to this player and is not counted in VN_aiMarks (the sender's
    20-mark cap does not apply to it). "clear the marks" on this player removes the copies
    (VN_sharedMarks). Clearing on the sender's side does not remove copies held by others.

    Anything from the network is treated as text: the name is only shown, never used
    to build a marker name.
*/

params ["_from", "_n", "_details", "_pos"];

if (isNil "VN_sharedMarks") then { VN_sharedMarks = []; };

private _name = format ["vn_shared_%1_%2", _n, floor random 1000000];
deleteMarkerLocal _name;
private _marker = createMarkerLocal [_name, _pos];
_marker setMarkerTypeLocal "hd_dot";
_marker setMarkerColorLocal "ColorGreen";
_marker setMarkerShapeLocal "ICON";
_marker setMarkerTextLocal format ["Mark %1 (%2)", _n, _from];
VN_sharedMarks pushBack _name;

["Voicenpc", format ["Mark %1 from %2: %3.", _n, _from, _details]] call VN_fnc_chatLine;
