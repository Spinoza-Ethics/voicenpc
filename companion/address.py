"""Who did the player address: one squadmate, several, the whole team, or nobody?

Address words are recognised in this order (the most specific wins):

  1. A lead list: two or more squadmates at the start of the utterance, joined by
     "and" ("one and three, hold fire", "Miller and Sam, move here", "units one and
     two") or by unit numbers said in a row ("2, 3 assign team blue"). Each item is a
     name or a unit number. Orders go to all of them; talk is answered by all of them.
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
from difflib import SequenceMatcher

from phrases import PHRASES
from roster import KIND_AMBIGUOUS, KIND_ONE, RosterEntry, fold, match_at, match_name, strip_phrase

KIND_NONE = "none"
KIND_UNIT = "unit"
KIND_TEAM = "team"
# "team blue hold fire": the squadmates on that team colour only.
KIND_COLOUR = "colour"
# The words a team colour is said with, and the team colour the game stores for each ("white" is the default MAIN).
TEAM_COLOUR_NAMES = {"white": "MAIN", "red": "RED", "green": "GREEN", "blue": "BLUE", "yellow": "YELLOW"}
COLOUR_TEAM_WORDS = frozenset({"team", "squad"})

# The address words (unit keywords, number words, team words, distance words) are in
# companion/voice.toml under [address].
NUMBER_WORDS = PHRASES.address_numbers
# Ordered longest first so "all of you" is tried before shorter words.
TEAM_PHRASES: tuple[tuple[str, ...], ...] = PHRASES.address_team_phrases

# Words that make a leading number a distance or a time, not a unit ("two hundred meters").
DISTANCE_WORDS = PHRASES.address_distance_words
LIST_KEYWORDS = PHRASES.address_list_keywords
LIST_JOINERS = PHRASES.address_list_joiners
LIST_FILLERS = PHRASES.address_list_fillers
GREETINGS = PHRASES.address_greetings
# A greeted word this close to a squadmate's name (difflib ratio) is that name when it was misheard.
VOCATIVE_RATIO = 0.5
MIN_VOCATIVE_LENGTH = 4

# Tokens are words and digits, so "unit 2" and "unit two" are read the same way.
_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
# A keyword and its number as neighbouring words, so "man, two guys" is not unit two.
# The lookahead rejects distances such as "man two hundred meters".
_KEYWORD_ALT = "|".join(re.escape(word) for word in PHRASES.address_unit_keywords)
_NUMBER_ALT = "|".join([r"\d", *(re.escape(word) for word in NUMBER_WORDS)])
_DISTANCE_ALT = "|".join(sorted((re.escape(word) for word in DISTANCE_WORDS), key=len, reverse=True))
_UNIT_PHRASE = re.compile(
    rf"(?<![a-z])({_KEYWORD_ALT}) ({_NUMBER_ALT})(?![a-z\d])"
    rf"(?!\s*(?:{_DISTANCE_ALT})\b)"
)


@dataclass(frozen=True)
class Address:
    kind: str = KIND_NONE
    entries: list[RosterEntry] = field(default_factory=list)
    phrase: str = ""
    colour: str = ""  # KIND_COLOUR only: the game's team colour name (RED, BLUE, ...)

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


def _lead_item(words: list[str], at: int, roster: list[RosterEntry]) -> tuple[RosterEntry, int, bool] | None:
    """One item of a lead list: a squadmate by name, or a unit number.

    The entry, the words it takes, and whether it was a unit number.
    """
    if at >= len(words):
        return None
    named = match_at(words, at, roster)
    if named is not None:
        return named[0], named[1], False
    entry = _entry_for_number(_number(words[at]), roster)
    return (entry, 1, True) if entry is not None else None


def _lead_list(transcript: str, roster: list[RosterEntry]) -> Address | None:
    """Two or more squadmates named at the start: "one and three, hold fire", "2, 3 assign team blue".

    Items are joined by "and", or a unit number may follow another unit number directly.
    Fillers after the list ("3, 4 should assign team red") belong to the address.
    """
    words = _TOKEN.findall(fold(transcript))
    at = 1 if words[:1] and words[0] in LIST_KEYWORDS else 0
    entries: list[RosterEntry] = []
    end = at  # words used by the last item, so a dangling "and" is not taken
    while True:
        item = _lead_item(words, at, roster)
        if item is None:
            break
        entry, size, is_number = item
        if entry not in entries:
            entries.append(entry)
        at += size
        end = at
        if at < len(words) and words[at] in LIST_JOINERS:
            at += 1
            continue
        # Unit numbers said in a row ("2 3 4") or squadmates' names said in a row ("Jones Dylan
        # Lewis", "Jones, Dylan,") are one list. A name followed by a number is not, so "Miller two
        # hundred meters" stays one squadmate.
        following = _lead_item(words, at, roster)
        if following is not None and following[2] == is_number:
            continue
        break
    while end < len(words) and words[end] in LIST_FILLERS:
        end += 1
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


def _colour_phrase(transcript: str) -> tuple[str, str]:
    """"team blue" or "blue team" (or "squad") with more words after it: (phrase, game colour), else ("", "").

    A bare "team blue" is not taken here: it has always meant "assign everyone blue", which the team path keeps.
    """
    words = _TOKEN.findall(fold(transcript))
    for i, word in enumerate(words):
        if word not in TEAM_COLOUR_NAMES:
            continue
        if i > 0 and words[i - 1] in COLOUR_TEAM_WORDS:
            phrase = (words[i - 1], word)
            start = i - 1
        elif i + 1 < len(words) and words[i + 1] in COLOUR_TEAM_WORDS:
            phrase = (word, words[i + 1])
            start = i
        else:
            continue
        if len(words) > start + len(phrase):
            return " ".join(phrase), TEAM_COLOUR_NAMES[word]
    return "", ""


def _greeted_name(transcript: str, roster: list[RosterEntry]) -> Address | None:
    """A greeting then a name close to a squadmate's: "yo luis, where is miller from" is Lewis.

    Speech to text often mishears a name ("luis" for "Lewis"). Then the name that was heard
    clearly ("Miller", later in the sentence) must not take the talk, so the greeted word wins.
    An exact squadmate name after the greeting is left to the normal path.
    """
    words = _TOKEN.findall(fold(transcript))
    if len(words) < 2 or words[0] not in GREETINGS:
        return None
    word = words[1]
    if len(word) < MIN_VOCATIVE_LENGTH:
        return None
    parts = {part for entry in roster for part in _TOKEN.findall(fold(entry.name))}
    if word in parts:
        return None
    best: RosterEntry | None = None
    best_ratio = VOCATIVE_RATIO
    for entry in roster:
        for part in _TOKEN.findall(fold(entry.name)):
            if len(part) < MIN_VOCATIVE_LENGTH:
                continue
            ratio = SequenceMatcher(None, word, part).ratio()
            if ratio > best_ratio:
                best, best_ratio = entry, ratio
    if best is None:
        return None
    return Address(KIND_UNIT, [best], f"{words[0]} {word}")


def resolve_address(transcript: str, roster: list[RosterEntry], marked_unit: str = "") -> Address:
    """Who the transcript is addressed to: a lead list, else a greeted name, name, unit number, then team.

    A shared name goes to the T-marked squadmate when he is one of the matches;
    otherwise it is ambiguous and the NPC asks which one.
    """
    leading = _lead_list(transcript, roster)
    if leading is not None:
        return leading
    greeted = _greeted_name(transcript, roster)
    if greeted is not None:
        return greeted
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
    colour_phrase, colour = _colour_phrase(transcript)
    if colour_phrase:
        return Address(KIND_COLOUR, [], colour_phrase, colour)
    phrase = _team_phrase(transcript)
    if phrase:
        return Address(KIND_TEAM, [], phrase)
    return Address()
