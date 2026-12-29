/*
    VN_fnc_buildContext
    Params: [npc, relation]. Returns a plain-text SITUATION report from the NPC's
    point of view: time and weather, its own state and position, its weapons and
    kit, the enemies it has spotted or heard, the thing the player marked, civilians it
    has seen, its squad, nearby vehicles, and the player. It is sent with every
    question so the reply can use real facts.

    Rules that keep it honest:
    - Enemies are listed only if the NPC knows about them (knowsAbout).
      Enemies it only heard get a rough position, not the true one.
    - Enemy vehicles, like enemy men, are listed (with crew count) only when
      the NPC knows about them.
    - MARKED AREA is the exception: when the player has a friendly T mark, men and
      vehicles within VN_markAwareRadius metres of the mark are listed even if this
      NPC has not spotted them, with a count line first (up to 16 details per report).
    - Directions are compass points plus a clock position, where 12 o'clock is
      the player's facing. Distances come from the NPC.
    - The text is capped at 8000 characters.
    - The entities the report lists are also stored in VN_contextDots, so the mod can
      draw small green dots over them for the player (VN_fnc_drawContextDots).
    - Targets are labelled by classification (VN_fnc_markName: Enemy, Civilian, Friendly,
      a vehicle kind, Building, Object). Only the ENEMY, VEHICLE and MARKED DETAIL lines may
      carry a vehicle's config displayName. The general MARKED line never does: it uses the
      kind word from VN_fnc_vehicleKind and the side. MARKED DETAIL (friendly only, asked for
      by the player's words, see companion/context_slices.py) gives the displayName, crew,
      speed and damage of a marked vehicle, or the family word of a marked object
      (VN_fnc_objectFamily). A marked object's asset name (VN_markedAsset) goes only on the
      MARKED ASSET line, which the NPC uses to name the thing in its reply. It is never a label.

    The report carries no reference tags. Map marks are never named by the NPC: the
    player marks with the T key and says "mark" (companion/commands.py).
*/

params ["_npc", "_relation"];

private _lines = [];
private _add = { params ["_t"]; _lines pushBack _t; };
// Entities named by the report, for the green context dots (one entry per object).
private _seen = [];
private _see = {
    params ["_o"];
    if (!isNull _o && {alive _o} && {_o != player} && {_o != _npc} && {!(_o in _seen)}) then {
        _seen pushBack _o;
    };
};

// "man", "vehicle" or "object" for a target, as VN_fnc_markName takes it.
private _kindOf = {
    params ["_o"];
    if (_o isKindOf "CAManBase") exitWith { "man" };
    if (_o isKindOf "AllVehicles") exitWith { "vehicle" };
    "object"
};
// Side classification for a vehicle line: Civilian, Friendly (the player's side) or Enemy.
private _sideClass = {
    params ["_s"];
    if (_s == civilian) exitWith { "Civilian" };
    if (_s == side group player) exitWith { "Friendly" };
    "Enemy"
};

private _pos = getPosATL _npc;
private _grp = group _npc;

private _nameOf = {
    params ["_c"];
    if (_c == "") then { "none" } else { getText (configFile >> "CfgWeapons" >> _c >> "displayName") }
};

private _itemName = {
    params ["_c"];
    private _n = getText (configFile >> "CfgMagazines" >> _c >> "displayName");
    if (_n == "") then { _n = getText (configFile >> "CfgWeapons" >> _c >> "displayName"); };
    if (_n == "") then { _n = _c; };
    _n
};

// --- Key for the reader ---------------------------------------------------
["NAME: " + name _npc] call _add;
["Directions are compass points plus a clock position, 12 o'clock = the player's facing. Distances are from the NPC."] call _add;

// --- Time and weather ------------------------------------------------------
private _hh = floor dayTime;
private _mm = floor ((dayTime - _hh) * 60);
private _hhText = str _hh;
if (_hh < 10) then { _hhText = "0" + _hhText; };
private _mmText = str _mm;
if (_mm < 10) then { _mmText = "0" + _mmText; };
private _daypart = if (sunOrMoon > 0.5) then { "daylight" } else { "night" };

