from profiles import ProfileStore, fallback_profile


def test_unknown_unit_has_no_profile():
    assert ProfileStore().get("unit-1") is None


def test_profile_is_kept_per_unit():
    store = ProfileStore()
    store.put("unit-1", "Likes fishing.")
    store.put("unit-2", "Hates rain.")
    assert store.get("unit-1") == "Likes fishing."
    assert store.get("unit-2") == "Hates rain."


def test_least_recently_used_profile_is_forgotten_first():
    store = ProfileStore(max_units=2)
    store.put("a", "A")
    store.put("b", "B")
    store.get("a")  # a is now the most recently used
    store.put("c", "C")
    assert store.get("b") is None
    assert store.get("a") == "A"
    assert store.get("c") == "C"


def test_fallback_profile_differs_by_role_and_is_never_empty():
    soldier = fallback_profile("soldier")
    civilian = fallback_profile("civilian")
    assert soldier and civilian
    assert soldier != civilian


def test_max_units_must_be_positive():
    import pytest

    with pytest.raises(ValueError):
        ProfileStore(max_units=0)


def test_default_store_keeps_a_whole_session_of_npcs():
    store = ProfileStore()
    for i in range(60):
        store.put(f"unit-{i}", f"life {i}")
    assert store.get("unit-0") == "life 0"
