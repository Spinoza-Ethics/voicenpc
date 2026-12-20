"""Which squadmates speak when the player addresses the whole team.

All odds live here so they can be tuned in one place. Tests pass a seeded
random.Random; the engine uses one by default.
"""

from __future__ import annotations

import random

from roster import RosterEntry

MODE_ORDER = "order"
MODE_CHAT = "chat"

# An order to the team: one squadmate acknowledges 60% of the time, two 20%, nobody 20%.
ORDER_ONE_SPEAKER = 0.60
ORDER_TWO_SPEAKERS = 0.20  # cumulative: a roll below ORDER_ONE + ORDER_TWO means two

# Team conversation: one squadmate answers 65% of the time, two 35%. Never nobody.
CHAT_ONE_SPEAKER = 0.65


def pick_speakers(roster: list[RosterEntry], mode: str, rng: random.Random) -> list[RosterEntry]:
    """Choose the squadmates who speak, in speaking order, without repeats."""
    if not roster:
        return []
    if mode == MODE_ORDER:
        roll = rng.random()
        if roll < ORDER_ONE_SPEAKER:
            count = 1
        elif roll < ORDER_ONE_SPEAKER + ORDER_TWO_SPEAKERS:
            count = 2
        else:
            count = 0
    elif mode == MODE_CHAT:
        count = 1 if rng.random() < CHAT_ONE_SPEAKER else 2
    else:
        raise ValueError(f"unknown speaker mode: {mode}")
    return rng.sample(roster, min(count, len(roster)))
