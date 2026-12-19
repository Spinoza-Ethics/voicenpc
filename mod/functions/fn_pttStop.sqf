/*
    VN_fnc_pttStop
    Key up: stop recording, let the companion transcribe and ask Gemini,
    then poll for the reply in the background.
*/

if (!VN_recording) exitWith {};
VN_recording = false;

private _target = VN_target;
if (isNull _target) exitWith {};

private _dist = round (player distance _target);
private _res = "vocal_bridge" callExtension format [
    "stop|%1|%2", [_target] call VN_fnc_unitName, _dist
];
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

if (!VN_polling) then {
    [_target] spawn VN_fnc_pollReply;
};
