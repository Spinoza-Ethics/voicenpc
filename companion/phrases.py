"""Every line of text the companion uses, loaded from voice.toml.

The file sits next to companion.exe (or main.py). Edit that file, not this
module. It holds the spoken phrases and word lists, the AI prompts and personas,
and the fixed replies. parse_phrases() checks each entry and raises PhraseFileError
with the entry that is wrong, so a typo cannot silently stop an order working or
blank out a reply.

Nothing here does matching: commands.py, address.py and context_slices.py do the
matching and read their word lists from PHRASES.
"""

from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PHRASE_FILE = "voice.toml"
# What a spoken phrase may contain once lower-cased: letters, apostrophes and spaces.
_PHRASE_TEXT = re.compile(r"[a-z' ]+")
_ACTION = re.compile(r"[a-z_]+")
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")

_TOP_KEYS = frozenset({"settings", "mark_delete", "address", "context", "command", "prompts", "replies", "profiles"})
_SETTING_KEYS = frozenset({
    "max_words", "max_words_for_one_word_phrase", "fuzzy_ratio", "mark_word", "question_words", "lead_ins",
    "team_lead_ins", "team_colours", "whole_utterance_phrases", "group_level_prefixes", "group_level_actions",
    "reply_target_chars", "reply_hard_chars", "advice_target_chars", "advice_hard_chars",
})
# The four reply length limits in [settings], and the pair each target must not exceed.
LIMIT_KEYS = ("reply_target_chars", "reply_hard_chars", "advice_target_chars", "advice_hard_chars")
_MARK_DELETE_KEYS = frozenset({"verbs", "numbers"})
_ADDRESS_KEYS = frozenset({
    "unit_keywords", "numbers", "team_phrases", "distance_words", "list_keywords", "list_joiners", "list_fillers",
    "greetings",
})
_CONTEXT_KEYS = frozenset({"always_labels", "full_report_phrases", "advice_phrases", "triggers"})
_COMMAND_KEYS = frozenset({"action", "ack", "phrases", "exact", "exact_only", "mark_place"})

PROMPT_KEYS = frozenset({
    "base_rules", "advice_rules", "profile_rules",
    "background_note", "situation_frame", "team_note", "team_chat_note", "profile_request",
    "memory_rules", "memory_request",
})
# Placeholders each code-filled prompt must use (and no others). Prompts not listed here have none.
PROMPT_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "background_note": frozenset({"profile"}),
    "situation_frame": frozenset({"situation", "user_text"}),
    "team_note": frozenset(),
    "team_chat_note": frozenset({"lines"}),
    "profile_request": frozenset({"name", "relation", "role"}),
    "memory_request": frozenset({"existing", "exchanges"}),
}
PERSONA_KEYS = frozenset({"friendly", "enemy", "civilian"})
PROFILE_KEYS = frozenset({"soldier", "civilian"})
# Every fixed reply, with the placeholders its text must use (and no others).
REPLY_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "empty_reply": frozenset(),
    "reset_reply": frozenset(),
    "generic_error": frozenset(),
    "nobody_reply": frozenset(),
    "recording_failed": frozenset(),
    "transcription_failed": frozenset(),
    "which_unit": frozenset({"phrase"}),
    "ai_error": frozenset({"error"}),
    "gemini_unreachable": frozenset(),
    "gemini_timeout": frozenset(),
    "gemini_key_invalid": frozenset(),
    "gemini_key_refused": frozenset({"detail"}),
    "gemini_model_missing": frozenset({"model"}),
    "gemini_rate_limited": frozenset(),
    "gemini_server_error": frozenset(),
    "gemini_http_error": frozenset({"status", "detail"}),
    "gemini_bad_shape": frozenset(),
    "gemini_empty_reply": frozenset(),
}


class PhraseFileError(ValueError):
    """voice.toml is missing, is not valid TOML, or has an entry that cannot work."""


@dataclass(frozen=True)
class CommandEntry:
    action: str
    ack: str
    phrases: tuple[str, ...]
    exact: tuple[str, ...]
    mark_place: bool


