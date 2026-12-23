from address import resolve_address
from roster import RosterEntry

ROSTER = [RosterEntry("n1", "Lewis", 1), RosterEntry("n2", "Miller", 2)]


def names(transcript):
    return [e.name for e in resolve_address(transcript, ROSTER).entries]


def test_greeted_name_wins_over_a_later_name():
    assert names("yo lewis where is miller from") == ["Lewis"]


def test_misheard_greeted_name_still_wins_over_a_later_name():
    assert names("yo luis where is miller from") == ["Lewis"]


def test_a_greeting_with_no_name_close_to_a_squadmate_does_not_address_anyone():
    assert names("hey there where is miller from") == ["Miller"]
    assert names("ok what is the plan") == []


def test_the_greeting_rule_leaves_a_plain_name_alone():
    assert names("miller where are you from") == ["Miller"]
