from prompts import BASE_RULES, PERSONAS, RELATIONS, normalize_relation, system_instruction


def test_there_are_exactly_three_relations_with_personas():
    assert set(RELATIONS) == {"friendly", "enemy", "civilian"}
    assert set(PERSONAS) == set(RELATIONS)


def test_every_instruction_includes_the_shared_rules():
    for relation in RELATIONS:
        assert BASE_RULES in system_instruction(relation)


def test_personas_are_different_from_each_other():
    assert len(set(PERSONAS.values())) == 3


def test_unknown_relation_falls_back_to_friendly():
    assert system_instruction("martian") == system_instruction("friendly")


def test_normalize_relation_lowercases_and_defaults():
    assert normalize_relation("Enemy") == "enemy"
    assert normalize_relation("") == "friendly"
    assert normalize_relation("zzz") == "friendly"


def test_rules_no_longer_force_the_report_into_every_reply():
    assert "Every message starts with a SITUATION block" not in BASE_RULES
    assert "never recite" in BASE_RULES.lower()


def test_rules_keep_the_short_character_cap_and_single_sentence_default():
    assert "100 characters" in BASE_RULES
    assert "one short sentence" in BASE_RULES.lower()


def test_rules_forbid_filler_and_unprompted_chat():
    lowered = BASE_RULES.lower()
    assert "filler" in lowered
    assert "do not volunteer" in lowered
    assert "small talk" not in lowered
    assert "personal life" not in lowered
    assert "sense of humour" not in lowered
    assert "life of your own" not in lowered


def test_profile_is_framed_as_background_only_when_asked():
    text = system_instruction("friendly", "Has a dog named Rex.")
    assert "Who you are: Has a dog named Rex." in text
    assert "Mention your life facts only if the player asks about you." in text


def test_profile_is_added_to_the_instruction():
    text = system_instruction("friendly", "Likes fishing. Misses his dog.")
    assert "Likes fishing. Misses his dog." in text
    assert text.startswith(BASE_RULES)


def test_rules_tell_the_npc_its_own_name_not_its_callsign():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "your name is in the you line" in lowered
    assert "callsign" in lowered
    assert "not your name" in lowered


def test_rules_describe_compass_directions_and_meters():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "north east" in lowered
    assert "meters" in lowered


def test_rules_cover_the_player_inventory_and_grid():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "player inventory" in lowered
    assert "grid" in lowered


def test_rules_ask_for_we_when_the_player_speaks_to_the_team():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "whole team" in lowered
    assert '"we", "us" or "our"' in lowered
    assert 'never "i"' in lowered


def test_no_profile_means_no_profile_section():
    assert system_instruction("enemy") == f"{BASE_RULES}\n\n{PERSONAS['enemy']}"


def test_rules_ask_for_one_concrete_action_for_the_best_attack():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "best attack" in lowered
    assert "one recommended action" in lowered
    assert "high ground" in lowered
    assert "bearing" in lowered


def test_rules_tell_the_npc_about_the_name_line_and_the_marked_unit():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "name line" in lowered
    assert "marked" in lowered


def test_rules_tell_the_npc_it_cannot_place_map_marks():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "cannot place map marks" in lowered
    assert "press shift+t on it" in lowered
    assert "[mark:x]" not in lowered and "[ref x]" not in lowered, "marks are never placed from a reply tag"


def test_rules_forbid_grid_spam_except_when_asked():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "never say a grid reference, coordinates or map numbers in any other answer" in lowered
    assert "do not read out a grid reference unless the player asks for a grid or coordinates" in lowered


def test_friendly_persona_acknowledges_only_orders_it_can_carry_out():
    persona = PERSONAS["friendly"]
    assert "order you can carry out" in persona
    assert "acknowledge it" in persona, "real orders still get a short acknowledgement"
    assert "you can't" in persona, "an impossible order is refused, not acknowledged"
    assert "med kit" in persona and "fetch ammo" in persona


def test_rules_use_marked_detail_only_when_asked_which_kind_or_occupancy():
    lowered = BASE_RULES.lower()
    assert "marked detail" in lowered
    assert "which kind" in lowered and "empty or occupied" in lowered


def test_rules_name_a_marked_object_from_its_asset_name():
    lowered = " ".join(BASE_RULES.lower().split())
    assert "marked asset" in lowered
    assert "church_01 is a church" in lowered
    assert "can't tell what it is" in lowered
    assert "never recite it" in lowered
    assert '"asset" or "model"' in BASE_RULES
