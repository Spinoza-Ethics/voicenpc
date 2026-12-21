/*
    VN_fnc_equip
    Params: [unit, mode]. Attaches or removes a squadmate's lasers, flashlights and
    silencers on its primary and handgun. Lasers and flashlights share the one rail
    slot (PointerSlot: index 1 of primaryWeaponItems / handgunItems). The muzzle slot
    is index 0.

    Modes:
      "default"     start state: lasers and flashlights detached from the rail, silencers
                    removed from the muzzle; beams and light off.
      "laser"       laser on the rail (a flashlight there is removed); beams on.
      "laser_off"   beams off. The laser stays on the rail.
      "light"       flashlight on the rail (a laser there is removed); light on.
      "light_off"   light off. The flashlight stays on the rail.
      "muzzle"      silencer on the muzzle (any other muzzle item is removed).
      "muzzle_off"  silencer removed.
      "away"        rail and muzzle attachments removed; beams and light off.

    VN_kit (unit variable) records the state for the default loop in fn_init.sqf:
      "default"  the start state was applied.
      "away"     the player said put away; the default is never re-applied.
      "manual"   any other order; the default is never re-applied.
      unset      the default has not been applied yet (only "default" leaves it set
                 when the unit holds a weapon).

    Returns "" when the order changed something, else the reason the NPC should say
    ("No weapon.", "No laser.", "No flashlight.", "No silencer.").

    Attachments come from compatibleItems on each weapon, filtered by classname.
*/

params ["_unit", "_mode"];

if (isNil "VN_equipLogged") then { VN_equipLogged = []; };

private _laserWords = ["laser", "pointer", "peq", "dbal"];
private _lightWords = ["flashlight", "light"];
private _silencerWords = ["snds", "suppress"];

// The items whose classname contains one of the words and none of the excluded words.
private _named = {
    params ["_list", "_words", "_not"];
    _list select {
        private _name = toLower _x;
        ((_words findIf { (_name find _x) >= 0 }) >= 0) && {(_not findIf { (_name find _x) >= 0 }) < 0}
    }
};

// The first item of _list that matches, or "".
private _first = {
    params ["_list", "_words", "_not"];
    private _hits = [_list, _words, _not] call _named;
    if (count _hits > 0) then { _hits select 0 } else { "" };
};

// The items in a weapon's slots: "primary" or "handgun".
private _items = {
    params ["_kind"];
    if (_kind == "primary") then { primaryWeaponItems _unit } else { handgunItems _unit };
};

// Attaches an item to a slot (0 muzzle, 1 rail). The item is put in the unit's inventory first when
// it is not carried, since the attach commands work from the inventory. Returns true when the
// slot holds the item afterwards, so a failed attach is not reported as a success.
private _attach = {
    params ["_kind", "_item", "_slot"];
    if (!(_item in items _unit)) then { _unit addItem _item; };
    if (_kind == "primary") then { _unit addPrimaryWeaponItem _item } else { _unit addHandgunItem _item };
    private _now = ((_kind call _items) param [_slot, ""]) == _item;
    if (!_now) then { diag_log format ["VN equip: %1 did not take %2 in slot %3", _kind, _item, _slot]; };
    _now
};

private _detach = {
    params ["_kind", "_item"];
    if (_item == "") exitWith {};
    if (_kind == "primary") then { _unit removePrimaryWeaponItem _item } else { _unit removeHandgunItem _item };
};

// Logs the raw compatibleItems array once per weapon class, to check the classname filters in game.
private _logCompat = {
    params ["_weapon", "_cands"];
    if (!(_weapon in VN_equipLogged)) then {
        VN_equipLogged pushBack _weapon;
        diag_log format ["VN equip: compatibleItems %1 = %2", _weapon, _cands];
    };
};

// [kind, weapon] for each weapon the unit holds.
private _weapons = [];
if (primaryWeapon _unit != "") then { _weapons pushBack ["primary", primaryWeapon _unit]; };
if (handgunWeapon _unit != "") then { _weapons pushBack ["handgun", handgunWeapon _unit]; };

private _changed = 0;
private _result = "";

