/*
    VN_fnc_clearMark
    No params. Erases the T-key mark and the selected-marker state. Called 8 s after
    a T press by the timer in VN_fnc_mark, and nowhere else, so the draw code and the
    timer cannot disagree about whether a mark exists.

    Does not touch VN_markRefs (the snapshot of the last situation report): a reply
    that arrives after the reset can still mark the object it named.
    Voice-made map markers (VN_fnc_markAi) are separate and are not removed.
*/

VN_marked = objNull;
VN_markedKind = "";
VN_markedLabel = "";
VN_markPos = [0, 0, 0];
VN_markCount = 0;
VN_markShownAt = -1000;
