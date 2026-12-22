/*
    VN_fnc_pttStart
    Key down: begin recording to the companion session. Nobody is picked here: the
    player names a squadmate or gives a squad order, and the companion decides after
    it hears the words. The crosshair is not used to choose who is addressed.
    The talk is refused only when no squadmate is alive.
*/

if (VN_recording) exitWith {};

// A reply to the last question is still on its way; a new question now would
// make the chat lines ambiguous, so ask the player to wait.
if (VN_polling) exitWith {
    ["Voicenpc", "Still waiting for the last reply."] call VN_fnc_chatLine;
};

private _mates = (units group player) select { alive _x && {!isPlayer _x} };
if (count _mates == 0) exitWith {
    ["Voicenpc", "No squadmate alive to talk to."] call VN_fnc_chatLine;
};

private _res = "vocal_bridge" callExtension "start||";
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

VN_target = objNull;
VN_recording = true;
// On screen while held, not in chat: cleared on release, on the empty reset, or on the first result.
["Listening...", 0] call VN_fnc_toast;

// Ends the take on its own if no speech comes (3 s) or speech runs to the cap (30 s).
[] spawn VN_fnc_pttWatch;
