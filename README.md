# voicenpc for Arma 3

Hold Right Shift, talk to your AI squadmate, and they answer in side chat.

- Players: read [PLAYER-README.txt](PLAYER-README.txt). It ships inside the release zip as `README.txt`.
- Developers: read on.

## How it works

```
Arma 3 (mod)  --callExtension-->  vocal_bridge_x64.dll  --HTTP 127.0.0.1:8765-->  companion.exe
                                                                                   mic -> Whisper (on your PC) -> Gemini
```

| Folder | What it is |
|---|---|
| `mod/` | The Arma 3 addon: push-to-talk key, picks the AI squadmate, shows the reply. |
| `dll/` | Small C++ DLL that passes the mod's calls to the companion. |
| `companion/` | Python app: records the mic, turns speech into text, asks Gemini, returns the reply. |
| `tools/` | PBO packer, plus tests that check the mod's function list. |

## Developer setup (once)

```powershell
cd "path\to\Arma 3 Vocal Npcs"
powershell -ExecutionPolicy Bypass -File setup-dev.ps1
```

It checks for Python 3.11+ and Visual Studio Build Tools (with "Desktop development with C++"), tells you exactly what to install if either is missing, then installs the Python packages, builds the DLL and runs all tests.

## Day-to-day development

1. **Run the companion from source:**
   ```powershell
   cd companion
   python main.py
   ```
   The first run asks for your Gemini key and saves it to `companion\config.json`. That file is only for you; the release build never includes it, and `.gitignore` keeps every `config.json` (and `dist\`, `build\`, `*.zip`) out of git. Only `config.example.json` is committed.

   Useful options: `--verbose` (technical logs), `--echo` (test mode that echoes back, no mic or key needed).

2. **Load the mod in Arma 3:** build once (below), then in the Arma 3 Launcher go to Mods, choose "Add local mod" and pick `dist\voicenpc\@voicenpc`. Turn BattlEye off.

3. **After changing mod or DLL code:** close Arma 3, run `build.ps1`, start Arma again.

## Build a release

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

It runs all tests, builds the DLL and `companion.exe`, packs the mod and makes:

- `dist\voicenpc\`: the release folder (for testing)
- `dist\voicenpc-v<version>.zip`: the file you give players

It refuses to finish if `config.json` or your API key would end up in the release. Close Arma 3 before building, because it locks the mod files. Add `-SkipTests` to build faster. Every build bumps the version in `VERSION` automatically: 1.0 → 1.1 → … → 1.9 → 2.0. Add `-NoBump` to rebuild the same number. The bump happens before the build, so a failed build still uses up its number.

## Tests

| What | Command |
|---|---|
| Companion | `cd companion; python -m pytest tests` |
| DLL (build it first) | `cd dll; python -m pytest tests` |
| Mod function list and PBO packer | `python -m pytest tools` |
| Type check | `cd companion; python -m mypy --ignore-missing-imports config.py history.py llm.py engine.py server.py main.py audio.py stt.py keys.py prompts.py context_slices.py profiles.py` |

## Release test checklist

Do this on the built zip before sharing it, ideally on a PC (or Windows user account) that has never run it.

**Install**
- [ ] Unzip `dist\voicenpc-v<version>.zip` to a new folder. It contains `companion.exe`, `README.txt`, `@voicenpc\` and **no** `config.json`.
- [ ] Copy `@voicenpc` into the Arma 3 folder, following `README.txt` word for word.

**First start of the companion**
- [ ] Double-click `companion.exe`. It asks for a key and shows the Google link.
- [ ] Paste a wrong key. It says the key is not valid and asks again.
- [ ] Press Enter with nothing typed. It quits and the window stays open until you press Enter.
- [ ] Start again, paste a working key. It says the key works, loads the speech model and shows READY.
- [ ] Start a second `companion.exe`. It says the companion is already running.

**In game** (BattlEye off, `@voicenpc` ticked, singleplayer or Editor Preview, AI soldier in your group)
- [ ] "voicenpc loaded" appears in chat at mission start.
- [ ] Companion start shows the talk key. Press a key, choose F, and within ~10 s chat says "talk key is now F" and F works.
- [ ] Hold the talk key, ask a question, let go. The NPC answers within a few seconds (side chat for friendlies, chat with name for enemies and civilians).
- [ ] Standing more than `talk_range_m` away and pressing the key says "no one close enough to talk to".
- [ ] Two NPCs in range: looking at one talks to that one.
- [ ] "Where are the enemies?" gets direction, distance and grid that match what you see. "How many rounds have you got?" matches the magazine.
- [ ] "What time is it? Where are we?" is correct. "How should we take that hill?" uses the real terrain.
- [ ] An enemy answers evasively and a civilian answers in plain words.
- [ ] Ask a follow-up that depends on the last answer. The reply makes sense.
- [ ] Tap the talk key without speaking. You get "Didn't catch that."
- [ ] Close the companion and press the key. You get "companion is not running".
- [ ] Turn BattlEye on and restart. Pressing the key says the DLL did not load.
- [ ] `--verbose` shows the situation report is not cut off in a busy mission, and no stutter on key release.

**Wrap-up**
- [ ] Note any confusing step in `README.txt` and fix the wording.
- [ ] Delete the test folder's `config.json` (it holds your key) before passing anything on.

## Bridge protocol (mod to companion)

| Mod call | Companion route | Reply |
|---|---|---|
| `"vocal_bridge" callExtension "config"` | `POST /config` | `[dik,"key name",range_m]` |
| `"vocal_bridge" callExtension "start\|<id>\|<unit>"` | `POST /start` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "stop\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /stop` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "poll"` | `POST /poll` | `["<status>","<text>","<relation>"]` |

`<relation>` is `friendly`, `enemy` or `civilian`. `<situation>` is the plain-text report built by `mod\functions\fn_buildContext.sqf`. Only the first four `|` separate fields, so the report may contain pipes. Statuses: `pending`, `reply`, `empty`, `error`, `idle`. The companion port is `port` in `config.json` (default 8765). The DLL uses the `VN_PORT` environment variable, default 8765.

## Tuning the NPCs

- Personas (how friendly, enemy and civilian NPCs talk) and the shared rules are in `companion\prompts.py`. Edit them in your editor and restart the companion.
- Talk key and talk range: `ptt_key`, `ptt_key_name` and `talk_range_m` in `config.json`. The companion asks for a new talk key at each start. The mod picks up changes within about 10 s.
- The situation report (what the NPC knows) is built in `mod\functions\fn_buildContext.sqf`. The companion always sends the NPC's own identity (YOU line) and the player's kit (PLAYER INVENTORY), and sends the other lines only when the player's words ask about them (`companion\context_slices.py`). The whole report is sent only when the player says "full report" or "sitrep".

## Things to know

- Every `mod\functions\fn_<name>.sqf` must be listed in `mod\config.cpp` under `CfgFunctions`. If one is missing, the game fails silently: the key does nothing and no error is logged. `python -m pytest tools` checks this.
- The DLL is not signed, so BattlEye blocks it. Players must turn BattlEye off.
- Arma logs are in `%LOCALAPPDATA%\Arma 3\*.rpt`. Search for `voicenpc`.
- The mod, DLL and companion must be released together: the bridge protocol changed in 0.2.