private _windFrom = ((wind select 0) atan2 (wind select 1)) + 180;
if (_windFrom < 0) then { _windFrom = _windFrom + 360; };

["TIME: " + _hhText + ":" + _mmText + " (" + _daypart + "). Overcast " + str (round (overcast * 100)) + " percent, rain " + str (round (rain * 100)) + " percent, fog " + str (round (fog * 100)) + " percent. Wind " + str (round (vectorMagnitude wind)) + " m/s from " + str (round _windFrom) + " degrees."] call _add;

// --- The NPC itself ---------------------------------------------------------
private _veh = vehicle _npc;
private _where = "on foot";
if (_veh != _npc) then {
    private _seat = (assignedVehicleRole _npc) param [0, "passenger"];
    _where = "in " + getText (configFile >> "CfgVehicles" >> typeOf _veh >> "displayName") + " as " + _seat;
};
// The NPC's own worst wound: the hit point with the most damage, above 5 percent.
private _hitInfo = getAllHitPointsDamage _npc;
private _worstHit = "none";
private _worstDmg = 0.05;
{
    private _d = (_hitInfo param [2, []]) param [_forEachIndex, 0];
    if (_d > _worstDmg) then {
        _worstDmg = _d;
        _worstHit = _x select [3];
    };
} forEach (_hitInfo param [0, []]);
private _relText = switch (_relation) do {
    case "enemy": { "ENEMY to the player" };
    case "civilian": { "CIVILIAN" };
    default { "FRIENDLY to the player" };
};
private _callsign = groupId _grp;
private _leaderText = if (leader _grp == _npc) then { ", group leader" } else { "" };
[format ["YOU: your name is %1. Rank %2, %3, %4%5. Squad callsign %6 is the group name, not your name. Health %7 percent, stance %8, behaviour %9, %10. Suppression %11 percent, fatigue %12 percent, life state %13, worst wound %14.",
    name _npc, rank _npc, getText (configFile >> "CfgVehicles" >> typeOf _npc >> "displayName"),
    _relText, _leaderText, _callsign, round ((1 - damage _npc) * 100), stance _npc, behaviour _npc, _where,
    round ((getSuppression _npc) * 100), round ((getFatigue _npc) * 100), lifeState _npc, _worstHit]] call _add;

// --- Group orders -------------------------------------------------------------
private _wpIdx = currentWaypoint _grp;
private _wpPos = waypointPosition [_grp, _wpIdx];
private _orders = "no current order, holding position";
if !(_wpPos isEqualTo [0, 0, 0]) then {
    _orders = format ["current order %1, %2", waypointType [_grp, _wpIdx], [getPosATL _npc, _wpPos] call VN_fnc_dirText];
};
["ORDERS: " + _orders + "."] call _add;
["TEAM: your team colour is " + (assignedTeam _npc) + " (MAIN means none)."] call _add;

// --- Position and terrain --------------------------------------------------
private _alt = round ((getPosASL _npc) select 2);
private _agl = round (_pos select 2);
private _locs = nearestLocations [_pos, ["NameCity", "NameCityCapital", "NameVillage", "NameLocal", "Hill", "NameMarine"], 3000];
private _locText = "no named place within 3 km";
if (count _locs > 0) then {
    private _loc = _locs select 0;
    _locText = "nearest named place " + text _loc + " " + ([_pos, locationPosition _loc] call VN_fnc_dirText);
};
private _cover = nearestTerrainObjects [_pos, ["TREE", "BUSH", "ROCK", "HOUSE", "WALL"], 50, false];
private _coverText = if (count _cover >= 15) then { "dense cover" } else { if (count _cover >= 5) then { "light cover" } else { "open ground" } };
private _roof = lineIntersectsSurfaces [
    ATLToASL [_pos select 0, _pos select 1, (_pos select 2) + 1.5],
    ATLToASL [_pos select 0, _pos select 1, (_pos select 2) + 25],
    _npc, objNull, true, 1
];
private _shelter = if (count _roof > 0) then { "roof overhead (inside or under cover)" } else { "open sky" };
private _waterText = if (surfaceIsWater _pos) then { ", standing in water" } else { "" };
[format ["POSITION: grid %1, altitude %2 m above sea level, %3 m above ground, facing %4 degrees. %5. %6, %7%8. Nearest road: %9.",
    mapGridPosition _npc, _alt, _agl, round (getDir _npc), _locText, _coverText, _shelter, _waterText,
    if (count (_pos nearRoads 50) > 0) then { "on or next to a road" } else { "none within 50 m" }]] call _add;

