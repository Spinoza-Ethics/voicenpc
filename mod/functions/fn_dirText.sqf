/*
    VN_fnc_dirText
    Params: [from position, to position]. Returns e.g. "120 m NE (1 o'clock)":
    the distance, the compass point, and the clock position relative to the
    player's facing (12 o'clock = straight ahead of the player).
*/

params ["_from", "_to"];

private _dist = _from distance2D _to;
private _distText = if (_dist < 100) then { str (round _dist) } else { str (round (_dist / 10) * 10) };

private _abs = [_from, _to] call BIS_fnc_dirTo;
private _compass = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"] select ((round (_abs / 45)) mod 8);

private _rel = _abs - (getDir player);
if (_rel < 0) then { _rel = _rel + 360; };
private _clock = (round (_rel / 30)) mod 12;
if (_clock == 0) then { _clock = 12; };

format ["%1 m %2 (%3 o'clock)", _distText, _compass, _clock]
