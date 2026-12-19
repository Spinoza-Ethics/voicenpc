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
