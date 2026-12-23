"""Which squadmate did the player address by name?

The mod sends the player's squad as one line inside the situation report:

    ROSTER: <netId>=<name>=<number>=<colour>;...  (colour is the team colour: MAIN, RED, GREEN, BLUE, YELLOW)

The companion strips that line before the model sees the report. A name is
matched as whole words, case-insensitive: full name first, then last name,
then first name. If two squadmates answer to the same word the match is
"ambiguous" and the NPC asks which one was meant, unless the player has
T-marked one of them: the mod then also sends "MARKED_UNIT: <netId>", and the
marked squadmate wins the shared name (see address.resolve_address).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

ROSTER_LABEL = "ROSTER"
# The squadmate the player T-marked: "MARKED_UNIT: <netId>". Only sent for a marked man.
MARKED_LABEL = "MARKED_UNIT"
MIN_PART_LENGTH = 3  # shorter first or last names ("Al", "Li") match too much ordinary speech

_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")

KIND_NONE = "none"
KIND_ONE = "one"
KIND_AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class RosterEntry:
    unit_id: str
    name: str
    number: int | None = None  # 1-based place in the squad, as the command bar numbers it
    colour: str = ""  # team colour as the game names it (MAIN, RED, GREEN, BLUE, YELLOW); "" when unknown


@dataclass(frozen=True)
class NameMatch:
    kind: str = KIND_NONE
    entries: list[RosterEntry] = field(default_factory=list)
    phrase: str = ""

    def remove_from(self, text: str) -> str:
        """The text without the matched name (lower case, accents removed), so the rest can be read as an order."""
        return strip_phrase(text, self.phrase)


def strip_phrase(text: str, phrase: str) -> str:
    """Lower case, accents removed, with every whole-word occurrence of phrase taken out."""
    text = fold(text)
    if not phrase:
        return text
    pattern = r"(?<![^\W\d_'])" + r"\W+".join(re.escape(p) for p in phrase.split()) + r"(?![^\W\d_'])"
    return " ".join(re.sub(pattern, " ", text).split()).strip(" ,.;:!?")


def _has_label(line: str, label: str) -> bool:
    return line.partition(":")[0].strip() == label


def _is_roster_line(line: str) -> bool:
    return _has_label(line, ROSTER_LABEL)


def parse_roster(report: str) -> list[RosterEntry]:
    entries: list[RosterEntry] = []
    for line in report.splitlines():
        if not _is_roster_line(line):
            continue
        body = line.partition(":")[2]
        for item in body.split(";"):
            unit_id, sep, rest = item.partition("=")
            # Current format "netId=name=number=colour"; "netId=name=number" and the older
            # "netId=name" are still accepted. Names never contain "=" (the mod strips it).
            parts = rest.split("=")
            colour = ""
            if len(parts) >= 3 and parts[-1].strip().isalpha() and parts[-2].strip().isdigit():
                colour = parts[-1].strip().upper()
                parts = parts[:-1]
            if len(parts) >= 2 and parts[-1].strip().isdigit():
                entry_number: int | None = int(parts[-1])
                name = "=".join(parts[:-1])
            else:
                name, entry_number = "=".join(parts), None
            unit_id, name = unit_id.strip(), name.strip()
            if sep and unit_id and name:
                entries.append(RosterEntry(unit_id, name, entry_number, colour))
    return entries


def parse_marked_unit(report: str) -> str:
    """The netId of the squadmate the player has T-marked, or "" when no man is marked."""
    for line in report.splitlines():
        if _has_label(line, MARKED_LABEL):
            return line.partition(":")[2].strip()
    return ""


def strip_roster(report: str) -> str:
    return "\n".join(
        line for line in report.splitlines()
        if not (_has_label(line, ROSTER_LABEL) or _has_label(line, MARKED_LABEL))
    )


def fold(text: str) -> str:
    """Lower case without accents, so "Jose" and "Jos\u00e9" match (speech to text drops accents)."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _find(words: list[str], phrase: tuple[str, ...]) -> int:
    size = len(phrase)
    for i in range(len(words) - size + 1):
        if tuple(words[i : i + size]) == phrase:
            return i
    return -1


def _phrases(entry: RosterEntry, level: int) -> tuple[str, ...]:
    """The phrase this squadmate answers to at a level: 0 full name, 1 last name, 2 first name."""
    parts = _WORD.findall(fold(entry.name))
    if not parts:
        return ()
    if level == 0:
        return (" ".join(parts),)
    part = parts[-1] if level == 1 else parts[0]
    if len(part) < MIN_PART_LENGTH and len(parts) > 1:
        return ()
    return (part,)


def match_at(words: list[str], at: int, roster: list[RosterEntry]) -> tuple[RosterEntry, int] | None:
    """The one squadmate whose name starts at words[at], with the number of words it takes.

    words are folded tokens. Full name first, then last, then first, as in match_name.
    A name shared by two squadmates matches nobody here (None): the caller decides.
    """
    for level in range(3):
        found: dict[str, tuple[RosterEntry, int]] = {}
        for entry in roster:
            for phrase in _phrases(entry, level):
                parts = phrase.split()
                if tuple(words[at : at + len(parts)]) == tuple(parts):
                    found.setdefault(entry.unit_id, (entry, len(parts)))
        if len(found) == 1:
            return next(iter(found.values()))
        if found:
            return None
    return None


def match_name(transcript: str, roster: list[RosterEntry]) -> NameMatch:
    words = _WORD.findall(fold(transcript))
    for level in range(3):
        found: dict[str, tuple[int, list[RosterEntry]]] = {}
        for entry in roster:
            for phrase in _phrases(entry, level):
                at = _find(words, tuple(phrase.split()))
                if at < 0:
                    continue
                _, entries = found.setdefault(phrase, (at, []))
                entries.append(entry)
        if not found:
            continue
        phrase, (_, entries) = min(found.items(), key=lambda item: item[1][0])
        unique = list({e.unit_id: e for e in entries}.values())
        return NameMatch(KIND_ONE if len(unique) == 1 else KIND_AMBIGUOUS, unique, phrase)
    return NameMatch()
