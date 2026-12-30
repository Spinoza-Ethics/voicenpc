from context_slices import ROLE_CIVILIAN, ROLE_SOLDIER, is_advice, role_from_context, select_context

REPORT = "\n".join(
    [
        "YOU: Sgt Miller, rifleman, friendly to the player. Group Alpha.",
        "TIME: 14:05 (afternoon). Overcast 40 percent, rain 0 percent, fog 0 percent. Wind 3 m/s from 90 degrees.",
        "POSITION: grid 034-112, altitude 120 m above sea level, 2 m above ground, facing 270 degrees. In open ground.",
        "HIGH GROUND: highest ground 30 m above the NPC, 2 o'clock.",
        "ORDERS: current order MOVE, 300 m 9 o'clock.",
        "WEAPONS: holding MX (28 rounds in the magazine, 4 spare magazines with 120 rounds). Primary MX, handgun none.",
        "INVENTORY: frag grenade x2, smoke grenade x1, first aid kit x1.",
        "ENEMY: 2 known to you. Nearest 240 m 11 o'clock, grid 036-110, altitude difference 0 m.",
        "SQUAD: 3 men, nearest 4 m 3 o'clock, health 90 percent.",
        "VEHICLE: none.",
        "PLAYER: Player, 12 m from you, health 100 percent, stance stand. Holding MX with 28 rounds in the magazine.",
    ]
)

PLAYER_KIT_LINE_BODY = (
    "Rifle MX 6.5 mm (28 rounds in the magazine), handgun 9 mm, 6 magazines, "
    "frag grenade x1, first aid kit x2, backpack radio."
)
REPORT_WITH_PLAYER_KIT = REPORT + "\nPLAYER INVENTORY: " + PLAYER_KIT_LINE_BODY


def labels(text: str) -> list[str]:
    return [line.split(":", 1)[0] for line in text.splitlines() if line]


def test_core_only_for_casual_chat():
    assert labels(select_context(REPORT, "hi there, how's it going")) == ["YOU"]


def test_time_for_a_time_question():
    assert labels(select_context(REPORT, "what's the time")) == ["YOU", "TIME"]


def test_enemies_for_a_seeing_question():
    assert labels(select_context(REPORT, "you see anything")) == ["YOU", "ENEMY"]


def test_weapons_for_an_ammo_question_and_inventory_for_a_gear_question():
    assert labels(select_context(REPORT, "got any ammo?")) == ["YOU", "WEAPONS"]
    assert labels(select_context(REPORT, "what gear do you carry?")) == ["YOU", "INVENTORY"]


def test_full_report_only_when_asked_for_it():
    assert labels(select_context(REPORT, "give me a full report")) == labels(REPORT)
    assert labels(select_context(REPORT, "sitrep")) == labels(REPORT)


def test_trigger_words_match_whole_words_only():
    # "ready" contains "day" and must not pull in the TIME line.
    assert labels(select_context(REPORT, "I am ready")) == ["YOU"]


def test_you_alone_does_not_pull_in_the_player_line():
    assert labels(select_context(REPORT, "do you want to go with me?")) == ["YOU"]


def test_health_question_pulls_in_the_player_line():
    assert labels(select_context(REPORT, "are you hurt?")) == ["YOU", "PLAYER"]


def test_missing_core_line_gives_empty_context():
    assert select_context("TIME: 14:05.", "hi") == ""


def test_soldier_when_carrying_gear():
    assert role_from_context(REPORT) == ROLE_SOLDIER


def test_civilian_when_unarmed():
    unarmed = "\n".join(
        [
            "YOU: Old man, local farmer.",
            "WEAPONS: holding nothing (0 rounds in the magazine, 0 spare magazines with 0 rounds). Primary none, handgun none, launcher none.",
            "INVENTORY: nothing.",
        ]
    )
    assert role_from_context(unarmed) == ROLE_CIVILIAN


