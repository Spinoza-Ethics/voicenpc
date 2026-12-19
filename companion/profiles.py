"""Made-up life details for each NPC, kept for the session.

A profile is generated once per unit (see Engine) and reused, so an NPC stays
consistent across talks. The store forgets the least recently used unit first.
"""

from __future__ import annotations

from collections import OrderedDict

from context_slices import ROLE_CIVILIAN, ROLE_SOLDIER

FALLBACK_PROFILES = {
    ROLE_SOLDIER: "You have been in the army for a few years and keep your head down. You miss a quiet cup of tea.",
    ROLE_CIVILIAN: "You run a small place on the edge of town and know everyone's business. You worry about your family.",
}


def fallback_profile(role: str) -> str:
    return FALLBACK_PROFILES.get(role, FALLBACK_PROFILES[ROLE_CIVILIAN])


class ProfileStore:
    """One profile per NPC for the whole session. 200 covers any realistic mission."""

    def __init__(self, max_units: int = 200) -> None:
        if max_units < 1:
            raise ValueError("max_units must be at least 1")
        self._max_units = max_units
        self._profiles: OrderedDict[str, str] = OrderedDict()

    def get(self, unit_id: str) -> str | None:
        profile = self._profiles.get(unit_id)
        if profile is not None:
            self._profiles.move_to_end(unit_id)
        return profile

    def put(self, unit_id: str, profile: str) -> None:
        self._profiles[unit_id] = profile
        self._profiles.move_to_end(unit_id)
        while len(self._profiles) > self._max_units:
            self._profiles.popitem(last=False)
