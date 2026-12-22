import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from address import KIND_NONE, KIND_TEAM, KIND_UNIT, resolve_address  # noqa: E402
from roster import KIND_AMBIGUOUS, RosterEntry, parse_roster  # noqa: E402

ROSTER = [
    RosterEntry("n1", "John Miller", 1),
    RosterEntry("n2", "Sam Carter", 2),
    RosterEntry("n3", "Ana Lopez", 3),
]


def test_unit_number_as_digit_or_word_addresses_that_unit():
    assert resolve_address("unit 2 hold position", ROSTER).entries == [ROSTER[1]]
    assert resolve_address("number two hold position", ROSTER).entries == [ROSTER[1]]
    assert resolve_address("soldier 3 crouch", ROSTER).entries == [ROSTER[2]]
    assert resolve_address("man one crouch", ROSTER).entries == [ROSTER[0]]


def test_unit_address_kind_and_phrase():
    a = resolve_address("unit 2 hold position", ROSTER)
    assert (a.kind, a.phrase) == (KIND_UNIT, "unit 2")
    assert a.remove_from("unit 2 hold position") == "hold position"


def test_a_number_without_a_keyword_or_a_known_unit_is_not_an_address():
    assert resolve_address("move two meters", ROSTER).kind == KIND_NONE
    assert resolve_address("man two hundred meters away", ROSTER).kind == KIND_NONE
    assert resolve_address("unit 7 follow me", ROSTER).kind == KIND_NONE


def test_keyword_and_number_must_be_neighbouring_words():
    # "two" is not unit two here; "guys" is the team word, so the team is addressed.
    assert resolve_address("hey man, two guys go left", ROSTER).kind == KIND_TEAM


def test_unit_numbers_need_the_roster_to_carry_numbers():
    old = [RosterEntry("n1", "John Miller")]
    assert resolve_address("unit 1 crouch", old).kind == KIND_NONE


def test_team_words_at_the_start_or_end_address_the_team():
    for text in ("team follow me", "follow me team", "hey team, crouch", "everyone get down", "hold fire guys"):
        assert resolve_address(text, ROSTER).kind == KIND_TEAM, text


def test_team_words_anywhere_in_the_sentence_address_the_team():
    for text in (
        "tell everyone to crouch",
        "the team, follow me",
        "tell the squad to crouch",
        "squad hold fire",
        "hey squad follow me",
        "squad follow me",
        "follow me squad",
        "hey team, hold fire",
    ):
        assert resolve_address(text, ROSTER).kind == KIND_TEAM, text


def test_all_of_you_is_a_team_address_and_removed_as_one_phrase():
    a = resolve_address("all of you hold fire", ROSTER)
    assert a.kind == KIND_TEAM
    assert a.remove_from("all of you hold fire") == "hold fire"


def test_team_word_inside_a_possessive_does_not_address_the_team():
    assert resolve_address("my team's gear is ready", ROSTER).kind == KIND_NONE


def test_team_remove_from_strips_the_team_word_wherever_it_is():
    assert resolve_address("Team, follow me", ROSTER).remove_from("Team, follow me") == "follow me"
    assert resolve_address("tell everyone to crouch", ROSTER).remove_from("tell everyone to crouch") == "tell to crouch"


def test_name_beats_unit_number_beats_team():
    assert resolve_address("Miller team follow me", ROSTER).kind == KIND_UNIT
    assert resolve_address("Miller team follow me", ROSTER).entries == [ROSTER[0]]
    assert resolve_address("unit 2 team hold", ROSTER).entries == [ROSTER[1]]


def test_a_shared_name_is_ambiguous():
    roster = [RosterEntry("n1", "John Miller", 1), RosterEntry("n2", "Pete Miller", 2)]
    a = resolve_address("Miller report", roster)
    assert a.kind == KIND_AMBIGUOUS
    assert [e.unit_id for e in a.entries] == ["n1", "n2"]


def test_ambiguous_name_resolves_to_the_marked_unit_when_he_is_one_of_them():
    roster = [RosterEntry("n1", "John Miller", 1), RosterEntry("n2", "Pete Miller", 2)]
    a = resolve_address("Miller report", roster, marked_unit="n2")
    assert a.kind == KIND_UNIT
    assert a.entries == [roster[1]]


def test_ambiguous_name_still_asks_when_the_marked_unit_is_not_one_of_them():
    roster = [RosterEntry("n1", "John Miller", 1), RosterEntry("n2", "Pete Miller", 2)]
    assert resolve_address("Miller report", roster, marked_unit="n9").kind == KIND_AMBIGUOUS
    assert resolve_address("Miller report", roster, marked_unit="").kind == KIND_AMBIGUOUS


