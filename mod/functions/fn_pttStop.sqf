/*
    VN_fnc_pttStop
    Key up: stop recording, then build the situation report and send the
    question. The report is built in a spawned script, so the key handler
    returns at once and input never stalls.

    The talk is always unresolved (no unit is picked by the crosshair), so the
    report has no unit context. A ROSTER line lists the player's AI squadmates as
    "<netId>=<name>=<number>=<colour>;...", so the companion can tell whom the player
    named, numbered ("unit 2") or addressed as the team. The number is the
    squadmate's place in units group player, counted from 1. A MARKED_UNIT line
    names the T-marked squadmate (a man in the squad), so a shared name goes to him.
*/

if (!VN_recording) exitWith {};
VN_recording = false;
["", 0] call VN_fnc_toast;

// Facing at release, for "watch behind / left / right" (body) and "look where I'm looking"
// (camera heading, a point 100 m ahead of the camera). The crosshair hit point is not used.
VN_bodyDir = getDir player;
VN_lookDir = [player, positionCameraToWorld [0, 0, 100]] call BIS_fnc_dirTo;

[VN_target, VN_pollToken] spawn {
    params ["_npc", "_takeToken"];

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
    private _squad = units group player;
    {
        if (alive _x && {!isPlayer _x}) then {
            // ";" and "=" are the roster's own separators.
            private _clean = (([_x] call VN_fnc_unitName) splitString ";=") joinString " ";
            // The team colour is the last field: "MAIN" when the squadmate has none (assignedTeam).
            _roster pushBack format ["%1=%2=%3=%4", netId _x, _clean, (_squad find _x) + 1, assignedTeam _x];
        };
    } forEach _squad;
    // Each report line is joined to the one before with a newline.
    private _addLine = {
        params ["_line"];
        if (_context != "") then { _context = _context + (toString [10]); };
        _context = _context + _line;
    };

    if (count _roster > 0) then {
        ["ROSTER: " + (_roster joinString ";")] call _addLine;
    };

    // A T-marked squadmate: the companion resolves a shared name to him. Only a living man in our squad.
    if (call VN_fnc_hasMark && {VN_markedKind == "man"} && {alive VN_marked}
        && {!isPlayer VN_marked} && {group VN_marked == group player}) then {
        ["MARKED_UNIT: " + netId VN_marked] call _addLine;
    };

    // A newer press already started while this report was being built: drop this old talk.
    if (_takeToken != VN_pollToken) exitWith {};

    // Joined with +, not format: the report is long and format truncates long text.
    private _res = "vocal_bridge" callExtension ("stop|" + _id + "|" + _name + "|" + _relation + "|" + _context);
    if (_res != "ok") exitWith {
        [_res] call VN_fnc_notifyError;
    };
    if (!VN_polling) then {
        [_npc, _relation] spawn VN_fnc_pollReply;
    };
};
