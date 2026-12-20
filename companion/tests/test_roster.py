from roster import RosterEntry, match_name, parse_marked_unit, parse_roster, strip_roster

REPORT = "\n".join(
    [
        "YOU: Bravo 2, rifleman.",
        "ROSTER: n1=John Miller;n2=Sam Carter;n3=Ana Lopez",
        "TIME: 14:05.",
    ]
)

MILLER = RosterEntry("n1", "John Miller")
CARTER = RosterEntry("n2", "Sam Carter")
LOPEZ = RosterEntry("n3", "Ana Lopez")
ROSTER = [MILLER, CARTER, LOPEZ]


def test_roster_is_parsed_from_the_report():
    assert parse_roster(REPORT) == ROSTER


def test_missing_or_garbled_roster_is_empty():
    assert parse_roster("YOU: x") == []
    assert parse_roster("ROSTER: ;;=;n9=") == []


def test_roster_line_is_removed_and_other_lines_are_kept():
    assert strip_roster(REPORT) == "YOU: Bravo 2, rifleman.\nTIME: 14:05."


def test_marked_unit_is_read_from_the_report_when_present():
    assert parse_marked_unit(REPORT + "\nMARKED_UNIT: n2") == "n2"


def test_marked_unit_is_empty_when_the_report_has_none():
    assert parse_marked_unit(REPORT) == ""


def test_marked_unit_line_is_removed_before_the_model_sees_the_report():
    assert strip_roster(REPORT + "\nMARKED_UNIT: n2") == "YOU: Bravo 2, rifleman.\nTIME: 14:05."


def test_last_name_addresses_a_squadmate():
    m = match_name("Miller, what do you see?", ROSTER)
    assert (m.kind, m.entries) == ("one", [MILLER])


def test_first_name_and_full_name_also_match_case_insensitively():
    assert match_name("hey sam get down", ROSTER).entries == [CARTER]
    assert match_name("ANA LOPEZ report", ROSTER).entries == [LOPEZ]


def test_names_match_whole_words_only():
    assert match_name("millers crossing is ahead", ROSTER).kind == "none"


def test_nobody_named_is_none():
    m = match_name("what do you see", ROSTER)
    assert (m.kind, m.entries) == ("none", [])


def test_two_squadmates_sharing_a_name_is_ambiguous():
    roster = [RosterEntry("n1", "John Miller"), RosterEntry("n2", "Pete Miller")]
    m = match_name("Miller report", roster)
    assert m.kind == "ambiguous"
    assert m.phrase == "miller"
    assert [e.unit_id for e in m.entries] == ["n1", "n2"]


def test_full_name_resolves_what_the_last_name_leaves_ambiguous():
    roster = [RosterEntry("n1", "John Miller"), RosterEntry("n2", "Pete Miller")]
    assert match_name("Pete Miller report", roster).entries == [roster[1]]


def test_the_matched_phrase_is_returned_so_it_can_be_removed_from_the_order():
    m = match_name("Miller hold fire", ROSTER)
    assert m.remove_from("Miller hold fire") == "hold fire"


def test_accents_do_not_stop_a_name_matching():
    roster = [RosterEntry("n1", "Jos\u00e9 Garc\u00eda")]
    assert match_name("Jose what do you see", roster).entries == roster
    assert match_name("Garcia report", roster).entries == roster
    roster = [RosterEntry("n1", "Jose Garcia")]
    assert match_name("Garc\u00eda report", roster).entries == roster
