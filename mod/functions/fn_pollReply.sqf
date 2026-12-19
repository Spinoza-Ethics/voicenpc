/*
    VN_fnc_pollReply
    Param: target AI unit. Polls the companion every 0.5 s until it returns a
    final result, then speaks it in side chat as the AI unit (or in system chat
    if the unit has died). Gives up after 45 s.

    Companion poll results are simple arrays: ["<status>","<text>"].
    Statuses: pending | reply | empty | error | idle.
*/

params ["_target"];

VN_polling = true;

private _deadline = time + 45;
private _done = false;

while {!_done && time < _deadline} do {
    sleep 0.5;

    private _raw = "vocal_bridge" callExtension "poll";
    if ((_raw select [0, 1]) != "[") exitWith {
        [_raw] call VN_fnc_notifyError;
        _done = true;
    };

    private _parsed = parseSimpleArray _raw;
    _parsed params [["_status", ""], ["_text", ""]];

    switch (_status) do {
        case "pending": {};
        case "reply";
        case "empty";
        case "error": {
            if (alive _target) then {
                _target sideChat _text;
            } else {
                systemChat _text;
            };
            _done = true;
        };
        default {
            // "idle": the companion has no job for us; stop polling.
            _done = true;
        };
    };
};

if (!_done) then {
    systemChat "Vocal NPC: no reply from companion (timed out).";
};

VN_polling = false;
