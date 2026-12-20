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
    ["Voicenpc", "Mod DLL did not load. Turn off BattlEye in the Arma 3 Launcher and restart the game."] call VN_fnc_chatLine;
};

if (_msg == "companion unreachable") then {
    _msg = "companion is not running. Start companion.exe and leave it open.";
};

["Voicenpc", _msg] call VN_fnc_chatLine;
