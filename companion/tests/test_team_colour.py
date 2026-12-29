from address import KIND_COLOUR, KIND_TEAM, resolve_address
from commands import resolve, resolve_team_order
from roster import RosterEntry, parse_roster

ROSTER = [
    RosterEntry("n1", "Lewis", 1, "BLUE"),
    RosterEntry("n2", "Miller", 2, "YELLOW"),
    RosterEntry("n3", "Sam", 3, "MAIN"),
]


def addressed(transcript):
    address = resolve_address(transcript, ROSTER)
    return address.kind, address.colour


def order(transcript):
    address = resolve_address(transcript, ROSTER)
    command = resolve_team_order(address.remove_from(transcript))
    return command.action if command else None


def test_team_colour_then_an_order_addresses_that_colour():
    assert addressed("team blue hold fire") == (KIND_COLOUR, "BLUE")
    assert addressed("team yellow move") == (KIND_COLOUR, "YELLOW")
    assert addressed("blue team regroup") == (KIND_COLOUR, "BLUE")


def test_each_team_colour_orders_only_that_colour():
    assert order("team blue hold fire") == "hold_fire"
    assert order("team red regroup") == "regroup"
    assert order("team yellow move") == "move_marked"
    assert order("team yellow flank") == "flank_ask"
    assert order("team blue flank left") == "flank_left"
    assert order("team blue crouch") == "crouch"
    assert order("team blue wedge") == "formation_wedge"


def test_a_colour_word_inside_an_order_is_not_a_behaviour_order():
    # "yellow" alone means "stay aware"; with the team word before it, it names the team.
    assert addressed("team yellow move") == (KIND_COLOUR, "YELLOW")
    assert resolve("yellow").action == "behaviour_aware"


def test_a_team_colour_with_no_order_keeps_the_whole_team_path():
    assert addressed("team blue") == (KIND_TEAM, "")
    assert addressed("assign team blue") == (KIND_TEAM, "")
    assert addressed("team, follow me") == (KIND_TEAM, "")


def test_team_colour_talk_with_no_order_still_goes_to_the_colour_address():
    assert addressed("team blue, what do you see") == (KIND_COLOUR, "BLUE")


def test_white_is_the_default_main_team():
    assert addressed("team white hold fire") == (KIND_COLOUR, "MAIN")


def test_roster_reads_the_team_colour_and_still_accepts_the_old_format():
    entries = parse_roster("ROSTER: n1=Lewis=1=BLUE;n2=Miller=2=MAIN\nWhat is the mood")
    assert [(e.name, e.number, e.colour) for e in entries] == [("Lewis", 1, "BLUE"), ("Miller", 2, "MAIN")]
    old = parse_roster("ROSTER: n1=Lewis=1;n2=Sam Carter")
    assert [(e.name, e.number, e.colour) for e in old] == [("Lewis", 1, ""), ("Sam Carter", None, "")]


# -- the engine's routing of a colour address (stubs out speech, the focus and the team paths) --

from types import SimpleNamespace  # noqa: E402

import engine as engine_module  # noqa: E402


def _routed(transcript, roster=ROSTER):
    eng = engine_module.Engine.__new__(engine_module.Engine)
    out = []
    eng._set_focus = lambda *a, **k: None
    eng._emit = lambda result, final=False, **kwargs: out.append(result)
    eng._speak_ack = lambda result, generation, *args, **kwargs: None
    eng._team_talk = lambda *a, **k: out.append("talk")
    eng._team_order = lambda command, roster, job: out.append(("team", command.action))
    job = SimpleNamespace(name="Miller", relation="friendly", generation=0, unit_id="n1")
    eng._colour_address(resolve_address(transcript, roster), roster, transcript, job, 0.0)
    return out


def test_colour_order_goes_to_that_colour_only_as_a_unit_order():
    (result,) = _routed("team blue hold fire")
    assert (result.action, result.unit_id, result.scope) == ("hold_fire", "n1", "unit")


def test_colour_order_lists_every_squadmate_of_that_colour():
    roster = [RosterEntry("n2", "Miller", 2, "YELLOW"), RosterEntry("n4", "Ray", 4, "YELLOW"), RosterEntry("n3", "Sam", 3, "MAIN")]
    (result,) = _routed("team yellow regroup", roster)
    assert result.unit_id == "n2,n4" and result.action == "regroup"


def test_colour_group_order_stays_squad_wide_and_missing_colour_says_so():
    assert _routed("team blue wedge") == [("team", "formation_wedge")]
    (nobody,) = _routed("team red regroup")
    assert nobody.status == "nobody" and "team red" in nobody.text


def test_colour_talk_with_no_order_goes_to_the_team():
    assert _routed("team blue, what do you see") == ["talk"]
