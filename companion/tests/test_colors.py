import main


def test_paint_adds_ansi_codes_on_a_console(monkeypatch):
    monkeypatch.setattr(main, "_color_enabled", lambda: True)
    assert main._paint("hi", main.GREEN) == "\x1b[32mhi\x1b[0m"


def test_paint_is_plain_text_when_output_is_not_a_console(monkeypatch):
    monkeypatch.setattr(main, "_color_enabled", lambda: False)
    assert main._paint("hi", main.YELLOW) == "hi"
