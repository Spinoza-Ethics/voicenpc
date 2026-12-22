"""Squad orders spoken to an NPC, matched locally so no AI call is needed.

A transcript is a command only when it is short (at most max_words words), is
not a question, and contains one of the phrases as whole words. The
longest matching phrase wins, so "hold fire" is never read as "fire".

The phrases, acks and word lists are not in this file. They live in
companion/voice.toml (loaded by phrases.py). To add an order, add a
[[command]] there and a case for its action id in mod/functions/fn_command.sqf.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from phrases import PHRASES

MAX_WORDS = PHRASES.max_words
MAX_WORDS_FOR_ONE_WORD_PHRASE = PHRASES.max_words_for_one_word_phrase
# Words said around an order to the team ("tell everyone to crouch", "the squad, stop").
# They are dropped before matching, so "tell to crouch" reads as "crouch".
TEAM_LEAD_INS = PHRASES.team_lead_ins
# Colours a squad order can name ("everyone red" = assign red to the squad).
TEAM_COLOURS = PHRASES.team_colours
# Polite or wordy lead-ins ("can you get down", "please hold fire"). Longest first.
# They are removed before matching, so they do not count towards MAX_WORDS.
LEAD_INS = PHRASES.lead_ins
# A fuzzy match must be this close (difflib ratio) to a multi-word phrase.
FUZZY_RATIO = PHRASES.fuzzy_ratio

_WORD = re.compile(r"[a-z']+")
# A spoken "6" ("watch my 6") is read as "six". _WORD would drop the digit otherwise.
_BARE_SIX = re.compile(r"(?<![a-z0-9])6(?![a-z0-9])")
_QUESTION_WORDS = PHRASES.question_words


@dataclass(frozen=True)
class Command:
    action: str
    ack: str
    phrases: tuple[str, ...]
    # Phrases that must match exactly. Fuzzy matching would turn "look at the west wall"
    # (close to "look east") or "eyes on the road" into an order.
    exact: tuple[str, ...] = ()


# Voice marks with a type word ("mark enemy") and a plain "mark that" are placed only when the
# utterance contains MARK_WORD. The marker stays "Mark N"; the type is said in chat and sent to the squad.
MARK_WORD = PHRASES.mark_word
COMMANDS: tuple[Command, ...] = tuple(
    Command(entry.action, entry.ack, entry.phrases, entry.exact) for entry in PHRASES.commands
)
# Voice mark actions (mark_place = true in the phrase file). The mod knows the label from the action id alone.
MARK_PLACE_ACTIONS = frozenset(entry.action for entry in PHRASES.commands if entry.mark_place)

# Orders that apply to the whole squad, never to one unit. A named order of this kind
# ("Miller, column") is routed to the team, because the game has no per-unit formation or speed.
GROUP_LEVEL_PREFIXES = PHRASES.group_level_prefixes
GROUP_LEVEL_ACTIONS = PHRASES.group_level_actions


def is_group_level(action: str) -> bool:
    return action.startswith(GROUP_LEVEL_PREFIXES) or action in GROUP_LEVEL_ACTIONS


def is_direction_watch(action: str) -> bool:
    """A head-watch toward a bearing or the player's facing ("watch north", "watch my six").

    Not the "that / there" phrases (watch_marked), which watch the T mark. An unnamed direction
    watch is an order to the whole team (engine), though it is still per unit in the game.
    """
    return action.startswith("watch_") and action != "watch_marked"


# Phrases that are an order only as the whole utterance ("put away"), so "put away your weapon"
# is left to the AI. Matched as a whole, not as a run of words inside a longer sentence.
WHOLE_UTTERANCE_PHRASES = PHRASES.whole_utterance

# (phrase words, command, may match fuzzily), longest phrase first.
def _may_fuzzy(command: Command, phrase: str) -> bool:
    """Watch and look orders match only exactly: their extras ("eyes on the road") are not orders."""
    if command.action.startswith(("watch_", "look_")):
        return False
    return phrase not in command.exact


_TABLE: tuple[tuple[tuple[str, ...], Command, bool], ...] = tuple(
    sorted(
        (
            (tuple(phrase.split()), command, _may_fuzzy(command, phrase))
            for command in COMMANDS
            for phrase in command.phrases
        ),
        key=lambda item: -len(item[0]),
    )
)


def _contains(words: list[str], phrase: tuple[str, ...]) -> bool:
    size = len(phrase)
    return any(tuple(words[i : i + size]) == phrase for i in range(len(words) - size + 1))


def strip_fillers(words: list[str]) -> list[str]:
    """Drop polite lead-ins ("can you", "please", "let's") from both ends of an utterance."""
    result = list(words)
    found = True
    while found:
        found = False
        for lead in LEAD_INS:
            if tuple(result[: len(lead)]) == lead:
                result = result[len(lead) :]
                found = True
                break
    while result and result[-1] == "please":
        result.pop()
    return result


def _near(words: list[str], phrase: tuple[str, ...]) -> bool:
    """True when a run of words matches a multi-word phrase word for word, each word close (typos, a slurred word).

    The run has the same number of words as the phrase, so one different word cannot pass
    ("put away the map" is not "put away the lasers").
    """
    size = len(phrase)
    for start in range(len(words) - size + 1):
        if all(SequenceMatcher(None, word, target).ratio() >= FUZZY_RATIO for word, target in zip(words[start : start + size], phrase)):
            return True
    return False


def _words(text: str) -> list[str]:
    """Lower-case words of a transcript, with a bare "6" read as "six"."""
    return _WORD.findall(_BARE_SIX.sub("six", text.lower()))


def _is_question(word: str) -> bool:
    return word.removesuffix("'s") in _QUESTION_WORDS


def resolve(transcript: str) -> Command | None:
    """The command the player spoke, or None if it is ordinary speech.

    A one-word phrase ("fire", "line", "stop") is an order only when it is nearly
    the whole utterance, so "stop the truck" or "is that a line of trees" are
    left to the AI. Exact phrases are tried before close matches, and close
    matches are only tried for multi-word phrases.
    """
    raw = _words(transcript)
    if not raw:
        return None
    words = strip_fillers(raw)
    # A question ("what time is it", "can you see the wedge") is not an order. A lead-in
    # ("can you", "could you") is stripped only so that an order said politely still counts.
    if _is_question(raw[0]) and words == raw:
        return None
    if not words or len(words) > MAX_WORDS or _is_question(words[0]):
        return None
    for phrase, command, _fuzzy in _TABLE:
        if len(phrase) == 1 and len(words) > MAX_WORDS_FOR_ONE_WORD_PHRASE:
            continue
        if phrase in WHOLE_UTTERANCE_PHRASES and tuple(words) != phrase:
            continue
        if not _allowed(command, words):
            continue
        if _contains(words, phrase):
            return command
    for phrase, command, fuzzy in _TABLE:
        if fuzzy and len(phrase) > 1 and phrase not in WHOLE_UTTERANCE_PHRASES and _allowed(command, words) and _near(words, phrase):
            return command
    return None


def _allowed(command: Command, words: list[str]) -> bool:
    """A voice mark is placed only when the words say "mark" (see MARK_WORD)."""
    return command.action not in MARK_PLACE_ACTIONS or MARK_WORD in words


def resolve_team_order(text: str) -> Command | None:
    """resolve() for an order to the whole team, after its address words are removed.

    The lead-in words are dropped first, so "tell everyone to crouch" (address removed:
    "tell to crouch") is the same order as "crouch". A bare colour is a team colour
    order: "everyone red" is "assign red" for the whole squad.
    """
    words = [word for word in _words(text) if word not in TEAM_LEAD_INS]
    if len(words) == 1 and words[0] in TEAM_COLOURS:
        return resolve(f"assign {words[0]}")
    return resolve(" ".join(words))


# Verbs that delete one voice mark, and the words that may sit between them and the number.
MARK_DELETE_VERBS = PHRASES.mark_delete_verbs
MARK_NUMBER_WORDS = PHRASES.mark_delete_numbers
# Digits are kept here (unlike _WORD), so "delete mark 2" reads the number.
_WORD_OR_DIGITS = re.compile(r"[a-z]+|\d+")


def resolve_mark_delete(transcript: str) -> int | None:
    """The voice mark number to delete ("delete mark two", "remove mark 7"), or None.

    Accepts digits of any size, and number words one to twenty. Numbers can pass twenty
    once earlier marks are deleted, but "twenty one" is not read as one number.
    """
    words = strip_fillers(_WORD_OR_DIGITS.findall(transcript.lower()))
    if not words or words[0] not in MARK_DELETE_VERBS:
        return None
    rest = words[1:]
    if rest[:1] == ["the"]:
        rest = rest[1:]
    if rest[:1] not in (["mark"], ["marks"]):
        return None
    rest = rest[1:]
    if rest[:1] == ["number"]:
        rest = rest[1:]
    if len(rest) != 1:
        return None
    token = rest[0]
    if token.isdigit():
        value = int(token)
        return value if value > 0 else None
    return MARK_NUMBER_WORDS.get(token)