def test_holding_a_rifle_alone_makes_a_soldier():
    report = "\n".join(
        [
            "YOU: Bravo 2, rifleman.",
            "WEAPONS: holding MX 6.5 mm (28 rounds in the magazine, 4 spare magazines with 120 rounds). Primary MX, handgun none, launcher none.",
            "INVENTORY: first aid kit x1.",
        ]
    )
    assert role_from_context(report) == ROLE_SOLDIER


def test_got_alone_does_not_pull_in_the_npc_inventory_line():
    assert labels(select_context(REPORT, "I got a question for you")) == ["YOU"]


def test_player_inventory_is_always_sent_even_for_casual_chat():
    assert labels(select_context(REPORT_WITH_PLAYER_KIT, "hi there")) == ["YOU", "PLAYER INVENTORY"]


def test_player_inventory_line_is_passed_through_unchanged():
    picked = select_context(REPORT_WITH_PLAYER_KIT, "hi there")
    assert "PLAYER INVENTORY: " + PLAYER_KIT_LINE_BODY in picked


def test_player_inventory_is_listed_for_a_carrying_question():
    assert labels(select_context(REPORT_WITH_PLAYER_KIT, "what are you carrying")) == [
        "YOU",
        "INVENTORY",
        "PLAYER INVENTORY",
    ]


def test_grid_question_pulls_in_position_line():
    assert "POSITION" in labels(select_context(REPORT, "what's your grid?"))


def test_asking_for_the_players_own_grid_pulls_in_the_player_line():
    assert "PLAYER" in labels(select_context(REPORT, "what's my grid?"))
    assert "PLAYER" in labels(select_context(REPORT, "give me my coordinates"))


# -- name, marked unit, civilians ------------------------------------------------

REPORT_WITH_SCENE = "\n".join(
    [
        "NAME: Miller",
        REPORT,
        "MARKED: Rifleman (EAST), 210 m north east, grid 036-110.",
        "CIVILIANS: Farmer, 40 m south, standing.",
    ]
)


def test_name_is_always_sent_and_the_marked_line_is_not():
    assert labels(select_context(REPORT_WITH_SCENE, "hi there")) == ["NAME", "YOU"]


def test_marked_lines_are_sent_only_when_the_player_talks_about_the_mark():
    for words in ("mark that", "who is that", "what is that over there", "is the marker still up"):
        assert "MARKED" in labels(select_context(REPORT_WITH_SCENE, words)), words
    for words in ("how are you doing", "nice day for it", "ok let's go", "what's up"):
        got = labels(select_context(REPORT_WITH_SCENE, words))
        assert "MARKED" not in got and "MARKED ASSET" not in got and "POSITION" not in got, words


def test_natural_mark_questions_send_the_marked_lines():
    report = REPORT_WITH_OBJECT_MARK
    for words in (
        "do you see that guard tower",
        "you see that?",
        "can you see it",
        "what do you see",
        "is that a church",
        "what kind of building is that",
        "look at that thing",
    ):
        got = labels(select_context(report, words))
        assert "MARKED" in got, words
        assert "MARKED ASSET" in got, words


def test_mark_reference_does_not_pull_the_marked_lines_into_everyday_talk():
    for words in ("that's cool", "nice day for it", "I think that is right", "how are you doing", "what's up"):
        assert "MARKED" not in labels(select_context(REPORT_WITH_OBJECT_MARK, words)), words


def test_civilians_are_sent_only_when_asked_about():
    assert "CIVILIANS" not in labels(select_context(REPORT_WITH_SCENE, "do you see anything"))
    for question in ["any civilians around", "who are the locals", "is that a villager", "any civvies", "any locals nearby"]:
        assert "CIVILIANS" in labels(select_context(REPORT_WITH_SCENE, question)), question


def test_a_report_without_a_you_line_is_still_empty_even_with_a_name():
    assert select_context("NAME: Miller\nMARKED: x", "hi") == ""


# -- map mark words send the enemy, vehicle and civilian lines (the NPC answers from them) ----------

