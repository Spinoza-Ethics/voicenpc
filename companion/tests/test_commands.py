import pytest

from commands import COMMANDS, MARK_PLACE_ACTIONS, is_group_level, resolve, resolve_mark_delete, resolve_team_order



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
        ("hold the line", "hold_position"),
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


@pytest.mark.parametrize("said", ["who is that", "put that on my map", "is that a mark on the truck", "what is that"])
def test_talk_without_the_word_mark_is_never_a_mark_order(said):
    assert resolve(said) is None or resolve(said).action not in MARK_PLACE_ACTIONS, said


@pytest.mark.parametrize("said", ["mark that", "mark that on the map", "mark this"])
def test_mark_that_places_a_voice_mark_on_the_t_mark(said):
    assert resolve(said).action == "mark_here", said


def test_mark_that_truck_is_the_mark_vehicle_phrase_in_voice_toml():
    # voice.toml lists "mark that truck" under mark_vehicle, and the phrase file wins.
    assert resolve("mark that truck").action == "mark_vehicle"


@pytest.mark.parametrize("said", ["park there"])
def test_a_fuzzy_match_without_the_word_mark_is_not_a_mark(said):
    # "park there" is close to "mark there"; the word rule stops that.
    assert resolve(said) is None, said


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


def test_look_at_that_is_a_marked_look_order_and_plain_look_is_too():
    # voice.toml lists a bare "look" under look_marked, so the phrase file wins.
    assert resolve("look at that").action == "look_marked"
    assert resolve("look there").action == "look_marked"
    assert resolve("look over there").action == "look_marked"
    assert resolve("team look there").action == "look_marked"
    assert resolve("look").action == "look_marked"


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


@pytest.mark.parametrize(
    "said, action",
    [
        ("switch weapons", "switch_weapon"),
        ("switch weapon", "switch_weapon"),
        ("swap weapons", "switch_weapon"),
        ("swap weapon", "switch_weapon"),
        ("change weapons", "switch_weapon"),
        ("change weapon", "switch_weapon"),
        ("switch your weapon", "switch_weapon"),
        ("switch your weapons", "switch_weapon"),
        ("switch to primary", "switch_primary"),
        ("switch to primary weapon", "switch_primary"),
        ("switch to rifle", "switch_primary"),
        ("switch to your rifle", "switch_primary"),
        ("rifle up", "switch_primary"),
        ("back to rifle", "switch_primary"),
        ("switch to secondary", "switch_secondary"),
        ("switch to secondary weapon", "switch_secondary"),
        ("switch to launcher", "switch_secondary"),
        ("switch to your launcher", "switch_secondary"),
        ("launcher up", "switch_secondary"),
        ("switch to handgun", "switch_handgun"),
        ("switch to handguns", "switch_handgun"),
        ("switch to pistol", "switch_handgun"),
        ("switch to pistols", "switch_handgun"),
        ("switch to your pistol", "switch_handgun"),
        ("switch to sidearm", "switch_handgun"),
        ("pistols out", "switch_handgun"),
        ("draw your pistol", "switch_handgun"),
        ("Miller, switch weapons", "switch_weapon"),
    ],
)
def test_weapon_switch_phrases_map_to_their_action(said, action):
    command = resolve(said)
    assert command is not None, said
    assert command.action == action
    assert command.ack


def test_switch_to_red_is_not_a_team_colour_and_rifle_is_not():
    assert resolve("switch to red") is None or resolve("switch to red").action != "team_red"
    assert resolve("switch to rifle").action == "switch_primary"


@pytest.mark.parametrize(
    "said",
    [
        "switch to pistol",
        "read the map",
        "blue skies ahead",
        "join the fight",
        "assign me a task",
        "look at the red roof",
        "unassign the sniper team",
    ],
)
def test_ordinary_speech_is_not_a_team_colour(said):
    command = resolve(said)
    assert command is None or not command.action.startswith("team_"), said


def test_a_typo_in_switch_to_rifle_is_the_primary_switch_not_red():
    assert resolve("switch to rife").action == "switch_primary"


@pytest.mark.parametrize("said", ["rifle", "pistol", "launcher", "weapons"])
def test_bare_weapon_nouns_are_not_orders(said):
    assert resolve(said) is None


@pytest.mark.parametrize(
    "action",
    ["switch_weapon", "switch_primary", "switch_secondary", "switch_handgun"],
)
def test_weapon_switches_are_per_unit_not_group_level(action):
    assert not is_group_level(action)


@pytest.mark.parametrize(
    "said",
    [
        "target that",
        "target it",
        "target the mark",
        "lock on",
        "lock on that",
        "lock on to it",
        "designate that",
        "acquire target",
        "Miller, target that",
        "unit two target that",
    ],
)
def test_target_that_locks_on_to_the_mark(said):
    command = resolve(said)
    assert command is not None, said
    assert command.action == "target_marked"
    assert command.ack
    assert command.action not in MARK_PLACE_ACTIONS