if (count _weapons == 0) then {
    _result = "No weapon.";
} else {
    switch (_mode) do {
        case "default": {
            {
                _x params ["_kind", "_weapon"];
                private _slots = _kind call _items;
                private _rail = _slots param [1, ""];
                if (_rail != "") then { [_kind, _rail] call _detach; };
                private _muzzle = _slots param [0, ""];
                if (_muzzle != "" && {count ([[_muzzle], _silencerWords, []] call _named) > 0}) then {
                    [_kind, _muzzle] call _detach;
                };
            } forEach _weapons;
            _unit enableIRLasers false;
            _unit enableGunLights "ForceOff";
        };
        case "laser": {
            {
                _x params ["_kind", "_weapon"];
                private _cands = compatibleItems _weapon;
                [_weapon, _cands] call _logCompat;
                private _laser = [_cands, _laserWords, _lightWords] call _first;
                // Fallback: the IR pointer the debug menu uses, when the filter finds nothing.
                if (_laser == "") then { _laser = "acc_pointer_IR"; };
                private _rail = (_kind call _items) param [1, ""];
                private _ok = true;
                if (_rail != _laser) then {
                    [_kind, _rail] call _detach;
                    _ok = [_kind, _laser, 1] call _attach;
                };
                if (_ok) then { _changed = _changed + 1; };
            } forEach _weapons;
            if (_changed > 0) then {
                _unit enableIRLasers true;
                // IR beams only show in COMBAT (the debug-menu setup that works).
                _unit setBehaviour "COMBAT";
            } else { _result = "No laser."; };
        };
        case "laser_off": {
            private _has = false;
            {
                _x params ["_kind", "_weapon"];
                private _rail = (_kind call _items) param [1, ""];
                if (_rail != "" && {count ([[_rail], _laserWords, _lightWords] call _named) > 0}) then { _has = true; };
            } forEach _weapons;
            if (_has) then { _unit enableIRLasers false; _changed = 1; } else { _result = "No laser."; };
        };
        case "light": {
            {
                _x params ["_kind", "_weapon"];
                private _cands = compatibleItems _weapon;
                [_weapon, _cands] call _logCompat;
                private _light = [_cands, _lightWords, []] call _first;
                if (_light != "") then {
                    private _rail = (_kind call _items) param [1, ""];
                    private _ok = true;
                    if (_rail != _light) then {
                        [_kind, _rail] call _detach;
                        _ok = [_kind, _light, 1] call _attach;
                    };
                    if (_ok) then { _changed = _changed + 1; };
                };
            } forEach _weapons;
            if (_changed > 0) then { _unit enableGunLights "ForceOn"; } else { _result = "No flashlight."; };
        };
        case "light_off": {
            private _has = false;
            {
                _x params ["_kind", "_weapon"];
                private _rail = (_kind call _items) param [1, ""];
                if (_rail != "" && {count ([[_rail], _lightWords, []] call _named) > 0}) then { _has = true; };
            } forEach _weapons;
            if (_has) then { _unit enableGunLights "ForceOff"; _changed = 1; } else { _result = "No flashlight."; };
        };
        case "muzzle": {
            {
                _x params ["_kind", "_weapon"];
                private _cands = compatibleItems _weapon;
                [_weapon, _cands] call _logCompat;
                private _silencer = [_cands, _silencerWords, []] call _first;
                if (_silencer != "") then {
                    private _muzzle = (_kind call _items) param [0, ""];
                    private _ok = true;
                    if (_muzzle != _silencer) then {
                        [_kind, _muzzle] call _detach;
                        _ok = [_kind, _silencer, 0] call _attach;
                    };
                    if (_ok) then { _changed = _changed + 1; };
                };
            } forEach _weapons;
            if (_changed == 0) then { _result = "No silencer."; };
        };
        case "muzzle_off": {
            {
                _x params ["_kind", "_weapon"];
                private _muzzle = (_kind call _items) param [0, ""];
                if (_muzzle != "" && {count ([[_muzzle], _silencerWords, []] call _named) > 0}) then {
                    [_kind, _muzzle] call _detach;
                    _changed = _changed + 1;
                };
            } forEach _weapons;
            if (_changed == 0) then { _result = "No silencer."; };
        };
        case "away": {
            {
                _x params ["_kind", "_weapon"];
                private _slots = _kind call _items;
                [_kind, _slots param [1, ""]] call _detach;
                [_kind, _slots param [0, ""]] call _detach;
                _changed = _changed + 1;
            } forEach _weapons;
            _unit enableIRLasers false;
            _unit enableGunLights "ForceOff";
        };
        default { _result = "Unknown equipment order."; };
    };
};

// The default kit is recorded only when a weapon was there to receive it.
if (_mode == "default") then {
    if (count _weapons > 0) then { _unit setVariable ["VN_kit", "default", true]; };
} else {
    _unit setVariable ["VN_kit", if (_mode == "away") then { "away" } else { "manual" }, true];
};

_result
