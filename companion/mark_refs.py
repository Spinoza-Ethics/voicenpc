"""NPC-resolved map marks: the reply names a target by its reference.

The situation report tags each target the NPC knows about with " [ref X]" at the
end of its line (mod/functions/fn_buildContext.sqf). When the player asks the NPC
to mark something, the reply ends with "[MARK:X]" for the matching ref. This module
reads those tags, keeps one valid mark, and removes every tag from the spoken text.

A ref the report did not list is dropped: the mod can only place a mark on a ref
it still holds. Failure means a mark is refused, never a wrong mark.
"""

from __future__ import annotations

import logging
import re

log = logging.getLogger("companion.mark_refs")

# "[ref E2]" at the end of a report line. "M" is the T-key mark.
REF_TAG = re.compile(r"\[ref ([A-Z]\d{1,3}|M)\]")
# "[MARK:E2]" in the reply, written by the NPC for the ref it means.
MARK_TAG = re.compile(r"\[MARK:([A-Z]\d{1,3}|M)\]")

NO_TARGET_TEXT = "I don't know where that is."
MARKED_TEXT = "Marked."


def report_refs(report: str) -> frozenset[str]:
    """Every ref the situation report offers, in the order they are needed."""
    return frozenset(REF_TAG.findall(report))


def split_reply(reply: str, refs: frozenset[str] | set[str]) -> tuple[str, str]:
    """Return (spoken text, ref to mark or "").

    Keeps the first tag that names a ref in `refs` and logs the others. Every tag is
    removed from the text. If the reply was only a tag, the text says what happened.
    """
    marks = MARK_TAG.findall(reply)
    text = MARK_TAG.sub("", REF_TAG.sub("", reply)).strip()
    valid = [ref for ref in marks if ref in refs]
    for ref in marks:
        if ref not in valid:
            log.warning("reply named ref %s, which the report does not offer; no mark placed", ref)
    if len(valid) > 1:
        log.info("reply named %d refs; marking %s only", len(valid), valid[0])
    ref = valid[0] if valid else ""
    if marks and not text:
        text = MARKED_TEXT if ref else NO_TARGET_TEXT
    return text, ref
