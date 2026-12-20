/*
    VN_fnc_hasMark
    No params. True when the T-key mark can be acted on: there is a mark and its
    object (if any) still exists. A dead man or vehicle keeps its mark (no timeout,
    no death clear). Orders with no mark fall back to the crosshair (see VN_fnc_command).
*/

if (VN_markedKind == "") exitWith { false };
if (VN_markedKind == "ground") exitWith { true };
!isNull VN_marked