def test_target_that_is_not_a_fire_or_map_mark_order():
    assert resolve("shoot that").action == "fire_marked"
    assert resolve("mark target").action == "mark_enemy"
    assert not is_group_level("target_marked")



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


def test_mark_that_is_a_mark_command_and_type_marks_are_relation_free():
    from engine import RELATION_FREE_ACTIONS

    assert resolve("mark that").action == "mark_here"
    for action in ("mark_enemy", "mark_vehicle", "mark_building", "mark_here"):
        assert action in RELATION_FREE_ACTIONS, f"{action} must run with no squad in range"



@pytest.mark.parametrize(
    ("said", "action"),
    [
        ("lasers on", "lasers_on"),
        ("laser on", "lasers_on"),
        ("turn on lasers", "lasers_on"),
        ("turn on the lasers", "lasers_on"),
        ("lasers up", "lasers_on"),
        ("IR lasers on", "lasers_on"),
        ("lasers off", "lasers_off"),
        ("laser off", "lasers_off"),
        ("turn off lasers", "lasers_off"),
        ("turn off the lasers", "lasers_off"),
        ("lasers down", "lasers_off"),
    ("switch combat mode", "behaviour_combat"),
    ("switch to combat mode", "behaviour_combat"),
    ("combat mode", "behaviour_combat"),
        ("flashlights on", "lights_on"),
        ("flashlight on", "lights_on"),
        ("lights on", "lights_on"),
        ("turn on flashlights", "lights_on"),
        ("turn on the flashlight", "lights_on"),
        ("weapon lights on", "lights_on"),
        ("flashlights off", "lights_off"),
        ("flashlight off", "lights_off"),
        ("lights off", "lights_off"),
        ("turn off flashlights", "lights_off"),
        ("turn off the flashlight", "lights_off"),
        ("silencers on", "silencers_on"),
        ("silencer on", "silencers_on"),
        ("suppressors on", "silencers_on"),
        ("put on silencers", "silencers_on"),
        ("fit silencers", "silencers_on"),
        ("silencers off", "silencers_off"),
        ("silencer off", "silencers_off"),
        ("suppressors off", "silencers_off"),
        ("take off silencers", "silencers_off"),
        ("remove silencers", "silencers_off"),
        ("put away", "put_away_kit"),
        ("put away lasers", "put_away_kit"),
        ("put away lights", "put_away_kit"),
        ("put away the lasers", "put_away_kit"),
        ("put away silencers", "put_away_kit"),
        ("unequip lasers", "put_away_kit"),
        ("unequip lights", "put_away_kit"),
        ("unequip silencers", "put_away_kit"),
        ("take off the lasers", "put_away_kit"),
        ("Miller, put away silencers", "put_away_kit"),
        ("lasers on please", "lasers_on"),
    ],
)
def test_squad_equipment_phrases_map_to_their_action(said, action):
    command = resolve(said)
    assert command is not None, said
    assert command.action == action
    assert command.ack


EQUIPMENT_ACTIONS = {
    "lasers_on", "lasers_off", "lights_on", "lights_off",
    "silencers_on", "silencers_off", "put_away_kit",
}


@pytest.mark.parametrize("said", ["lights", "lasers", "silencers", "put away your weapon", "put away the map"])
def test_ordinary_speech_with_equipment_words_is_not_an_equipment_order(said):
    command = resolve(said)
    assert command is None or command.action not in EQUIPMENT_ACTIONS, said


def test_put_away_is_an_order_only_as_the_whole_utterance():
    assert resolve("put away").action == "put_away_kit"
    assert resolve("put away your weapon") is None


def test_equipment_orders_are_per_unit_or_team_not_group_level():
    for action in EQUIPMENT_ACTIONS:
        assert not is_group_level(action), action



def test_existing_orders_still_win_over_equipment_phrases():
    assert resolve("hold fire").action == "hold_fire"
    assert resolve("stop").action == "hold_position"
    assert resolve("switch to rifle").action == "switch_primary"


# -- watch direction orders -------------------------------------------------------------

