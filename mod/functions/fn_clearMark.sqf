/*
    VN_fnc_clearMark
    No params. Resets the T-key mark state. Called by VN_fnc_mark before it stores a
    new mark, and by "clear the marks" (VN_fnc_command, case mark_clear). A mark is
    never erased by a timer.

    Voice-made map markers (VN_fnc_markAi) are separate; "clear the marks" removes
    those too, through VN_fnc_markAi.

    Also clears the green dots for the marked awareness area (VN_areaDots); the dots
    from the last situation report (VN_contextDots) stay until the next talk.
*/

VN_marked = objNull;
VN_markedKind = "";
VN_markedLabel = "";
VN_markedAsset = "";
VN_markPos = [0, 0, 0];
VN_areaDots = [];
