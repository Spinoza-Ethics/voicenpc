/*
    VN_fnc_chatLine
    Params: [tag, text]. Shows text to all players in system chat as "tag: text" (remoteExec). Long text is
    wrapped at word boundaries into lines of at most 90 characters; the first line
    carries the tag and the rest are indented under it.

    Tags: the speaking squadmate's name (also for team talk), "Voicenpc" for system notes.
    systemChat has no wrapping of its own, so this is the only place lines are split.
*/

params [["_tag", "Voicenpc"], ["_text", ""]];

private _maxLen = 90;
private _lines = [];
private _cur = "";

{
    if (_x != "") then {
        if (_cur == "") then {
            _cur = _x;
        } else {
            if ((count _cur) + 1 + (count _x) > _maxLen) then {
                _lines pushBack _cur;
                _cur = _x;
            } else {
                _cur = _cur + " " + _x;
            };
        };
    };
} forEach (_text splitString " ");

if (_cur != "") then { _lines pushBack _cur; };
if (count _lines == 0) exitWith {};

format ["%1: %2", _tag, _lines select 0] remoteExec ["systemChat", 0];
{
    ("    " + _x) remoteExec ["systemChat", 0];
} forEach (_lines select [1, (count _lines) - 1]);
