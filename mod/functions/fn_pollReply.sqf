/*
    VN_fnc_pollReply
    Params: [npc, relation]. The npc is objNull when the player pressed the key
    with nobody in range and is addressing a squadmate by name. Polls the
    companion every 0.15 s until a final result arrives, then shows each result in
    system chat as "<name>: <text>", using the speaker's real name for every
    relation (side chat would show the squad callsign instead). Team results show
    as "Team" instead of the squadmate's name. Gives up after 45 s.
    Every line goes through VN_fnc_chatLine, which tags and wraps it.
    On-screen only: "Listening..." is cleared here on the first result, "Unrecognized."
    and a refused order's reason are shown by VN_fnc_toast. A successful order is silent.

    One talk can produce several results (a team talk has one or two speakers).
    Every result but the last has more = "1"; keep polling while it is set.

    Companion poll results are simple arrays:
      ["<status>","<text>","<relation>","<unit name>","<action>","<unit net id>","<scope>","<more>"]
    Statuses:
      pending       keep waiting
      reply, empty, error   show the text as the unit
      ask           show the text as "Voicenpc" (a question from the NPC system, e.g. "Which Miller?")
      command       run the squad order <action> once, for the scope ("team", "unit" or ""),
                    then show each acknowledgement; empty text shows nothing. A "mark_delete"
                    command deletes the voice mark numbered in the unit id field instead
                    (VN_fnc_markAi)
      nobody        nobody was addressed (text shown on screen)
      need_context  the player named a squadmate: build that unit's report, post it back, keep waiting
      idle          nothing to wait for; stop
*/

params ["_npc", "_relation"];

// A new press bumps VN_pollToken and cancels this loop; an older loop never shows late results.
VN_pollToken = VN_pollToken + 1;
private _token = VN_pollToken;
VN_polling = true;

private _deadline = time + 45;
private _done = false;
private _ran = false;      // the squad order has run; only the first command result runs it
private _problem = "";     // why the order could not be carried out, if it could not
private _heard = false;    // the first non-pending result has arrived; the listening notice is cleared once

while {!_done && {time < _deadline} && {_token == VN_pollToken}} do {
    sleep 0.15;
    if (_token == VN_pollToken) then {
    private _raw = "vocal_bridge" callExtension "poll";
    if (_token == VN_pollToken) then {
    if ((_raw select [0, 1]) != "[") then {
        [_raw] call VN_fnc_notifyError;
        _done = true;
    } else {
        private _parsed = parseSimpleArray _raw;
        _parsed params [
            ["_status", ""], ["_text", ""], ["_unused", ""],
            ["_unitName", ""], ["_action", ""], ["_unitId", ""],
            ["_scope", ""], ["_more", "0"]
        ];
        private _last = _more != "1";

        // The first real result ends "Listening..." on screen.
        if (!_heard && {_status != "pending"}) then {
            _heard = true;
            ["", 0] call VN_fnc_toast;
        };

        // The unit addressed: the one the companion names, else the one we talked to.
        // objNull when the player addressed nobody in particular.
        private _addressee = if (_unitId != "") then { objectFromNetId _unitId } else { objNull };
        if (isNull _addressee) then { _addressee = _npc; };

        // Who speaks: the addressee, else the first living squadmate (an order given
        // with nobody in range).
        private _speaker = _addressee;
        if (isNull _speaker) then {
            private _mates = (units group player) select { alive _x && {!isPlayer _x} };
            if (count _mates > 0) then { _speaker = _mates select 0; };
        };
        // The squadmate who answers is shown by name, also for a team talk (the scope only
        // decides who gets an order, see below).
        private _who = if (_unitName != "") then { _unitName } else { if (isNull _speaker) then { "Voicenpc" } else { [_speaker] call VN_fnc_unitName } };

        switch (_status) do {
            case "pending": {};
            case "need_context": {
                // The companion names the squadmate whose report it needs (a team talk asks
                // for each speaker in turn), so use that unit, not the addressee.
                private _asked = objectFromNetId _unitId;
                if (!isNull _asked) then { _speaker = _asked; };
                if (isNull _speaker || {!alive _speaker}) then {
                    ["Voicenpc", "That squadmate is not available."] call VN_fnc_chatLine;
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
                if (!_ran) then {
                    _ran = true;
                    // A team order goes to everyone, so it has no single addressee.
                    private _target = if (_scope == "team") then { objNull } else { _addressee };
                    // Several units named ("one and three, hold fire"): the unit net ids are comma-separated.
                    private _picked = if (_scope == "unit") then {
                        ((_unitId splitString ",") apply { objectFromNetId _x }) select { !isNull _x }
                    } else { [] };
                    if (count _picked > 0) then { _target = _picked select 0; };
                    if (_action == "mark_delete") then {
                        // The mark number is in the unit id field. VN_fnc_markAi says the outcome itself.
                        _problem = [objNull, _action, [], _unitId] call VN_fnc_markAi;
                    } else {
                        // Nil-safe: a command function that failed to compile returns nothing.
                        private _res = [_target, _action, _scope, _picked] call VN_fnc_command;
                        _problem = if (isNil "_res") then { "" } else { _res };
                    };
                    // A successful order is silent: the squad just does it. A refused one shows its reason on screen.
                    if (_problem != "") then { [_problem, 4] call VN_fnc_toast; };
                };
                if (_last) then { _done = true; };
            };
            case "nobody": {
                // Nobody was addressed: a short on-screen notice, not a chat line.
                [_text, 4] call VN_fnc_toast;
                _done = true;
            };

            case "reply";
            case "empty";
            case "error": {
                // The reply is shown as the unit's own words. A reply never places a map mark.
                [_who, _text] call VN_fnc_chatLine;
                if (_last) then { _done = true; };
            };
            case "ask": {
                // The question is the NPC system's, not the unit's: it is tagged "Voicenpc".
                ["Voicenpc", _text] call VN_fnc_chatLine;
                if (_last) then { _done = true; };
            };
            default {
                // "idle": the companion has no job for us; stop polling.
                _done = true;
            };
        };
    };
    };
    };
};

if (_token == VN_pollToken) then {
    if (!_done) then {
        ["Voicenpc", "No reply from companion (timed out)."] call VN_fnc_chatLine;
    };
    VN_polling = false;
};
