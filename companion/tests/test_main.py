import json

import pytest

import main
from llm import GeminiError


def test_missing_key_refuses_to_start_with_clear_message(tmp_path, capsys):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"gemini_api_key": ""}), encoding="utf-8")
    code = main.main(["--config", str(cfg)])
    err = capsys.readouterr().err
    assert code == 2
    assert "gemini_api_key" in err


def test_missing_config_without_a_keyboard_creates_template_and_stops(tmp_path, capsys):
    path = tmp_path / "config.json"
    code = main.main(["--config", str(path)])
    assert code == 2
    created = json.loads(path.read_text(encoding="utf-8"))
    assert created["gemini_api_key"] == "PASTE-YOUR-GEMINI-KEY-HERE"
    assert "config.json" in capsys.readouterr().err


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt=""):
        self.prompts.append(prompt)
        return self.answers.pop(0)


def test_setup_asks_for_key_checks_it_and_saves_it(tmp_path, capsys):
    path = tmp_path / "config.json"
    checked = []
    ok = main.ask_for_key(path, ask=Answers("  AIzaGOODKEY  "), check=lambda k, m: checked.append(k))
    assert ok
    assert checked == ["AIzaGOODKEY"]
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["gemini_api_key"] == "AIzaGOODKEY"
    assert saved["gemini_model"] == main.TEMPLATE["gemini_model"]
    assert "AIzaGOODKEY" not in capsys.readouterr().err


def test_setup_keeps_other_settings_in_an_existing_config(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"gemini_api_key": "PASTE-YOUR-GEMINI-KEY-HERE", "port": 9999}), encoding="utf-8")
    assert main.ask_for_key(path, ask=Answers("AIzaGOODKEY"), check=lambda k, m: None)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["port"] == 9999 and saved["gemini_api_key"] == "AIzaGOODKEY"


def test_setup_retries_after_a_bad_key(tmp_path, capsys):
    path = tmp_path / "config.json"

    def check(key, model):
        if key == "bad":
            raise GeminiError("Gemini API key is not valid.")

    assert main.ask_for_key(path, ask=Answers("bad", "AIzaGOODKEY"), check=check)
    assert json.loads(path.read_text(encoding="utf-8"))["gemini_api_key"] == "AIzaGOODKEY"
    assert "not valid" in capsys.readouterr().err


def test_setup_gives_up_on_empty_answer(tmp_path):
    path = tmp_path / "config.json"
    assert not main.ask_for_key(path, ask=Answers(""), check=lambda k, m: None)
    assert not path.exists()


def test_setup_gives_up_when_input_is_closed(tmp_path):
    def closed(prompt=""):
        raise EOFError

    assert not main.ask_for_key(tmp_path / "config.json", ask=closed, check=lambda k, m: None)


def test_port_in_use_says_companion_is_already_running(tmp_path, capsys):
    from server import make_server

    class Idle:
        pass

    busy = make_server("127.0.0.1", 0, Idle())
    try:
        cfg = tmp_path / "config.json"
        cfg.write_text(json.dumps({"gemini_api_key": "AIzaGOODKEY"}), encoding="utf-8")
        code = main.main(["--config", str(cfg), "--port", str(busy.server_address[1])])
    finally:
        busy.server_close()
    assert code == 3
    assert "already running" in capsys.readouterr().err


def test_echo_engine_round_trip():
    eng = main.EchoEngine()
    eng.start("Bravo 2")
    eng.stop("Bravo 2", "12")
    res = eng.poll()
    assert res.status == "reply"
    assert res.text == "echo from Bravo 2 at 12 m"
    assert eng.poll().status == "idle"


@pytest.mark.parametrize("flag", ["--echo"])
def test_echo_mode_needs_no_config(flag, tmp_path, monkeypatch):
    # echo mode must not touch config.json; stop before serving
    monkeypatch.setattr(main, "serve", lambda server: 0)
    assert main.main([flag, "--config", str(tmp_path / "none.json"), "--port", "0"]) == 0
    assert not (tmp_path / "none.json").exists()
