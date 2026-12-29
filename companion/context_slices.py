"""Pick the part of the SITUATION report that matches what the player said.

The report is a list of lines, each starting with a label such as "TIME:" or
"ENEMY:". Only a few lines are always sent (YOU, NAME and PLAYER INVENTORY). Other
lines are sent when the player's words match that label's trigger list, or in full
when the player asks for a full report. MARKED AREA (the awareness radius around
the mark) is also sent with enemy/vehicle/civilian questions and always in full
reports and advice when it exists.
"""

from __future__ import annotations

import re

from phrases import PHRASES

ROLE_SOLDIER = "soldier"
ROLE_CIVILIAN = "civilian"

CORE_LABEL = "YOU"
# Labels, full-report phrases, advice phrases and the trigger words for each label are in
# companion/voice.toml under [context]. The MARKED DETAIL trigger words are not in
# ALWAYS_LABELS, and "what is that" deliberately does not match them (the general MARKED line answers it).
ALWAYS_LABELS = PHRASES.context_always
FULL_PHRASES = PHRASES.context_full_report
ADVICE_PHRASES = PHRASES.context_advice
TRIGGERS: dict[str, frozenset[str]] = PHRASES.context_triggers
_WORD = re.compile(r"[a-z']+")
_ROLE_GEAR = frozenset({"rifle", "carbine", "smg", "lmg", "frag", "grenade", "smoke"})


def _label(line: str) -> str:
    head, sep, _ = line.partition(":")
    return head.strip() if sep else ""


def _lines(report: str) -> list[str]:
    return [line for line in report.splitlines() if line.strip()]


# Labels of the marked thing. They are never sent just because the player asked for the full picture
# or for advice: only when the player's words ask about the mark (see _wanted).
MARK_LABELS = frozenset(label for label in TRIGGERS if label.startswith("MARKED"))
# Awareness-radius lines around the mark: sent with mark, enemy, vehicle and civilian questions,
# and always in full reports and advice answers when the mark exists.
MARK_AREA_LABEL = "MARKED AREA"
_AREA_WITH = frozenset({"ENEMY", "VEHICLE", "CIVILIANS"})
_NOISE = re.compile(r"[^a-z' ]+")


def _normal(text: str) -> str:
    """Lower case, punctuation removed, words single-spaced: "What's that?" -> "what's that"."""
    return " ".join(_NOISE.sub(" ", text.lower()).split())


def _triggered(text: str, words: set[str], triggers: frozenset[str]) -> bool:
    """A single-word trigger matches a word; a multi-word trigger ("who is that") matches the phrase."""
    for trigger in triggers:
        if " " in trigger:
            if f" {trigger} " in f" {text} ":
                return True
        elif trigger in words:
            return True
    return False


def _wanted(text: str, always: frozenset[str]) -> set[str]:
    words = set(_WORD.findall(text))
    return {label for label, triggers in TRIGGERS.items() if _triggered(text, words, triggers)} | set(always)


def is_advice(player_text: str) -> bool:
    """True when the player asks what to do, the best approach or route, or for advice."""
    text = " ".join(player_text.lower().split())
    return any(phrase in text for phrase in ADVICE_PHRASES)


def select_context(report: str, player_text: str, always: frozenset[str] = frozenset()) -> str:
    """Return the report lines that answer what the player said.

    `always` adds labels to the picked lines whatever the words (team talk adds SQUAD).
    Advice questions and full-report requests get every line, except the marked-thing lines,
    which still need the player's words to ask about the mark. MARKED AREA is kept: it is the
    awareness radius around the mark and is always wanted in those answers when it exists.
    Returns "" when the report has no YOU line (the caller sends "unknown").
    """
    lines = _lines(report)
    core = [line for line in lines if _label(line) == CORE_LABEL]
    if not core:
        return ""

    text = _normal(player_text)
    wanted = _wanted(text, frozenset(always))
    if wanted & _AREA_WITH:
        wanted.add(MARK_AREA_LABEL)
    if any(phrase in text for phrase in FULL_PHRASES) or is_advice(player_text):
        return "\n".join(
            line
            for line in lines
            if _label(line) not in MARK_LABELS or _label(line) in wanted or _label(line) == MARK_AREA_LABEL
        )
    picked = [line for line in lines if _label(line) in ALWAYS_LABELS or _label(line) in wanted]
    return "\n".join(picked)


def role_from_context(report: str) -> str:
    """Soldier if the NPC holds a weapon or carries combat gear, otherwise civilian."""
    for line in _lines(report):
        label = _label(line)
        if label not in ("WEAPONS", "INVENTORY"):
            continue
        lowered = line.lower()
        if label == "WEAPONS" and "holding nothing" not in lowered:
            return ROLE_SOLDIER
        if set(_WORD.findall(lowered)) & _ROLE_GEAR:
            return ROLE_SOLDIER
    return ROLE_CIVILIAN
