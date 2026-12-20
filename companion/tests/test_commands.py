import pytest

from commands import COMMANDS, is_group_level, resolve, resolve_team_order



@pytest.mark.parametrize(
    "said, action",
    [
        ("hold fire", "hold_fire"),
        ("cease fire", "hold_fire"),
        ("fire", "open_fire"),
        ("open fire", "open_fire"),
        ("fire at will", "open_fire"),
        ("crouch", "crouch"),
        ("stand up", "stand"),
        ("on your feet", "stand"),
        ("get down", "prone"),
        ("prone", "prone"),
        ("follow me", "follow_me"),
        ("regroup", "regroup"),
        ("move here", "move_here"),
        ("go here", "move_here"),
        ("move there", "move_marked"),
        ("go there", "move_marked"),
        ("move to the mark", "move_marked"),

        ("column", "formation_column"),
        ("line", "formation_line"),
        ("wedge", "formation_wedge"),
        ("vee", "formation_vee"),
        ("echelon left", "formation_echelon_left"),
        ("echelon right", "formation_echelon_right"),
        ("stag column", "formation_stag_column"),
        ("staggered column", "formation_stag_column"),
        ("file formation", "formation_file"),
        ("diamond", "formation_diamond"),
        ("slow down", "speed_limited"),
        ("walking pace", "speed_limited"),
        ("normal speed", "speed_normal"),
        ("full speed", "speed_full"),
        ("double time", "speed_full"),
        ("sprint", "speed_full"),
        ("hold position", "hold_position"),
        ("stop", "hold_position"),
    ],
)
def test_phrase_maps_to_its_action(said, action):
    command = resolve(said)
    assert command is not None
    assert command.action == action
    assert command.ack


def test_longest_phrase_wins_so_hold_fire_is_not_fire():
    assert resolve("hold fire").action == "hold_fire"
    assert resolve("cease fire").action == "hold_fire"
    assert resolve("fire at will").action == "open_fire"
    assert resolve("fire").action == "open_fire"


def test_case_and_punctuation_do_not_matter():
    assert resolve("  Hold FIRE!  ").action == "hold_fire"
    assert resolve("Follow me, please.").action == "follow_me"


def test_phrase_must_match_whole_words():
    assert resolve("fireplace") is None
    assert resolve("lineup") is None


def test_unknown_speech_is_not_a_command():
    assert resolve("what do you see") is None
    assert resolve("") is None


def test_long_speech_is_never_a_command():
    assert resolve("I think we should maybe hold fire until the others get here") is None


def test_questions_are_never_commands():
    assert resolve("where did the fire come from") is None
    assert resolve("what is the wedge") is None


def test_every_action_is_unique_and_has_phrases_and_an_ack():
    actions = [c.action for c in COMMANDS]
    assert len(actions) == len(set(actions))
    for command in COMMANDS:
        assert command.phrases and command.ack


def test_questions_with_contractions_are_never_commands():
    for said in ["where's the line", "what's the fire", "what's the best line of attack", "who's on the wedge"]:
        assert resolve(said) is None, said


def test_a_single_common_word_is_only_an_order_when_it_is_nearly_alone():
    assert resolve("fire") is not None
    assert resolve("fire now") is not None
    assert resolve("stop the truck") is None
    assert resolve("can you see the wedge") is None
    assert resolve("is that a line of trees") is None


def test_multi_word_phrases_still_work_inside_a_short_sentence():
    assert resolve("everyone hold fire now") is not None
    assert resolve("all of you follow me please").action == "follow_me"


def test_team_order_drops_the_address_lead_in_words():
    assert resolve_team_order("tell to crouch").action == "crouch"
    assert resolve_team_order("tell the to crouch").action == "crouch"
    assert resolve_team_order("the to get down").action == "prone"
    assert resolve_team_order("hey hold fire").action == "hold_fire"


def test_team_order_still_ignores_ordinary_speech():
    assert resolve_team_order("tell to how are you holding up") is None
    assert resolve_team_order("the line of trees ahead") is None


def test_bare_file_is_never_an_order_so_ordinary_talk_is_safe():
    assert resolve("file") is None
    assert resolve("send me the file from the armoury") is None


def test_formation_and_speed_actions_are_group_level_and_others_are_not():
    assert all(is_group_level(c.action) for c in COMMANDS if c.action.startswith(("formation_", "speed_")))
    assert not is_group_level("hold_position")
    assert not is_group_level("follow_me")