// --- High ground: highest terrain 200 m and 500 m away, in 8 directions ------
private _baseH = getTerrainHeightASL _pos;
private _hiDiff = 0;
private _hiPos = _pos;
{
    private _r = _x;
    for "_d" from 0 to 315 step 45 do {
        private _p = [(_pos select 0) + (sin _d) * _r, (_pos select 1) + (cos _d) * _r, 0];
        private _diff = (getTerrainHeightASL _p) - _baseH;
        if (_diff > _hiDiff) then {
            _hiDiff = _diff;
            _hiPos = _p;
        };
    };
} forEach [200, 500];
private _hiText = "no high ground within 500 m";
if (_hiDiff > 10) then {
    _hiText = format ["highest ground %1 m above the NPC, %2", round _hiDiff, [_pos, _hiPos] call VN_fnc_dirText];
};
["HIGH GROUND: " + _hiText + "."] call _add;

// --- Weapons and kit --------------------------------------------------------
private _cur = currentWeapon _npc;
private _inMag = if (_cur == "") then { 0 } else { _npc ammo _cur };
private _compat = if (_cur == "") then { [] } else { compatibleMagazines _cur };
private _spareN = 0;
private _spareRounds = 0;
{
    _x params ["_mcls", "_mrounds"];
    if (_mcls in _compat) then {
        _spareN = _spareN + 1;
        _spareRounds = _spareRounds + _mrounds;
    };
} forEach (magazinesAmmo _npc);

[format ["WEAPONS: holding %1 (%2 rounds in the magazine, %3 spare magazines with %4 rounds). Primary %5, handgun %6, launcher %7.",
    [_cur] call _nameOf, _inMag, _spareN, _spareRounds,
    [primaryWeapon _npc] call _nameOf, [handgunWeapon _npc] call _nameOf, [secondaryWeapon _npc] call _nameOf]] call _add;

private _counts = createHashMap;
{
    private _n = [_x] call _itemName;
    _counts set [_n, (_counts getOrDefault [_n, 0]) + 1];
} forEach ((magazines _npc) + (assignedItems _npc) + (uniformItems _npc) + (vestItems _npc) + (backpackItems _npc));
private _invParts = [];
{ _invParts pushBack (_x + " x" + str (_counts get _x)); } forEach (keys _counts);
if (count _invParts == 0) then { _invParts = ["nothing"]; };
["INVENTORY: " + (((_invParts select [0, 20]) joinString ", ")) + "."] call _add;

// --- The player's kit (always sent, so the NPC knows what the player carries) --
private _plWeapons = [];
{
    if (_x != "") then { _plWeapons pushBack ([_x] call _nameOf); };
} forEach [primaryWeapon player, handgunWeapon player, secondaryWeapon player];
if (count _plWeapons == 0) then { _plWeapons = ["no weapons"]; };

private _plCounts = createHashMap;
{
    private _n = [_x] call _itemName;
    _plCounts set [_n, (_plCounts getOrDefault [_n, 0]) + 1];
} forEach ((magazines player) + (assignedItems player) + (uniformItems player) + (vestItems player) + (backpackItems player));
private _plParts = [];
{ _plParts pushBack (_x + " x" + str (_plCounts get _x)); } forEach (keys _plCounts);
if (count _plParts == 0) then { _plParts = ["nothing"]; };

["PLAYER INVENTORY: weapons " + (_plWeapons joinString ", ") + ". Carrying " + ((_plParts select [0, 25]) joinString ", ") + "."] call _add;

