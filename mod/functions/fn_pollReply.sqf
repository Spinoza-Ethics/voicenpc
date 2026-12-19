/*
    VN_fnc_pollReply
    Params: [npc, relation]. Polls the companion every 0.5 s until it returns a
    final result, then shows it. Friendly NPCs answer in side chat. Enemies and
    civilians answer in system chat with their name, because side chat is only
    seen by the player's own side. Gives up after 45 s.

    Companion poll results are simple arrays: ["<status>","<text>","<relation>"].
    Statuses: pending | reply | empty | error | idle.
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
        _parsed params [["_status", ""], ["_text", ""], ["_rel", _relation]];

        switch (_status) do {
            case "pending": {};
            case "reply";
            case "empty";
            case "error": {
                if (alive _npc && {_rel == "friendly"}) then {
                    _npc sideChat _text;
                } else {
                    systemChat format ["%1: %2", name _npc, _text];
                };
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
    systemChat "Vocal NPC: no reply from companion (timed out).";
};

VN_polling = false;
