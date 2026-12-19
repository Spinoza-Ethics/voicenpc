/*
    VN_fnc_init
    Registers the push-to-talk handlers on the main display (DIK codes) and
    starts the config sync loop. Runs once per client. No-op on dedicated servers.
*/

if (!hasInterface) exitWith {};

VN_recording = false;
VN_polling = false;
VN_keyDown = false;
VN_target = objNull;

// Defaults until the companion answers. VN_fnc_syncConfig overwrites them.
VN_talkRange = 20;
VN_pttName = "Right Shift";

// Push-to-talk key: DIK code. 54 = Right Shift.
if (isNil "VN_pttKeys") then { VN_pttKeys = [54]; };

[] spawn VN_fnc_syncConfig;

[] spawn {
    waitUntil { !isNull (findDisplay 46) };
    private _display = findDisplay 46;
    diag_log format ["[VocalNPC] loaded, talk key %1 (%2), range %3 m", VN_pttKeys, VN_pttName, VN_talkRange];
    systemChat format ["Vocal NPC loaded. Hold %1 and talk to someone within %2 m.", VN_pttName, VN_talkRange];

    _display displayAddEventHandler ["KeyDown", {
        params ["_display", "_key"];
        // Key auto-repeat fires KeyDown again while held; only the first one counts.
        if (_key in VN_pttKeys && {!VN_keyDown}) then {
            VN_keyDown = true;
            call VN_fnc_pttStart;
        };
        false
    }];

    _display displayAddEventHandler ["KeyUp", {
        params ["_display", "_key"];
        if (_key in VN_pttKeys) then {
            VN_keyDown = false;
            call VN_fnc_pttStop;
        };
        false
    }];
};
