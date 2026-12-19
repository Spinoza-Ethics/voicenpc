/*
    VN_fnc_pttStart
    Key down: begin recording to the target AI unit's companion session.
*/

if (VN_recording) exitWith {};

private _target = call VN_fnc_findTarget;
if (isNull _target) exitWith {
    systemChat "Vocal NPC: no AI squadmate with a radio in your group.";
};

private _res = "vocal_bridge" callExtension format ["start|%1", [_target] call VN_fnc_unitName];
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

VN_target = _target;
VN_recording = true;
