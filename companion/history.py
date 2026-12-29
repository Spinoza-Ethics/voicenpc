"""Conversation memory, kept separately for each NPC.

A turn is one user utterance plus the assistant reply to it. Only the transcript
and the reply are stored, never the situation report, to keep requests small.
History stays in this process only; a new mission/game session clears it.
"""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Turn:
    user: str
    assistant: str


class PerUnitHistory:
    """Last `max_turns` turns for each NPC, for at most `max_units` NPCs.

    The least recently used NPC is forgotten first.
    """

    def __init__(self, max_turns: int = 5, max_units: int = 20) -> None:
        if max_turns < 1 or max_units < 1:
            raise ValueError("max_turns and max_units must be at least 1")
        self._max_turns = max_turns
        self._max_units = max_units
        self._units: OrderedDict[str, deque[Turn]] = OrderedDict()

    def turns(self, unit_id: str) -> list[Turn]:
        turns = self._units.get(unit_id)
        if turns is None:
            return []
        self._units.move_to_end(unit_id)
        return list(turns)

    def add(self, unit_id: str, user: str, assistant: str) -> None:
        turns = self._units.get(unit_id)
        if turns is None:
            turns = deque(maxlen=self._max_turns)
            self._units[unit_id] = turns
        turns.append(Turn(user=user, assistant=assistant))
        self._units.move_to_end(unit_id)
        while len(self._units) > self._max_units:
            self._units.popitem(last=False)

    def clear(self) -> None:
        self._units.clear()
