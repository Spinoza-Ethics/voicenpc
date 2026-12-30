/*
    VN_fnc_init
    Registers the push-to-talk and mark handlers on the main display (DIK codes)
    and starts the config sync loop. Runs once per client per mission. No-op on dedicated servers.
    Also makes a fresh VN_sessionId per mission so the companion clears AI memory on a
    mission restart or a game relaunch.
*/

if (!hasInterface) exitWith {};

VN_recording = false;
VN_polling = false;
VN_pollToken = 0;
VN_keyDown = false;
VN_markKeyDown = false;
VN_target = objNull;
// New id for this mission/game session. Every talk carries it to the companion, which
// forgets all AI memory and history when the id changes (mission restart, new game, relaunch).
VN_sessionId = format ["%1-%2", floor (random 1000000000), floor (diag_tickTime * 1000)];
VN_sessionTime = time;
// The T-key mark. VN_marked is the object (objNull for a ground mark); VN_markPos is
// always set; VN_markedKind is "man", "vehicle", "object", "ground" or "" (no mark).
VN_marked = objNull;
VN_markedKind = "";
VN_markedLabel = "";
VN_markedAsset = "";       // object marks only: the asset name for the NPC's reply (fn_mark); never shown on the mark
VN_markPos = [0, 0, 0];
VN_snapRadius = 5;         // a T press snaps to an object this close to the crosshair ray
VN_clearRadius = 15;       // a T press this close to the current mark (player and aim) clears it
VN_markAwareRadius = 75;   // the situation report lists everything this close to the T mark
// Green context dots: what the last report told the NPC, plus everything in the marked area.
VN_contextDots = [];
VN_areaDots = [];
// Player facing at key release (fn_pttStop): body direction and camera heading. Used by watch orders.
VN_bodyDir = 0;
VN_lookDir = 0;

// Colour of the T-key mark, set by VN_fnc_mark from the side of what was marked.
// Orange until the first mark. AI map marks (fn_markAi) keep ColorBlue and are a separate thing.
VN_markDrawColor = [1, 0.5, 0, 1];

// Defaults until the companion answers. VN_fnc_syncConfig overwrites them.
VN_pttName = "Caps Lock";
VN_markName = "Shift+T";

// Push-to-talk key: DIK code. 58 = Caps Lock.
if (isNil "VN_pttKeys") then { VN_pttKeys = [58]; };
// Mark key: DIK code. 20 = T, held with Shift (Shift+T). VN_markShift = false lets the key work alone.
if (isNil "VN_markKeys") then { VN_markKeys = [20]; };
if (isNil "VN_markShift") then { VN_markShift = true; };

[] spawn VN_fnc_syncConfig;

// Draws the green context dots under the T-key mark. Registered once.
addMissionEventHandler ["Draw3D", { call VN_fnc_drawContextDots; call VN_fnc_drawMarks; }];

// Announces a friendly squadmate's death in chat. Enemy deaths are not announced:
// the player would not see them either.
addMissionEventHandler ["EntityKilled", {
    params ["_killed"];
    if (!isNull _killed && {!isPlayer _killed} && {group _killed == group player}) then {
        [[_killed] call VN_fnc_unitName, "Down."] call VN_fnc_chatLine;
    };
}];

// Squadmates start in AWARE with lasers, flashlights and silencers off (fn_equip "default"
// detaches them). Checked every 5 s over the player's group, so squadmates who join later get
// it too. A unit is left alone once its VN_kit is set ("default", "away" or "manual"), so a
// put-away or a manual order is kept. Each squadmate also gets a one-time setup (VN_combat):
// AWARE behaviour, no cover or suppression reactions, and spoken lines muted (setSpeaker
// "NoVoice"; grunts and pain are not affected). It is set once so later orders stick.
[] spawn {
    while {true} do {
        {
            if (alive _x && {!isPlayer _x}) then {
                if (isNil {_x getVariable "VN_kit"}) then {
                    [_x, "default"] call VN_fnc_equip;
                };
                if (isNil {_x getVariable "VN_combat"}) then {
                    _x setVariable ["VN_combat", true];
                    _x setBehaviour "AWARE";
                    _x disableAI "COVER";       // stops running to cover / bounding
                    _x disableAI "SUPPRESSION"; // stops dropping prone / freezing when shot at
                    _x setSpeaker "NoVoice";    // mutes spoken AI lines (wiki; verify in game)
                };
            };
        } forEach (units group player);
        sleep 5;
    };
};

[] spawn {
    waitUntil { !isNull (findDisplay 46) };
    private _display = findDisplay 46;
    diag_log format ["[voicenpc] loaded, talk key %1 (%2), mark key %3 (%4)", VN_pttKeys, VN_pttName, VN_markKeys, VN_markName];
    systemChat format ["voicenpc loaded. Hold %1 and say a squadmate's name or an order. Mark something with %2, then say mark.", VN_pttName, VN_markName];

    _display displayAddEventHandler ["KeyDown", {
        params ["_display", "_key", "_shift"];
        // Key auto-repeat fires KeyDown again while held; only the first one counts.
        if (_key in VN_pttKeys && {!VN_keyDown}) then {
            VN_keyDown = true;
            call VN_fnc_pttStart;
        };
        if (_key in VN_markKeys && {!VN_markKeyDown} && {!VN_markShift || {_shift}}) then {
            VN_markKeyDown = true;
            call VN_fnc_mark;
        };
        false
    }];

    _display displayAddEventHandler ["KeyUp", {
        params ["_display", "_key"];
        if (_key in VN_pttKeys) then {
            VN_keyDown = false;
            call VN_fnc_pttStop;
        };
        if (_key in VN_markKeys) then {
            VN_markKeyDown = false;
        };
        false
    }];
};
