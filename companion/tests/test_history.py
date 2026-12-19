import pytest

from history import PerUnitHistory


def test_keeps_only_last_five_turns_per_unit():
    h = PerUnitHistory(max_turns=5)
    for i in range(8):
        h.add("unit-a", f"user {i}", f"assistant {i}")
    turns = h.turns("unit-a")
    assert len(turns) == 5
    assert [t.user for t in turns] == [f"user {i}" for i in range(3, 8)]
    assert turns[-1].assistant == "assistant 7"


def test_each_unit_has_its_own_history():
    h = PerUnitHistory()
    h.add("a", "hello from a", "hi a")
    assert h.turns("b") == []
    assert h.turns("a")[0].user == "hello from a"


def test_least_recently_used_unit_is_forgotten_beyond_max_units():
    h = PerUnitHistory(max_turns=5, max_units=2)
    h.add("u1", "x", "y")
    h.add("u2", "x", "y")
    h.turns("u1")  # touch u1 so u2 becomes the oldest
    h.add("u3", "x", "y")
    assert h.turns("u2") == []
    assert len(h.turns("u1")) == 1


def test_clear_forgets_everything():
    h = PerUnitHistory()
    h.add("a", "b", "c")
    h.clear()
    assert h.turns("a") == []


@pytest.mark.parametrize("kwargs", [{"max_turns": 0}, {"max_units": 0}])
def test_rejects_zero_caps(kwargs):
    with pytest.raises(ValueError):
        PerUnitHistory(**kwargs)
