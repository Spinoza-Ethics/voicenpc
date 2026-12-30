/*
    VN_fnc_syncConfig
    Spawned once from VN_fnc_init and runs forever. Every 10 s it asks the
    companion for the talk key, talk range and mark key, so a key changed when
    the companion starts takes effect without restarting Arma. If the companion
    is not running, the reply is an error string and the current values stay.

    The companion answers [talkDik, "talk key name", rangeM, markDik, "mark key name", markShift].
    markShift is 1 when the mark key needs Shift held (Shift+T), 0 when it works alone.
*/

while {true} do {
    private _raw = "vocal_bridge" callExtension "config";
    if ((_raw select [0, 1]) == "[") then {
        private _parsed = parseSimpleArray _raw;
        _parsed params [["_dik", 58], ["_name", "Caps Lock"], ["_range", 20], ["_markDik", 20], ["_markName", "Shift+T"], ["_markShift", 1]];
        // _range is sent for protocol compatibility; the mod no longer picks a talk target by range.
        if (_dik isEqualType 0 && {_dik != (VN_pttKeys select 0)}) then {
            VN_pttKeys = [_dik];
            ["Voicenpc", format ["Talk key is now %1.", _name]] call VN_fnc_chatLine;
        };
        VN_pttName = _name;
        if (_markDik isEqualType 0 && {_markDik != (VN_markKeys select 0)}) then {
            VN_markKeys = [_markDik];
            ["Voicenpc", format ["Mark key is now %1.", _markName]] call VN_fnc_chatLine;
        };
        if (_markName isEqualType "") then { VN_markName = _markName; };
        if (_markShift isEqualType 0) then { VN_markShift = _markShift != 0; };
    };
    sleep 10;
};
