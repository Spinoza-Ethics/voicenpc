/*
    VN_fnc_relation
    Param: unit. Returns "civilian", "friendly" or "enemy" from the player's
    point of view. Civilians are checked first, so a civilian is never treated
    as an enemy.
*/

params ["_unit"];

if (side _unit == civilian) exitWith { "civilian" };
if ([side group player, side group _unit] call BIS_fnc_sideIsFriendly) exitWith { "friendly" };
"enemy"
