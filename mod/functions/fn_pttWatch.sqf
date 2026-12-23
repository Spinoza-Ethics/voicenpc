/*
    VN_fnc_pttWatch
    Runs while a take is open (VN_recording). Polls the companion every 0.25 s and
    ends the take itself, so the player is not left with a silent mic:
      empty  no speech within the companion's speech wait (3 s). Show its text
             ("Didn't catch that. Press and speak again."), stop listening.
             The companion has already dropped the take; the key-up does nothing.
      cap    speech ran to the 30 s cap. Send the normal stop (VN_fnc_pttStop),
             so the take is answered, not thrown away.
    Only one watcher runs at a time: every start takes a new token, and an older
    watcher exits when it no longer holds the newest one.
    Results for a talk in progress (reply, command...) are only read by
    VN_fnc_pollReply, which never runs while a take is open.
*/

if (!VN_recording) exitWith {};

VN_watchToken = (if (isNil "VN_watchToken") then { 0 } else { VN_watchToken }) + 1;
private _token = VN_watchToken;

while { VN_recording && {_token == VN_watchToken} } do {
    sleep 0.25;
    if (!VN_recording || {_token != VN_watchToken}) exitWith {};

    private _raw = "vocal_bridge" callExtension "poll";
    if ((_raw select [0, 1]) == "[") then {
        private _parsed = parseSimpleArray _raw;
        _parsed params [["_status", ""], ["_text", ""]];
        switch (_status) do {
            case "empty": {
                // The reset is a notice, not a chat line; it clears "Listening...".
                [_text, 4] call VN_fnc_toast;
                VN_recording = false;
            };
            case "cap": {
                call VN_fnc_pttStop;
            };
        };
    } else {
        // The companion is down or failed: end the take here, or the watcher would loop forever
        // and leave the talk key refused until the game restarts. Tell the companion to stop too
        // (its result is ignored), so it does not keep a take open that nothing polls.
        "vocal_bridge" callExtension "stop|";
        VN_recording = false;
        ["", 0] call VN_fnc_toast;
        [_raw] call VN_fnc_notifyError;
    };
};
