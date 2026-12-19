/*
    VN_fnc_pttStart
    Key down: pick the NPC in talk range and begin recording to its companion session.
*/

if (VN_recording) exitWith {};

private _npc = [VN_talkRange] call VN_fnc_findTarget;
if (isNull _npc) exitWith {
    systemChat format ["Vocal NPC: no one close enough to talk to (within %1 m).", VN_talkRange];
};

private _res = "vocal_bridge" callExtension format ["start|%1|%2", netId _npc, [_npc] call VN_fnc_unitName];
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

VN_target = _npc;
VN_recording = true;
systemChat format ["Vocal NPC: talking to %1 (%2).", [_npc] call VN_fnc_unitName, [_npc] call VN_fnc_relation];
