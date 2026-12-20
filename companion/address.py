"""Who did the player address: one squadmate, several, the whole team, or nobody?

Address words are recognised in this order (the most specific wins):

  1. A lead list: two or more squadmates at the start of the utterance, joined by
     "and" ("one and three, hold fire", "Miller and Sam, move here", "units one and
     two"). Each item is a name or a unit number. Orders go to all of them; talk
     goes to the first one named.
  2. A squadmate's name, matched by roster.match_name ("Miller", "Sam Carter").
  3. A unit number: a keyword ("unit", "number", "soldier", "man") followed by a
     digit or word from one to nine ("unit 2", "number two").
  4. A bare unit number at the very start of the utterance, followed by more words
     ("two, follow me", "two hold fire"). A number is not an address when a distance
     or time word follows it ("two hundred meters north").
  5. The team: "team", "squad", "everyone", "everybody", "guys", "all of you".
     A team word counts anywhere in the utterance ("tell everyone to crouch",
     "hey team, hold fire"). A possessive is a different word, so "my team's
     gear" is not an order.

The number is the unit's place in the squad (RosterEntry.number).
Address.remove_from strips the address words so the rest can be read as an order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from roster import KIND_AMBIGUOUS, KIND_ONE, RosterEntry, fold, match_at, match_name, strip_phrase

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

# Words that make a leading number a distance or a time, not a unit ("two hundred meters").
DISTANCE_WORDS = frozenset(
    {"hundred", "thousand", "meters", "meter", "metres", "metre", "km", "kilometers", "kilometres",
     "feet", "minutes", "seconds", "m", "o"}
)
LIST_KEYWORDS = frozenset({"unit", "units"})
LIST_JOINERS = frozenset({"and"})

# Tokens are words and digits, so "unit 2" and "unit two" are read the same way.
_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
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


def _entry_for_number(value: int | None, roster: list[RosterEntry]) -> RosterEntry | None:
    matches = [entry for entry in roster if value is not None and entry.number == value]
    return matches[0] if matches else None


def _lead_item(words: list[str], at: int, roster: list[RosterEntry]) -> tuple[RosterEntry, int] | None:
    """One item of a lead list: a squadmate by name, or a unit number. The entry and the words it takes."""
    if at >= len(words):
        return None
    named = match_at(words, at, roster)
    if named is not None:
        return named
    entry = _entry_for_number(_number(words[at]), roster)
    return (entry, 1) if entry is not None else None


def _lead_list(transcript: str, roster: list[RosterEntry]) -> Address | None:
    """Two or more squadmates named at the start: "one and three, hold fire"."""
    words = _TOKEN.findall(fold(transcript))
    at = 1 if words[:1] and words[0] in LIST_KEYWORDS else 0
    entries: list[RosterEntry] = []
    end = at  # words used by the last item, so a dangling "and" is not taken
    while True:
        item = _lead_item(words, at, roster)
        if item is None:
            break
        entry, size = item
        if entry not in entries:
            entries.append(entry)
        at += size
        end = at
        if at < len(words) and words[at] in LIST_JOINERS:
            at += 1
            continue
        break
    if len(entries) < 2 or end >= len(words):
        return None
    return Address(KIND_UNIT, entries, " ".join(words[:end]))


def _unit_address(transcript: str, roster: list[RosterEntry]) -> Address | None:
    for match in _UNIT_PHRASE.finditer(fold(transcript)):
        entry = _entry_for_number(_number(match.group(2)), roster)
        if entry is not None:
            return Address(KIND_UNIT, [entry], match.group(0))
    return None


def _bare_number_address(transcript: str, roster: list[RosterEntry]) -> Address | None:
    """A unit number as the first word, followed by more speech: "two, follow me"."""
    words = _TOKEN.findall(fold(transcript))
    if len(words) < 2 or words[1] in DISTANCE_WORDS:
        return None
    entry = _entry_for_number(_number(words[0]), roster)
    if entry is None:
        return None
    return Address(KIND_UNIT, [entry], words[0])


def _team_phrase(transcript: str) -> str:
    words = _TOKEN.findall(fold(transcript))
    for phrase in TEAM_PHRASES:
        size = len(phrase)
        if any(tuple(words[i : i + size]) == phrase for i in range(len(words) - size + 1)):
            return " ".join(phrase)
    return ""


def resolve_address(transcript: str, roster: list[RosterEntry], marked_unit: str = "") -> Address:
    """Who the transcript is addressed to: a lead list, else name, unit number, then team.

    A shared name goes to the T-marked squadmate when he is one of the matches;
    otherwise it is ambiguous and the NPC asks which one.
    """
    leading = _lead_list(transcript, roster)
    if leading is not None:
        return leading
    name = match_name(transcript, roster)
    if name.kind == KIND_AMBIGUOUS:
        marked_entries = [entry for entry in name.entries if marked_unit and entry.unit_id == marked_unit]
        if marked_entries:
            return Address(KIND_UNIT, marked_entries[:1], name.phrase)
        return Address(KIND_AMBIGUOUS, list(name.entries), name.phrase)
    if name.kind == KIND_ONE:
        return Address(KIND_UNIT, list(name.entries), name.phrase)
    unit = _unit_address(transcript, roster) or _bare_number_address(transcript, roster)
    if unit is not None:
        return unit
    phrase = _team_phrase(transcript)
    if phrase:
        return Address(KIND_TEAM, [], phrase)
    return Address()