@pytest.mark.parametrize(
    "said, action",
    [
        ("watch north", "watch_north"),
        ("look north", "watch_north"),
        ("watch to the north", "watch_north"),
        ("eyes north", "watch_north"),
        ("watch north east", "watch_north_east"),
        ("watch northeast", "watch_north_east"),
        ("look northeast", "watch_north_east"),
        ("watch east", "watch_east"),
        ("look to the east", "watch_east"),
        ("watch south east", "watch_south_east"),
        ("watch southeast", "watch_south_east"),
        ("watch south", "watch_south"),
        ("eyes south", "watch_south"),
        ("watch south west", "watch_south_west"),
        ("watch southwest", "watch_south_west"),
        ("look southwest", "watch_south_west"),
        ("watch west", "watch_west"),
        ("watch to the west", "watch_west"),
        ("watch north west", "watch_north_west"),
        ("watch northwest", "watch_north_west"),
        ("watch behind", "watch_behind"),
        ("watch behind us", "watch_behind"),
        ("look behind", "watch_behind"),
        ("watch my six", "watch_behind"),
        ("watch my back", "watch_behind"),
        ("watch the rear", "watch_behind"),
        ("watch left", "watch_left"),
        ("look left", "watch_left"),
        ("eyes left", "watch_left"),
        ("watch the left", "watch_left"),
        ("watch right", "watch_right"),
        ("look to the right", "watch_right"),
        ("watch the right", "watch_right"),
        ("watch where I'm looking", "watch_facing"),
        ("look where I'm looking", "watch_facing"),
        ("watch where I am looking", "watch_facing"),
        ("watch what I'm looking at", "watch_facing"),
        ("eyes front", "watch_cancel"),
        ("eyes forward", "watch_cancel"),
        ("stop watching", "watch_cancel"),
        ("cancel watch", "watch_cancel"),
        ("watch nothing", "watch_cancel"),
        ("watch over there", "watch_marked"),
        ("watch there", "watch_marked"),
        ("eyes on that", "watch_marked"),
        ("keep an eye on that", "watch_marked"),
        ("watch that spot", "watch_marked"),
    ],
)
def test_watch_direction_phrases_map_to_their_action(said, action):
    command = resolve(said)
    assert command is not None, said
    assert command.action == action
    assert command.ack


@pytest.mark.parametrize(
    "said, action",
    [
        ("watch north west", "watch_north_west"),
        ("watch north east", "watch_north_east"),
        ("look north east", "watch_north_east"),
        ("watch south west", "watch_south_west"),
        ("look behind us", "watch_behind"),
        ("look left", "watch_left"),
        ("stop watching", "watch_cancel"),
        ("stop", "hold_position"),
    ],
)
def test_longer_watch_phrase_wins_over_its_prefix(said, action):
    assert resolve(said).action == action


def test_a_spoken_six_is_read_as_six_so_watch_my_6_is_watch_behind():
    assert resolve("watch my 6").action == "watch_behind"
    assert resolve("Watch my 6.").action == "watch_behind"


def test_existing_look_and_watch_phrases_keep_their_actions():
    assert resolve("look at that").action == "look_marked"
    assert resolve("look there").action == "look_marked"
    assert resolve("look over there").action == "look_marked"
    assert resolve("watch that").action == "watch_marked"
    assert resolve("cover that").action == "watch_marked"
    assert resolve("look left").action == "watch_left"


@pytest.mark.parametrize(
    "said",
    ["eyes on the road", "watch the test results", "watch lift", "look best at the truck", "eyes on the wall"],
)
def test_direction_and_extra_watch_phrases_are_not_matched_fuzzily(said):
    # A close word is ordinary speech here; the direction and "that/there" extras must match exactly.
    assert resolve(said) is None, said



@pytest.mark.parametrize("said", ["north", "left", "right", "behind", "front", "watch", "eyes"])
def test_bare_direction_words_are_not_orders(said):
    assert resolve(said) is None


@pytest.mark.parametrize("said", ["what do you see to the north", "where is the enemy to the left"])
def test_questions_about_directions_are_not_orders(said):
    assert resolve(said) is None


def test_watch_orders_are_per_unit_or_team_not_group_level():
    watch_actions = [c.action for c in COMMANDS if c.action.startswith("watch_")]
    assert "watch_north" in watch_actions and "watch_cancel" in watch_actions
    for action in watch_actions:
        assert not is_group_level(action), action


def test_direction_watch_helper_excludes_the_that_there_phrases():
    from commands import is_direction_watch

    assert is_direction_watch("watch_north") and is_direction_watch("watch_cancel")
    assert not is_direction_watch("watch_marked")
    assert not is_direction_watch("look_marked")


@pytest.mark.parametrize(
    "said, action",
    [
        ("flank left", "flank_left"),
        ("go left", "flank_left"),
        ("flank right", "flank_right"),
        ("advance", "advance"),
        ("push forward", "advance"),
        ("stay back", "stay_back"),
        ("get behind me", "stay_back"),
        ("radio move", "move_radio"),
        ("move there on the radio", "move_radio"),
        ("move there", "move_marked"),
        ("careless", "behaviour_careless"),
        ("mount up", "mount_vehicle"),
        ("get in the vehicle", "mount_vehicle"),
    ],
)
def test_movement_and_mount_orders_map_to_their_action(said, action):
    command = resolve(said)
    assert command is not None and command.action == action
