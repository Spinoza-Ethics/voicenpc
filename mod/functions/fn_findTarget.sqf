/*
    VN_fnc_findTarget
    Returns the first AI unit in the player's group that has a radio item,
    or objNull if there is none.
*/

private _target = objNull;

{
    if (!isPlayer _x && alive _x && {"ItemRadio" in (assignedItems _x) || {"ItemRadio" in (items _x)}}) exitWith {
        _target = _x;
    };
} forEach (units group player);

_target
