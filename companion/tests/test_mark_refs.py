from mark_refs import MARKED_TEXT, NO_TARGET_TEXT, report_refs, split_reply

REPORT_LINES = "\n".join(
    [
        "YOU: Bravo 2, rifleman.",
        "ENEMY: Enemy, spotted, grid 036-110, altitude difference 0 m. [ref E1]",
        "VEHICLE: Truck (Enemy), crew 2, north east, 300 m. [ref V1]",
        "CIVILIANS: Civilian, grid 036-111, stance up. [ref C1]",
        "MARKED: the player marked Enemy, spotted by you. [ref M]",
        "SQUAD: 3 men.",
    ]
)


def test_report_refs_lists_every_tagged_line_and_nothing_else():
    assert report_refs(REPORT_LINES) == {"E1", "V1", "C1", "M"}
    assert report_refs("YOU: Bravo 2.\nSQUAD: alone.") == frozenset()


def test_a_valid_tag_gives_its_ref_and_is_removed_from_the_text():
    text, ref = split_reply("Enemy truck, grid 036-110. [MARK:V1]", {"V1", "M"})
    assert (text, ref) == ("Enemy truck, grid 036-110.", "V1")


def test_the_mark_tag_may_sit_anywhere_in_the_reply():
    text, ref = split_reply("[MARK:M] That is the spot, grid 036-110.", {"M"})
    assert (text, ref) == ("That is the spot, grid 036-110.", "M")


def test_an_unknown_ref_is_dropped_and_no_mark_is_placed():
    text, ref = split_reply("Over there, grid 036-110. [MARK:E9]", {"E1"})
    assert ref == ""
    assert text == "Over there, grid 036-110."


def test_an_unknown_ref_alone_says_it_does_not_know_where_that_is():
    text, ref = split_reply("[MARK:E9]", {"E1"})
    assert (text, ref) == (NO_TARGET_TEXT, "")


def test_a_tag_only_reply_with_a_valid_ref_says_marked():
    assert split_reply("[MARK:E1]", {"E1"}) == (MARKED_TEXT, "E1")


def test_only_the_first_valid_tag_is_used_and_the_rest_are_logged(caplog):
    with caplog.at_level("INFO", logger="companion.mark_refs"):
        text, ref = split_reply("Two of them, grid 036-110. [MARK:E1] [MARK:V1] [MARK:C7]", {"E1", "V1"})
    assert ref == "E1"
    assert text == "Two of them, grid 036-110."
    assert "C7" in caplog.text


def test_reply_without_tags_is_unchanged():
    assert split_reply("Copy that.", {"E1"}) == ("Copy that.", "")


def test_ref_echoed_from_the_report_is_stripped_from_the_text():
    text, ref = split_reply("Truck, north east. [ref V1] [MARK:V1]", {"V1"})
    assert (text, ref) == ("Truck, north east.", "V1")