def test_a_unique_name_is_never_overridden_by_the_marked_unit():
    a = resolve_address("Carter report", ROSTER, marked_unit="n1")
    assert a.entries == [ROSTER[1]]


def test_marked_unit_with_an_unrelated_name_falls_through_to_team_rules():
    assert resolve_address("team follow me", ROSTER, marked_unit="n1").kind == KIND_TEAM


def test_roster_line_carries_the_unit_number_and_old_format_still_parses():
    report = "ROSTER: n1=John Miller=1;n2=Sam Carter=2;n3=Ana Lopez"
    assert parse_roster(report) == [
        RosterEntry("n1", "John Miller", 1),
        RosterEntry("n2", "Sam Carter", 2),
        RosterEntry("n3", "Ana Lopez", None),
    ]


# -- bare unit numbers and lead lists (sections 3 and 4) -------------------------------

NUMBERED = [
    RosterEntry("n1", "John Miller", 1),
    RosterEntry("n2", "Sam Carter", 2),
    RosterEntry("n3", "Ana Lopez", 3),
]


def test_a_bare_number_first_addresses_that_unit():
    a = resolve_address("two, follow me", NUMBERED)
    assert (a.kind, a.entries) == (KIND_UNIT, [NUMBERED[1]])
    assert a.remove_from("two, follow me") == "follow me"


def test_a_bare_number_as_a_digit_or_word_both_work():
    assert resolve_address("3 hold position", NUMBERED).entries == [NUMBERED[2]]
    assert resolve_address("one, crouch", NUMBERED).entries == [NUMBERED[0]]


def test_a_distance_after_a_number_is_not_an_address():
    assert resolve_address("two hundred meters north", NUMBERED).kind == KIND_NONE
    assert resolve_address("three meters left", NUMBERED).kind == KIND_NONE


def test_a_number_later_in_the_sentence_is_not_an_address():
    assert resolve_address("we should move two units north", NUMBERED).kind == KIND_NONE


def test_a_lone_number_with_nothing_after_it_is_not_an_address():
    assert resolve_address("two", NUMBERED).kind == KIND_NONE


def test_unit_two_and_a_name_first_still_work_with_the_bare_rule():
    assert resolve_address("unit two", NUMBERED).entries == [NUMBERED[1]]
    assert resolve_address("Miller two", NUMBERED).entries == [NUMBERED[0]]


def test_a_lead_list_of_numbers_addresses_each_unit():
    a = resolve_address("one and three, hold fire", NUMBERED)
    assert (a.kind, a.entries) == (KIND_UNIT, [NUMBERED[0], NUMBERED[2]])
    assert a.remove_from("one and three, hold fire") == "hold fire"


def test_a_lead_list_of_names_and_units_with_the_keyword():
    a = resolve_address("Carter and Miller, move here", NUMBERED)
    assert [e.unit_id for e in a.entries] == ["n2", "n1"]
    b = resolve_address("units one and two hold position", NUMBERED)
    assert [e.unit_id for e in b.entries] == ["n1", "n2"]


def test_a_dangling_and_is_not_taken_into_the_address():
    a = resolve_address("one and then hold fire", NUMBERED)
    assert a.kind == KIND_UNIT and a.entries == [NUMBERED[0]]
    assert a.remove_from("one and then hold fire") == "and then hold fire"


def test_a_single_name_is_not_a_lead_list():
    a = resolve_address("Miller hold fire", NUMBERED)
    assert a.entries == [NUMBERED[0]]


def test_consecutive_unit_numbers_form_a_list_without_and():
    a = resolve_address("2, 3 assign team blue", NUMBERED)
    assert (a.kind, a.entries) == (KIND_UNIT, [NUMBERED[1], NUMBERED[2]])
    assert a.remove_from("2, 3 assign team blue") == "assign team blue"


def test_fillers_after_a_number_list_belong_to_the_address():
    a = resolve_address("3, 4 should assign team red", NUMBERED + [RosterEntry("n4", "Ben Ross", 4)])
    assert [e.unit_id for e in a.entries] == ["n3", "n4"]
    assert a.remove_from("3, 4 should assign team red") == "assign team red"


def test_a_name_then_a_number_is_not_a_list():
    assert resolve_address("Miller 2 follow me", NUMBERED).entries == [NUMBERED[0]]


def test_a_named_list_is_recognised_for_talk_without_an_order():
    roster = [RosterEntry("n1", "John Jones", 1), RosterEntry("n2", "Sam Davis", 2)]
    a = resolve_address("Jones and Davis, how you doing today?", roster)
    assert [e.unit_id for e in a.entries] == ["n1", "n2"]
