from test_engine_speech import make, run

ROSTER = "YOU: Bravo 1.\nROSTER: n1=Jones=1;n2=Dylan=2;n3=Miller=3"


def order(text):
    eng, speech = make(text=text)
    eng.start("", "")
    eng.stop("", "", "friendly", ROSTER)
    run(eng)
    return speech


def test_a_team_wide_order_is_done_without_speech():
    assert order("everyone hold fire").said == []


def test_a_formation_order_to_the_squad_is_silent():
    assert order("column").said == []


def test_a_team_colour_order_to_the_squad_is_silent():
    assert order("everyone blue").said == []


def test_an_order_to_several_named_units_is_silent():
    assert order("Jones and Dylan hold fire").said == []


def test_an_order_to_one_named_squadmate_is_spoken_by_him():
    said = order("Miller hold fire").said
    assert len(said) == 1
    assert said[0][1] == "n3"