def test_mark_words_send_the_enemy_vehicle_and_civilian_lines():
    report = REPORT + "\nCIVILIANS: Civilian, north, grid 036-111, stance up."
    for words in ("mark that", "put that on my map", "mark the truck"):
        got = labels(select_context(report, words))
        assert "ENEMY" in got and "CIVILIANS" in got, words
    assert "VEHICLE" in labels(select_context(REPORT, "mark that"))


def test_marked_line_is_sent_only_when_the_player_talks_about_the_mark():
    report = REPORT + "\nMARKED: the player marked Enemy, spotted by you."
    assert "MARKED" not in labels(select_context(report, "hi there"))
    assert "MARKED" in labels(select_context(report, "mark that"))


# -- marked detail: only when the player asks which kind, its name, or whether it is occupied ---

REPORT_WITH_DETAIL = (
    REPORT
    + "\nMARKED: the player marked a Truck (Friendly), 40 m north, grid 036-111, altitude difference 0 m, in the open."
    + "\nMARKED DETAIL: the marked vehicle is Hunter, empty, speed 0 km/h, damage 0 percent."
)


def test_marked_detail_is_not_always_sent_and_the_general_line_still_is():
    got = labels(select_context(REPORT_WITH_DETAIL, "what is that"))
    assert "MARKED" in got and "MARKED DETAIL" not in got


def test_marked_detail_is_sent_for_a_kind_or_occupancy_question():
    for question in ["which kind of rock is it", "is it empty", "is someone in it", "what's it called", "is it crewed"]:
        assert "MARKED DETAIL" in labels(select_context(REPORT_WITH_DETAIL, question)), question


def test_marked_detail_never_carries_a_ref_tag():
    detail = [line for line in REPORT_WITH_DETAIL.splitlines() if line.startswith("MARKED DETAIL:")]
    assert detail and "[ref" not in detail[0]


# -- advice: asking what to do sends the whole picture --------------------------

def test_advice_questions_send_the_full_report():
    for question in ["what should we do?", "what's the best approach", "what's the best route to the treeline",
                     "how should we handle this", "what would you do", "any advice?", "what's next"]:
        assert is_advice(question), question
        assert labels(select_context(REPORT, question)) == labels(REPORT), question


def test_ordinary_questions_are_not_advice():
    for question in ["what's the time", "got any ammo?", "are you hurt?", "hi there", "move to the road"]:
        assert not is_advice(question), question


# -- marked object asset name: always sent for an object mark ---------------------------

REPORT_WITH_OBJECT_MARK = REPORT + (
    "\nMARKED: the player marked an object (Building), 50 m north, grid 036-110, altitude difference 0 m, in the open."
    "\nMARKED ASSET: the marked object's asset name is church_01."
)


def test_marked_asset_is_sent_when_the_player_asks_about_the_mark_but_not_for_casual_chat():
    for question in ["what is that", "who is that"]:
        assert "MARKED ASSET" in labels(select_context(REPORT_WITH_OBJECT_MARK, question)), question
    assert "MARKED ASSET" not in labels(select_context(REPORT_WITH_OBJECT_MARK, "hi there"))


def test_marked_asset_is_not_sent_when_nothing_is_marked_as_an_object():
    assert "MARKED ASSET" not in labels(select_context(REPORT_WITH_SCENE, "what is that"))


# -- the marked thing stays out of ordinary talk and out of full or advice answers ----------------

def test_everyday_that_and_thing_do_not_bring_the_marked_line_in():
    for words in ("that's cool", "I think that is right", "one thing to say", "good thing we are here"):
        assert "MARKED" not in labels(select_context(REPORT_WITH_SCENE, words)), words


def test_question_phrases_about_the_thing_still_send_the_marked_line():
    for words in ("What's that?", "who is that", "what is it", "Who's that guy"):
        assert "MARKED" in labels(select_context(REPORT_WITH_SCENE, words)), words


def test_advice_does_not_send_the_marked_line_unless_asked_about():
    advice = select_context(REPORT_WITH_SCENE, "what should we do?")
    assert "MARKED" not in labels(advice) and "CIVILIANS" in labels(advice)
    assert "MARKED" in labels(select_context(REPORT_WITH_SCENE, "what should we do about that mark?"))