@dataclass(frozen=True)
class Prompts:
    """The AI rules, personas and code-filled wording, exactly as written in [prompts]."""

    base_rules: str
    advice_rules: str
    profile_rules: str
    background_note: str
    situation_frame: str
    team_note: str
    team_chat_note: str
    profile_request: str
    memory_rules: str
    memory_request: str
    personas: dict[str, str]


@dataclass(frozen=True)
class Phrases:
    commands: tuple[CommandEntry, ...]
    max_words: int
    max_words_for_one_word_phrase: int
    fuzzy_ratio: float
    mark_word: str
    question_words: frozenset[str]
    lead_ins: tuple[tuple[str, ...], ...]
    team_lead_ins: frozenset[str]
    team_colours: frozenset[str]
    whole_utterance: frozenset[tuple[str, ...]]
    group_level_prefixes: tuple[str, ...]
    group_level_actions: frozenset[str]
    mark_delete_verbs: frozenset[str]
    mark_delete_numbers: dict[str, int]
    address_unit_keywords: tuple[str, ...]
    address_numbers: dict[str, int]
    address_team_phrases: tuple[tuple[str, ...], ...]
    address_distance_words: frozenset[str]
    address_list_keywords: frozenset[str]
    address_list_joiners: frozenset[str]
    address_list_fillers: frozenset[str]
    address_greetings: frozenset[str]
    context_always: frozenset[str]
    context_full_report: tuple[str, ...]
    context_advice: tuple[str, ...]
    context_triggers: dict[str, frozenset[str]]
    prompts: Prompts
    replies: dict[str, str]
    profiles: dict[str, str]
    reply_target_chars: int
    reply_hard_chars: int
    advice_target_chars: int
    advice_hard_chars: int


def phrase_file_path() -> Path:
    """voice.toml next to companion.exe when frozen, else next to this module."""
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    return base / PHRASE_FILE


