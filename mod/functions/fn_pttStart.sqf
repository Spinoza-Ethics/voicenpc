/*
    VN_fnc_pttStart
    Key down: pick the NPC in talk range and begin recording to its companion session.
    With nobody in range but at least one squadmate alive, recording still starts
    and the talk is "unresolved": the player must name a squadmate or give a
    squad order, and the companion decides after it hears the words.
*/

if (VN_recording) exitWith {};

// A reply to the last question is still on its way; a new question now would
// make the chat lines ambiguous, so ask the player to wait.
if (VN_polling) exitWith {
    systemChat "voicenpc: still waiting for the last reply.";
};

private _npc = [VN_talkRange] call VN_fnc_findTarget;
private _mates = (units group player) select { alive _x && {!isPlayer _x} };
if (isNull _npc && {count _mates == 0}) exitWith {
    systemChat format ["voicenpc: no one close enough to talk to (within %1 m).", VN_talkRange];
};

private _id = if (isNull _npc) then { "" } else { netId _npc };
private _name = if (isNull _npc) then { "" } else { [_npc] call VN_fnc_unitName };

private _res = "vocal_bridge" callExtension format ["start|%1|%2", _id, _name];
if (_res != "ok") exitWith {
    [_res] call VN_fnc_notifyError;
};

VN_target = _npc;
VN_recording = true;
if (isNull _npc) then {
    systemChat "voicenpc: listening. Say a squadmate's name or give an order.";
} else {
    systemChat format ["voicenpc: talking to %1 (%2).", _name, [_npc] call VN_fnc_relation];
};
