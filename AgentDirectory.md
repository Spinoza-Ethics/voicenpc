# AgentDirectory

## 1. Overview

voicenpc is an Arma 3 mod (singleplayer) for talking to AI squadmates by voice. The player holds a push-to-talk key; a local Python companion records the mic, transcribes it with Parakeet (ONNX, on the PC), then either runs a spoken squad order directly or asks Google Gemini for an in-character reply. The reply shows in game chat under the squadmate's name and is spoken aloud by a Kokoro voice (ONNX, on the PC) through the PC speakers. The speech models download on first run into `RequiredAiModels\`. Players get the zip from `dist\` (named by the release name typed in build.ps1); developers use `DEVELOPER-README.md`.

## 2. Stack and commands

- Windows only. Python 3.11+, Visual Studio Build Tools ("Desktop development with C++"), PowerShell 5.1. SQF (mod), C++ (DLL), Python (companion).
- Python deps: `companion\requirements.txt` (onnx-asr, kokoro-onnx, sounddevice, numpy); dev adds pytest, mypy, pyinstaller (`companion\requirements-dev.txt`). The Gemini call uses plain `urllib` (`companion\llm.py`). Model downloads use `urllib` (`companion\models.py`).
- One-time setup (checks tools, pip install, builds DLL, runs tests, sets `core.hooksPath=.githooks`): `powershell -ExecutionPolicy Bypass -File setup-dev.ps1`
- Run companion from source: `cd companion; python main.py` (`--verbose`, `--echo` = no mic/key needed, `--config path.json`).
- Build release: `powershell -ExecutionPolicy Bypass -File build.ps1` (`-SkipTests`, `-NoBump`, `-ReleaseName "<name>"`, `-NoRelease`). Asks at the start whether to make a GitHub Release and for its name. Bumps `VERSION`, runs tests, builds DLL, `companion.exe` (PyInstaller), packs PBO, zips, scans for leaked API keys, records the release request. Close Arma 3 first.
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
  voice.toml            EVERY line of text: phrases the player says, NPC acks, word lists, AI rules and personas ([prompts]), fixed replies ([replies]), fallback backgrounds ([profiles]) and reply length limits ([settings]); shipped next to companion.exe
