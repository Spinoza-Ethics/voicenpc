/*
    VN_fnc_hasMark
    No params. True when the T-key mark can be acted on:
      ground   always (it never clears by death)
      object   while the object exists
      man, vehicle   while the thing is alive
    A mark that is no longer valid is cleared by VN_fnc_drawMarks, not here.
    Orders with no valid mark fall back to the crosshair (see VN_fnc_command).
*/

if (VN_markedKind == "") exitWith { false };
if (VN_markedKind == "ground") exitWith { true };
if (isNull VN_marked) exitWith { false };
if (VN_markedKind == "object") exitWith { true };
alive VN_marked
