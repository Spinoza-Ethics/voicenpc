import pytest

from history import History


def test_history_keeps_only_last_five_turns():
    h = History(max_turns=5)
    for i in range(8):
        h.add(f"user {i}", f"assistant {i}")
    turns = h.turns()
    assert len(h) == 5
    assert [t.user for t in turns] == [f"user {i}" for i in range(3, 8)]
    assert turns[-1].assistant == "assistant 7"


def test_history_default_cap_is_five():
    assert History().max_turns == 5


def test_history_clear_empties_it():
    h = History(2)
    h.add("a", "b")
    h.clear()
    assert len(h) == 0


def test_history_rejects_zero_cap():
    with pytest.raises(ValueError):
        History(0)
