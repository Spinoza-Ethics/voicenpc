/*
    VN_fnc_mark
    Mark key pressed (Shift+T by default). Places a new mark on what the player is
    looking at. Pressing the mark key again on the same thing (or the same ground
    spot) removes the mark instead of re-placing it. A mark stays until the next
    mark-key press that clears or replaces it, or "clear the marks"
    (VN_fnc_clearMark); there is no timeout.

    Clearing by T:
      - Same target: looking at the already marked object, or at the same ground spot
        (within VN_snapRadius), clears the mark.
      - Grace clear: a press while the player is within VN_clearRadius metres of the
        current mark, and aimed within VN_clearRadius metres of it, clears the mark.
        A press aimed elsewhere still places a new mark, even when the player stands
        next to the old one.

    Target, in order:
      1. The thing under the crosshair (cursorObject), if it is a valid target.
      2. Else the valid object nearest the crosshair RAY (the line from the camera
         through the crosshair's hit point), within VN_snapRadius of that hit point:
         a man, vehicle, building or terrain object.
      3. Else a ground mark at the hit point.

    Never marked: the player, other players, the player's own vehicle, and a dead
    vehicle (a dead man can be marked). A man or vehicle that dies after it is marked
    keeps its mark. There is no fallback to enemies further away: the crosshair decides.

    Stored: VN_marked (objNull for ground), VN_markPos, VN_markedKind ("man",
    "vehicle", "object" or "ground"), VN_markedLabel (classification, VN_fnc_markName),
    VN_markedAsset (objects only: the asset name, else ""; for the NPC's reply, see
    fn_buildContext MARKED ASSET), VN_markDrawColor. Men and vehicles are "revealed" to the squad so they show up
    in squadmates' reports. The mark is drawn until it is replaced or cleared (VN_fnc_drawMarks).
    A new mark also fills VN_areaDots with the men and vehicles in its awareness radius,
    drawn as green context dots (VN_fnc_drawContextDots).

    Colour (VN_markDrawColor), by side against the player's side: blue for the player's
    side, purple for civilians, red for any other side. Objects and ground marks: orange.
*/

// Crosshair hit point first: screenToWorld can fail while the camera is moving or the
// view is invalid. Falling back to the player's position keeps the mark key from erroring.
private _hitPos = screenToWorld [0.5, 0.5];
if (!(_hitPos isEqualType []) || {count _hitPos < 3} || {!((_hitPos select 0) isEqualType 0)} || {!((_hitPos select 1) isEqualType 0)} || {!((_hitPos select 2) isEqualType 0)}) then {
    _hitPos = getPosATL player;
};

// Grace clear: close to the current mark and aimed near it, the press removes the mark.
if (VN_markedKind != "") then {
    private _markAt = if (!isNull VN_marked) then { getPosATL VN_marked } else { VN_markPos };
    if (player distance2D _markAt <= VN_clearRadius && {_hitPos distance2D _markAt <= VN_clearRadius}) exitWith {
        call VN_fnc_clearMark;
        systemChat "voicenpc: mark cleared.";
    };
};

private _markable = {
    params ["_u"];
    !isNull _u
    && {!isPlayer _u}
    && {_u != player}
    && {_u != vehicle player}
    // Men inherit from AllVehicles in Arma, so the man check comes first: a dead man can be marked.
    && {!(_u isKindOf "AllVehicles") || {_u isKindOf "CAManBase"} || {alive _u}}
};

// Distance of an object's centre from the crosshair ray (camera -> hit point), in metres.
// Objects behind the camera are pushed away by their distance from the camera.
private _camPos = positionCameraToWorld [0, 0, 0];
private _rayDir = vectorNormalized (_hitPos vectorDiff _camPos);
private _offRay = {
    params ["_o"];
    private _rel = (getPosWorld _o) vectorDiff _camPos;
    private _along = _rel vectorDotProduct _rayDir;
    if (_along < 0) exitWith { 1000 + vectorMagnitude _rel };
    vectorMagnitude (_rel vectorDiff (_rayDir vectorMultiply _along))
};