def test_a_full_report_request_does_not_send_the_marked_line_unless_asked_about():
    assert "MARKED" not in labels(select_context(REPORT_WITH_SCENE, "give me a full report"))


# -- marked area: everything within the mark's awareness radius --------------------

REPORT_WITH_AREA = REPORT_WITH_SCENE + (
    "\nMARKED AREA: 10 enemies, 0 friendlies, 1 civilian and 1 vehicle within 75 m of the marked thing."
    "\nMARKED AREA: Enemy, under 50 meters north (12 o'clock) from you, 8 m from the mark, stance standing, grid 036-110."
)


def test_marked_area_is_sent_for_mark_enemy_vehicle_and_civilian_questions():
    for words in (
        "what is that",
        "how many enemies are around the mark",
        "what do you see?",
        "any vehicles nearby",
        "any civilians around",
        "what's around that",
    ):
        assert "MARKED AREA" in labels(select_context(REPORT_WITH_AREA, words)), words


def test_marked_area_is_sent_in_full_reports_and_advice():
    for words in ("full report", "what should we do?", "best approach"):
        assert "MARKED AREA" in labels(select_context(REPORT_WITH_AREA, words)), words


def test_marked_area_stays_out_of_casual_chat():
    assert "MARKED AREA" not in labels(select_context(REPORT_WITH_AREA, "hi there"))
    assert "MARKED AREA" not in labels(select_context(REPORT_WITH_AREA, "how are you doing"))


# -- world detail: weather, terrain, ownership, weapons and casualties -----------------

REPORT_WITH_COUNTS = (
    REPORT_WITH_AREA
    + "\nMARKED: the player marked a Truck (Enemy), 40 m north, grid 036-111, altitude difference 0 m, in the open. Side East (OPFOR), faction OPF_F."
    + "\nVEHICLE: 2 within 500 m (nearest 2 listed below). Each line states owner, crew and side."
    + "\nVEHICLE: Offroad (Friendly), crew 1, under 50 meters south (6 o'clock) from you. Side West (BLUFOR), faction BLU_F, crew 1 (Miller), owner player's squad, damage 0 percent, speed 0 km/h."
    + "\nCASUALTIES: 2 dead bodies or wrecks within 500 m (nearest 2 listed below). Dead contacts are not in the ENEMY list."
    + "\nCASUALTIES: dead Enemy soldier, 60 m east, grid 036-112, stance prone."
    + "\nCASUALTIES: destroyed Offroad (Enemy), 70 m east, grid 036-112, damage 100 percent."
)


def test_weather_questions_pull_in_the_time_line():
    for question in ["is it cloudy", "how windy is it", "is it cold outside", "what's the visibility", "any storm"]:
        assert "TIME" in labels(select_context(REPORT, question)), question


def test_terrain_questions_pull_in_the_position_line():
    for question in ["what's the terrain like", "what's the slope", "what's the surface", "any buildings near", "where is the nearest road"]:
        assert "POSITION" in labels(select_context(REPORT, question)), question


def test_ownership_and_side_questions_send_the_marked_and_vehicle_lines():
    for question in ["who owns that truck", "whose vehicle is that", "is that guy friendly", "is that enemy dead", "what weapon is he holding"]:
        got = labels(select_context(REPORT_WITH_COUNTS, question))
        assert "MARKED" in got or "VEHICLE" in got, question


def test_holding_questions_send_the_squad_weapon_details():
    assert "SQUAD" in labels(select_context(REPORT, "what is miller holding"))


def test_casualty_questions_pull_in_the_casualties_line():
    for question in ["is anyone dead", "how many killed", "any casualties", "is there a wreck", "is there a body"]:
        assert "CASUALTIES" in labels(select_context(REPORT_WITH_COUNTS, question)), question


def test_casualties_stay_out_of_casual_chat():
    assert "CASUALTIES" not in labels(select_context(REPORT_WITH_COUNTS, "how are you doing"))
    assert "CASUALTIES" not in labels(select_context(REPORT_WITH_COUNTS, "nice day for it"))
