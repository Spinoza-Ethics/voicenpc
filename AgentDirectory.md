# AgentDirectory

## 1. Overview

voicenpc is an Arma 3 mod (singleplayer) for talking to AI squadmates by voice. The player holds a push-to-talk key; a local Python companion records the mic, transcribes it with Whisper on the PC, then either runs a spoken squad order directly or asks Google Gemini for an in-character reply. The reply shows in game chat under the squadmate's name. Players get `dist\voicenpc-v<version>.zip`; developers use `DEVELOPER-README.md`.

## 2. Stack and commands

- Windows only. Python 3.11+, Visual Studio Build Tools ("Desktop development with C++"), PowerShell 5.1. SQF (mod), C++ (DLL), Python (companion).
- Python deps: `companion\requirements.txt` (pywhispercpp, sounddevice, numpy); dev adds pytest, mypy, pyinstaller (`companion\requirements-dev.txt`). The Gemini call uses plain `urllib` (`companion\llm.py`).
- One-time setup (checks tools, pip install, builds DLL, runs tests, sets `core.hooksPath=.githooks`): `powershell -ExecutionPolicy Bypass -File setup-dev.ps1`
- Run companion from source: `cd companion; python main.py` (`--verbose`, `--echo` = no mic/key needed, `--config path.json`).
- Build release: `powershell -ExecutionPolicy Bypass -File build.ps1` (`-SkipTests`, `-NoBump`). Bumps `VERSION`, runs tests, builds DLL, `companion.exe` (PyInstaller), packs PBO, zips, scans for leaked API keys, records a release request. Close Arma 3 first.
- Tests (all from `DEVELOPER-README.md` "Tests"):
  - `cd companion; python -m pytest tests`
  - `cd dll; python -m pytest tests` (needs the DLL built)
  - `python -m pytest tools` (PBO packer, version bump, release marker, mod function-list and scope checks)
  - Types: `cd companion; python -m mypy --ignore-missing-imports <modules>` (module list in `DEVELOPER-README.md`)
- No CI config. Lint: none configured.

## 3. Directory structure

```
AGENTS.MD            agent rules (do not edit)
AgentDirectory.md    this file
README.md            player guide; build.ps1 ships it as README.txt in the zip
DEVELOPER-README.md  developer guide + manual release test checklist
VERSION              current version (auto-bumped by build.ps1)
build.ps1            release build
setup-dev.ps1        one-time dev setup
companion/           Python app (see section 4); tests/ holds its pytest suite
  config.example.json   the only config committed; real config.json is git-ignored
dll/                 vocal_bridge.cpp (WinHTTP forwarder), build.bat, tests/
mod/                 Arma addon: config.cpp (CfgPatches, CfgFunctions, CfgRemoteExec) + functions/fn_*.sqf
tools/               pack_pbo.py, bump_version.py, release_marker.py, release_on_push.ps1, and tests (test_*.py)
.githooks/pre-push   calls tools\release_on_push.ps1 on pushes to main
Developer Tools/     scratch: build command note, SQF reference HTML
plans/               plans (none yet; create when needed)
build/ dist/         generated output (git-ignored). build/addon/vocal_npc is stale from an old name.
.mypy_cache .pytest_cache  caches
```

## 4. Architecture

```
Arma 3 mod (SQF) --callExtension--> vocal_bridge_x64.dll --HTTP 127.0.0.1:8765--> companion (mic -> Whisper -> Gemini)
```