private _target = objNull;
private _cursor = cursorObject;
if (!isNull _cursor && {[_cursor] call _markable}) then {
    _target = _cursor;
} else {
    private _near = (nearestObjects [_hitPos, ["Thing", "Man", "AllVehicles", "Building"], VN_snapRadius])
        + (nearestTerrainObjects [_hitPos, ["TREE", "SMALL TREE", "BUSH", "ROCK", "HOUSE", "WALL"], VN_snapRadius, false]);
    _near = _near select { !isNull _x && {[_x] call _markable} };
    if (count _near > 0) then {
        _near = [_near, [], { [_x] call _offRay }, "ASCEND"] call BIS_fnc_sortBy;
        _target = _near select 0;
    };
};

private _kind = "ground";
if (!isNull _target) then {
    _kind = if (_target isKindOf "CAManBase") then {
        "man"
    } else {
        if (_target isKindOf "AllVehicles") then { "vehicle" } else { "object" }
    };
};

// Toggle off: a second press on the same object, or the same ground spot, removes the mark.
private _sameTarget = false;
if (VN_markedKind != "") then {
    if (VN_markedKind == "ground" && {_kind == "ground"}) then {
        _sameTarget = _hitPos distance2D VN_markPos <= VN_snapRadius;
    } else {
        if (VN_markedKind != "ground" && {_kind != "ground"} && {_target == VN_marked}) then {
            _sameTarget = true;
        };
    };
};
if (_sameTarget) exitWith {
    call VN_fnc_clearMark;
    systemChat "voicenpc: mark cleared.";
};

private _pos = if (isNull _target) then { _hitPos } else { getPosATL _target };
// A squadmate (in the player's group) is labelled by name; everything else by classification.
private _label = if (_kind == "ground") then {
    "Marked point"
} else {
    if (_kind == "man" && {group _target == group player}) then { name _target } else { [_target, _kind] call VN_fnc_markName }
};

// The asset name of an object mark, for the NPC's reply only (never shown on the mark, see VN_fnc_markName).
// It is the class name when the object has one (typeOf), else the model file name without its folder
// and ".p3d" (getModelInfo). Terrain objects often have no class. "" when neither is known.
private _asset = "";
if (_kind == "object" && {!isNull _target}) then {
    _asset = typeOf _target;
    if (_asset == "") then {
        // getModelInfo returns [modelPath, ...]; the path uses backslashes (a3\...\bluntstone_01.p3d).
        private _info = getModelInfo _target;
        if (_info isEqualType [] && {count _info > 0} && {(_info select 0) isEqualType ""}) then {
            private _model = _info select 0;
            private _parts = _model splitString "\";
            if (count _parts > 0) then {
                _asset = _parts select (count _parts - 1);
                if (count _asset > 4 && {toLower (_asset select [count _asset - 4]) == ".p3d"}) then {
                    _asset = _asset select [0, count _asset - 4];
                };
            };
        };
    };
};

// Forget the old mark before storing the new one.
call VN_fnc_clearMark;
VN_marked = _target;
VN_markPos = _pos;
VN_markedKind = _kind;
VN_markedLabel = _label;
VN_markedAsset = _asset;
// Green dots over everything in the marked area, before the player even speaks.
VN_areaDots = [objNull] call VN_fnc_contextArea;

// Side colour, judged against the player's side (not BIS_fnc_sideIsFriendly: an
// independent side is red, not friendly-orange).
VN_markDrawColor = if (_kind == "ground" || {_kind == "object"}) then {
    [1, 0.5, 0, 1]
} else {
    if (side group _target == civilian) then {
        [0.6, 0.2, 0.9, 1]
    } else {
        if (side group _target == side group player) then { [0, 0.4, 1, 1] } else { [1, 0, 0, 1] }
    }
};

if (_kind == "man" || {_kind == "vehicle"}) then {
    private _listeners = (units group player) select { alive _x && {!isPlayer _x} };
    {
        if (!isPlayer _x && {alive _x} && {!(_x in _listeners)}
            && {[side group player, side group _x] call BIS_fnc_sideIsFriendly}) then {
            _listeners pushBack _x;
        };
    } forEach (player nearEntities ["CAManBase", 300]);
    { _x reveal [_target, 4]; } forEach _listeners;
};

if (_kind == "ground") then {
    systemChat format ["voicenpc: marked a point, grid %1.", mapGridPosition _pos];
} else {
    systemChat format ["voicenpc: marked %1, grid %2.", _label, mapGridPosition _pos];
};
