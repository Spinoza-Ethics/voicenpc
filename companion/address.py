"""Who did the player address: one squadmate, the whole team, or nobody?

Three kinds of address word are recognised, in this order (the most specific wins):

  1. A squadmate's name, matched by roster.match_name ("Miller", "Sam Carter").
  2. A unit number: a keyword ("unit", "number", "soldier", "man") followed by a
     digit or word from one to nine ("unit 2", "number two"). The number is the
     unit's place in the squad (RosterEntry.number).
  3. The team: "team", "squad", "everyone", "everybody", "guys", "all of you".
     A team word counts anywhere in the utterance ("tell everyone to crouch",
     "hey team, hold fire"). A possessive is a different word, so "my team's
     gear" is not an order.

Address.remove_from strips the address words so the rest can be read as an order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from roster import KIND_AMBIGUOUS, KIND_ONE, RosterEntry, fold, match_name, strip_phrase

KIND_NONE = "none"
KIND_UNIT = "unit"
KIND_TEAM = "team"

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
# Ordered longest first so "all of you" is tried before shorter words.
TEAM_PHRASES: tuple[tuple[str, ...], ...] = (
    ("all", "of", "you"),
    ("team",),
    ("squad",),
    ("everyone",),
    ("everybody",),
    ("guys",),
)

_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
# A keyword and its number as neighbouring words, so "man, two guys" is not unit two.
# The lookahead rejects distances such as "man two hundred meters".
_UNIT_PHRASE = re.compile(
    r"(?<![a-z])(unit|number|soldier|man) (\d|one|two|three|four|five|six|seven|eight|nine)(?![a-z\d])"
    r"(?!\s*(?:hundred|thousand|meters?|metres?|km|kilometers?|kilometres?|feet|minutes?|seconds?|m|o)\b)"
)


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
    for match in _UNIT_PHRASE.finditer(fold(transcript)):
        value = _number(match.group(2))
        matches = [entry for entry in roster if entry.number == value]
        if matches:
            return Address(KIND_UNIT, matches[:1], match.group(0))
    return None


def _team_phrase(transcript: str) -> str:
    words = _WORD.findall(fold(transcript))
    for phrase in TEAM_PHRASES:
        size = len(phrase)
        if any(tuple(words[i : i + size]) == phrase for i in range(len(words) - size + 1)):
            return " ".join(phrase)
    return ""


def resolve_address(transcript: str, roster: list[RosterEntry], marked_unit: str = "") -> Address:
    """Who the transcript is addressed to. Name first, then unit number, then team.

    A shared name goes to the T-marked squadmate when he is one of the matches;
    otherwise it is ambiguous and the NPC asks which one.
    """
    name = match_name(transcript, roster)
    if name.kind == KIND_AMBIGUOUS:
        marked_entries = [entry for entry in name.entries if marked_unit and entry.unit_id == marked_unit]
        if marked_entries:
            return Address(KIND_UNIT, marked_entries[:1], name.phrase)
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