- Mod: `mod\functions\fn_init.sqf` (postInit) wires keys; `fn_pttStart/Stop` begin/end a talk and send the situation report built by `fn_buildContext.sqf`; `fn_pollReply.sqf` polls for results and shows them; `fn_command.sqf` runs squad orders; `fn_mark*`, `fn_drawMarks`, `fn_lookMarked` handle the T mark and voice map marks; `fn_chatLine` tags/wraps chat.
- DLL: `dll\vocal_bridge.cpp` forwards `config|start|stop|context|poll` to the companion; port from env `VN_PORT` (default 8765). Returns an error string rather than hanging.
- Companion (`companion\`):
  - `main.py` entry: key prompt, push-to-talk key capture, starts server.
  - `server.py` HTTP routes `/config /start /stop /context /poll /health`; sanitises replies for SQF.
  - `engine.py` talk state machine and reply queue; routing order is address -> command -> nobody -> need_context -> LLM.
  - `address.py`, `team.py`, `roster.py`, `transcript_fix.py` decide who is addressed and fix misheard names.
  - `commands.py` spoken order phrase table (no AI call); `mark_refs.py` validates `[MARK:ref]` tags.
  - `context_slices.py` picks which report lines go to the model; `prompts.py` personas; `llm.py` Gemini client; `history.py`, `profiles.py` per-unit memory/identity.
  - `stt.py` + `audio.py` Whisper and mic; `keys.py` key capture; `config.py` settings.
- Bridge protocol (routes, `/poll` 8-item array, statuses) is documented in `DEVELOPER-README.md` "Bridge protocol". Mod, DLL and companion are released together.
- External services: Google Gemini (HTTPS), the Whisper model (pywhispercpp) is downloaded on first run (`whisper_model`, default `base.en`, about 150 MB).
- Release flow: `build.ps1` writes `build\publish-release.txt`; `pre-push` on `main` runs `tools\release_on_push.ps1`, which creates GitHub Release `v<version>` (repo `Spinoza-Ethics/voicenpc`, needs `gh`) with the zip once the push lands. Log: `build\release-on-push.log`.

## 5. Conventions

- Python: `from __future__ import annotations`, type hints, module docstrings, mypy-clean list in README; tests mirror modules as `companion\tests\test_<module>.py`.
- SQF functions: one file per function `fn_<name>.sqf`, called as `VN_fnc_<name>`.
- Chat tags: `[Name]` squadmate, `[Team]` team, `[Voicenpc]` system notes.
- Labels on marks are classifications (Enemy, Truck...), never model names.
- Reply text sent to SQF is printable ASCII only, no quotes or backslashes (`server.sanitize`).

## 6. Common edit points

- New spoken order: `Command` in `companion\commands.py` + `case` in `mod\functions\fn_command.sqf` (tests fail if missing).
- New SQF function: file in `mod\functions\` + `class <name> {};` in `mod\config.cpp` `CfgFunctions`.
- NPC personality/rules: `companion\prompts.py`.
- What the NPC knows: `mod\functions\fn_buildContext.sqf` and `companion\context_slices.py`.
- Addressing odds/rules: `companion\address.py`, `companion\team.py`.
- Settings/defaults: `companion\config.py`, `companion\main.py` (TEMPLATE), `companion\config.example.json`.
- Protocol change: `server.py`, `dll\vocal_bridge.cpp`, `fn_pollReply.sqf`, and the README protocol table.
- Player-facing text: `README.md` (shipped as `README.txt`). Release checks: `DEVELOPER-README.md` checklist.

## 7. Gotchas

1. Every `fn_*.sqf` must be in `mod\config.cpp` `CfgFunctions`, or the game fails silently. `python -m pytest tools` checks this.
2. The DLL is unsigned, so BattlEye blocks it; BattlEye must be off.
3. Never commit or ship `config.json` (holds the Gemini key). `.gitignore` and `build.ps1` guard this. Name only: `gemini_api_key`.
4. `build/`, `dist/`, `*.dll`, `*.exe`, `*.pbo`, `*.zip` are generated and git-ignored; do not hand-edit.
5. `build.ps1` bumps `VERSION` before building, so a failed build still uses a number; every build also requests a GitHub Release for the next push to main.
6. Close Arma 3 before building (it locks mod files); build.ps1 kills a running `companion.exe`.
7. Logs: `%LOCALAPPDATA%\Arma 3\*.rpt` (search `voicenpc`); companion `--verbose`.
8. Situation reports can contain `|`; only the first four are field separators.
9. Voice marks keep refs of the most recent report only; a late reply may resolve against a newer report.
10. Unverified in game: `isKindOf` on terrain objects (`fn_objectFamily.sqf`), `screenToWorld` height for ground marks (`fn_mark.sqf`, `fn_markAi.sqf`), `assignTeam` in multiplayer, some behaviour/ROE names. Treat as "verify in game".
11. Singleplayer only.
