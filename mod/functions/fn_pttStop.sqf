/*
    VN_fnc_pttStop
    Key up: stop recording, then build the situation report and send the
    question. The report is built in a spawned script, so the key handler
    returns at once and input never stalls.

    The report is for the unit in talk range (none when the talk is
    unresolved). A ROSTER line lists the player's AI squadmates as
    "<netId>=<name>;...", so the companion can tell whom the player named.
*/

if (!VN_recording) exitWith {};
VN_recording = false;

// Remember where the player is aiming now; "move here" goes there.
VN_aimPos = screenToWorld [0.5, 0.5];

[VN_target] spawn {
    params ["_npc"];

    private _relation = "friendly";
    private _context = "";
    private _id = "";
    private _name = "";
    if (!isNull _npc) then {
        _relation = [_npc] call VN_fnc_relation;
        _context = [_npc, _relation] call VN_fnc_buildContext;
        _id = netId _npc;
        _name = [_npc] call VN_fnc_unitName;
    };

    private _roster = [];
    {
        if (alive _x && {!isPlayer _x}) then {
            // ";" and "=" are the roster's own separators.
            private _clean = (([_x] call VN_fnc_unitName) splitString ";=") joinString " ";
            _roster pushBack format ["%1=%2", netId _x, _clean];
        };
    } forEach (units group player);
    if (count _roster > 0) then {
        if (_context != "") then { _context = _context + (toString [10]); };
        _context = _context + "ROSTER: " + (_roster joinString ";");
    };

    // Joined with +, not format: the report is long and format truncates long text.
    private _res = "vocal_bridge" callExtension ("stop|" + _id + "|" + _name + "|" + _relation + "|" + _context);
    if (_res != "ok") exitWith {
        [_res] call VN_fnc_notifyError;
    };
    if (!VN_polling) then {
        [_npc, _relation] spawn VN_fnc_pollReply;
    };
};
