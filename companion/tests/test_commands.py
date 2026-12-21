import pytest

from commands import COMMANDS, is_group_level, resolve, resolve_mark_delete, resolve_team_order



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


def test_a_fuzzy_phrase_is_still_an_order_when_a_word_is_slightly_off():
    assert resolve("hold fier").action == "hold_fire"


@pytest.mark.parametrize(
    "said, action",
    [
        ("can you get down behind that wall", "prone"),
        ("could you hold fire", "hold_fire"),
        ("please hold fire", "hold_fire"),
        ("let's follow me", "follow_me"),
        ("go ahead and sneak", "behaviour_stealth"),
        ("i want you to crouch", "crouch"),
        ("tell everyone to crouch", "crouch"),
        ("everyone hold fire now", "hold_fire"),
        ("get your heads down", "prone"),
        ("keep your heads down", "prone"),
        ("pick it up", "stand"),
        ("lock and load", "open_fire"),
        ("hey hold fire", "hold_fire"),
        ("hold fier", "hold_fire"),
    ],
)
def test_natural_phrasing_is_an_order(said, action):
    command = resolve(said)
    assert command is not None, said
    assert command.action == action


@pytest.mark.parametrize(
    "said",
    [
        "is that a line of trees",
        "stop the truck",
        "fire the flare",
        "what do you see up ahead",
        "can you see the wedge",
        "could you tell me where the line is",
        "the line of trees ahead",
        "please send the file over",
        "hold the fire until I tell you",
    ],
)
def test_ordinary_speech_with_order_words_is_not_an_order(said):
    assert resolve(said) is None, said


def test_fillers_do_not_count_towards_the_word_limit():
    assert resolve("could you please get down behind that wall").action == "prone"


def test_no_fuzzy_match_for_a_single_word_phrase():
    assert resolve("fyre") is None
    assert resolve("stoq") is None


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


@pytest.mark.parametrize(
    "said, action",
    [
        ("relax", "behaviour_safe"),
        ("at ease", "behaviour_safe"),
        ("stay alert", "behaviour_aware"),
        ("go stealth", "behaviour_stealth"),
        ("sneak", "behaviour_stealth"),
        ("combat ready", "behaviour_combat"),
        ("watch that", "watch_marked"),
        ("cover that", "watch_marked"),
        ("suppress that", "suppress_marked"),
        ("shoot that", "fire_marked"),
        ("engage that", "fire_marked"),
        ("patrol to the mark", "patrol_marked"),
        ("secure the mark", "secure_marked"),
        ("guard here", "guard_here"),
        ("reload", "reload"),
        ("hold the line", "no_retreat"),
        ("fall back", "retreat_ok"),
        ("get out", "leave_vehicle"),
        ("dismount", "leave_vehicle"),
        ("clear the marks", "mark_clear"),
        ("clear marks", "mark_clear"),
    ],
)
def test_new_orders_map_to_their_action(said, action):
    command = resolve(said)
    assert command is not None
    assert command.action == action


@pytest.mark.parametrize("said", ["mark that", "put that on my map", "mark that on the map"])
def test_mark_requests_are_not_squad_orders_so_the_npc_answers_them(said):
    # The NPC resolves the target from the conversation and its report (see mark_refs.py).
    assert resolve(said) is None


@pytest.mark.parametrize(
    "said",
    [
        "mark here", "mark there", "mark this spot", "mark this place", "mark over there",
        "mark the spot", "mark that spot", "mark the position", "mark that position", "drop a mark",
        "put a mark here", "place a mark", "mark the location",
    ],
)
def test_mark_here_phrases_place_a_voice_mark(said):
    assert resolve(said).action == "mark_here"


def test_mark_here_does_not_take_the_move_or_guard_phrases():
    assert resolve("move here").action == "move_here"
    assert resolve("go here").action == "move_here"
    assert resolve("guard here").action == "guard_here"


def test_did_you_miss_me_is_not_a_command():
    assert resolve("did you miss me") is None