// --- The thing the player marked with the mark key (friendlies only) ----------
// A ground mark is a point only: grid and bearing, no object details.
if (_relation == "friendly" && {call VN_fnc_hasMark} && {VN_markedKind == "ground"}) then {
    private _gp = VN_markPos;
    ["MARKED: the player marked a point on the ground, " + ([_pos, _gp] call VN_fnc_dirText) + ", grid " + (mapGridPosition _gp) + ", altitude difference " + str (round ((_gp select 2) - (_pos select 2))) + " m."] call _add;
};
if (_relation == "friendly" && {call VN_fnc_hasMark} && {VN_markedKind != "ground"}) then {
    private _m = VN_marked;
    private _mp = getPosATL _m;
    private _mGrid = mapGridPosition _mp;
    private _mAlt = round ((_mp select 2) - (_pos select 2));
    private _mDir = [_pos, _mp] call VN_fnc_dirText;
    if (VN_markedKind == "man") then {
        private _mCover = if (count (lineIntersectsSurfaces [eyePos _npc, eyePos _m, _npc, _m, true, 1]) > 0) then { "behind cover" } else { "in the open" };
        private _mk = _npc knowsAbout _m;
        private _mKnown = if (_mk >= 2) then { "identified" } else { if (_mk >= 1) then { "spotted" } else { "not yet seen by you" } };
        private _mWeapon = primaryWeapon _m;
        private _mWeaponText = if (_mk < 1) then { "weapon unknown" } else {
            if (_mWeapon == "") then { "no primary weapon" } else {
                format ["primary weapon %1, %2 magazines, %3 rounds in the current magazine",
                    [_mWeapon] call _nameOf, count (magazines _m), _m ammo currentWeapon _m]
            }
        };
        private _mVeh = if (vehicle _m != _m) then {
            "in " + getText (configFile >> "CfgVehicles" >> typeOf (vehicle _m) >> "displayName")
        } else { "on foot" };
        [(format ["MARKED: the player marked %1, %2 by you, %3 from you, grid %4, altitude difference %5 m, %6, stance %7, %8, %9, health %10 percent.",
            VN_markedLabel, _mKnown,
            _mDir,
            _mGrid, _mAlt, _mWeaponText, stance _m, _mVeh, _mCover,
            round ((1 - damage _m) * 100)])] call _add;
    } else {
        // Vehicles and objects: no eye position, so cover is checked to the top of the object's centre.
        private _mCover = if (count (lineIntersectsSurfaces [eyePos _npc, (ATLToASL _mp) vectorAdd [0, 0, 1.5], _npc, _m, true, 1]) > 0) then { "behind cover" } else { "in the open" };
        if (VN_markedKind == "vehicle") then {
            // General line only: kind word and side. Name, crew, speed and damage go on MARKED DETAIL.
            [format ["MARKED: the player marked a %1 (%2), %3 from you, grid %4, altitude difference %5 m, %6.",
                [_m] call VN_fnc_vehicleKind, [side _m] call _sideClass,
                _mDir, _mGrid, _mAlt, _mCover]] call _add;
            private _mCrew = if (count crew _m == 0) then { "empty" } else { "crewed by " + str (count crew _m) };
            ["MARKED DETAIL: the marked vehicle is " + VN_markedLabel + ", " + _mCrew + ", speed " + str (round (speed _m)) + " km/h, damage " + str (round (damage _m * 100)) + " percent."] call _add;
        } else {
            [format ["MARKED: the player marked an object (%1), %2 from you, grid %3, altitude difference %4 m, %5.",
                VN_markedLabel, _mDir, _mGrid, _mAlt, _mCover]] call _add;
            ["MARKED DETAIL: the marked object is classed as " + ([_m] call VN_fnc_objectFamily) + "."] call _add;
            // The game's asset name for the object, for the NPC's reply only (prompts.py names it in plain English).
            // Always sent for an object mark (companion/context_slices.py ALWAYS_LABELS). "unknown" when none was found.
            if (VN_markedAsset == "") then {
                ["MARKED ASSET: unknown."] call _add;
            } else {
                ["MARKED ASSET: the marked object's asset name is " + VN_markedAsset + "."] call _add;
            };
        };
    };
};


