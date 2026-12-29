"""Squad memory: a few short facts from earlier talks, shared by the whole squad.

Every reply adds one exchange to a pending batch. When BATCH exchanges are pending, the model
boils them down to at most FACTS_PER_BATCH short facts ("Jones: from Chicago"). The facts are
kept oldest-first and dropped when they pass MAX_FACTS or MAX_CHARS, so only a small, bounded
amount is sent with each question. That keeps the API cost low.

Facts are stored in memory only: they are forgotten when the companion stops or
when the mod starts a new mission/game session (Engine.start receives a new session id).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Iterable

BATCH = 4  # exchanges condensed into one model call
FACTS_PER_BATCH = 3
MAX_FACTS = 12
MAX_CHARS = 800  # total characters of facts kept
FACT_CHARS = 120  # one fact, longer ones are cut
_BULLET = ("- ", "• ", "* ")


@dataclass(frozen=True)
class Exchange:
    speaker: str
    said: str  # what the player said to the squadmate
    reply: str  # what the squadmate answered


def render_exchanges(batch: Iterable[Exchange]) -> str:
    return "\n".join(f'- {e.speaker}: player said "{e.said}"; {e.speaker} answered "{e.reply}"' for e in batch)


def parse_facts(text: str) -> list[str]:
    """The fact lines from the model's answer. "NONE" or anything without bullets gives no facts."""
    facts: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        for bullet in _BULLET:
            if line.startswith(bullet):
                fact = " ".join(line[len(bullet):].split())[:FACT_CHARS]
                if fact and fact.upper() != "NONE":
                    facts.append(fact)
                break
    return facts[:FACTS_PER_BATCH]


def _size(facts: list[str]) -> int:
    return sum(len(fact) + 3 for fact in facts)  # " | " between facts


class SquadMemory:
    def __init__(self, batch: int = BATCH) -> None:
        if batch < 1:
            raise ValueError("batch must be at least 1")
        self._batch = batch
        self._facts: list[str] = []
        self._pending: list[Exchange] = []
        self._lock = threading.Lock()

    def facts(self) -> list[str]:
        with self._lock:
            return list(self._facts)

    def as_text(self) -> str:
        """One line for the prompt, or "" when there is nothing to remember."""
        facts = self.facts()
        return ("MEMORY: " + " | ".join(facts)) if facts else ""

    def add(self, speaker: str, said: str, reply: str) -> list[Exchange]:
        """Record one exchange. Returns the full batch to condense when it fills, else an empty list."""
        with self._lock:
            self._pending.append(Exchange(speaker=speaker or "Squad", said=said, reply=reply))
            if len(self._pending) < self._batch:
                return []
            batch, self._pending = self._pending, []
            return batch

    def merge(self, new_facts: Iterable[str]) -> None:
        with self._lock:
            for fact in new_facts:
                fact = " ".join(fact.split())[:FACT_CHARS]
                if fact and fact not in self._facts:
                    self._facts.append(fact)
            while self._facts and (len(self._facts) > MAX_FACTS or _size(self._facts) > MAX_CHARS):
                self._facts.pop(0)

    def clear(self) -> None:
        """Forget every fact and any exchanges waiting to be condensed (new game session)."""
        with self._lock:
            self._facts.clear()
            self._pending.clear()
