"""Help speech-to-text get squadmate names and order words right.

Two parts, both pure functions so they are unit-testable without whisper:

- whisper_prompt(): the initial prompt given to whisper, listing the squad names
  and the order phrases, so whisper prefers them when it is unsure.
- correct(): after transcription, a word that is close to a squad name is replaced
  by that name (difflib ratio >= 0.8; names of 3+ letters). Order words are common
  English, so they need ratio >= 0.9 and a 5+ letter word. Ordinary speech
  ("over", "three") is left alone.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable

from commands import COMMANDS

CORRECTION_RATIO = 0.8  # squad names
ORDER_WORD_RATIO = 0.9  # order words: common English, so only near-exact misspellings
MIN_NAME_LENGTH = 3
MIN_ORDER_WORD_LENGTH = 4  # order words shorter than this are never prompt or correction candidates
MIN_ORDER_TOKEN_LENGTH = 5  # a transcript word this short is never corrected to an order word
PROMPT_LIMIT = 600  # characters; whisper's prompt budget is small

_TOKEN = re.compile(r"[A-Za-z']+")


def _order_words() -> list[str]:
    """Distinct order-phrase words in table order, short words removed."""
    seen: dict[str, None] = {}
    for command in COMMANDS:
        for phrase in command.phrases:
            for word in phrase.split():
                if len(word) >= MIN_ORDER_WORD_LENGTH:
                    seen.setdefault(word, None)
    return list(seen)


def _name_parts(names: Iterable[str]) -> list[str]:
    parts: dict[str, None] = {}
    for name in names:
        for part in _TOKEN.findall(name):
            if len(part) >= MIN_NAME_LENGTH:
                parts.setdefault(part, None)
    return list(parts)


def whisper_prompt(names: Iterable[str]) -> str:
    """Initial prompt for whisper: the squad names, then the order phrases. Empty if no names."""
    squad = _name_parts(names)
    if not squad:
        return ""
    phrases = ", ".join(_order_words())
    prompt = f"Squad: {', '.join(squad)}. Orders: {phrases}."
    return prompt[:PROMPT_LIMIT]


def correct(transcript: str, names: Iterable[str]) -> str:
    """Replace misheard words that are close to a squad name or an order word.

    Names use CORRECTION_RATIO. Order words are common English ("over", "three"
    are close to "cover", "there"), so they need the stricter ORDER_WORD_RATIO
    and a token of at least MIN_ORDER_TOKEN_LENGTH letters. With no squad names
    there is nothing to correct against, so the transcript is returned unchanged.
    """
    squad = _name_parts(names)
    if not squad:
        return transcript
    name_words = {part.lower(): part for part in squad}
    order_words = {word.lower(): word.lower() for word in _order_words()}
    known = {**order_words, **name_words}

    def fix(match: re.Match[str]) -> str:
        token = match.group(0)
        lower = token.lower()
        if len(token) < MIN_NAME_LENGTH or lower in known:
            return token
        best, best_ratio = token, 0.0
        for candidate, replacement in name_words.items():
            # A three-letter name ("Sam") is close to common words ("same"): demand a near-exact match.
            needed = ORDER_WORD_RATIO if len(candidate) <= MIN_NAME_LENGTH else CORRECTION_RATIO
            ratio = SequenceMatcher(None, lower, candidate).ratio()
            if ratio >= needed and ratio > best_ratio:
                best, best_ratio = replacement, ratio
        if len(token) >= MIN_ORDER_TOKEN_LENGTH:
            for candidate, replacement in order_words.items():
                ratio = SequenceMatcher(None, lower, candidate).ratio()
                if ratio >= ORDER_WORD_RATIO and ratio > best_ratio:
                    best, best_ratio = replacement, ratio
        return best

    return _TOKEN.sub(fix, transcript)
