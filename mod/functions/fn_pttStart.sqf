/*
    VN_fnc_pttStart
    Key down: begin recording to the companion session. Nobody is picked here: the
    player names a squadmate or gives a squad order, and the companion decides after
    it hears the words. The crosshair is not used to choose who is addressed.
    The talk is refused only when no squadmate is alive.

    Each press carries VN_sessionId (new per mission/game session), so the companion
    clears all AI history and squad memory when the game or mission restarts.
*/

if (VN_recording) exitWith {};

// A reply to the last question is still on its way: cut it off and take this new talk instead.
// The companion drops the old work when it gets this start; the token stops the old poll loop.
VN_pollToken = VN_pollToken + 1;
VN_polling = false;
// The old report's dots go away until the companion asks for the new speaker's context.
VN_contextDots = [];

private _mates = (units group player) select { alive _x && {!isPlayer _x} };
if (count _mates == 0) exitWith {
    ["Voicenpc", "No squadmate alive to talk to."] call VN_fnc_chatLine;
};

// Mission time going backwards means a mission restarted without postInit rerunning:
// start a fresh memory session as well.
if (isNil "VN_sessionId" || {time < VN_sessionTime}) then {
    VN_sessionId = format ["%1-%2", floor (random 1000000000), floor (diag_tickTime * 1000)];
    VN_sessionTime = time;
};
private _res = "vocal_bridge" callExtension ("start|||" + VN_sessionId);
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

VN_target = objNull;
VN_recording = true;
// On screen while held, not in chat: cleared on release, on the empty reset, or on the first result.
["Listening...", 0] call VN_fnc_toast;

// Ends the take on its own if no speech comes (3 s) or speech runs to the cap (30 s).
[] spawn VN_fnc_pttWatch;
