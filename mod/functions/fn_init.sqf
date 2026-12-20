/*
    VN_fnc_init
    Registers the push-to-talk and mark handlers on the main display (DIK codes)
    and starts the config sync loop. Runs once per client. No-op on dedicated servers.
*/

if (!hasInterface) exitWith {};

VN_recording = false;
VN_polling = false;
VN_keyDown = false;
VN_markKeyDown = false;
VN_target = objNull;
VN_marked = objNull;
VN_markedKind = "";
VN_markedLabel = "";
VN_aimPos = [0, 0, 0];

// Mark colour, shared by the T-key mark and the AI marks: a blue dot.
VN_markColor = [0, 0.4, 1, 1];

// Defaults until the companion answers. VN_fnc_syncConfig overwrites them.
VN_talkRange = 20;
VN_pttName = "Right Shift";
VN_markName = "T";

// Push-to-talk key: DIK code. 54 = Right Shift.
if (isNil "VN_pttKeys") then { VN_pttKeys = [54]; };
// Mark key: DIK code. 20 = T.
if (isNil "VN_markKeys") then { VN_markKeys = [20]; };

[] spawn VN_fnc_syncConfig;

// Draws the blue mark over VN_marked. Registered once.
addMissionEventHandler ["Draw3D", { call VN_fnc_drawMarks; }];

// Announces a friendly squadmate's death in chat. Enemy deaths are not announced:
// the player would not see them either.
addMissionEventHandler ["EntityKilled", {
    params ["_killed"];
    if (!isNull _killed && {!isPlayer _killed} && {group _killed == group player}) then {
        [[_killed] call VN_fnc_unitName, "Down."] call VN_fnc_chatLine;
    };
}];

[] spawn {
    waitUntil { !isNull (findDisplay 46) };
    private _display = findDisplay 46;
    diag_log format ["[voicenpc] loaded, talk key %1 (%2), mark key %3 (%4), range %5 m", VN_pttKeys, VN_pttName, VN_markKeys, VN_markName, VN_talkRange];
    systemChat format ["voicenpc loaded. Hold %1 and talk to someone within %2 m. Press %3 to mark a target.", VN_pttName, VN_talkRange, VN_markName];

    _display displayAddEventHandler ["KeyDown", {
        params ["_display", "_key"];
        // Key auto-repeat fires KeyDown again while held; only the first one counts.
        if (_key in VN_pttKeys && {!VN_keyDown}) then {
            VN_keyDown = true;
            call VN_fnc_pttStart;
        };
        if (_key in VN_markKeys && {!VN_markKeyDown}) then {
            VN_markKeyDown = true;
            call VN_fnc_mark;
        };
        false
    }];

    _display displayAddEventHandler ["KeyUp", {
        params ["_display", "_key"];
        if (_key in VN_pttKeys) then {
            VN_keyDown = false;
            call VN_fnc_pttStop;
        };
        if (_key in VN_markKeys) then {
            VN_markKeyDown = false;
        };
        false
    }];
};
