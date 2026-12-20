/*
    VN_fnc_markRef
    Params: [ref]. Places a voice map mark on the target the NPC named in its reply
    (the companion's "[MARK:<ref>]" tag, see companion/mark_refs.py). The ref is looked
    up in VN_markRefs, the table VN_fnc_buildContext wrote when the report was made.
    Each entry is [object, position at build time, isGroundPoint].

    Refuses (returns a short line for the NPC to say) when:
      - the ref is not in the table                          "I can't find that one."
      - the man, vehicle or object it names is dead or gone  "That one is gone."
    A ground mark (isGroundPoint) is a point and is always placed at its stored position.
    A unit or vehicle is marked where it is now, so a moving target is marked correctly.

    Returns "" on success, or the refusal. The marker work is done by VN_fnc_markAi,
    so the 20-marker cap applies here too.
*/

params ["_ref"];

if (!(_ref in keys VN_markRefs)) exitWith { "I can't find that one." };

private _entry = VN_markRefs get _ref;
_entry params ["_obj", "_snapPos", "_ground"];

private _pos = _snapPos;
private _gone = false;
if (!_ground) then {
    if (isNull _obj) then {
        _gone = true;
    } else {
        if (_obj isKindOf "AllVehicles" && {!alive _obj}) then {
            _gone = true;
        } else {
            _pos = getPosATL _obj;
        };
    };
};
if (_gone) exitWith { "That one is gone." };

[objNull, "mark_at", _pos] call VN_fnc_markAi
