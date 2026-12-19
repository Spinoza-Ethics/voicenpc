/*
    VN_fnc_init
    Registers the push-to-talk handlers on the main display (DIK codes).
    Runs once per client. Safe to call on dedicated servers (no-op).
*/

if (!hasInterface) exitWith {};

VN_recording = false;
VN_polling = false;
VN_target = objNull;

// Push-to-talk keys: DIK codes. 54 = Right Shift.
if (isNil "VN_pttKeys") then { VN_pttKeys = [54]; };

[] spawn {
    waitUntil { !isNull (findDisplay 46) };
    private _display = findDisplay 46;
    diag_log format ["[VocalNPC] loaded, push-to-talk keys %1", VN_pttKeys];
    systemChat "Vocal NPC loaded. Hold Right Shift to talk to your squad.";

    _display displayAddEventHandler ["KeyDown", {
        params ["_display", "_key"];
        if (_key in VN_pttKeys) then { call VN_fnc_pttStart; };
        false
    }];

    _display displayAddEventHandler ["KeyUp", {
        params ["_display", "_key"];
        if (_key in VN_pttKeys) then { call VN_fnc_pttStop; };
        false
    }];
};
