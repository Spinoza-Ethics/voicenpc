/*
    VN_fnc_markShare
    Params: [pos, n, label]. Sends a new voice mark to the squad and to nearby players.
    Called by VN_fnc_markAi after the mark is made on this player's side.

    Recipients: every other living human player in the player's group, and every other
    living human player within VN_shareRadius metres (300) of the mark point. AI units
    are not sent to: they are not players. Single player has nobody to send to.

    Details sent (one line, for the receiver's chat): the mark number, the label if any,
    the grid, the nearest named place within 1 km, the height above sea level, and whether
    the point is built-up, wooded or open.

    Each recipient runs VN_fnc_markReceive (remoteExec; the function is listed in
    CfgRemoteExec in mod/config.cpp). Nothing is sent when there is no recipient.
*/

params ["_pos", "_n", ["_label", ""]];

if (isNil "VN_shareRadius") then { VN_shareRadius = 300; };

private _recipients = allPlayers select {
    _x != player
    && {alive _x}
    && {(group _x == group player) || {_x distance2D _pos <= VN_shareRadius}}
};
if (count _recipients == 0) exitWith {};

private _parts = [];
if (_label != "") then { _parts pushBack _label; };
_parts pushBack format ["grid %1", mapGridPosition _pos];

private _loc = nearestLocation [_pos, ""];
if (!isNull _loc && {(locationPosition _loc) distance2D _pos < 1000}) then {
    private _name = text _loc;
    if (_name != "") then {
        _parts pushBack format ["near %1 (%2 m)", _name, round ((locationPosition _loc) distance2D _pos)];
    };
};

_parts pushBack format ["%1 m ASL", round (getTerrainHeightASL _pos)];

private _terrain = if (count (nearestObjects [_pos, ["House", "Building"], 25]) > 0) then {
    "built-up"
} else {
    if (count (nearestTerrainObjects [_pos, ["TREE", "SMALL TREE", "BUSH"], 20, false]) >= 5) then { "wooded" } else { "open" }
};
_parts pushBack _terrain;

[name player, _n, _parts joinString ", ", _pos] remoteExec ["VN_fnc_markReceive", _recipients];