@pytest.mark.parametrize(
    "said, number",
    [
        ("delete mark two", 2),
        ("delete mark 2", 2),
        ("remove mark two", 2),
        ("clear mark seven", 7),
        ("delete the mark five", 5),
        ("delete mark number twelve", 12),
        ("please delete mark 20", 20),
        ("delete mark 25", 25),
    ],
)
def test_delete_mark_reads_the_number(said, number):
    assert resolve_mark_delete(said) == number


@pytest.mark.parametrize(
    "said",
    [
        "clear the marks", "clear marks", "delete mark", "delete mark zero", "delete mark 0",
        "did you delete mark two", "delete mark twenty one", "delete mark two hundred", "mark two",
        "delete the truck",
    ],
)
def test_not_a_delete_mark_request(said):
    assert resolve_mark_delete(said) is None



@pytest.mark.parametrize(
    "said, action",
    [
        ("hold position", "hold_position"),
        ("hold here", "hold_position"),
        ("stay here", "hold_position"),
        ("stop", "hold_position"),
        ("get down", "prone"),
        ("get up", "stand"),
        ("move here", "move_here"),
        ("go here", "move_here"),
        ("move to the mark", "move_marked"),
        ("fire", "open_fire"),
        ("hold fire", "hold_fire"),
    ],
)
def test_existing_orders_still_win_over_the_new_phrases(said, action):
    assert resolve(said).action == action


def test_look_at_that_is_a_marked_look_order_and_plain_look_is_not():
    assert resolve("look at that").action == "look_marked"
    assert resolve("look there").action == "look_marked"
    assert resolve("look over there").action == "look_marked"
    assert resolve("team look there").action == "look_marked"
    assert resolve("look") is None


def test_new_group_level_orders_go_to_the_team():
    for action in ("behaviour_safe", "behaviour_combat", "patrol_marked", "secure_marked", "guard_here",
                   "no_retreat", "retreat_ok", "leave_vehicle"):
        assert is_group_level(action), action
    for action in ("watch_marked", "suppress_marked", "fire_marked", "reload", "mark_clear"):
        assert not is_group_level(action), action



# -- team colours (section 5) ----------------------------------------------------------

@pytest.mark.parametrize(
    "said, action",
    [
        ("assign red", "team_red"),
        ("join blue", "team_blue"),
        ("switch to red", "team_red"),
        ("assign green", "team_green"),
        ("assign yellow", "team_yellow"),
        ("assign white", "team_main"),
        ("unassign", "team_clear"),
        ("reset colour", "team_clear"),
    ],
)
def test_team_colour_phrases_are_orders(said, action):
    assert resolve(said).action == action


def test_a_colour_as_an_address_is_not_a_colour_order():
    assert resolve("red team") is None
    assert resolve("blue team, hold fire").action == "hold_fire"


def test_team_colour_orders_are_per_unit_not_group_level():
    assert not is_group_level("team_red")
    assert not is_group_level("team_clear")


def test_a_bare_colour_said_to_the_whole_team_is_a_colour_order():
    from commands import resolve_team_order

    assert resolve_team_order("red").action == "team_red"
    assert resolve_team_order("to red").action == "team_red"
    assert resolve_team_order("crouch").action == "crouch"


@pytest.mark.parametrize(
    ("said", "action"),
    [
        ("mark enemy", "mark_enemy"),
        ("mark the enemy", "mark_enemy"),
        ("mark enemies", "mark_enemy"),
        ("mark that enemy over there", "mark_enemy"),
        ("mark vehicle", "mark_vehicle"),
        ("mark a vehicle", "mark_vehicle"),
        ("mark that vehicle", "mark_vehicle"),
        ("mark building", "mark_building"),
        ("drop a mark on the building", "mark_building"),
    ],
)
def test_type_marks_place_a_labelled_voice_mark(said, action):
    assert resolve(said).action == action


def test_mark_that_alone_still_goes_to_the_npc_and_type_marks_are_relation_free():
    from engine import RELATION_FREE_ACTIONS

    assert resolve("mark that") is None
    for action in ("mark_enemy", "mark_vehicle", "mark_building", "mark_here"):
        assert action in RELATION_FREE_ACTIONS, f"{action} must run with no squad in range"
