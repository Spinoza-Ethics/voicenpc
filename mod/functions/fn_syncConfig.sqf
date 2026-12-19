/*
    VN_fnc_syncConfig
    Spawned once from VN_fnc_init and runs forever. Every 10 s it asks the
    companion for the talk key and talk range, so a key changed when the
    companion starts takes effect without restarting Arma. If the companion is
    not running, the reply is an error string and the current values stay.
*/

while {true} do {
    private _raw = "vocal_bridge" callExtension "config";
    if ((_raw select [0, 1]) == "[") then {
        private _parsed = parseSimpleArray _raw;
        _parsed params [["_dik", 54], ["_name", "Right Shift"], ["_range", 20]];
        if (_dik isEqualType 0 && {_dik != (VN_pttKeys select 0)}) then {
            VN_pttKeys = [_dik];
            systemChat format ["Vocal NPC: talk key is now %1.", _name];
        };
        VN_pttName = _name;
        if (_range isEqualType 0) then { VN_talkRange = _range; };
    };
    sleep 10;
};
