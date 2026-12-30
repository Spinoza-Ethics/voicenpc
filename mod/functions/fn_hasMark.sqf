/*
    VN_fnc_hasMark
    No params. True when the T-key mark can be acted on: there is a mark and its
    object (if any) still exists. A dead man or vehicle keeps its mark (no timeout,
    no death clear). Every order that needs a place or a thing uses the T mark only;
    with no mark VN_fnc_command refuses ("Press Shift+T to mark something, then speak.").
*/

if (VN_markedKind == "") exitWith { false };
if (VN_markedKind == "ground") exitWith { true };
!isNull VN_marked
