import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from roster import RosterEntry  # noqa: E402
from team import CHAT_ONE_SPEAKER, MODE_CHAT, MODE_ORDER, ORDER_ONE_SPEAKER, ORDER_TWO_SPEAKERS, pick_speakers  # noqa: E402

ROSTER = [RosterEntry("n1", "A"), RosterEntry("n2", "B"), RosterEntry("n3", "C")]


def test_order_odds_are_roughly_60_20_20():
    rng = random.Random(1)
    counts = Counter(len(pick_speakers(ROSTER, MODE_ORDER, rng)) for _ in range(20000))
    assert abs(counts[1] / 20000 - ORDER_ONE_SPEAKER) < 0.02
    assert abs(counts[2] / 20000 - ORDER_TWO_SPEAKERS) < 0.02
    assert abs(counts[0] / 20000 - (1 - ORDER_ONE_SPEAKER - ORDER_TWO_SPEAKERS)) < 0.02


def test_chat_always_has_one_or_two_speakers_roughly_65_35():
    rng = random.Random(2)
    counts = Counter(len(pick_speakers(ROSTER, MODE_CHAT, rng)) for _ in range(20000))
    assert set(counts) == {1, 2}
    assert abs(counts[1] / 20000 - CHAT_ONE_SPEAKER) < 0.02


def test_speakers_are_distinct_squadmates_from_the_roster():
    rng = random.Random(3)
    for _ in range(200):
        speakers = pick_speakers(ROSTER, MODE_CHAT, rng)
        assert len({s.unit_id for s in speakers}) == len(speakers)
        assert set(speakers) <= set(ROSTER)


def test_a_one_person_squad_never_gets_two_speakers():
    rng = random.Random(4)
    assert all(len(pick_speakers(ROSTER[:1], MODE_CHAT, rng)) == 1 for _ in range(200))


def test_empty_squad_has_no_speakers():
    assert pick_speakers([], MODE_CHAT, random.Random(5)) == []
    assert pick_speakers([], MODE_ORDER, random.Random(5)) == []


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError):
        pick_speakers(ROSTER, "shout", random.Random(6))
