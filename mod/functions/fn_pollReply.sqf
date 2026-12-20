/*
    VN_fnc_pollReply
    Params: [npc, relation]. The npc is objNull when the player pressed the key
    with nobody in range and is addressing a squadmate by name. Polls the
    companion every 0.5 s until it returns a final result, then shows it in
    system chat as "<name>: <text>", using the speaker's real name for every
    relation (side chat would show the squad callsign instead). Gives up after 45 s.

    Companion poll results are simple arrays:
      ["<status>","<text>","<relation>","<unit name>","<action>","<unit net id>"]
    Statuses:
      pending       keep waiting
      reply, empty, error, ask   show the text as the unit
      command       run the squad order <action>, then show the acknowledgement
      nobody        nobody was addressed
      need_context  the player named a squadmate: build that unit's report, post it back, keep waiting
      idle          nothing to wait for; stop
*/

params ["_npc", "_relation"];

VN_polling = true;

private _deadline = time + 45;
private _done = false;

while {!_done && time < _deadline} do {
    sleep 0.5;

    private _raw = "vocal_bridge" callExtension "poll";
    if ((_raw select [0, 1]) != "[") then {
        [_raw] call VN_fnc_notifyError;
        _done = true;
    } else {
        private _parsed = parseSimpleArray _raw;
        _parsed params [
            ["_status", ""], ["_text", ""], ["_rel", _relation],
            ["_unitName", ""], ["_action", ""], ["_unitId", ""]
        ];

        // Who speaks: the unit the companion names, else the unit we talked to,
        // else the first living squadmate (an order given with nobody in range).
        private _speaker = if (_unitId != "") then { objectFromNetId _unitId } else { objNull };
        if (isNull _speaker) then { _speaker = _npc; };
        if (isNull _speaker) then {
            private _mates = (units group player) select { alive _x && {!isPlayer _x} };
            if (count _mates > 0) then { _speaker = _mates select 0; };
        };
        private _who = if (_unitName != "") then { _unitName } else { if (isNull _speaker) then { "voicenpc" } else { name _speaker } };

        switch (_status) do {
            case "pending": {};
            case "need_context": {
                if (isNull _speaker || {!alive _speaker}) then {
                    systemChat "voicenpc: that squadmate is not available.";
                    _done = true;
                } else {
                    private _speakerRel = [_speaker] call VN_fnc_relation;
                    private _ctx = [_speaker, _speakerRel] call VN_fnc_buildContext;
                    private _res = "vocal_bridge" callExtension (
                        "context|" + (netId _speaker) + "|" + ([_speaker] call VN_fnc_unitName) + "|" + _speakerRel + "|" + _ctx
                    );
                    if (_res != "ok") then {
                        [_res] call VN_fnc_notifyError;
                        _done = true;
                    } else {
                        _deadline = time + 45;
                    };
                };
            };
            case "command": {
                private _problem = "";
                if (isNull _speaker) then {
                    _problem = "No squad to order.";
                } else {
                    _problem = [_speaker, _action] call VN_fnc_command;
                };
                systemChat format ["%1: %2", _who, if (_problem != "") then { _problem } else { _text }];
                _done = true;
            };
            case "nobody": {
                systemChat format ["voicenpc: %1", _text];
                _done = true;
            };
            case "reply";
            case "ask";
            case "empty";
            case "error": {
                systemChat format ["%1: %2", _who, _text];
                _done = true;
            };
            default {
                // "idle": the companion has no job for us; stop polling.
                _done = true;
            };
        };
    };
};

if (!_done) then {
    systemChat "voicenpc: no reply from companion (timed out).";
};

VN_polling = false;
