"""Personas and the shared rules for the AI reply.

The text lives in companion/voice.toml under [prompts], not here. This module
reads it from PHRASES, so edit that file to tune how each kind of NPC talks
(restart companion.exe to apply; no mod rebuild).
Each reply is generated from BASE_RULES plus the persona for the NPC's relation
to the player. The player's situation report goes in the user message.
"""

from __future__ import annotations

from phrases import PHRASES

RELATIONS = ("friendly", "enemy", "civilian")

BASE_RULES: str = PHRASES.prompts.base_rules
ADVICE_RULES: str = PHRASES.prompts.advice_rules
PERSONAS: dict[str, str] = dict(PHRASES.prompts.personas)


def normalize_relation(relation: str) -> str:
    """Map anything unexpected to a known relation (friendly by default)."""
    value = (relation or "").strip().lower()
    return value if value in PERSONAS else "friendly"


def system_instruction(relation: str, profile: str = "", advice: bool = False) -> str:
    """Rules, then the persona for the relation, then this NPC's background.

    Tactical advice to a friendly squad member uses ADVICE_RULES instead, since the
    reply must weigh the whole situation rather than answer a single fact.
    """
    if advice and normalize_relation(relation) == "friendly":
        text = ADVICE_RULES
    else:
        text = f"{BASE_RULES}\n\n{PERSONAS[normalize_relation(relation)]}"
    profile = profile.strip()
    if profile:
        text += PHRASES.prompts.background_note.format(profile=profile)
    return text
