/*
    VN_fnc_buildContext
    Params: [npc, relation]. Returns a plain-text SITUATION report from the NPC's
    point of view: time, date and weather, its own state and position, terrain,
    its weapons and kit, the enemies it has spotted or heard, casualties, the thing
    the player marked, civilians it has seen, its squad, nearby vehicles, and the
    player. It is sent with every question so the reply can use real facts.

    Rules that keep it honest:
    - Enemies are listed only if the NPC knows about them (knowsAbout).
      Enemies it only heard get a rough position, not the true one.
    - Enemy vehicles, like enemy men, are listed (with crew count) only when
      the NPC knows about them.
    - MARKED AREA is the exception: when the player has a friendly T mark, men and
      vehicles within VN_markAwareRadius metres of the mark are listed even if this
      NPC has not spotted them, with a count line first (up to 16 details per report).
    - Every man and vehicle line carries side and faction. Empty, unknown and allied
      sides are not defaulted to "Enemy".
    - Every list that is capped starts with a count line and says how many are shown,
      so the NPC reports the real total instead of counting lines.
    - Men inside vehicles are counted once in the enemy/friendly/civilian total;
      vehicles are counted separately. A count note says so on the MARKED AREA block.
    - Casualties (dead men and wrecked vehicles) are listed separately so dead
      contacts do not disappear from the picture.
    - Directions are compass points plus a clock position, where 12 o'clock is
      the player's facing. Distances come from the NPC.
    - The text is capped at 12000 characters.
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

// True only for a real vehicle. In Arma, Man inherits from AllVehicles, so
// isKindOf "AllVehicles" is also true for soldiers and must never be used alone.
private _isVehicle = {
    params ["_o"];
    (_o isKindOf "LandVehicle") || {_o isKindOf "Air"} || {_o isKindOf "Ship"}
};

private _sidePlayer = side group player;
private _pos = getPosATL _npc;
private _grp = group _npc;

// Readable side name for a side value (west, east, ...).
private _sideName = {
    params ["_s"];
    if (_s == west) exitWith { "West (BLUFOR)" };
    if (_s == east) exitWith { "East (OPFOR)" };
    if (_s == resistance) exitWith { "Independent (INDFOR)" };
    if (_s == civilian) exitWith { "Civilian" };
    if (_s == sideEmpty) exitWith { "Empty" };
    if (_s == sideUnknown) exitWith { "Unknown side" };
    if (_s == sideLogic) exitWith { "Logic" };
    if (_s == sideEnemy) exitWith { "Enemy" };
    "Other side"
};

// Relationship to the player: Civilian, Friendly (same or allied side), Enemy, or Unknown.
// Empty, unknown and logic sides are never treated as enemy.
private _sideClass = {
    params ["_s"];
    if (_s == civilian) exitWith { "Civilian" };
    if (_s == sideEmpty || {_s == sideUnknown} || {_s == sideLogic}) exitWith { "Unknown" };
    if ([_sidePlayer, _s] call BIS_fnc_sideIsFriendly) exitWith { "Friendly" };
    "Enemy"
};

// Faction display name, falling back to the faction class, then "unknown".
private _factionText = {
    params ["_f"];
    if (_f == "") exitWith { "unknown" };
    private _n = getText (configFile >> "CfgFactionClasses" >> _f >> "displayName");
    if (_n == "") then { _n = _f; };
    _n
};

// "side West (BLUFOR), faction BLU_F" for a unit or vehicle.
private _sideFaction = {
    params ["_u"];
    format ["side %1, faction %2", [side _u] call _sideName, [faction _u] call _factionText]
};

private _nameOf = {
    params ["_c"];
    if (_c == "") exitWith { "none" };
    private _n = getText (configFile >> "CfgWeapons" >> _c >> "displayName");
    if (_n == "") then { _n = _c; };
    _n
};

private _itemName = {
    params ["_c"];
    private _n = getText (configFile >> "CfgMagazines" >> _c >> "displayName");
    if (_n == "") then { _n = getText (configFile >> "CfgWeapons" >> _c >> "displayName"); };
    if (_n == "") then { _n = _c; };
    _n
};

// The weapon a unit is holding, with loaded rounds and its other carried weapons.
// Returns "dead" or "no weapon" when that is the honest answer.
private _weaponText = {
    params ["_u"];
    if (!alive _u) exitWith { "dead" };
    private _cw = currentWeapon _u;
    if (_cw == "") exitWith { "no weapon" };
    private _compat = compatibleMagazines _cw;
    private _spareN = 0;
    private _spareR = 0;
    {
        _x params ["_mcls", "_mrounds"];
        if (_mcls in _compat) then {
            _spareN = _spareN + 1;
            _spareR = _spareR + _mrounds;
        };
    } forEach (magazinesAmmo _u);
    private _parts = [format ["%1 with %2 rounds in the magazine", [_cw] call _nameOf, _u ammo _cw]];
    if (_spareN > 0) then { _parts pushBack format ["%1 spare magazines with %2 rounds", _spareN, _spareR]; };
    private _other = [];
    private _prim = primaryWeapon _u;
    private _hand = handgunWeapon _u;
    private _sec = secondaryWeapon _u;
    if (_prim != "" && {_prim != _cw}) then { _other pushBack ("primary " + ([_prim] call _nameOf)); };
    if (_hand != "") then { _other pushBack ("handgun " + ([_hand] call _nameOf)); };
    if (_sec != "") then { _other pushBack ("launcher " + ([_sec] call _nameOf)); };
    if (count _other > 0) then { _parts pushBack (_other joinString ", "); };
    _parts joinString ", "
};

// Crew and ownership of a vehicle: count, friendly names (own squad only) and owner.
private _crewText = {
    params ["_v"];
    private _cr = crew _v;
    if (count _cr == 0) exitWith { "crew 0 (empty, no one inside), owner none" };
    private _ownSquad = false;
    private _friendlyNames = [];
    private _friendlyN = 0;
    private _civN = 0;
    private _enemyN = 0;
    {
        private _u = _x;
        if (_u in (units group player)) then { _ownSquad = true; };
        private _cl = [side _u] call _sideClass;
        if (_cl == "Friendly") then {
            _friendlyN = _friendlyN + 1;
            _friendlyNames pushBack name _u;
        } else {
            if (_cl == "Civilian") then { _civN = _civN + 1; } else { _enemyN = _enemyN + 1; };
        };
    } forEach _cr;
    private _owner = if (_ownSquad) then { "player's squad" } else {
        if (_enemyN > 0) then { "enemy" } else { if (_civN > 0) then { "civilian" } else { "friendly force" } }
    };
    private _who = if (_ownSquad && {count _friendlyNames > 0}) then {
        " (" + (_friendlyNames joinString ", ") + ")"
    } else {
        if (_enemyN > 0) then { " (" + str _enemyN + " enemy)" } else {
            if (_civN > 0) then { " (" + str _civN + " civilian)" } else { "" }
        }
    };
    format ["crew %1%2, owner %3", count _cr, _who, _owner]
};

// --- Key for the reader ---------------------------------------------------
["NAME: " + name _npc] call _add;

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
private _visText = if (fog > 0.7 || {rain > 0.7}) then { "very poor" } else {
    if (fog > 0.4 || {rain > 0.4}) then { "poor" } else {
        if (overcast > 0.7) then { "moderate" } else { "good" }
    }
};
private _date = date;
private _timeLine = format ["TIME: %1:%2 (%3). Date day %4, month %5, year %6. Overcast %7 percent, rain %8 percent, fog %9 percent.",
    _hhText, _mmText, _daypart, _date select 2, _date select 1, _date select 0,
    round (overcast * 100), round (rain * 100), round (fog * 100)];
_timeLine = _timeLine + format [" Temperature %1 C, humidity %2 percent, gusts %3 percent, lightnings %4 percent.",
    round ((ambientTemperature) select 0), round (humidity * 100), round (gusts * 100), round (lightnings * 100)];
_timeLine = _timeLine + format [" Wind %1 m/s from %2 degrees. Visibility %3.",
    round (vectorMagnitude wind), round _windFrom, _visText];
[_timeLine] call _add;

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
private _youLine = format ["YOU: your name is %1. Rank %2, %3, %4%5. Squad callsign %6 is the group name, not your name. Health %7 percent, stance %8, behaviour %9.",
    name _npc, rank _npc, getText (configFile >> "CfgVehicles" >> typeOf _npc >> "displayName"),
    _relText, _leaderText, _callsign, round ((1 - damage _npc) * 100), stance _npc, behaviour _npc];
_youLine = _youLine + format [" %1. Suppression %2 percent, fatigue %3 percent, life state %4, worst wound %5.",
    _where, round ((getSuppression _npc) * 100), round ((getFatigue _npc) * 100), lifeState _npc, _worstHit];
[_youLine] call _add;
[format ["YOU SIDE: %1.", [_npc] call _sideFaction]] call _add;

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
private _locsAll = nearestLocations [_pos, ["NameCity", "NameCityCapital", "NameVillage", "NameLocal", "Hill", "NameMarine"], 3000];
_locsAll = [_locsAll, [], { _pos distance (locationPosition _x) }, "ASCEND"] call BIS_fnc_sortBy;
private _locParts = [];
{
    if (count _locParts < 3) then {
        _locParts pushBack format ["%1 %2", text _x, [_pos, locationPosition _x] call VN_fnc_dirText];
    };
} forEach _locsAll;
private _locText = if (count _locParts == 0) then { "no named place within 3 km" } else { _locParts joinString ", " };

private _cover = nearestTerrainObjects [_pos, ["TREE", "BUSH", "ROCK", "HOUSE", "WALL", "FENCE"], 50, false];
private _coverText = if (count _cover >= 15) then { "dense cover" } else { if (count _cover >= 5) then { "light cover" } else { "open ground" } };
private _roof = lineIntersectsSurfaces [
    ATLToASL [_pos select 0, _pos select 1, (_pos select 2) + 1.5],
    ATLToASL [_pos select 0, _pos select 1, (_pos select 2) + 25],
    _npc, objNull, true, 1
];
private _shelter = if (count _roof > 0) then { "roof overhead (inside or under cover)" } else { "open sky" };

private _waterDepthText = "";
if (surfaceIsWater _pos) then {
    _waterDepthText = ", standing in water about " + str (round (abs (getTerrainHeightASL _pos))) + " m deep";
};

private _surf = surfaceType _pos;
if (_surf == "") then { _surf = "unknown"; } else {
    if ((_surf select [0, 1]) == "#") then { _surf = _surf select [1]; };
};
private _surfZ = (((surfaceNormal _pos) select 2) max (-1)) min 1;
private _slopeDeg = round (acos _surfZ);

private _blds = nearestTerrainObjects [_pos, ["HOUSE", "CHURCH", "CHAPEL", "FUELSTATION", "HOSPITAL", "LIGHTHOUSE", "POWERPLANT", "WATERTOWER", "BUNKER", "FORTRESS", "VIEWTOWER", "CASTLE"], 150, false];
private _bldText = "none within 150 m";
if (count _blds > 0) then {
    _bldText = str (count _blds) + " within 150 m, nearest " + ([_pos, getPosATL (_blds select 0)] call VN_fnc_dirText);
};

private _roads = _pos nearRoads 150;
private _roadText = "none within 150 m";
if (count _roads > 0) then {
    private _road = _roads select 0;
    _roadText = [_pos, getPosATL _road] call VN_fnc_dirText;
    if ((_pos distance2D (getPosATL _road)) <= 50) then { _roadText = _roadText + " (on or next to a road)"; };
};

private _posLine = format ["POSITION: grid %1, altitude %2 m above sea level, %3 m above ground, facing %4 degrees. %5, %6%7.",
    mapGridPosition _npc, _alt, _agl, round (getDir _npc), _coverText, _shelter, _waterDepthText];
_posLine = _posLine + format [" Surface %1, slope %2 degrees. Nearest named places: %3. Buildings and structures within 150 m: %4. Nearest road: %5.",
    _surf, _slopeDeg, _locText, _bldText, _roadText];
[_posLine] call _add;

// --- High ground and low ground, in 8 directions ----------------------------
private _baseH = getTerrainHeightASL _pos;
private _hiDiff = 0;
private _hiPos = _pos;
private _loDiff = 0;
private _loPos = _pos;
{
    private _r = _x;
    for "_d" from 0 to 315 step 45 do {
        private _p = [(_pos select 0) + (sin _d) * _r, (_pos select 1) + (cos _d) * _r, 0];
        private _diff = (getTerrainHeightASL _p) - _baseH;
        if (_diff > _hiDiff) then {
            _hiDiff = _diff;
            _hiPos = _p;
        };
        if (_diff < _loDiff) then {
            _loDiff = _diff;
            _loPos = _p;
        };
    };
} forEach [100, 200, 350, 500];
private _hiText = "no high ground within 500 m";
if (_hiDiff > 10) then {
    _hiText = format ["highest ground %1 m above the NPC, %2", round _hiDiff, [_pos, _hiPos] call VN_fnc_dirText];
};
private _loText = "no lower ground within 500 m";
if (_loDiff < -10) then {
    _loText = format ["lowest ground %1 m below the NPC, %2", round (-_loDiff), [_pos, _loPos] call VN_fnc_dirText];
};
["HIGH GROUND: " + _hiText + ". LOW GROUND: " + _loText + "."] call _add;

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
        private _mWeaponText = if (_mk < 1) then { "weapon unknown" } else { [_m] call _weaponText };
        private _mVeh = if (vehicle _m != _m) then {
            "in a " + ([vehicle _m] call VN_fnc_vehicleKind)
        } else { "on foot" };
        // The marked man's own label carries the side classification, or a squadmate's name.
        private _mRel = if (group _m == group player) then { "your squadmate" } else { [side _m] call _sideClass };
        private _mText = format ["MARKED: the player marked %1 (%2), %3 by you, %4 from you, grid %5, altitude difference %6 m.",
            VN_markedLabel, _mRel, _mKnown, _mDir, _mGrid, _mAlt];
        _mText = _mText + format [" %1, stance %2, %3, %4, health %5 percent.",
            _mWeaponText, stance _m, _mVeh, _mCover, round ((1 - damage _m) * 100)];
        [_mText] call _add;
    } else {
        // Vehicles and objects: no eye position, so cover is checked to the top of the object's centre.
        private _mCover = if (count (lineIntersectsSurfaces [eyePos _npc, (ATLToASL _mp) vectorAdd [0, 0, 1.5], _npc, _m, true, 1]) > 0) then { "behind cover" } else { "in the open" };
        if (VN_markedKind == "vehicle") then {
            // General line only: kind word and side. Name, crew, speed and damage go on MARKED DETAIL.
            private _mSideCls = [side _m] call _sideClass;
            private _mSideTx = [side _m] call _sideName;
            private _mFacTx = [faction _m] call _factionText;
            [format ["MARKED: the player marked a %1 (%2), %3 from you, grid %4, altitude difference %5 m, %6. Side %7, faction %8.",
                [_m] call VN_fnc_vehicleKind, _mSideCls,
                _mDir, _mGrid, _mAlt, _mCover, _mSideTx, _mFacTx]] call _add;
            private _mCrew = [_m] call _crewText;
            ["MARKED DETAIL: the marked vehicle is " + VN_markedLabel + ", " + _mCrew + ", speed " + str (round (speed _m)) + " km/h, damage " + str (round (damage _m * 100)) + " percent, " + ([_m] call _sideFaction) + "."] call _add;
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
        && {_x isKindOf "CAManBase" || {[_x] call _isVehicle}}
    };
    private _areaPairs = [];
    { _areaPairs pushBack [(_areaPos distance _x), _x]; } forEach _areaNear;
    _areaPairs = [_areaPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
    _areaNear = _areaPairs apply { _x select 1 };

    private _areaEnemies = 0;
    private _areaFriendlies = 0;
    private _areaCivs = 0;
    private _areaVehicles = 0;
    private _areaCrew = 0;
    private _areaDetail = [];
    {
        [_x] call _see;
        private _ax = _x;
        // Men are checked first: in Arma, Man inherits from AllVehicles.
        if ([_ax] call _isVehicle) then {
            _areaVehicles = _areaVehicles + 1;
            if (count _areaDetail < 16) then {
                private _vhLine = format ["MARKED AREA: %1 (vehicle, %2), %3, %4 from you, %5 m from the mark, grid %6.",
                    [_ax, "vehicle"] call VN_fnc_markName, [side _ax] call _sideClass,
                    [_ax] call _crewText, [_pos, getPosATL _ax] call VN_fnc_dirText,
                    round (_areaPos distance _ax), mapGridPosition _ax];
                _vhLine = _vhLine + format [" %1, damage %2 percent, speed %3 km/h.",
                    [_ax] call _sideFaction, round (damage _ax * 100), round (speed _ax)];
                _areaDetail pushBack _vhLine;
            };
        } else {
            private _areaLabel = [side _ax] call _sideClass;
            if (_areaLabel == "Enemy") then { _areaEnemies = _areaEnemies + 1; } else {
                if (_areaLabel == "Civilian") then { _areaCivs = _areaCivs + 1; } else {
                    if (_areaLabel == "Friendly") then { _areaFriendlies = _areaFriendlies + 1; };
                };
            };
            private _inVeh = vehicle _ax != _ax;
            if (_inVeh) then { _areaCrew = _areaCrew + 1; };
            if (count _areaDetail < 16) then {
                private _vehNote = if (_inVeh) then {
                    "crew member in a " + ([vehicle _ax] call VN_fnc_vehicleKind) + " (already counted in the men total, not extra)"
                } else { "on foot" };
                _areaDetail pushBack format ["MARKED AREA: %1, %2 from you, %3 m from the mark, grid %4, stance %5, %6, %7, weapon %8.",
                    _areaLabel, [_pos, getPosATL _ax] call VN_fnc_dirText, round (_areaPos distance _ax),
                    mapGridPosition _ax, stance _ax, [_ax] call _sideFaction, _vehNote, [_ax] call _weaponText];
            };
        };
    } forEach _areaNear;

    if (count _areaNear == 0) then {
        ["MARKED AREA: nothing else within " + str VN_markAwareRadius + " m of the marked thing."] call _add;
    } else {
        [format ["MARKED AREA: %1 enemies, %2 friendlies, %3 civilians and %4 vehicles within %5 m of the marked thing.",
            _areaEnemies, _areaFriendlies, _areaCivs, _areaVehicles, VN_markAwareRadius]] call _add;
        ["MARKED AREA: Count rule: men inside vehicles are counted once in the enemy, friendly and civilian totals above; vehicles are counted separately. Never add crew to the men counts again. " + (str _areaCrew) + " of the men counted above are crew inside vehicles; use the vehicle crew counts for how many are inside, never add them to the men totals."] call _add;
        { [_x] call _add; } forEach _areaDetail;
        if (count _areaNear > 16) then {
            [format ["MARKED AREA: %1 more entities within %2 m are not listed below (%3 of %4 shown). The count line above is the real total; do not assume the listed ones are all of them.",
                (count _areaNear) - 16, VN_markAwareRadius, 16, count _areaNear]] call _add;
        };
    };
};

// --- Enemies this NPC knows about (nearest first) ---------------------------
private _pairs = [];
{
    if (alive _x && {_x != _npc}) then { _pairs pushBack [_npc distance _x, _x]; };
} forEach (_npc targets [true, 1500]);
_pairs = [_pairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;

private _enemyMenObjs = [];
private _enemyVehObjs = [];
{
    private _et = _x select 1;
    if ([_et] call _isVehicle) then {
        _enemyVehObjs pushBackUnique _et;
        { if (alive _x) then { _enemyMenObjs pushBackUnique _x; }; } forEach (crew _et);
    } else {
        _enemyMenObjs pushBackUnique _et;
    };
} forEach _pairs;
private _enemyMen = count _enemyMenObjs;
private _enemyVeh = count _enemyVehObjs;
private _enemyCrew = 0;
{ if (vehicle _x != _x) then { _enemyCrew = _enemyCrew + 1; }; } forEach _enemyMenObjs;

// One line per contact: a vehicle and its crew are one contact, not a vehicle plus extra men.
private _enemyContacts = [];
{
    private _t = _x select 1;
    if (!(_t in _enemyContacts)) then {
        private _vehOf = if ([_t] call _isVehicle) then { objNull } else { vehicle _t };
        if (isNull _vehOf || {_vehOf == _t} || {!(_vehOf in _enemyVehObjs)}) then {
            _enemyContacts pushBack _t;
        };
    };
} forEach _pairs;

if (_enemyMen + _enemyVeh == 0) then {
    ["ENEMY: none known to you within 1500 m. That means none spotted or heard, not that none exist."] call _add;
} else {
    private _enemyTotal = _enemyMen + _enemyVeh;
    private _enemyShow = 12 min (count _enemyContacts);
    [format ["ENEMY: %1 known to you within 1500 m (%2 men including %3 crew inside vehicles, %4 vehicles; crew are in the men count, vehicles are separate). Nearest %5 listed below.",
        _enemyTotal, _enemyMen, _enemyCrew, _enemyVeh, _enemyShow]] call _add;
    private _enemyCount = 0;
    {
        if (_enemyCount < 12) then {
            private _t = _x;
            [_t] call _see;
            private _kn = _npc knowsAbout _t;
            private _known = if (_kn >= 2) then { "identified" } else { if (_kn >= 1) then { "spotted" } else { "heard, unsure" } };
            private _tp = getPosATL _t;
            private _extra = "";
            if (_kn < 1) then {
                // Only heard: a rough position, and no details the NPC could not see.
                _tp = _tp vectorAdd [(random 60) - 30, (random 60) - 30, 0];
                _extra = ", heard only, details unknown, weapon unknown";
            } else {
                _extra = _extra + ", " + ([_t] call _sideFaction);
                if ([_t] call _isVehicle) then {
                    _extra = _extra + ", vehicle " + ([_t, "vehicle"] call VN_fnc_markName) + ", crew " + str (count (crew _t));
                } else {
                    if (vehicle _t != _t) then { _extra = _extra + ", riding in a " + ([vehicle _t] call VN_fnc_vehicleKind); };
                    if (_kn >= 2) then { _extra = _extra + ", weapon " + ([_t] call _weaponText); } else { _extra = _extra + ", weapon not identified"; };
                };
                if (count (lineIntersectsSurfaces [eyePos _npc, eyePos _t, _npc, _t, true, 1]) > 0) then { _extra = _extra + ", behind cover"; };
                if (speed _t > 1) then { _extra = _extra + ", moving"; } else { _extra = _extra + ", stationary"; };
                if (_kn >= 2) then { _extra = _extra + ", health " + str (round ((1 - damage _t) * 100)) + " percent"; };
            };
            [format ["ENEMY: %1 (%2), %3, grid %4, altitude difference %5 m%6.",
                [_t, [_t] call _kindOf] call VN_fnc_markName, _known,
                [_pos, _tp] call VN_fnc_dirText, mapGridPosition _tp,
                round ((_tp select 2) - (_pos select 2)), _extra]] call _add;
            _enemyCount = _enemyCount + 1;
        };
    } forEach _enemyContacts;
};

// --- Civilians this NPC has seen (nearest first) ------------------------------
private _civPairs = [];
{
    if (alive _x && {_x != _npc} && {side group _x == civilian} && {(_npc knowsAbout _x) > 0}) then {
        _civPairs pushBack [_npc distance _x, _x];
    };
} forEach (_npc nearEntities ["CAManBase", 300]);
_civPairs = [_civPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
if (count _civPairs == 0) then {
    ["CIVILIANS: none seen within 300 m."] call _add;
} else {
    private _civTotal = count _civPairs;
    private _civShow = 8 min _civTotal;
    [format ["CIVILIANS: %1 seen within 300 m (nearest %2 listed below).", _civTotal, _civShow]] call _add;
    private _civCount = 0;
    {
        if (_civCount < 8) then {
            private _c = _x select 1;
            [_c] call _see;
            private _cInVeh = vehicle _c != _c;
            private _cVehNote = if (_cInVeh) then { "in a " + ([vehicle _c] call VN_fnc_vehicleKind) } else { "on foot" };
            [format ["CIVILIANS: %1, %2 from you, grid %3, stance %4, %5, %6, weapon %7, health %8 percent.",
                [_c, "man"] call VN_fnc_markName,
                [_pos, getPosATL _c] call VN_fnc_dirText, mapGridPosition _c, stance _c,
                [_c] call _sideFaction, _cVehNote, [_c] call _weaponText, round ((1 - damage _c) * 100)]] call _add;
            _civCount = _civCount + 1;
        };
    } forEach _civPairs;
};

// --- Squad members -----------------------------------------------------------
private _mates = (units _grp) select { _x != _npc && {alive _x} };
if (count _mates == 0) then {
    ["SQUAD: you are alone."] call _add;
} else {
    private _mateShow = 10 min (count _mates);
    [format ["SQUAD: %1 other squadmates alive; nearest %2 listed below. Each line includes their weapon.", count _mates, _mateShow]] call _add;
    private _mateCount = 0;
    {
        if (_mateCount < 10) then {
            private _sm = _x;
            [_sm] call _see;
            private _smInVeh = vehicle _sm != _sm;
            private _smVeh = if (_smInVeh) then { "in a " + ([vehicle _sm] call VN_fnc_vehicleKind) } else { "on foot" };
            [format ["SQUAD: %1, %2, %3, health %4 percent, stance %5, %6, grid %7, weapon %8.",
                name _sm, rank _sm, [_pos, getPosATL _sm] call VN_fnc_dirText,
                round ((1 - damage _sm) * 100), stance _sm, _smVeh, mapGridPosition _sm, [_sm] call _weaponText]] call _add;
            _mateCount = _mateCount + 1;
        };
    } forEach _mates;
};

// --- Vehicles nearby ---------------------------------------------------------
// Friendly and civilian vehicles are listed. Anything else (enemy, or a side the
// NPC cannot place) is listed only once this NPC knows about it, so an unseen
// enemy vehicle and its crew count never reach the report.
private _vehPairs = [];
private _grpSide = side _grp;
{
    private _open = ([_grpSide, side _x] call BIS_fnc_sideIsFriendly) || {side _x == civilian};
    if (alive _x && {_x != _veh} && {_open || {(_npc knowsAbout _x) > 0}}) then {
        _vehPairs pushBack [_npc distance _x, _x];
    };
} forEach (_npc nearEntities [["LandVehicle", "Air", "Ship"], 500]);
_vehPairs = [_vehPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
if (count _vehPairs == 0) then {
    ["VEHICLE: none within 500 m."] call _add;
} else {
    private _vehTotal = count _vehPairs;
    private _vehShow = 8 min _vehTotal;
    [format ["VEHICLE: %1 within 500 m (nearest %2 listed below). Each line states owner, crew and side.", _vehTotal, _vehShow]] call _add;
    private _vehCount = 0;
    {
        if (_vehCount < 8) then {
            private _v = _x select 1;
            [_v] call _see;
            private _vLine = format ["VEHICLE: %1 (%2), crew %3, %4.",
                [_v, "vehicle"] call VN_fnc_markName, [side _v] call _sideClass, count (crew _v),
                [_pos, getPosATL _v] call VN_fnc_dirText];
            _vLine = _vLine + format [" %1, %2, damage %3 percent, speed %4 km/h.",
                [_v] call _sideFaction, [_v] call _crewText, round (damage _v * 100), round (speed _v)];
            [_vLine] call _add;
            _vehCount = _vehCount + 1;
        };
    } forEach _vehPairs;
};

// --- The player ------------------------------------------------------------
private _plVehText = "on foot";
if (vehicle player != player) then { _plVehText = "in a " + ([vehicle player] call VN_fnc_vehicleKind); };
private _plLine = format ["PLAYER: %1, %2, %3 from you, grid %4, health %5 percent, stance %6, %7.",
    name player, rank player, [_pos, getPosATL player] call VN_fnc_dirText, mapGridPosition player,
    round ((1 - damage player) * 100), stance player, _plVehText];
_plLine = _plLine + format [" Holding %1. %2.", [player] call _weaponText, [player] call _sideFaction];
[_plLine] call _add;

// --- Casualties: dead men and wrecked vehicles near the NPC ------------------
private _deadPairs = [];
{
    if (!alive _x && {_x != _npc} && {_x != player} && {_x != vehicle player} && {_x != vehicle _npc}
        && {_x isKindOf "CAManBase" || {[_x] call _isVehicle}}) then {
        _deadPairs pushBack [_npc distance _x, _x];
    };
} forEach (nearestObjects [_pos, ["Man", "AllVehicles"], 500]);
_deadPairs = [_deadPairs, [], { _x select 0 }, "ASCEND"] call BIS_fnc_sortBy;
if (count _deadPairs == 0) then {
    ["CASUALTIES: none within 500 m."] call _add;
} else {
    private _deadTotal = count _deadPairs;
    private _deadShow = 8 min _deadTotal;
    [format ["CASUALTIES: %1 dead bodies or wrecks within 500 m (nearest %2 listed below). Dead contacts are not in the ENEMY list.", _deadTotal, _deadShow]] call _add;
    private _deadCount = 0;
    {
        if (_deadCount < 8) then {
            private _d = _x select 1;
            private _dDir = [_pos, getPosATL _d] call VN_fnc_dirText;
            private _dLine = "";
            if ([_d] call _isVehicle) then {
                _dLine = format ["CASUALTIES: destroyed %1 (%2), %3 from you, grid %4, damage %5 percent.",
                    [_d, "vehicle"] call VN_fnc_markName, [side _d] call _sideClass, _dDir, mapGridPosition _d, round (damage _d * 100)];
            } else {
                private _dName = if (_d in (units group player)) then { " " + name _d } else { "" };
                _dLine = format ["CASUALTIES: dead %1 soldier%2, %3 from you, grid %4, stance %5.",
                    [side _d] call _sideClass, _dName, _dDir, mapGridPosition _d, stance _d];
            };
            [_dLine] call _add;
            _deadCount = _deadCount + 1;
        };
    } forEach _deadPairs;
};

VN_contextDots = _seen;

private _text = _lines joinString (toString [10]);
if (count _text > 12000) then { _text = _text select [0, 12000]; };
_text