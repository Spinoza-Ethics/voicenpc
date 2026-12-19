/*
    VN_fnc_pttStop
    Key up: stop recording, then build the situation report and send the
    question. The report is built in a spawned script, so the key handler
    returns at once and input never stalls.
*/

if (!VN_recording) exitWith {};
VN_recording = false;

private _npc = VN_target;
if (isNull _npc) exitWith {};

[_npc] spawn {
    params ["_npc"];
    private _relation = [_npc] call VN_fnc_relation;
    private _context = [_npc, _relation] call VN_fnc_buildContext;
    private _res = "vocal_bridge" callExtension format [
        "stop|%1|%2|%3|%4", netId _npc, [_npc] call VN_fnc_unitName, _relation, _context
    ];
    if (_res != "ok") exitWith {
        [_res] call VN_fnc_notifyError;
    };
    if (!VN_polling) then {
        [_npc, _relation] spawn VN_fnc_pollReply;
    };
};
