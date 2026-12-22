/*
    VN_fnc_toast
    Params: [text, seconds]. Shows a short notice on screen (PLAIN DOWN layer, cutText)
    for "Listening...", "Unrecognized." and refused orders. Notices are not kept in chat.
    An empty text clears the notice. A seconds value above 0 clears it after that long;
    0 keeps it until the next notice or an empty one (used for "Listening...").
    The stamp makes an older timer leave a newer notice alone.
    NPC speech and errors stay in system chat (VN_fnc_chatLine).
*/

params [["_text", ""], ["_seconds", 0]];

private _stamp = diag_tickTime;
VN_toastStamp = _stamp;

if (_text == "") exitWith {
    cutText ["", "PLAIN DOWN"];
};

cutText [_text, "PLAIN DOWN"];
// The reason stays in the RPT log too, since the notice is brief.
diag_log format ["[voicenpc] notice: %1", _text];

if (_seconds > 0) then {
    [_stamp, _seconds] spawn {
        params ["_s", "_sec"];
        sleep _sec;
        if (VN_toastStamp == _s) then { cutText ["", "PLAIN DOWN"]; };
    };
};
