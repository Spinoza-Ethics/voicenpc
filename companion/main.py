"""Companion entry point.

  companion.exe / python main.py        run with config.json next to this program
  python main.py --config path.json     run with another config
  python main.py --echo                 test mode: echoes back, no mic or API key needed
  python main.py --verbose              show technical logs

On first run (or when the key is missing) it asks for a Gemini API key in the
console, checks it with Google, and saves it to config.json.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable

from config import DEFAULT_PORT, PLACEHOLDER_KEY, Config, ConfigError, load_config
from engine import EngineError, Result
from llm import GeminiError, check_key
from server import make_server

HERE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

KEY_URL = "https://aistudio.google.com/apikey"

TEMPLATE = {
    "gemini_api_key": PLACEHOLDER_KEY,
    "gemini_model": "gemini-3.5-flash-lite",
    "port": DEFAULT_PORT,
    "ptt_mode": "hold",
    "whisper_model": "base.en",
}

EXIT_CONFIG = 2
EXIT_ALREADY_RUNNING = 3

log = logging.getLogger("companion")


def say(text: str = "") -> None:
    print(text, file=sys.stderr, flush=True)


class EchoEngine:
    """Test stand-in: stop() immediately queues an echo reply."""

    def __init__(self) -> None:
        self._pending: list[Result] = []
        self._recording = False
        self._unit = ""

    def start(self, unit: str = "") -> None:
        if self._recording:
            raise EngineError("already recording")
        self._recording = True
        self._unit = unit

    def stop(self, unit: str = "", distance: str = "") -> None:
        if not self._recording:
            raise EngineError("not recording")
        self._recording = False
        self._pending.append(Result("reply", f"echo from {unit or self._unit} at {distance or '?'} m"))

    def poll(self) -> Result:
        return self._pending.pop(0) if self._pending else Result("idle")


class DeferredEngine:
    """Lets the server claim its port before the slow speech model loads."""

    def __init__(self) -> None:
        self.target: Any | None = None

    def _ready(self) -> Any:
        if self.target is None:
            raise EngineError("Companion is still starting. Try again in a few seconds.")
        return self.target

    def start(self, unit: str = "") -> None:
        self._ready().start(unit=unit)

    def stop(self, unit: str = "", distance: str = "") -> None:
        self._ready().stop(unit=unit, distance=distance)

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
            key = ask("Paste your key and press Enter (or just Enter to quit): ").strip()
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


# -- startup --------------------------------------------------------------------


def build_engine(cfg: Config) -> Any:
    from audio import Recorder
    from engine import Engine
    from llm import GeminiClient
    from stt import WhisperTranscriber

    transcriber = WhisperTranscriber(cfg.whisper_model)
    say("Loading the speech model (the first time this downloads about 150 MB)...")
    transcriber.preload()
    return Engine(
        recorder=Recorder(sample_rate=cfg.sample_rate),
        transcriber=transcriber,
        llm=GeminiClient(cfg.gemini_api_key, cfg.gemini_model, cfg.persona),
        history=None,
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
    parser = argparse.ArgumentParser(description="Vocal NPC companion for Arma 3")
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    parser.add_argument("--echo", action="store_true", help="test mode: echo replies, no mic or key needed")
    parser.add_argument("--port", type=int, default=None, help="override the port in config.json")
    parser.add_argument("--verbose", action="store_true", help="show technical logs")
    args = parser.parse_args(argv)
    setup_logging(args.verbose)

    cfg: Config | None = None
    if not args.echo:
        interactive = sys.stdin is not None and sys.stdin.isatty()
        cfg = load_or_setup(args.config, interactive)
        if cfg is None:
            return EXIT_CONFIG
        log.debug("config: %s", json.dumps(cfg.redacted()))

    port = args.port if args.port is not None else (cfg.port if cfg else DEFAULT_PORT)
    engine = DeferredEngine()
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
    say("Vocal NPC companion is READY." + ("  (echo test mode)" if cfg is None else ""))
    say("  - Leave this window open while you play.")
    say("  - In Arma 3: hold Right Shift, speak, then let go.")
    say("  - To stop: close this window.")
    say()
    return serve(server)


if __name__ == "__main__":
    code = main()
    if code != 0 and getattr(sys, "frozen", False):
        # Double-clicked exe: keep the window open so the message can be read.
        try:
            input("Press Enter to close...")
        except (EOFError, KeyboardInterrupt):
            pass
    raise SystemExit(code)