// --- Everything around the thing the player marked (friendly only) ------------
// A large awareness radius around the T mark: men and vehicles near the mark are
// listed even when this NPC has not spotted them, so marking a spot tells the squad
// what is around it (for example every enemy in a group around a marked enemy).
if (_relation == "friendly" && {call VN_fnc_hasMark}) then {
    private _areaPos = if (VN_markedKind == "ground") then { VN_markPos } else { getPosATL VN_marked };
    private _areaNear = (nearestObjects [_areaPos, ["Man", "AllVehicles"], VN_markAwareRadius]) select {
        alive _x
        && {_x != _npc}
        && {_x != vehicle _npc}
        && {_x != player}
        && {VN_markedKind == "ground" || {_x != VN_marked}}
    };
    private _areaPairs = [];
    { _areaPairs pushBack [(_areaPos distance _x), _x]; } forEach _areaNear;
    _areaPairs = [_areaPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
    _areaNear = _areaPairs apply { _x select 1 };

    private _areaEnemies = 0;
    private _areaFriendlies = 0;
    private _areaCivs = 0;
    private _areaVehicles = 0;
    private _areaDetail = [];
    {
        [_x] call _see;
        if (_x isKindOf "AllVehicles") then {
            _areaVehicles = _areaVehicles + 1;
            if (count _areaDetail < 16) then {
                _areaDetail pushBack format ["MARKED AREA: %1 (%2), crew %3, %4 from you, %5 m from the mark, grid %6.",
                    [_x, "vehicle"] call VN_fnc_markName, [side _x] call _sideClass, count (crew _x),
                    [_pos, getPosATL _x] call VN_fnc_dirText, round (_areaPos distance _x), mapGridPosition _x];
            };
        } else {
            private _areaLabel = [_x, "man"] call VN_fnc_markName;
            if (_areaLabel == "Enemy") then { _areaEnemies = _areaEnemies + 1; } else {
                if (_areaLabel == "Civilian") then { _areaCivs = _areaCivs + 1; } else { _areaFriendlies = _areaFriendlies + 1; };
            };
            if (count _areaDetail < 16) then {
                _areaDetail pushBack format ["MARKED AREA: %1, %2 from you, %3 m from the mark, stance %4, grid %5.",
                    _areaLabel, [_pos, getPosATL _x] call VN_fnc_dirText, round (_areaPos distance _x),
                    stance _x, mapGridPosition _x];
            };
        };
    } forEach _areaNear;

    if (count _areaNear == 0) then {
        ["MARKED AREA: nothing else within " + str VN_markAwareRadius + " m of the marked thing."] call _add;
    } else {
        [format ["MARKED AREA: %1 enemies, %2 friendlies, %3 civilians and %4 vehicles within %5 m of the marked thing.",
            _areaEnemies, _areaFriendlies, _areaCivs, _areaVehicles, VN_markAwareRadius]] call _add;
        { [_x] call _add; } forEach _areaDetail;
    };
};

// --- Enemies this NPC knows about (nearest first) ---------------------------
private _pairs = [];
{
    if (alive _x && {_x != _npc}) then { _pairs pushBack [_npc distance _x, _x]; };
} forEach (_npc targets [true, 1500]);
_pairs = [_pairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;

private _enemyCount = 0;
{
    if (_enemyCount < 12) then {
        private _t = _x select 1;
        [_t] call _see;
        private _kn = _npc knowsAbout _t;
        private _known = if (_kn >= 2) then { "identified" } else { if (_kn >= 1) then { "spotted" } else { "heard, unsure" } };
        private _tp = getPosATL _t;
        private _extra = "";
        if (_kn < 1) then {
            // Only heard: a rough position, and no details the NPC could not see.
            _tp = _tp vectorAdd [(random 60) - 30, (random 60) - 30, 0];
        } else {
            if (vehicle _t != _t) then { _extra = _extra + ", in a vehicle" };
            if (_kn >= 2 && {primaryWeapon _t != ""}) then { _extra = _extra + ", armed with " + ([primaryWeapon _t] call _nameOf) };
            if (count (lineIntersectsSurfaces [eyePos _npc, eyePos _t, _npc, _t, true, 1]) > 0) then { _extra = _extra + ", behind cover" };
        };
        [format ["ENEMY: %1, %2, %3, grid %4, altitude difference %5 m%6.",
            [_t, [_t] call _kindOf] call VN_fnc_markName, _known,
            [_pos, _tp] call VN_fnc_dirText, mapGridPosition _tp,
            round ((_tp select 2) - (_pos select 2)), _extra]] call _add;
        _enemyCount = _enemyCount + 1;
    };
} forEach _pairs;
if (_enemyCount == 0) then { ["ENEMY: none known to you."] call _add; };

// --- Civilians this NPC has seen (nearest first) ------------------------------
private _civPairs = [];
{
    if (alive _x && {_x != _npc} && {side group _x == civilian} && {(_npc knowsAbout _x) > 0}) then {
        _civPairs pushBack [_npc distance _x, _x];
    };
} forEach (_npc nearEntities ["CAManBase", 300]);
_civPairs = [_civPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
private _civCount = 0;
{
    if (_civCount < 8) then {
        private _c = _x select 1;
        [_c] call _see;
        [format ["CIVILIANS: %1, %2, grid %3, stance %4.",
            [_c, "man"] call VN_fnc_markName,
            [_pos, getPosATL _c] call VN_fnc_dirText, mapGridPosition _c, stance _c]] call _add;
        _civCount = _civCount + 1;
    };
} forEach _civPairs;
if (_civCount == 0) then { ["CIVILIANS: none seen."] call _add; };

// --- Squad members -----------------------------------------------------------
private _mateCount = 0;
{
    if (_x != _npc && {alive _x} && {_mateCount < 10}) then {
        [_x] call _see;
        [format ["SQUAD: %1, %2, %3, health %4 percent.",
            name _x, rank _x, [_pos, getPosATL _x] call VN_fnc_dirText, round ((1 - damage _x) * 100)]] call _add;
        _mateCount = _mateCount + 1;
    };
} forEach (units _grp);
if (_mateCount == 0) then { ["SQUAD: you are alone."] call _add; };

// --- Vehicles nearby ---------------------------------------------------------
// Friendly and civilian vehicles are listed. Anything else (enemy, or a side the
// NPC cannot place) is listed only once this NPC knows about it, so an unseen
// enemy vehicle and its crew count never reach the report.
private _vehCount = 0;
private _grpSide = side _grp;
{
    private _open = ([_grpSide, side _x] call BIS_fnc_sideIsFriendly) || {side _x == civilian};
    if (_vehCount < 8 && {alive _x} && {_x != _veh} && {_open || {(_npc knowsAbout _x) > 0}}) then {
        [_x] call _see;
        [format ["VEHICLE: %1 (%2), crew %3, %4.",
            [_x, "vehicle"] call VN_fnc_markName, [side _x] call _sideClass, count (crew _x),
            [_pos, getPosATL _x] call VN_fnc_dirText]] call _add;
        _vehCount = _vehCount + 1;
    };
} forEach (_npc nearEntities [["LandVehicle", "Air", "Ship"], 500]);

// --- The player ------------------------------------------------------------
private _plWeapon = currentWeapon player;
private _plRounds = if (_plWeapon == "") then { 0 } else { player ammo _plWeapon };
private _plVeh = if (vehicle player != player) then { ", in a vehicle" } else { "" };
[format ["PLAYER: %1, %2, %3 from you, grid %4, health %5 percent, stance %6%7. Holding %8 with %9 rounds in the magazine.",
    name player, rank player, [_pos, getPosATL player] call VN_fnc_dirText, mapGridPosition player,
    round ((1 - damage player) * 100), stance player, _plVeh, [_plWeapon] call _nameOf, _plRounds]] call _add;

VN_contextDots = _seen;

private _text = _lines joinString (toString [10]);
if (count _text > 8000) then { _text = _text select [0, 8000]; };
_text