def load_phrases(path: Path) -> Phrases:
    """Read and validate the phrase file at path."""
    if not path.is_file():
        raise PhraseFileError(f"{PHRASE_FILE} not found at {path}. It must sit next to companion.exe.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise PhraseFileError(f"{path} is not valid TOML: {exc}") from exc
    try:
        return parse_phrases(data)
    except PhraseFileError as exc:
        raise PhraseFileError(f"{exc} (in {path})") from exc


def _check_keys(table: dict[str, Any], allowed: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise PhraseFileError(f"{where}: unknown field(s) {', '.join(unknown)}. Check the spelling.")


def _require_keys(table: dict[str, Any], required: frozenset[str], where: str) -> None:
    missing = sorted(required - set(table))
    if missing:
        raise PhraseFileError(f"{where}: missing {', '.join(missing)}. Add it back; the companion needs it.")


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    if not isinstance(value, dict):
        raise PhraseFileError(f"[{name}] must be a table")
    return value


def _phrase(value: Any, where: str) -> str:
    """One spoken phrase, lower-cased and with single spaces. Rejects anything the matcher cannot read."""
    if not isinstance(value, str):
        raise PhraseFileError(f"{where}: expected text, got {value!r}")
    text = " ".join(value.lower().split())
    if not text:
        raise PhraseFileError(f"{where}: a phrase is empty")
    if not _PHRASE_TEXT.fullmatch(text):
        raise PhraseFileError(
            f"{where}: {value!r} has characters other than a-z, apostrophe and space. "
            "Write numbers as words (six, not 6)."
        )
    return text


def _identifier_list(value: Any, where: str) -> tuple[str, ...]:
    """Action-style names (lower-case letters and underscores), such as "formation_" or "patrol_marked"."""
    if not isinstance(value, list):
        raise PhraseFileError(f"{where}: must be a list of names")
    for item in value:
        if not isinstance(item, str) or not re.fullmatch(r"[a-z_]+", item):
            raise PhraseFileError(f"{where}: {item!r} must be lower-case letters and underscores")
    return tuple(value)


def _label_set(value: Any, where: str) -> frozenset[str]:
    """Report labels as written (upper case, such as "PLAYER INVENTORY"). Must be non-empty text."""
    if not isinstance(value, list):
        raise PhraseFileError(f"{where}: must be a list of labels")
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise PhraseFileError(f"{where}: each label must be non-empty text")
    return frozenset(" ".join(item.split()) for item in value)


def _phrase_list(value: Any, where: str, allow_empty: bool = True) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise PhraseFileError(f"{where}: must be a list of phrases")
    result = tuple(_phrase(item, where) for item in value)
    if not result and not allow_empty:
        raise PhraseFileError(f"{where}: needs at least one phrase")
    return result


def _word_list(value: Any, where: str) -> tuple[str, ...]:
    """A list of single lower-case words (or short phrases), in file order."""
    return _phrase_list(value, where)


def _word_set(value: Any, where: str) -> frozenset[str]:
    return frozenset(_word_list(value, where))


def _phrase_groups(value: Any, where: str) -> tuple[tuple[str, ...], ...]:
    """A list of phrases, each phrase given as a list of words: [["all", "of", "you"], ["team"]]."""
    if not isinstance(value, list):
        raise PhraseFileError(f"{where}: must be a list of word lists")
    groups: list[tuple[str, ...]] = []
    for item in value:
        if not isinstance(item, list) or not item:
            raise PhraseFileError(f"{where}: each entry must be a non-empty list of words")
        groups.append(tuple(_phrase(word, where) for word in item))
    return tuple(groups)


def _number_map(value: Any, where: str) -> dict[str, int]:
    if not isinstance(value, dict):
        raise PhraseFileError(f"{where}: must be a table of word = number")
    result: dict[str, int] = {}
    for word, number in value.items():
        if isinstance(number, bool) or not isinstance(number, int):
            raise PhraseFileError(f"{where}: {word} must be a whole number")
        result[_phrase(word, where)] = number
    return result


def _bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise PhraseFileError(f"{where} must be true or false")
    return value


def _command(raw: Any, index: int, seen: set[str]) -> CommandEntry:
    if not isinstance(raw, dict):
        raise PhraseFileError(f"[[command]] entry {index} is not a table")
    action = raw.get("action")
    if not isinstance(action, str) or not _ACTION.fullmatch(action):
        raise PhraseFileError(f"[[command]] entry {index}: action must be lower-case letters and underscores")
    where = f"command '{action}'"
    if action in seen:
        raise PhraseFileError(f"{where} is listed twice; each action must be unique")
    seen.add(action)
    _check_keys(raw, _COMMAND_KEYS, where)
    ack = raw.get("ack")
    if not isinstance(ack, str) or not ack.strip():
        raise PhraseFileError(f"{where}: ack must be the text the NPC says back")
    phrases = _phrase_list(raw.get("phrases"), f"{where} phrases", allow_empty=False)
    exact_only = _bool(raw.get("exact_only", False), f"{where}: exact_only")
    mark_place = _bool(raw.get("mark_place", False), f"{where}: mark_place")
    if exact_only:
        exact = phrases
    else:
        exact = _phrase_list(raw.get("exact", []), f"{where} exact")
        stray = [phrase for phrase in exact if phrase not in phrases]
        if stray:
            raise PhraseFileError(f"{where}: exact lists {stray}, which are not in phrases")
    return CommandEntry(action, ack.strip(), phrases, exact, mark_place)


def _prompt_text(value: Any, where: str) -> str:
    """A prompt is kept exactly as written; it only has to be non-empty text."""
    if not isinstance(value, str) or not value.strip():
        raise PhraseFileError(f"{where} must be non-empty text")
    return value


def _prompts(section: dict[str, Any]) -> Prompts:
    _check_keys(section, PROMPT_KEYS | {"personas"}, "[prompts]")
    _require_keys(section, PROMPT_KEYS | {"personas"}, "[prompts]")
    personas_raw = section["personas"]
    if not isinstance(personas_raw, dict):
        raise PhraseFileError("[prompts.personas] must be a table")
    _check_keys(personas_raw, PERSONA_KEYS, "[prompts.personas]")
    _require_keys(personas_raw, PERSONA_KEYS, "[prompts.personas]")
    texts = {key: _prompt_text(section[key], f"[prompts] {key}") for key in sorted(PROMPT_KEYS)}
    for key, declared in PROMPT_PLACEHOLDERS.items():
        _check_placeholders(texts[key], declared, f"[prompts] {key}")
    return Prompts(
        base_rules=texts["base_rules"],
        advice_rules=texts["advice_rules"],
        profile_rules=texts["profile_rules"],
        background_note=texts["background_note"],
        situation_frame=texts["situation_frame"],
        team_note=texts["team_note"],
        team_chat_note=texts["team_chat_note"],
        profile_request=texts["profile_request"],
        memory_rules=texts["memory_rules"],
        memory_request=texts["memory_request"],
        personas={relation: _prompt_text(personas_raw[relation], f"[prompts.personas] {relation}") for relation in sorted(PERSONA_KEYS)},
    )


def _check_placeholders(text: str, declared: frozenset[str], where: str) -> None:
    """The text must use exactly the placeholders declared for it, and no stray braces."""
    found = frozenset(_PLACEHOLDER.findall(text))
    if found != declared:
        want = ", ".join("{" + name + "}" for name in sorted(declared)) or "none"
        raise PhraseFileError(f"{where}: placeholders must be {want}, not the ones written here")
    left_over = _PLACEHOLDER.sub("", text)
    if "{" in left_over or "}" in left_over:
        raise PhraseFileError(f"{where}: stray brace. Only the placeholders named beside the key use braces.")


def _profiles(section: dict[str, Any]) -> dict[str, str]:
    """Fallback backgrounds: exactly soldier and civilian, each non-empty."""
    _check_keys(section, PROFILE_KEYS, "[profiles]")
    _require_keys(section, PROFILE_KEYS, "[profiles]")
    return {key: _prompt_text(section[key], f"[profiles] {key}") for key in sorted(PROFILE_KEYS)}


def _limits(settings: dict[str, Any]) -> dict[str, int]:
    """Reply length limits in characters. Each target must not be above its hard limit."""
    limits: dict[str, int] = {}
    for name in LIMIT_KEYS:
        value = settings.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise PhraseFileError(f"[settings] {name} must be a whole number of characters, 1 or more")
        limits[name] = value
    for target, hard in (("reply_target_chars", "reply_hard_chars"), ("advice_target_chars", "advice_hard_chars")):
        if limits[target] > limits[hard]:
            raise PhraseFileError(f"[settings] {target} ({limits[target]}) is larger than {hard} ({limits[hard]})")
    return limits


def _replies(section: dict[str, Any]) -> dict[str, str]:
    """Every reply must be present, non-empty, and use exactly the placeholders declared for it."""
    _check_keys(section, frozenset(REPLY_PLACEHOLDERS), "[replies]")
    _require_keys(section, frozenset(REPLY_PLACEHOLDERS), "[replies]")
    replies: dict[str, str] = {}
    for key in REPLY_PLACEHOLDERS:
        where = f"[replies] {key}"
        text = section[key]
        if not isinstance(text, str) or not text.strip():
            raise PhraseFileError(f"{where} must be non-empty text")
        found = frozenset(_PLACEHOLDER.findall(text))
        if found != REPLY_PLACEHOLDERS[key]:
            want = ", ".join("{" + name + "}" for name in sorted(REPLY_PLACEHOLDERS[key])) or "none"
            raise PhraseFileError(f"{where}: placeholders must be {want}, not the ones written here")
        if "{" in _PLACEHOLDER.sub("", text) or "}" in _PLACEHOLDER.sub("", text):
            raise PhraseFileError(f"{where}: stray brace. Only the placeholders named beside the key use braces.")
        replies[key] = text
    return replies


def parse_phrases(data: dict[str, Any]) -> Phrases:
    """Validate the decoded phrase file and build Phrases. Raises PhraseFileError naming the bad entry."""
    _check_keys(data, _TOP_KEYS, "the file")

    settings = _section(data, "settings")
    _check_keys(settings, _SETTING_KEYS, "[settings]")
    mark_delete = _section(data, "mark_delete")
    _check_keys(mark_delete, _MARK_DELETE_KEYS, "[mark_delete]")
    address = _section(data, "address")
    _check_keys(address, _ADDRESS_KEYS, "[address]")
    context = _section(data, "context")
    _check_keys(context, _CONTEXT_KEYS, "[context]")
    prompts = _prompts(_section(data, "prompts"))
    replies = _replies(_section(data, "replies"))
    profiles = _profiles(_section(data, "profiles"))
    limits = _limits(settings)

    max_words = settings.get("max_words", 6)
    one_word = settings.get("max_words_for_one_word_phrase", 2)
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 1:
        raise PhraseFileError("[settings] max_words must be a whole number of 1 or more")
    if not isinstance(one_word, int) or isinstance(one_word, bool) or one_word < 1:
        raise PhraseFileError("[settings] max_words_for_one_word_phrase must be a whole number of 1 or more")
    fuzzy = settings.get("fuzzy_ratio", 0.85)
    if isinstance(fuzzy, bool) or not isinstance(fuzzy, (int, float)) or not 0 < fuzzy <= 1:
        raise PhraseFileError("[settings] fuzzy_ratio must be a number above 0 and up to 1")
    mark_word = _phrase(settings.get("mark_word", "mark"), "[settings] mark_word")
    if " " in mark_word:
        raise PhraseFileError("[settings] mark_word must be one word")

    raw_commands = data.get("command")
    if not isinstance(raw_commands, list) or not raw_commands:
        raise PhraseFileError("the file has no [[command]] entries")
    seen: set[str] = set()
    commands = tuple(_command(raw, index, seen) for index, raw in enumerate(raw_commands, start=1))

    triggers_raw = context.get("triggers", {})
    if not isinstance(triggers_raw, dict):
        raise PhraseFileError("[context.triggers] must be a table of label = [words]")
    triggers = {str(label): _word_set(words, f"[context.triggers] {label}") for label, words in triggers_raw.items()}

    return Phrases(
        commands=commands,
        max_words=max_words,
        max_words_for_one_word_phrase=one_word,
        fuzzy_ratio=float(fuzzy),
        mark_word=mark_word,
        question_words=_word_set(settings.get("question_words", []), "[settings] question_words"),
        lead_ins=_phrase_groups(settings.get("lead_ins", []), "[settings] lead_ins"),
        team_lead_ins=_word_set(settings.get("team_lead_ins", []), "[settings] team_lead_ins"),
        team_colours=_word_set(settings.get("team_colours", []), "[settings] team_colours"),
        whole_utterance=frozenset(
            tuple(phrase.split())
            for phrase in _phrase_list(settings.get("whole_utterance_phrases", []), "[settings] whole_utterance_phrases")
        ),
        group_level_prefixes=_identifier_list(settings.get("group_level_prefixes", []), "[settings] group_level_prefixes"),
        group_level_actions=frozenset(_identifier_list(settings.get("group_level_actions", []), "[settings] group_level_actions")),
        mark_delete_verbs=_word_set(mark_delete.get("verbs", []), "[mark_delete] verbs"),
        mark_delete_numbers=_number_map(mark_delete.get("numbers", {}), "[mark_delete] numbers"),
        address_unit_keywords=_word_list(address.get("unit_keywords", []), "[address] unit_keywords"),
        address_numbers=_number_map(address.get("numbers", {}), "[address] numbers"),
        address_team_phrases=_phrase_groups(address.get("team_phrases", []), "[address] team_phrases"),
        address_distance_words=_word_set(address.get("distance_words", []), "[address] distance_words"),
        address_list_keywords=_word_set(address.get("list_keywords", []), "[address] list_keywords"),
        address_list_joiners=_word_set(address.get("list_joiners", []), "[address] list_joiners"),
        address_list_fillers=_word_set(address.get("list_fillers", []), "[address] list_fillers"),
        address_greetings=_word_set(address.get("greetings", []), "[address] greetings"),
        context_always=_label_set(context.get("always_labels", []), "[context] always_labels"),
        context_full_report=_phrase_list(context.get("full_report_phrases", []), "[context] full_report_phrases"),
        context_advice=_phrase_list(context.get("advice_phrases", []), "[context] advice_phrases"),
        context_triggers=triggers,
        prompts=prompts,
        replies=replies,
        profiles=profiles,
        reply_target_chars=limits["reply_target_chars"],
        reply_hard_chars=limits["reply_hard_chars"],
        advice_target_chars=limits["advice_target_chars"],
        advice_hard_chars=limits["advice_hard_chars"],
    )


PHRASES: Phrases = load_phrases(phrase_file_path())
