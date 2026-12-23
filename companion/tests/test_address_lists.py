from address import KIND_UNIT, resolve_address
from commands import resolve
from roster import parse_roster

ROSTER = parse_roster("ROSTER: n1=Jones=1;n2=Dylan=2;n3=Lewis=3;n4=Carter=4;n5=Miller=5")


def names(text):
    address = resolve_address(text, ROSTER)
    return address.kind, [entry.name for entry in address.entries], address.remove_from(text)


def test_names_said_in_a_row_are_one_list():
    kind, who, rest = names("Jones Dylan Lewis assign team yellow")
    assert kind == KIND_UNIT and who == ["Jones", "Dylan", "Lewis"]
    assert rest == "assign team yellow"


def test_comma_separated_names_then_a_team_colour_order():
    kind, who, rest = names("Jones, Dylan, assign team red")
    assert who == ["Jones", "Dylan"]
    assert resolve(rest).action == "team_red"


def test_unit_numbers_in_a_row_are_a_list_and_the_order_runs():
    kind, who, rest = names("2, 3, 4 assign team blue")
    assert who == ["Dylan", "Lewis", "Carter"]
    assert resolve(rest).action == "team_blue"


def test_a_name_then_a_distance_is_still_one_squadmate():
    kind, who, rest = names("Miller two hundred meters north")
    assert who == ["Miller"]


def test_a_name_then_a_plain_question_is_one_squadmate():
    kind, who, rest = names("Miller what do you see")
    assert who == ["Miller"] and rest == "what do you see"


def test_names_then_talk_are_all_addressed():
    kind, who, rest = names("Jones Dylan what do you see")
    assert who == ["Jones", "Dylan"] and rest == "what do you see"
