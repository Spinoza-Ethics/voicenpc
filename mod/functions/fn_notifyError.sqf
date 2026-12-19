/*
    VN_fnc_notifyError
    Param: raw bridge response ("error|<msg>" or anything else).
    Shows a short system chat notice. Used when the companion is not running
    or reports a failure before any AI unit has spoken.
*/

params ["_raw"];

private _msg = if (_raw find "error|" == 0) then { _raw select [6] } else { _raw };

if (_raw == "") exitWith {
    // callExtension returns "" when the DLL is not loaded at all.
    systemChat "Vocal NPC: mod DLL did not load. Turn off BattlEye in the Arma 3 Launcher and restart the game.";
};

if (_msg == "companion unreachable") then {
    _msg = "companion is not running. Start companion.exe and leave it open.";
};

systemChat format ["Vocal NPC: %1", _msg];
