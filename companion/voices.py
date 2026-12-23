"""Which Kokoro voice each squadmate, enemy and civilian speaks with.

Each unit gets one voice the first time it speaks, and keeps it for the session. Units
of the same relation draw from the same pool in order, so squadmates sound different from
each other and from enemies and civilians. When a pool runs out, voices repeat.
"""

from __future__ import annotations

from typing import Iterable

# Kokoro v1.0 voice names (see kokoro-onnx VOICES list). af/am are American, bf/bm British.
POOLS: dict[str, tuple[str, ...]] = {
    "friendly": ("am_adam", "am_michael", "bm_george", "bm_lewis", "am_eric", "am_liam"),
    "enemy": ("am_fenrir", "am_puck", "bm_daniel", "am_onyx"),
    "civilian": ("af_bella", "af_sarah", "af_nicole", "bf_emma", "bf_isabella", "af_heart"),
}
DEFAULT_RELATION = "friendly"


class VoiceBook:
    def __init__(self, available: Iterable[str] | None = None) -> None:
        """`available` is the set of voices the loaded model has. Missing names are dropped from the pools."""
        allowed = set(available) if available is not None else None
        self._pools: dict[str, tuple[str, ...]] = {}
        for relation, names in POOLS.items():
            kept = tuple(n for n in names if allowed is None or n in allowed)
            self._pools[relation] = kept or _fallback(allowed)
        self._assigned: dict[str, str] = {}
        self._next: dict[str, int] = {relation: 0 for relation in POOLS}

    def voice_for(self, unit_id: str, relation: str) -> str:
        """The voice this unit speaks with. The same unit always gets the same voice."""
        if unit_id in self._assigned:
            return self._assigned[unit_id]
        key = relation if relation in self._pools else DEFAULT_RELATION
        pool = self._pools[key]
        voice = pool[self._next[key] % len(pool)]
        self._next[key] += 1
        self._assigned[unit_id] = voice
        return voice


def _fallback(allowed: set[str] | None) -> tuple[str, ...]:
    if allowed:
        return (sorted(allowed)[0],)
    return ("af_sarah",)