dll/                 vocal_bridge.cpp (WinHTTP forwarder), build.bat, tests/
mod/                 Arma addon: config.cpp (CfgPatches, CfgFunctions, CfgRemoteExec) + functions/fn_*.sqf
tools/               pack_pbo.py, bump_version.py, release_marker.py, release_on_push.ps1, and tests (test_*.py)
.githooks/pre-push   calls tools\release_on_push.ps1 on pushes to main
Developer Tools/     scratch: build command note, SQF reference HTML
plans/               feature plans (Incomplete-/Completed- prefix)
build/ dist/         generated output (git-ignored). build/addon/vocal_npc is stale from an old name.
RequiredAiModels/     speech models, downloaded on first run (git-ignored, not in the zip): Parakeet STT\ and KOKORO TTS\ (next to companion.exe, or companion\ when run from source)
.mypy_cache .pytest_cache  caches
```

## 4. Architecture

```
Arma 3 mod (SQF) --callExtension--> vocal_bridge_x64.dll --HTTP 127.0.0.1:8765--> companion (mic -> Parakeet -> Gemini -> Kokoro -> speakers)
```

- Mod: `mod\functions\fn_init.sqf` (postInit) wires keys and runs a 5 s loop that gives each squadmate the start state (`fn_equip` "default": lasers and flashlights detached from the rail, silencers removed, beams and light off; tracked in unit var `VN_kit`) and, once per unit (`VN_combat`), sets AWARE behaviour, disables COVER and SUPPRESSION AI, and mutes spoken lines (`setSpeaker "NoVoice"`); `fn_pttStart/Stop` begin/end a talk and send the situation report built by `fn_buildContext.sqf`; `fn_pttWatch` polls while a take is open and ends it on the 3 s reset (`empty`) or the 30 s cap (`cap`); `fn_pollReply.sqf` polls for results and shows them; `fn_toast.sqf` shows the on-screen notice ("Listening...", "Unrecognized.", refused orders; `VN_fnc_toast`); `fn_command.sqf` runs squad orders; `fn_equip.sqf` attaches or removes lasers, flashlights and silencers for those orders; `fn_mark*`, `fn_drawMarks`, `fn_lookMarked` handle the T mark and voice map marks; `fn_chatLine` tags/wraps chat.
- DLL: `dll\vocal_bridge.cpp` forwards `config|start|stop|context|poll` to the companion; port from env `VN_PORT` (default 8765). Returns an error string rather than hanging.
- Companion (`companion\`):
  - `main.py` entry: first-run key prompt, console K (change talk key any time, `change_talk_key`) and H (help) via `watch_console` on a thread, startup banner, starts server.
  - `server.py` HTTP routes `/config /start /stop /context /poll /health`; sanitises replies for SQF.
  - `engine.py` talk state machine and reply queue; the take timers (3 s no-speech reset, 30 s cap) are checked in `poll()`; routing order is address -> command -> focus (unnamed plain speech follows the last addressee for `focus_timeout_s`, 60 s, held in `_Focus`) -> nobody ("Unrecognized.") -> need_context -> LLM.
  - `address.py`, `team.py`, `roster.py`, `transcript_fix.py` decide who is addressed and fix misheard names; `transcript_fix.correct` fixes names after Parakeet (Parakeet takes no prompt).
  - `voice.toml` is the single list of text: spoken phrases, acks, word lists, the AI `[prompts]`, the fixed `[replies]`, the fallback backgrounds `[profiles]` and the reply length limits (`reply_target_chars` etc. in `[settings]`). `phrases.py` loads and validates it (a bad entry stops start-up and names the field). `commands.py` matches orders from it with no AI call, including the voice mark phrases (`mark_place = true`; the word "mark" is required, `MARK_WORD`). The NPC's reply is spoken text only; it never places a mark.
  - `context_slices.py` picks which report lines go to the model (labels and trigger words from `voice.toml` `[context]`); `prompts.py` builds the AI system text from `[prompts]`; `llm.py` Gemini client; `history.py` per-unit memory. `profiles.py` and `llm.make_profile` are not called by the talk path (`profiles.fallback_profile(role)` is used).
  - `stt.py` Parakeet TDT 0.6B v2 (fp16, onnx-asr, CPU) with output normalized to lower-case words and numbers as words; `models.py` model manifest (exact file sizes), download with `.part` files, and `ModelStatus` (the state lines the player sees); `tts.py` Kokoro v1.0 wrapper and `Speaker` (one worker thread, plays through sounddevice, `stop()` on each press); `voices.py` one Kokoro voice per unit from friendly, enemy and civilian pools; `audio.py` persistent mic stream with RMS speech onset per take; `keys.py` key capture; `config.py` settings (incl. `CaptureSettings`).
  - Speech path: `engine.py` speaks squadmate replies and order acknowledgements through `Speech` (`Speaker` or `NullSpeech`); system notes ("Unrecognized.", errors, "Voicenpc:" lines) are never spoken. `Engine.start()` calls `Speech.stop()`; each take carries the speech generation of its press, so lines from an earlier press are dropped.
  - Start-up: `main.build_engine` runs `models.py` downloads and loads (Parakeet required, Kokoro optional), prints the "AI models" block, and prints READY only when Parakeet is ready. H reprints the block.
- Bridge protocol (routes, `/poll` 8-item array, statuses) is documented in `DEVELOPER-README.md` "Bridge protocol". Mod, DLL and companion are released together.
- External services: Google Gemini (HTTPS). Model files download on first run from Hugging Face (`istupakov/parakeet-tdt-0.6b-v2-onnx`, about 1.4 GB fp16) and GitHub (`thewh1teagle/kokoro-onnx` release `model-files-v1.0`, about 354 MB) into `RequiredAiModels\Parakeet STT\` and `RequiredAiModels\KOKORO TTS\`, next to companion.exe (or `companion\` from source). Exact file names and sizes are in `companion\models.py`.
- Release flow: `build.ps1` writes `build\publish-release.txt`; `pre-push` on `main` runs `tools\release_on_push.ps1`, which creates the GitHub Release named in `build\publish-name.txt` (tag = name with spaces as `-`; repo `Spinoza-Ethics/voicenpc`, needs `gh`) with `dist\<tag>.zip` once the push lands. Log: `build\release-on-push.log`.

## 5. Conventions

- Python: `from __future__ import annotations`, type hints, module docstrings, mypy-clean list in README; tests mirror modules as `companion\tests\test_<module>.py`.
- SQF functions: one file per function `fn_<name>.sqf`, called as `VN_fnc_<name>`.
- Chat prefixes: `Name:` squadmate, `Team:` team, `Voicenpc:` system notes. Sent to all players via `remoteExec ["systemChat", 0]`.
- Labels on marks are classifications (Enemy, Truck...), never model names. A marked object's asset name (`VN_markedAsset`) goes only on the `MARKED ASSET` report line, for the NPC's reply.
- Text is data: put spoken phrases, AI prompts and fixed replies in `companion\voice.toml`, not in Python. Spoken phrases are lower-case words only, numbers as words (`six`). Replies use `{name}` placeholders, listed beside each key.
- Reply text sent to SQF is printable ASCII only, no quotes or backslashes (`server.sanitize`).

## 6. Common edit points

- New spoken order: a `[[command]]` block in `companion\voice.toml` + `case` in `mod\functions\fn_command.sqf` (tests fail if missing).
- New SQF function: file in `mod\functions\` + `class <name> {};` in `mod\config.cpp` `CfgFunctions`.
- NPC personality/rules: `companion\voice.toml` `[prompts]` (read by `companion\prompts.py`).
- What the NPC knows: `mod\functions\fn_buildContext.sqf` and `companion\context_slices.py`.
- Addressing odds/rules: `companion\address.py`, `companion\team.py`. Lead lists (`[address] list_joiners`, `list_fillers` in `voice.toml`): "and" or consecutive unit numbers; every listed unit obeys an order and answers talk.
- Conversation focus (who unnamed talk goes to) and its timeout: `companion\engine.py` (`_Focus`, `_route`, `_live_focus`), `focus_timeout_s` in `companion\config.py`.
- Phrases, acks, word lists, address words, report trigger words, AI prompts, fixed replies, fallback backgrounds and reply length limits: `companion\voice.toml`.
- Settings/defaults: `companion\config.py`, `companion\main.py` (TEMPLATE), `companion\config.example.json`. Voice settings: `speak_replies`, `tts_volume`.
- Speech model, its file list or sizes: `companion\models.py` (`PARAKEET_FILES`, `KOKORO_FILES`), `companion\stt.py` (`QUANTIZATION`). Voice pools: `companion\voices.py`. Playback: `companion\tts.py`.
- Start-up messages and the AI models block: `companion\main.py` (`build_engine`, `_fetch`, `print_model_status`).
- Take timers (wait, cap, noise margin): `companion\config.py` (`CaptureSettings`), `companion\audio.py` (speech onset), `companion\engine.py` (`_watch_take`); the mod side is `mod\functions\fn_pttWatch.sqf`.
- Protocol change: `server.py`, `dll\vocal_bridge.cpp`, `fn_pollReply.sqf`, and the README protocol table.
- Map marks and orders that need a place: `companion\voice.toml` (`mark_place = true` for voice marks) + `mod\functions\fn_command.sqf` (the `case` and, if it needs a mark, the `_needsMark` list). Mark phrases must contain "mark".
- Player-facing text: `README.md` (shipped as `README.txt`). Release checks: `DEVELOPER-README.md` checklist.
- On-screen notice vs chat: `mod\functions\fn_toast.sqf` (`VN_fnc_toast`) for "Listening...", "Unrecognized.", "Didn't catch that" and refused orders; squadmate speech and errors stay in chat (`fn_chatLine`). A successful order is silent (`fn_pollReply.sqf` command case).

## 7. Gotchas

1. Every `fn_*.sqf` must be in `mod\config.cpp` `CfgFunctions`, or the game fails silently. `python -m pytest tools` checks this.
2. The DLL is unsigned, so BattlEye blocks it; BattlEye must be off.
3. Never commit or ship `config.json` (holds the Gemini key). `.gitignore` and `build.ps1` guard this. Name only: `gemini_api_key`.
4. `build/`, `dist/`, `*.dll`, `*.exe`, `*.pbo`, `*.zip` are generated and git-ignored; do not hand-edit.
5. `build.ps1` bumps `VERSION` before building, so a failed build still uses a number; every build also requests a GitHub Release for the next push to main.
6. Close Arma 3 before building (it locks mod files); build.ps1 kills a running `companion.exe`.
7. Logs: `%LOCALAPPDATA%\Arma 3\*.rpt` (search `voicenpc`); companion `--verbose`.
8. Situation reports can contain `|`; only the first four are field separators.
9. The crosshair is used only for the T press (`fn_mark.sqf` picks what to mark). No order uses it: place orders need the T mark and refuse with "Press T to mark something, then speak." when there is none. The NPC never places map marks; its reply is text only.
10. Unverified in game: `typeOf` and `getModelInfo` on terrain objects (asset name, `fn_mark.sqf`; `typeOf` is often empty for terrain, and the name falls back to the model file name), `isKindOf` on terrain objects (`fn_objectFamily.sqf`), `screenToWorld` height for ground marks (`fn_mark.sqf`, `fn_markAi.sqf`), `assignTeam` in multiplayer, some behaviour/ROE names. Treat as "verify in game".
11. Singleplayer only.
12. The mic stream opens at companion start and stays open (Windows shows the mic in use). `audio.Recorder.open()` is called in `main.build_engine`; a press only arms buffering.
13. Take timers depend on the mod polling: `Engine.poll()` runs `_watch_take`, and `fn_pttWatch` calls `/poll` every 0.25 s while `VN_recording`. If the watcher stops, a silent take is not reset and a long one is not capped until the key is released.
14. A reset (`empty`) ends the take in the engine, so the later `/stop` is a no-op (`_auto_ended`). A cap (`cap`) does not end the take by itself: the mod must send the normal stop, and the take is then processed.
15. Gemini: no profile call is made (fixed fallback per role). Zero thinking budget was not applied: Google's thinking docs list `gemini-3.5-flash-lite` as minimal-by-default, and the zero budget field is not documented for that model. Verify before changing `llm.py`.
16. Unverified in game: the 3 s reset and 30 s cap timing through the watcher, and speech onset thresholds (`audio.py` CALIBRATION_S, MIN_RMS, `silence_margin_db`) in a real room. Treat as "verify in game".
17. Squad equipment (`fn_equip.sqf`) is unverified in game: `compatibleItems` 1-argument form and the classname filters (log "VN equip: compatibleItems" in the RPT), attaching items the unit does not carry, and enableIRLasers/enableGunLights behaviour. "Lasers on" falls back to `acc_pointer_IR` when the filter finds nothing and sets the unit to COMBAT (IR beams did not show in AWARE; the debug-menu setup that works uses COMBAT + `enableIRLasers true` + `acc_pointer_IR`). The start state (`fn_equip` "default") and `setSpeaker "NoVoice"` (mutes AI spoken lines; from the community wiki, not verified in game; grunts and pain are not muted) are also unverified. Restart the mission to test: a unit already in COMBAT keeps it because `VN_combat` is per unit. "Put away your weapon" is not an order: "put away" only matches as the whole utterance (`commands.WHOLE_UTTERANCE_PHRASES`).
18. Watch directions (`fn_command.sqf` `watch_*`) are unverified in game: `BIS_fnc_dirTo` sign for the camera heading (`VN_lookDir` = bearing to `positionCameraToWorld [0, 0, 100]`, set in `fn_pttStop.sqf`), `lookAt` on a point 100 m away, the body turn (`setDir` plus group `setFormDir`, only for stopped units more than 60 degrees off), and head turns in vehicles. Watches are cancelled only by movement orders and by a new watch (`fn_command.sqf` `_cancelsWatch`: `doWatch objNull` and `lookAt objNull`); `lookAt objNull` as a reset is unverified. All `watch_*` and `look_*` actions are never fuzzy-matched (`commands._may_fuzzy`), whatever their `exact` list says. An unnamed direction watch goes to the team (`commands.is_direction_watch`, `engine.py`).
19. `talk_range_m` (`config.py`, `/config`) is still sent to the mod but the mod no longer uses it: talks are not tied to a range or to the crosshair.
20. Fuzzy matching (`commands._near`) is word by word: a fuzzy order has the same number of words as the phrase, and each word must be at difflib ratio >= 0.75 ("hold fier" matches "hold fire"; "put away the map" does not match "put away the lasers"). Phrases are still matched as whole words inside a short utterance, so a short phrase can match inside an ordinary sentence. Only exact-mark phrases are protected by the "mark" word rule.
21. No phrase may appear in two commands in `voice.toml` (for example `hold the line`, `watch my six`, `open fire`). The first match wins, so a duplicate silently shadows the other command. This is a convention, not enforced by a test.
22. A question is not an order: `commands.resolve()` checks the raw first word, so "what time is it" and "can you see the wedge" stay with the AI. A polite lead-in is stripped only when the rest is an order, so "could you hold fire" and "can you get down behind that wall" are orders.
21. Conversation focus is held in the companion process, not in the mod: it is not cleared by a mission restart or a new mission (it clears on timeout or when the focused unit leaves the roster). The mod's `need_context` path for a focused unit (`fn_pollReply.sqf` builds the report for the unit named in the result) is unverified in game. Lists and team talks rely on the same path for every squadmate after the first, so a list talk is the test case.
22. `voice.toml` is read at start-up, from the folder that holds companion.exe (or `companion\` when run from source). The build copies it into `dist\voicenpc`. Editing it (phrases, prompts, replies, profiles or limits) needs a companion restart, not a mod rebuild. Mod (SQF) strings are not in it. A broken entry stops the companion at start-up. `phrases.py` loads it at import time, so `main.py` catches import and crash errors, prints the traceback, and waits for Enter so the window does not close (any non-zero exit does the same).
23. Every `callExtension` runs on Arma's main thread. A refused localhost connection takes about 2 s on the dev PC, so `dll\vocal_bridge.cpp` probes the port with a 50 ms non-blocking connect before WinHTTP. Keep that probe: without it, every call while the companion was closed froze the game. `fn_pttWatch` ends the take on any non-array poll reply.
24. Team colour (`assignTeam`, `team_*` in `fn_command.sqf`) is separate from combat mode: "hold fire" sets GREEN and "open fire" sets RED, but "assign red" only sets the team colour. Team colour phrases are `exact_only` in `voice.toml` (no fuzzy match). An unnamed colour order ("assign red" with no name or "everyone") is refused, so it never colours the whole squad. Notice behaviour (`cutText` PLAIN DOWN stacking and clearing) is unverified in game.
25. Speech models are not in the zip. First run downloads about 1.8 GB (Parakeet fp16 1.43 GB, Kokoro 354 MB) into `RequiredAiModels\`. A file counts as ready only with its exact size from `models.py`; a partial download is `<name>.part` and restarts on the next run. Parakeet failing stops the companion before READY (speech is required). Kokoro failing leaves replies as text.
26. Parakeet uses the fp16 export. The int8 export (636 MB) transcribed the same test phrases clearly worse (0 of 6 exact against 6 of 6 for fp16 and for Whisper base.en), so do not switch to int8 without a new test. All accuracy numbers so far come from synthetic speech (Kokoro output); real microphone speech is "verify in game".
27. Parakeet has no initial prompt, so squad names are only fixed afterwards by `transcript_fix.correct`. Its output is normalized (lower case, no punctuation, digits as words) in `stt.normalize_transcript`; the order and address matching depends on that. Tense errors ("moved" for "move") are not corrected.
28. Speech and the mic: a new press cuts the current line (`Speaker.stop`). Speech from the PC speakers can still reach the mic if the player talks while a line plays.
29. Speech rules: conversation replies are spoken, with the answering squadmate's voice. A single named squadmate speaks his order acknowledgement ("Miller, get cover"). Team-wide orders (formations, move, colours, "everyone ...") and orders to several units are done silently; the ack text still shows in chat (`engine._speak_ack`).
30. Kokoro voice names in `voices.py` must exist in kokoro-v1.0; a missing name is dropped from its pool and the pool falls back to the names the model has.
31. PyInstaller bundles only packages installed in the Python that runs it. `build.ps1` installs `companion\requirements-dev.txt` and checks the speech imports before building. Unit tests use fakes, so they do not catch a missing package; the packaged exe does. A "speech engine could not load: <reason>" error carries the real import failure.
32. Kokoro's import chain (`phonemizer` -> `segments` -> `csvw` -> `language_tags`) reads JSON data files. `build.ps1` passes `--collect-all` for language_tags, csvw, segments, phonemizer and rdflib; without them the frozen exe fails to load Kokoro. Verified with a frozen test build that plays a Kokoro line.
33. `build.ps1` keeps `dist\voicenpc\RequiredAiModels` across rebuilds (moved to `build\keep-models` and back) and keeps it out of the zip. A rebuild used to wipe the models, which made the next run download them again.
35. Build output is silenced on purpose: PyInstaller runs at `--log-level ERROR`, pip runs quietly, and onnxruntime uses `--collect-data`/`--collect-binaries` (not `--collect-all`) so its optional `onnxruntime.quantization` is never imported. The two remaining PyInstaller warnings (`_name.dll`, `_handle.dll`) come from `dlinfo`'s Linux/macOS code and are false positives on Windows. Full list: `build\pyinstaller\companion\warn-companion.txt`; check it if the exe misses a module at runtime.
36. Report lines sent to the NPC (`voice.toml` `[context]`): `always_labels` is only YOU, NAME and PLAYER INVENTORY. MARKED and MARKED ASSET carry grid and bearing, so they are sent only when the player's words match their trigger lists (mark, marker, ping, or a question phrase such as "who is that"...). Trigger lists hold topic words only; everyday words ("ok", "day", "around", "people", "that", "thing") are kept out so casual talk does not pull in grid or enemy lines. Phrase triggers ("who is that") match whole phrases. MARKED lines are also kept out of full-report and advice answers unless the player's words ask about the mark. `base_rules` also forbids grid, bearing and enemy detail in ordinary conversation.
37. Team talk naming: a team reply is shown under the speaking squadmate's name (`fn_pollReply.sqf`), not "Team". The mod answers `need_context` for the unit the companion names in `unit_id`, not the addressee; a team talk asks for each speaker in turn.
38. Squad memory (`memory.py`, shared by the whole squad, in memory only): every reply adds an exchange to a batch of 4. A full batch is condensed by one small Gemini call (`llm.summarize_memory`, prompts `memory_rules` and `memory_request` in `voice.toml`) on a background thread into at most 3 short facts, such as "Jones: from Chicago". At most 12 facts and 800 characters are kept, oldest dropped first, and sent as a `MEMORY:` line in the SITUATION block. Caps are constants at the top of `memory.py`. The per-unit verbatim history (last 5 turns, `history.py`) is unchanged. A failed condense keeps the old facts and logs a warning. Facts are lost when the companion stops.
34. Address lists (`address._lead_list`): unit numbers in a row ("2 3 4") and squadmates' names in a row ("Jones Dylan Lewis", "Jones, Dylan,") are one list. A name followed by a number is not chained, so "Miller two hundred meters" stays one squadmate. Team colour orders after a list run through `commands.resolve` ("assign team blue").
39. Greeted names (`address._greeted_name`, `[address] greetings` in `voice.toml`): a greeting ("yo", "hey", "ok"...) followed by a word close to a squadmate's name (difflib ratio >= 0.5, 4+ letters) addresses that squadmate, even if another squadmate is named later. This fixes speech-to-text mishearing the first name ("yo luis where is miller from" was read as Miller). An exact name after the greeting is handled by the normal path. A name split in two words ("lou is") is not caught.
40. New movement and mount orders (`voice.toml` `[[command]]`, `fn_command.sqf`): `move_radio` (commandMove, needs the T mark), `flank_left`/`flank_right` (`player getRelPos [50, ±90]`), `advance` (`[40, 0]`), `stay_back` (`[40, 180]`), `behaviour_careless` (CARELESS), `mount_vehicle` (nearest vehicle within 60 m, `assignAsCargo` + `orderGetIn`). Unverified in game: commandMove callout, orderGetIn for cargo seats, and the CARELESS behaviour.
41. Held direction watch (fn_command.sqf watch_*): each bearing watch applies `doWatch` on a point 100 m away and `lookAt` the same point, then a spawned loop re-applies both every second until a new watch, "look at that" (look_marked) or watch_cancel resets VN_watchStamp. Movement and other orders do not end the watch. `lookAt` alone was dropped within seconds, which is why `doWatch` is used. The 1-second re-aim and 3600 s cap are unverified in game.
43. Colour orders (`address.py` `_colour_phrase`, `engine._colour_address`): "team <colour>" or "<colour> team" with an order after it ("team blue hold fire") addresses the squadmates whose team colour matches. The colour comes from the ROSTER line (`netId=name=number=COLOUR`, `fn_pttStop.sqf` `assignedTeam`, `roster.py` `RosterEntry.colour`). The order then goes as a unit order to those units; formations, speed and behaviour go to the whole squad. "team blue" alone keeps the old meaning (assign everyone blue). "move" alone is `move_marked` (needs the T mark) and "flank" alone is `flank_ask` ("Left or right?"). Unverified in game: `assignedTeam` values in multiplayer.
42. T-mark grace clear (fn_mark.sqf): a T press with the player within VN_clearRadius (15 m, fn_init.sqf) of the mark and aimed within 15 m of it clears the mark. A press aimed elsewhere still re-places it. Unverified in game.
