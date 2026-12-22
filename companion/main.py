"""Companion entry point.

  companion.exe / python main.py        run with config.json next to this program
  python main.py --config path.json     run with another config
  python main.py --echo                 test mode: echoes back, no mic or API key needed
  python main.py --verbose              show technical logs

On first run (or when the key is missing) it asks for a Gemini API key in the
console, checks it with Google, and saves it to config.json. Each start it also
lets you change the push-to-talk key for 30 seconds.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import traceback
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable


def hold_window_open() -> None:
    """Keep a double-clicked console window open so the error can be read."""
    try:
        input("Press Enter to close...")
    except (EOFError, KeyboardInterrupt, OSError):
        pass


# Imports come after hold_window_open(). phrases.py loads voice.toml at import
# time, so a bad or missing voice.toml fails here, before main() runs.
try:
    from config import (
        DEFAULT_PORT,
        PLACEHOLDER_KEY,
        Config,
        ConfigError,
        TalkSettings,
        load_config,
    )
    from engine import EngineError, Result
    from keys import ARMA_CONFLICTS, capture_key, key_is_down
    from llm import GeminiError, check_key
    from server import make_server
except Exception:
    print("", file=sys.stderr)
    print("voicenpc companion could not start. Error:", file=sys.stderr)
    traceback.print_exc()
    hold_window_open()
    raise SystemExit(1)

HERE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

KEY_URL = "https://aistudio.google.com/apikey"

TEMPLATE = {
    "gemini_api_key": PLACEHOLDER_KEY,
    "gemini_model": "gemini-3.5-flash-lite",
    "port": DEFAULT_PORT,
    "ptt_mode": "hold",
    "ptt_key": 58,
    "ptt_key_name": "Caps Lock",
    "talk_range_m": 20,
    "mark_key": 20,
    "mark_key_name": "T",
    "whisper_model": "base.en",
    "speech_wait_s": 3,
    "max_hold_s": 30,
    "silence_margin_db": 12,
    "focus_timeout_s": 60,
}

EXIT_CONFIG = 2
EXIT_ALREADY_RUNNING = 3

log = logging.getLogger("companion")


def say(text: str = "") -> None:
    print(text, file=sys.stderr, flush=True)


GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
_RESET = "\x1b[0m"


def _color_enabled() -> bool:
    return sys.stderr is not None and sys.stderr.isatty()


def _enable_ansi_on_windows() -> None:
    """Old Windows consoles ignore ANSI colour codes until this mode is switched on."""
    if sys.platform != "win32":
        return
    import ctypes

    kernel32 = ctypes.windll.kernel32
    for std_handle in (-11, -12):  # stdout, stderr
        handle = kernel32.GetStdHandle(std_handle)
        mode = ctypes.c_ulong()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING


def _paint(text: str, code: str) -> str:
    return f"{code}{text}{_RESET}" if _color_enabled() else text


class EchoEngine:
    """Test stand-in: stop() immediately queues an echo reply."""

    def __init__(self) -> None:
        self._pending: list[Result] = []
        self._recording = False
        self._name = ""

    def talk_settings(self) -> TalkSettings:
        return TalkSettings()

    def start(self, unit_id: str = "", name: str = "") -> None:
        if self._recording:
            raise EngineError("already recording")
        self._recording = True
        self._name = name

    def stop(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        if not self._recording:
            raise EngineError("not recording")
        self._recording = False
        text = f"echo from {name or self._name} ({relation}) ctx {len(context)} chars"
        self._pending.append(Result("reply", text, name or self._name, relation))

    def provide_context(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        raise EngineError("no talk is waiting for that unit's context")

    def poll(self) -> Result:
        return self._pending.pop(0) if self._pending else Result("idle")


class DeferredEngine:
    """Lets the server claim its port before the slow speech model loads.

    /config is answered right away from the talk settings, so the game can
    learn the talk key even while the speech model is still loading.
    """

    def __init__(self, talk: TalkSettings | None = None) -> None:
        self.target: Any | None = None
        self._talk = talk or TalkSettings()

    def _ready(self) -> Any:
        if self.target is None:
            raise EngineError("Companion is still starting. Try again in a few seconds.")
        return self.target

    def talk_settings(self) -> TalkSettings:
        return self._talk

    def start(self, unit_id: str = "", name: str = "") -> None:
        self._ready().start(unit_id=unit_id, name=name)

    def stop(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        self._ready().stop(unit_id=unit_id, name=name, relation=relation, context=context)

    def provide_context(self, unit_id: str = "", name: str = "", relation: str = "friendly", context: str = "") -> None:
        self._ready().provide_context(unit_id=unit_id, name=name, relation=relation, context=context)

    def poll(self) -> Result:
        return self.target.poll() if self.target is not None else Result("idle")


# -- first-run key setup ------------------------------------------------------


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def needs_key(path: Path) -> bool:
    key = _read_json(path).get("gemini_api_key")
    return not isinstance(key, str) or not key.strip() or key.strip() == PLACEHOLDER_KEY


def ask_for_key(
    path: Path,
    ask: Callable[[str], str] = input,
    check: Callable[[str, str], None] = check_key,
) -> bool:
    """Ask for a Gemini key, check it works, save it. False if the user gives up."""
    data = {**TEMPLATE, **_read_json(path)}
    model = str(data["gemini_model"])
    say("=" * 60)
    say("First-time setup: this needs a free Gemini API key.")
    say(f"  1. Open {KEY_URL} and sign in with a Google account.")
    say("  2. Click 'Create API key' and copy it.")
    say("  3. Paste it below (right-click pastes in this window).")
    say("=" * 60)
    while True:
        try:
            key = ask(_paint("Paste your key and press Enter (or just Enter to quit): ", GREEN)).strip()
        except (EOFError, KeyboardInterrupt):
            key = ""
        if not key:
            say("No key entered. Run the companion again when you have one.")
            return False
        say("Checking the key with Google...")
        try:
            check(key, model)
        except GeminiError as exc:
            say(f"That didn't work: {exc}")
            continue
        data["gemini_api_key"] = key
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        say(f"Key works. Saved to {path}")
        say()
        return True


def load_or_setup(path: Path, interactive: bool) -> Config | None:
    if needs_key(path):
        if not interactive:
            if not path.exists():
                path.write_text(json.dumps(TEMPLATE, indent=2) + "\n", encoding="utf-8")
            say(f"No Gemini API key yet. Open {path} in Notepad and put your key")
            say('between the quotes after "gemini_api_key", save, and start the companion again.')
            return None
        if not ask_for_key(path):
            return None
    try:
        return load_config(path)
    except ConfigError as exc:
        say(f"Problem in config.json: {exc}")
        return None


# -- talk key --------------------------------------------------------------------


def console_key_pressed() -> bool:
    """True once if a key was pressed in this console (the key is consumed)."""
    import msvcrt

    if msvcrt.kbhit():
        msvcrt.getch()
        return True
    return False


def _save_talk_key(path: Path, dik: int, name: str) -> None:
    data = _read_json(path)  # read-modify-write: the API key and other settings stay
    data["ptt_key"] = dik
    data["ptt_key_name"] = name
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def choose_talk_key(
    path: Path,
    cfg: Config,
    pressed: Callable[[], bool],
    capture: Callable[[], tuple[int, str] | None],
    wait: float = 30.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> Config:
    """Show the current talk key, give the player 30 seconds to change it."""
    say(_paint(f"Talk key: {cfg.ptt_key_name}. Press any key within {wait:g} s to change it.", YELLOW))
    deadline = clock() + wait
    changing = False
    while clock() < deadline:
        if pressed():
            changing = True
            break
        sleep(0.05)
    if not changing:
        return cfg

    say("Press the new talk key now (Esc to cancel).")
    picked = capture()
    if picked is None:
        say(f"Talk key unchanged: {cfg.ptt_key_name}.")
        return cfg
    dik, name = picked
    if name in ARMA_CONFLICTS:
        say(f"Warning: {name} is already used by Arma 3. It still works, but Arma may also react to it.")
    _save_talk_key(path, dik, name)
    say(f"Talk key set to {name}. Saved to {path}.")
    return replace(cfg, ptt_key=dik, ptt_key_name=name)


# -- startup --------------------------------------------------------------------


def build_engine(cfg: Config) -> Any:
    from audio import MicrophoneError, Recorder
    from engine import Engine
    from llm import GeminiClient
    from stt import WhisperTranscriber

    transcriber = WhisperTranscriber(cfg.whisper_model)
    say("Loading the speech model (the first time this downloads about 150 MB)...")
    transcriber.preload()
    recorder = Recorder(sample_rate=cfg.sample_rate, silence_margin_db=cfg.silence_margin_db)
    try:
        recorder.open()  # kept open from now on; a press only starts buffering
    except MicrophoneError as exc:
        # Not fatal: the first press retries and reports the microphone problem to the player.
        log.warning("microphone not ready at start: %s", exc)
    return Engine(
        recorder=recorder,
        transcriber=transcriber,
        llm=GeminiClient(cfg.gemini_api_key, cfg.gemini_model),
        talk=cfg.talk_settings(),
        capture=cfg.capture_settings(),
    )


def serve(server: Any) -> int:
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def setup_logging(verbose: bool) -> None:
    if verbose:
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            stream=sys.stderr,
        )
    else:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S", stream=sys.stderr)
        logging.getLogger("pywhispercpp").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="voicenpc companion for Arma 3")
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    parser.add_argument("--echo", action="store_true", help="test mode: echo replies, no mic or key needed")
    parser.add_argument("--port", type=int, default=None, help="override the port in config.json")
    parser.add_argument("--verbose", action="store_true", help="show technical logs")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)
    _enable_ansi_on_windows()

    cfg: Config | None = None
    if not args.echo:
        interactive = sys.stdin is not None and sys.stdin.isatty()
        cfg = load_or_setup(args.config, interactive)
        if cfg is None:
            return EXIT_CONFIG
        if interactive:
            cfg = choose_talk_key(
                args.config, cfg, console_key_pressed, lambda: capture_key(key_is_down)
            )
        log.debug("config: %s", json.dumps(cfg.redacted()))

    port = args.port if args.port is not None else (cfg.port if cfg else DEFAULT_PORT)
    talk = cfg.talk_settings() if cfg else TalkSettings()
    engine = DeferredEngine(talk)
    try:
        server = make_server("127.0.0.1", port, engine)
    except OSError:
        say(f"The companion is already running (port {port} is in use).")
        say("Use the window that is already open, or close it and start again.")
        return EXIT_ALREADY_RUNNING

    try:
        engine.target = EchoEngine() if cfg is None else build_engine(cfg)
    except Exception as exc:  # noqa: BLE001 - show the player something readable
        server.server_close()
        say(f"Could not start: {exc}")
        return 1

    say()
    say("voicenpc companion is READY." + ("  (echo test mode)" if cfg is None else ""))
    say(f"  - Talk key: {talk.key_name}. Hold it, speak, then let go.")
    say(f"  - No speech within {cfg.speech_wait_s if cfg else 3:g} s of pressing: it resets, press again.")
    say("  - Say a squadmate's name or an order while holding the key. You do not need to aim at anyone.")
    say("  - To place a map mark, press T on the thing, then say \"mark that\".")
    say("  - Leave this window open while you play. To stop: close this window.")
    say()
    return serve(server)


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:  # noqa: BLE001 - any crash must leave the error visible
        print("", file=sys.stderr)
        print("voicenpc companion crashed. Error:", file=sys.stderr)
        traceback.print_exc()
        code = 1
    if code != 0:
        # Double-clicked exe or script: keep the window open so the message can be read.
        hold_window_open()
    raise SystemExit(code)
