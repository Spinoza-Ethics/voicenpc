"""Who did the player address: one squadmate, the whole team, or nobody?

Three kinds of address word are recognised, in this order (the most specific wins):

  1. A squadmate's name, matched by roster.match_name ("Miller", "Sam Carter").
  2. A unit number: a keyword ("unit", "number", "soldier", "man") followed by a
     digit or word from one to nine ("unit 2", "number two"). The number is the
     unit's place in the squad (RosterEntry.number).
  3. The team: "team", "squad", "everyone", "everybody", "guys", "all of you".
     A team word counts only at the start (optionally after "hey", "ok" and
     similar) or at the end of the utterance, so "my team's gear" is not an order.

Address.remove_from strips the address words so the rest can be read as an order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from roster import KIND_AMBIGUOUS, KIND_ONE, RosterEntry, fold, match_name, strip_phrase

KIND_NONE = "none"
KIND_UNIT = "unit"
KIND_TEAM = "team"

UNIT_KEYWORDS = frozenset({"unit", "number", "soldier", "man"})
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
# "man two hundred meters" is a distance, not unit two.
NOT_A_UNIT_NUMBER_BEFORE = frozenset(
    {"hundred", "thousand", "meter", "meters", "metre", "metres", "m", "km", "kilometer", "kilometers",
     "kilometre", "kilometres", "feet", "minute", "minutes", "second", "seconds", "o"}
)
# Ordered longest first so "all of you" is tried before shorter words.
TEAM_PHRASES: tuple[tuple[str, ...], ...] = (
    ("all", "of", "you"),
    ("team",),
    ("squad",),
    ("everyone",),
    ("everybody",),
    ("guys",),
)
FILLERS = frozenset({"hey", "ok", "okay", "right", "alright", "listen", "yo", "hi", "attention"})

_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
_TOKEN = re.compile(r"[a-z]+|\d+")


@dataclass(frozen=True)
class Address:
    kind: str = KIND_NONE
    entries: list[RosterEntry] = field(default_factory=list)
    phrase: str = ""

    def remove_from(self, text: str) -> str:
        return strip_phrase(text, self.phrase)


def _number(token: str) -> int | None:
    if token.isdigit():
        value = int(token)
        return value if 1 <= value <= 9 else None
    return NUMBER_WORDS.get(token)


def _unit_address(transcript: str, roster: list[RosterEntry]) -> Address | None:
    tokens = _TOKEN.findall(fold(transcript))
    for i in range(len(tokens) - 1):
        if tokens[i] not in UNIT_KEYWORDS:
            continue
        value = _number(tokens[i + 1])
        if value is None:
            continue
        if i + 2 < len(tokens) and tokens[i + 2] in NOT_A_UNIT_NUMBER_BEFORE:
            continue
        matches = [entry for entry in roster if entry.number == value]
        if matches:
            return Address(KIND_UNIT, matches[:1], f"{tokens[i]} {tokens[i + 1]}")
    return None


def _team_phrase(transcript: str) -> str:
    words = _WORD.findall(fold(transcript))
    starts = [0] + ([1] if words and words[0] in FILLERS else [])
    for phrase in TEAM_PHRASES:
        size = len(phrase)
        if any(tuple(words[s : s + size]) == phrase for s in starts):
            return " ".join(phrase)
        if tuple(words[-size:]) == phrase:
            return " ".join(phrase)
    return ""


def resolve_address(transcript: str, roster: list[RosterEntry]) -> Address:
    """Who the transcript is addressed to. Name first, then unit number, then team."""
    name = match_name(transcript, roster)
    if name.kind == KIND_AMBIGUOUS:
        return Address(KIND_AMBIGUOUS, list(name.entries), name.phrase)
    if name.kind == KIND_ONE:
        return Address(KIND_UNIT, list(name.entries), name.phrase)
    unit = _unit_address(transcript, roster)
    if unit is not None:
        return unit
    phrase = _team_phrase(transcript)
    if phrase:
        return Address(KIND_TEAM, [], phrase)
    return Address()
