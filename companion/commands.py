"""Squad orders spoken to an NPC, matched locally so no AI call is needed.

A transcript is a command only when it is short (at most MAX_WORDS words), is
not a question, and contains one of the phrases below as whole words. The
longest matching phrase wins, so "hold fire" is never read as "fire".

The table is data: to add an order, add a Command here and a case for its
action id in mod/functions/fn_command.sqf.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

MAX_WORDS = 6
MAX_WORDS_FOR_ONE_WORD_PHRASE = 2
# Words said around an order to the team ("tell everyone to crouch", "the squad, stop").
# They are dropped before matching, so "tell to crouch" reads as "crouch".
TEAM_LEAD_INS = frozenset({"tell", "to", "the", "please"})
# Colours a squad order can name ("everyone red" = assign red to the squad).
TEAM_COLOURS = frozenset({"white", "red", "green", "blue", "yellow"})
# Polite or wordy lead-ins ("can you get down", "please hold fire"). Longest first.
# They are removed before matching, so they do not count towards MAX_WORDS.
LEAD_INS: tuple[tuple[str, ...], ...] = (
    ("i", "want", "you", "to"),
    ("go", "ahead", "and"),
    ("tell", "everyone", "to"),
    ("tell", "the", "squad", "to"),
    ("can", "you"),
    ("could", "you"),
    ("would", "you"),
    ("will", "you"),
    ("let's",),
    ("please",),
    ("hey",),
)
# A fuzzy match must be this close (difflib ratio) to a multi-word phrase.
FUZZY_RATIO = 0.85

_WORD = re.compile(r"[a-z']+")
# A spoken "6" ("watch my 6") is read as "six". _WORD would drop the digit otherwise.
_BARE_SIX = re.compile(r"(?<![a-z0-9])6(?![a-z0-9])")
_QUESTION_WORDS = frozenset({"who", "what", "where", "when", "why", "how", "which", "is", "are", "did", "does"})


@dataclass(frozen=True)
class Command:
    action: str
    ack: str
    phrases: tuple[str, ...]
    # Phrases that must match exactly. Fuzzy matching would turn "look at the west wall"
    # (close to "look east") or "eyes on the road" into an order.
    exact: tuple[str, ...] = ()


# Voice marks with a type word ("mark enemy"). Each is its own action, so the mod knows the
# label from the action id alone. The marker stays "Mark N"; the type is said in chat and sent to the squad.
MARK_PLACE_ACTIONS = frozenset({"mark_here", "mark_enemy", "mark_vehicle", "mark_building"})
# A voice mark is placed only when the utterance contains this word as a whole word.
MARK_WORD = "mark"


def _type_mark_phrases(noun: str, plural: str) -> tuple[str, ...]:
    return (
        f"mark {noun}", f"mark the {noun}", f"mark this {noun}", f"mark that {noun}", f"mark a {noun}",
        f"mark {noun} here", f"mark the {noun} here", f"mark {noun} there", f"mark the {noun} there",
        f"mark {noun} over there", f"mark the {noun} over there", f"mark {plural}",
        f"drop a mark on the {noun}", f"drop a mark on {noun}", f"place a mark on the {noun}",
        f"put a mark on the {noun}",
    )


MARK_TYPE_COMMANDS: tuple[Command, ...] = (
    Command("mark_enemy", "Enemy marked.", _type_mark_phrases("enemy", "enemies")),
    Command("mark_vehicle", "Vehicle marked.", _type_mark_phrases("vehicle", "vehicles")),
    Command("mark_building", "Building marked.", _type_mark_phrases("building", "buildings")),
)

COMMANDS: tuple[Command, ...] = (
    Command("hold_fire", "Holding fire.", ("hold fire", "hold your fire", "cease fire", "stop firing", "weapons hold")),
    Command("open_fire", "Opening fire.", ("fire", "open fire", "fire at will", "weapons free", "lock and load")),
    Command("crouch", "Crouching.", ("crouch", "get low", "kneel")),
    Command("stand", "Standing.", ("stand", "stand up", "on your feet", "get up", "pick it up")),
    Command("prone", "Going prone.", ("prone", "go prone", "get down", "lie down", "hit the dirt", "get your heads down", "keep your heads down")),
    Command("follow_me", "Following.", ("follow me", "follow", "come with me", "on me")),
    Command("regroup", "Regrouping.", ("regroup", "form up", "fall in", "rally on me")),
    Command("move_here", "Moving.", ("move here", "go here")),
    Command("move_marked", "Moving to the mark.", ("move to the mark", "go to the mark", "move to target", "go to marked", "move there", "go there")),
    Command("formation_column", "Column.", ("column", "form column", "column formation")),
    Command("formation_line", "Line.", ("line", "form line", "line formation", "line abreast")),
    Command("formation_wedge", "Wedge.", ("wedge", "form wedge", "wedge formation")),
    Command("formation_vee", "Vee.", ("vee", "form vee", "vee formation")),
    Command("formation_echelon_left", "Echelon left.", ("echelon left",)),
    Command("formation_echelon_right", "Echelon right.", ("echelon right",)),
    Command("formation_stag_column", "Staggered column.", ("staggered column", "stag column", "stagger column")),
    Command("formation_file", "File.", ("file formation", "form file")),
    Command("formation_diamond", "Diamond.", ("diamond", "diamond formation")),
    Command("speed_limited", "Slowing down.", ("slow down", "walking pace")),
    Command("speed_normal", "Normal speed.", ("normal speed", "normal pace")),
    Command("speed_full", "Full speed.", ("full speed", "double time", "sprint")),
    Command("hold_position", "Holding position.", ("hold position", "hold here", "stay here", "stay put", "stop", "halt")),
    Command("behaviour_safe", "Relaxing.", ("relax", "at ease")),
    Command("behaviour_aware", "Staying alert.", ("stay alert",)),
    Command("behaviour_stealth", "Going stealth.", ("go stealth", "sneak")),
    Command(
        "behaviour_combat",
        "Combat ready.",
        ("combat ready", "combat mode", "switch combat mode", "switch to combat mode", "switch to combat"),
        exact=("combat mode", "switch combat mode", "switch to combat mode", "switch to combat"),
    ),
    Command("look_marked", "Looking.", ("look at that", "look there", "look over there")),
    Command(
        "watch_marked",
        "Watching.",
        (
            "watch that", "cover that", "watch over there", "watch there", "eyes on that",
            "keep an eye on that", "watch that spot", "watch that position",
        ),
        exact=(
            "watch over there", "watch there", "eyes on that", "keep an eye on that",
            "watch that spot", "watch that position",
        ),
    ),
    # Head-watch toward a compass point, or relative to the player (fn_command.sqf). Each is
    # per unit, like the other orders. The bearing is 100 m from each addressed unit.
    # Direction phrases are exact only (no fuzzy match): a close word is too often ordinary speech.
    Command(
        "watch_north",
        "Watching north.",
        ("watch north", "look north", "watch to the north", "look to the north", "eyes north"),
        exact=("watch north", "look north", "watch to the north", "look to the north", "eyes north"),
    ),
    Command(
        "watch_north_east",
        "Watching north east.",
        ("watch north east", "watch northeast", "look north east", "look northeast"),
        exact=("watch north east", "watch northeast", "look north east", "look northeast"),
    ),
    Command(
        "watch_east",
        "Watching east.",
        ("watch east", "look east", "watch to the east", "look to the east", "eyes east"),
        exact=("watch east", "look east", "watch to the east", "look to the east", "eyes east"),
    ),
    Command(
        "watch_south_east",
        "Watching south east.",
        ("watch south east", "watch southeast", "look south east", "look southeast"),
        exact=("watch south east", "watch southeast", "look south east", "look southeast"),
    ),
    Command(
        "watch_south",
        "Watching south.",
        ("watch south", "look south", "watch to the south", "look to the south", "eyes south"),
        exact=("watch south", "look south", "watch to the south", "look to the south", "eyes south"),
    ),
    Command(
        "watch_south_west",
        "Watching south west.",
        ("watch south west", "watch southwest", "look south west", "look southwest"),
        exact=("watch south west", "watch southwest", "look south west", "look southwest"),
    ),
    Command(
        "watch_west",
        "Watching west.",
        ("watch west", "look west", "watch to the west", "look to the west", "eyes west"),
        exact=("watch west", "look west", "watch to the west", "look to the west", "eyes west"),
    ),
    Command(
        "watch_north_west",
        "Watching north west.",
        ("watch north west", "watch northwest", "look north west", "look northwest"),
        exact=("watch north west", "watch northwest", "look north west", "look northwest"),
    ),
    Command(
        "watch_behind",
        "Watching behind.",
        (
            "watch behind", "watch behind us", "look behind", "look behind us", "watch my six",
            "watch our six", "watch six", "watch my back", "watch our back", "watch the rear",
            "watch our rear",
        ),
        exact=(
            "watch behind", "watch behind us", "look behind", "look behind us", "watch my six",
            "watch our six", "watch six", "watch my back", "watch our back", "watch the rear",
            "watch our rear",
        ),
    ),
    Command(
        "watch_left",
        "Watching left.",
        ("watch left", "look left", "watch to the left", "look to the left", "eyes left", "watch the left"),
        exact=("watch left", "look left", "watch to the left", "look to the left", "eyes left", "watch the left"),
    ),
    Command(
        "watch_right",
        "Watching right.",
        ("watch right", "look right", "watch to the right", "look to the right", "eyes right", "watch the right"),
        exact=("watch right", "look right", "watch to the right", "look to the right", "eyes right", "watch the right"),
    ),
    Command(
        "watch_facing",
        "Watching where you look.",
        (
            "watch where i'm looking", "look where i'm looking", "watch where i am looking",
            "look where i am looking", "watch where i look", "look where i look",
            "watch what i'm looking at",
        ),
        exact=(
            "watch where i'm looking", "look where i'm looking", "watch where i am looking",
            "look where i am looking", "watch where i look", "look where i look",
            "watch what i'm looking at",
        ),
    ),
    # "stop watching" is longer than "stop", so it wins over hold_position.
    Command(
        "watch_cancel",
        "Eyes front.",
        ("eyes front", "eyes forward", "stop watching", "stop looking", "cancel watch", "cancel the watch", "watch nothing"),
        exact=("stop watching", "stop looking", "cancel watch", "cancel the watch", "watch nothing"),
    ),
    Command("suppress_marked", "Suppressing.", ("suppress that",)),
    Command("fire_marked", "Engaging.", ("shoot that", "engage that")),
    Command("patrol_marked", "Patrolling to the mark.", ("patrol to the mark",)),
    Command("secure_marked", "Securing the mark.", ("secure the mark",)),
    Command("guard_here", "Guarding here.", ("guard here",)),
    Command("reload", "Reloading.", ("reload",)),
    Command("no_retreat", "Holding the line.", ("hold the line",)),
    Command("retreat_ok", "Falling back if needed.", ("fall back",)),
    Command("leave_vehicle", "Getting out.", ("get out", "dismount")),
    Command("mark_clear", "Marks cleared.", ("clear the marks", "clear marks")),
    # A voice mark on the T-key mark (fn_command.sqf). It needs the word "mark" in the utterance
    # (see MARK_WORD), so "who is that" or "put that on my map" never place one. With nothing
    # T-marked the mod refuses ("Press T to mark something, then speak.").
    Command(
        "mark_here",
        "Marked.",
        (
            "mark that", "mark here", "mark there", "mark this spot", "mark this place", "mark over there",
            "mark the spot", "mark that spot", "mark the position", "mark that position",
            "mark this position", "mark the place", "mark this", "mark the location",
            "mark that location", "mark this location", "drop a mark", "place a mark",
            "put a mark here", "put a mark there",
        ),
    ),
    *MARK_TYPE_COMMANDS,
    # Weapon switches are per unit. They sit before the team colours so "switch to rifle"
    # is tried before the fuzzy "switch to red" (team_red) when a word is slightly off.
    # "switch weapons" toggles from the rifle to the launcher and back (decided in fn_command.sqf).
    Command(
        "switch_weapon",
        "Switching weapons.",
        (
            "switch weapons", "switch weapon", "swap weapons", "swap weapon", "change weapons",
            "change weapon", "switch your weapon", "switch your weapons",
        ),
    ),
    Command(
        "switch_primary",
        "Switching to primary.",
        (
            "switch to primary", "switch to primary weapon", "switch to rifle", "switch to your rifle",
            "rifle up", "back to rifle",
        ),
    ),
    Command(
        "switch_secondary",
        "Switching to launcher.",
        (
            "switch to secondary", "switch to secondary weapon", "switch to launcher",
            "switch to your launcher", "launcher up",
        ),
    ),
    Command(
        "switch_handgun",
        "Switching to pistol.",
        (
            "switch to handgun", "switch to handguns", "switch to pistol", "switch to pistols",
            "switch to your pistol", "switch to sidearm", "pistols out", "draw your pistol",
        ),
    ),
    # Squad equipment, per unit or the whole squad (fn_equip.sqf). Lasers and flashlights share
    # the one rail slot. "Put away" removes rail and muzzle attachments and stops the default laser.
    Command("lasers_on", "Lasers on.", ("lasers on", "laser on", "turn on lasers", "turn on the lasers", "lasers up", "ir lasers on")),
    Command("lasers_off", "Lasers off.", ("lasers off", "laser off", "turn off lasers", "turn off the lasers", "lasers down")),
    Command(
        "lights_on",
        "Flashlights on.",
        ("flashlights on", "flashlight on", "lights on", "turn on flashlights", "turn on the flashlight", "weapon lights on"),
    ),
    Command(
        "lights_off",
        "Flashlights off.",
        ("flashlights off", "flashlight off", "lights off", "turn off flashlights", "turn off the flashlight"),
    ),
    Command(
        "silencers_on",
        "Silencers on.",
        ("silencers on", "silencer on", "suppressors on", "suppressor on", "put on silencers", "fit silencers"),
    ),
    Command(
        "silencers_off",
        "Silencers off.",
        ("silencers off", "silencer off", "suppressors off", "take off silencers", "remove silencers"),
    ),
    Command(
        "put_away_kit",
        "Putting it away.",
        (
            "put away", "put away lasers", "put away lights", "put away the lasers", "put away silencers",
            "unequip lasers", "unequip lights", "unequip silencers", "take off the lasers",
        ),
    ),
    # Team colours: per unit (a named unit or a multi-select) or the whole squad ("everyone red").
    # Phrases avoid the word "team", which is an address word.
    Command("team_main", "Back to white.", ("assign white", "join white", "default colour")),
    Command("team_red", "Red team.", ("assign red", "join red", "switch to red")),
    Command("team_green", "Green team.", ("assign green", "join green")),
    Command("team_blue", "Blue team.", ("assign blue", "join blue")),
    Command("team_yellow", "Yellow team.", ("assign yellow", "join yellow")),
    Command("team_clear", "No team colour.", ("unassign", "reset colour", "no colour")),
)
# Orders that apply to the whole squad, never to one unit. A named order of this kind
# ("Miller, column") is routed to the team, because the game has no per-unit formation or speed.
GROUP_LEVEL_PREFIXES = ("formation_", "speed_", "behaviour_")
GROUP_LEVEL_ACTIONS = frozenset({"patrol_marked", "secure_marked", "guard_here", "no_retreat", "retreat_ok", "leave_vehicle"})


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
WHOLE_UTTERANCE_PHRASES = frozenset({("put", "away")})

# (phrase words, command, may match fuzzily), longest phrase first.
_TABLE: tuple[tuple[tuple[str, ...], Command, bool], ...] = tuple(
    sorted(
        (
            (tuple(phrase.split()), command, phrase not in command.exact)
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
    """True when a run of two or more words is close to a multi-word phrase (typos, a slurred word)."""
    target = " ".join(phrase)
    for size in range(max(2, len(phrase) - 1), min(len(words), len(phrase) + 1) + 1):
        for start in range(len(words) - size + 1):
            window = " ".join(words[start : start + size])
            if SequenceMatcher(None, window, target).ratio() >= FUZZY_RATIO:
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
    if not raw or _is_question(raw[0]):
        return None
    words = strip_fillers(raw)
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
MARK_DELETE_VERBS = frozenset({"delete", "remove", "clear"})
MARK_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}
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
