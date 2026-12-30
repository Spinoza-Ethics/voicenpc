voicenpc: developer guide
=========================

Developer documentation. For the player guide, see [README.md](README.md). It ships in the release zip as `README.txt`. A file-by-file map for AI agents is in [AgentDirectory.md](AgentDirectory.md).

How it works
------------

```
Arma 3 mod  --callExtension-->  vocal_bridge_x64.dll  --HTTP 127.0.0.1:8765-->  companion
                                                                                 mic -> Parakeet (on your PC) -> Gemini -> Kokoro (on your PC) -> speakers
```

| Folder | Purpose |
|---|---|
| `mod/` | Arma 3 addon: push-to-talk key, picks the squadmate, shows the reply |
| `dll/` | Small C++ DLL that passes the mod's calls to the companion |
| `companion/` | Python app: records the mic, transcribes speech, asks Gemini, returns the reply |
| `tools/` | PBO packer, version bump, release helpers, and tests that check the mod's function list |

Setup
-----

You need Windows with Arma 3, Python 3.11 or newer (tick "Add python.exe to PATH"), Build Tools for Visual Studio with "Desktop development with C++", a microphone, and a free [Gemini API key](https://aistudio.google.com/apikey).

Run once from the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File setup-dev.ps1
```

It checks your tools and says what to install if something is missing. Then it installs the Python packages, builds the DLL, runs all tests and turns on the git push hook (`core.hooksPath .githooks`).

Develop
-------

Run the companion from source:

```powershell
cd companion
python main.py
```

The first run asks for your Gemini key and saves it to `companion\config.json`. That file is only for you. The release build never includes it, and `.gitignore` keeps every `config.json` out of git. Only `config.example.json` is committed.

Options:
- `--verbose` shows technical logs.
- `--echo` is a test mode that echoes back, with no mic or key needed.

Load the mod in Arma 3: build once (below), then in the Launcher open Mods, choose "Add local mod" and pick `dist\voicenpc\@voicenpc`. Turn BattlEye off.

After changing mod or DLL code, close Arma 3, run `build.ps1`, and start Arma again. After changing only companion code, restart `python main.py`.

Arma logs are the .rpt files in `%LOCALAPPDATA%\Arma 3\`. Search them for `voicenpc`.

Build a release
---------------

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

It runs all tests, builds the DLL and `companion.exe`, packs the mod, and makes:

- `dist\voicenpc\`: the release folder, for testing
- `dist\<name>.zip`: the file you give players. The name is the one you type when build.ps1 asks for a GitHub Release (or `dist\voicenpc-v<version>.zip` when you answer No)

Notes:
- Close Arma 3 first. It locks the mod files.
- It refuses to finish if `config.json` or your API key would end up in the release.
- `-SkipTests` builds faster. `-NoBump` rebuilds the same version number.
- Every build bumps `VERSION` first: 1.0, 1.1, ... 1.9, 2.0. A failed build still uses up its number.

Each build asks `Make a GitHub Release from this build? (y/N)`. On Yes it asks for a release name, which becomes the release title and the zip file name (spaces become `-` in the tag). Use `-ReleaseName "<name>"` or `-NoRelease` to skip the questions. When you push `main`, the `pre-push` hook (`tools\release_on_push.ps1`, needs the `gh` CLI) waits for the push to land, then publishes the release with the zip attached. If the zip is missing the push is cancelled. If a release with that tag already exists, nothing new is made and a warning is shown. Progress is logged in `build\release-on-push.log`.

Tests
-----

| What | Command |
|---|---|
| Companion | `cd companion; python -m pytest tests` |
| DLL (build it first) | `cd dll; python -m pytest tests` |
| Mod function list and PBO packer | `python -m pytest tools` |
| Type check | `cd companion; python -m mypy --ignore-missing-imports config.py history.py llm.py engine.py server.py main.py audio.py stt.py tts.py voices.py models.py keys.py prompts.py context_slices.py profiles.py commands.py phrases.py roster.py address.py team.py transcript_fix.py memory.py` |

Release test checklist
----------------------

Run this on the built zip before sharing it, ideally on a PC or Windows user account that has never run it.

Install:

- [ ] Unzip the zip in `dist\` to a new folder. It contains `companion.exe`, `voice.toml`, `README.txt`, `@voicenpc\` and no `config.json`.
- [ ] In the Arma 3 Launcher, add `@voicenpc` as a local mod (Mods, Add local mod), following `README.txt` word for word.

First start of the companion:

- [ ] Double-click `companion.exe`. It asks for a key and shows the Google link.
- [ ] Paste a wrong key. It says the key is not valid and asks again.
- [ ] Press Enter with nothing typed. It quits and the window stays open until you press Enter.
- [ ] Start again, paste a working key. It says the key works, loads the speech model and shows READY.
- [ ] Start a second `companion.exe`. It says the companion is already running.

In game:

Setup: BattlEye off, `@voicenpc` ticked, singleplayer or Editor Preview, an AI soldier in your group.

Basics
- [ ] "voicenpc loaded" appears in chat at mission start.
- [ ] Companion start shows the talk key and the K/H hints. Click the companion window, press K, press F. Within about 10 s the new key works (old key no longer does), and `config.json` holds `ptt_key` 33 with the API key unchanged.
- [ ] Hold the talk key, ask a question, let go. The NPC answers within a few seconds, in chat as "[<real name>] text" (never the squad callsign). Long replies wrap onto indented lines under the tag.
- [ ] Tap the talk key without speaking. After about 3 s the on-screen notice (not chat) says "Didn't catch that. Press and speak again." and "Listening..." is gone. Letting go after that does nothing, and pressing again listens.
- [ ] Quiet orders: "crouch" with a named squadmate gives no chat line, the stance changes, and "Listening..." clears on release. "Crouch" with a bad name shows the reason on screen, not in chat. Each notice is also logged to the RPT as `[voicenpc] notice: ...` (search `voicenpc`).
- [ ] Notices: "Listening..." and "Unrecognized." show on screen and clear after about 4 s (or on release / the first result). They do not stack: a newer notice replaces an older one.
- [ ] Hold the talk key and speak within 3 s, then let go. The reply arrives as before (the take is not reset).
- [ ] Hold the talk key, speak, and keep holding past 30 s. The take is answered at 30 s without releasing the key; releasing afterwards does nothing more.
- [ ] Alt-tab out during a silent hold. The take resets within about 3 s, so the mic is not left listening.
- [ ] Speech timing: for about 10 identical phrases, note the `speech` time in `--verbose` (Parakeet fp16 measured about 0.1 to 0.16 s per clip on the dev PC, against about 0.8 s for Whisper base.en). Then play a reply and note how long the first spoken line takes after the reply text appears. TTS now synthesizes sentence chunks (first chunk starts playback while the next chunk is synthesized) and Gemini keeps its HTTPS connection alive. A second talk in a row should skip the TLS handshake.
- [ ] Talk over a reply: ask a long question and, while the reply is still being generated or spoken, press the talk key and ask something else. The first answer is dropped (no late chat line, no old speech finishing) and the new one is answered. Pressing quickly again while the old sound is playing cuts it immediately.
- [ ] First run without the model folders: the console shows "AI models:" with both models "Downloading", then "Downloaded" and "Ready". Stop the companion, disconnect the internet, delete `RequiredAiModels\Parakeet STT`, start: it says Parakeet failed, names the folder, and waits for Enter. Reconnect and start again: it downloads and reaches READY. Press H to see the block again.
- [ ] Kokoro missing (delete `RequiredAiModels\KOKORO TTS`, no internet): the companion still reaches READY, the block says the voice failed and "Replies stay as text.", and replies appear in chat without sound.
- [ ] Speak: with `speak_replies` true, a question gets a spoken reply in the squadmate's voice, and an order gets a spoken acknowledgement. With `speak_replies` false in config.json, nothing is spoken and the block says "Off (speak_replies is false in config.json)".
- [ ] Two squadmates: each keeps its own voice across replies. Pressing the key again while a line is playing cuts it.
- [ ] Parakeet on real microphone speech: check names ("Miller", "Sam Carter"), unit numbers ("two") and order words on about 20 real phrases, and record the misses in `plans\Incomplete-Replace-Whisper-With-Parakeet-And-Kokoro.md`.
- [ ] Close the companion and press the key. You get "companion is not running".
- [ ] Turn BattlEye on and restart. Pressing the key says the DLL did not load.
- [ ] With no squadmate alive, press the key. It says "No squadmate alive to talk to.". With a squadmate alive, the key starts listening whatever the crosshair is on (no range check), the press shows "Listening...", and a sentence naming nobody with no live focus gets "Unrecognized." and nothing is sent to an AI squadmate.
- [ ] Focus: "Miller, what do you see" then, within 60 s, "and what about the enemy" goes to the same squadmate. After 60 s of silence the same sentence gets "Unrecognized.". Also check the mod asks for the focused squadmate's report (`need_context`) and that the answer shows under his name (the mod side is unverified in game).
- [ ] Two NPCs in range: looking at one talks to that one.
- [ ] `--verbose` shows the situation report is not cut off in a busy mission, and there is no stutter on key release.

Conversation
- [ ] "Where are the enemies?" gets direction, distance and grid that match what you see. "How many rounds have you got?" matches the magazine.
- [ ] "What time is it? Where are we?" is correct. "How should we take that hill?" uses the real terrain.
- [ ] "What's the best attack?" gives one concrete action with cover and a bearing.
- [ ] An enemy answers evasively and a civilian answers in plain words.
- [ ] Ask a follow-up that depends on the last answer. The reply makes sense.
- [ ] Memory reset: talk for a few turns (include a fact like "my name is Sam" and ask about it next turn). Restart the mission and ask the same follow-up; the squad no longer remembers the previous mission, and `--verbose` logs "New game session: cleared conversation memory" when the first talk of the new mission starts. Repeat after closing and reopening Arma (companion left running): same reset. Closing and reopening the companion alone also starts empty.
- [ ] Stand near a civilian and an enemy vehicle and ask "what do you see?" and "any civilians around?". The replies describe them, with weapon and crew where known.
- [ ] Ask a squadmate "how are you holding up?" after being shot at. The answer reflects suppression, fatigue and wounds in the YOU line.
- [ ] An enemy vehicle the squad has not spotted does not appear in any VEHICLE line (ask "what vehicles are nearby?").
- [ ] A squadmate's death is announced in chat as "[Name] Down.". Enemy deaths are not announced.
- [ ] "What team are you on?" is answered from the TEAM line of the report.

Addressing
- [ ] Say a squadmate's name ("Miller, what do you see?") while 150 m away and not looking at them. Miller answers. Two squadmates with the same name make the NPC ask "Which Miller?".
- [ ] Looking at Sam and saying "Miller, hold fire": only Miller's name appears in chat, and no "Talking to Sam" line appears when you press the talk key.
- [ ] Two Millers, looking at one: "Which Miller?" is tagged Voicenpc, not with the unit you look at.
- [ ] Say a name slightly wrong ("Millar, hold fire"). The companion log shows "Heard ..., read as ..." and the order runs.
- [ ] With a squadmate T-marked, a shared name ("Miller, what do you see?") goes to the marked Miller instead of asking "Which Miller?". A shared name with no marked Miller still asks.
- [ ] "Miller, follow me" moves only Miller.
- [ ] "Unit 2, hold position" and "Miller, hold position": only that unit stops, and chat stays quiet (orders are silent). Unit numbers match the command bar (verify in game).
- [ ] "Two, follow me" moves only unit 2 (a bare number first). "Two hundred meters north" addresses nobody.
- [ ] "One and three, hold fire": units 1 and 3 change combat mode, unit 2 does not, and chat stays quiet. "Miller and Sam, move here" names both.
- [ ] "Team, follow me": everyone follows, and chat stays quiet.
- [ ] "Team, what do you see?" (a team talk, live Gemini): replies use "we"/"us"/"our" and no "I". "Miller, what do you see?" still answers in "I".
- [ ] "Tell everyone to crouch" and "hey team, hold fire": the squad obeys, and chat stays quiet (no acknowledgement line).
- [ ] "Team, how are you holding up?": one or two different squadmates reply, and the second does not repeat the first.
- [ ] Unaddressed "crouch" and "follow me" behave as before.

Orders
- [ ] Say "hold fire", "open fire", "crouch", "stand up", "get down", "follow me", "regroup", "column", "wedge", "move here", "hold position". Each runs at once and the companion log shows no Gemini request.
- [ ] "Can you get down behind that wall" and "tell everyone to crouch" run as orders with no Gemini request in the log.
- [ ] Speed: say "hold fire" and "crouch" and time the reply. Each should act within about a second of letting go of the key. `--verbose` shows the speech time per command.
- [ ] "Unit 2, wedge formation": the whole squad forms WEDGE (named group orders go to the team).
- [ ] "Stag column", "file formation", "diamond": each sets that formation for the squad.
- [ ] "Slow down", "normal speed", "full speed": the squad changes speed.
- [ ] "Relax", "stay alert", "go stealth", "combat ready": the squad's behaviour changes (verify each in game; ROE and behaviour names are unverified).
- [ ] "Patrol to the mark", "secure the mark", "guard here": the squad takes the matching waypoint (verify each in game).
- [ ] "Reload", "hold the line", "fall back", "get out": reload and dismount apply to the addressed unit or the squad. "Hold the line" is now `hold_position` (the squad holds its spot); "no retreat" is `no_retreat`. "Fall back" changes the squad's retreat behaviour.
- [ ] "Use a med kit" or "go fetch ammo": the NPC says "I can't do that." (not "Copy."). Real orders still get "Copy." or "Moving.". If the model still says "Copy." to an impossible order, the canned-line fallback is the next step.
- [ ] "Miller, assign red" changes only Miller's team colour. "Everyone blue" changes the whole squad. "Assign red" with no name is refused on screen with "Say a squadmate's name, or everyone." and changes nobody. "Unassign" clears it. Speech with no order ("read the map", "blue skies ahead", "switch to pistol") changes no colour. Check the colour shows on other clients: `assignTeam` may need a `remoteExec` in multiplayer (unverified). `unassignTeam _unit` is a unary command (confirmed from the RPT).
- [ ] "Switch weapons" with a rifle and launcher carried: the unit holds the launcher; said again, it holds the rifle.
- [ ] "Switch to pistol" / "switch to handgun": the unit holds the handgun.
- [ ] A unit with no launcher hears "No launcher." when toggled from the rifle.
- [ ] "<name>, switch weapons" changes only that unit.
- [ ] "Switch to red" is no longer a colour order (removed); "switch to rifle" switches to the rifle. Team colour words are exact-only, so they are not fuzzy-matched. "Hold fire" / "open fire" change combat mode (GREEN / RED), which is separate from team colour (`assignTeam`).
- [ ] Weapon switches: check the unit holds the weapon a few seconds after the order (selectWeapon timing), and that secondaryWeapon is "" for units with no launcher on every faction (unverified).

Squad equipment (lasers, flashlights, silencers)
- [ ] A fresh mission: every squadmate starts in AWARE (`behaviour` in the debug console, or the stance/alert in the UI), with no IR beams at night, no flashlight, no silencer, and no laser on the rail, within 5 s of the mission starting and with no voice command. The player's own rifle is not changed.
- [ ] In a firefight the squad makes no spoken shouts or call-outs (`setSpeaker "NoVoice"`). Grunts and pain sounds are still heard (unverified; record the result in `plans\Incomplete-Squad-Start-State-And-Voice.md`).
- [ ] After the start state, "lasers on" and "flashlights on" still attach an item to the rail (the item is added to the inventory first, and a failed attach is logged as "VN equip: ... did not take" and reported as "No laser."), and "silencers on" fits one. "Switch combat mode" sets the unit to COMBAT.
- [ ] "Flashlights on" swaps the laser for a flashlight on that unit only when scoped to the unit; "flashlights on" to the team swaps all.
- [ ] "Put away lasers" removes the rail item and turns beams off, and the default does not re-attach after 10 s.
- [ ] "Silencers on" fits a silencer to the rifle; "silencers off" removes it.
- [ ] "Put away" with no weapon: reply says "No weapon." for that unit, others are done.
- [ ] "Put away your weapon" is not an equipment order (the NPC answers it).
- [ ] Raw `compatibleItems` output for a rifle and a pistol is logged in the RPT (`diag_log`, "VN equip: compatibleItems") and matches the filters in `mod\functions\fn_equip.sqf` (laser, flashlight, silencer words). The 1-argument form is used; the plan's 2-argument `PointerSlot` form was not used.
- [ ] `addPrimaryWeaponItem` / `addHandgunItem` attach an item the unit does not carry (unverified).
- [ ] Lasers attached but beams not visible in SAFE; they show once behaviour changes to AWARE or COMBAT (unverified).

Watch directions
- [ ] "Watch north" with a squadmate standing: the head turns to the north point; "eyes front" clears it.
- [ ] "Watch north east" and "watch southwest" (one word) both resolve to the right compass point.
- [ ] "Watch my six" / "watch behind": the unit faces away from the player's body direction.
- [ ] "Watch left" / "watch right" relative to the player's body.
- [ ] "Look where I'm looking" uses the camera heading, not the crosshair: the unit watches the point 100 m ahead of the camera (verify the bearing sign in game).
- [ ] "Watch that" uses the Shift+T mark. With nothing marked it says "Press Shift+T to mark something, then speak." and nobody turns.
- [ ] "Miller, watch north" moves only Miller's head. "Watch north" with no name turns the whole team.
- [ ] Team colour orders (squadmates given colours with "Miller, assign red"): "team blue, hold fire" changes only the blue squadmates' combat mode; "team red, regroup" regroups only the reds; "team yellow, move" with no Shift+T mark says "Press Shift+T to mark something, then speak."; "team green, flank" asks "Left or right?"; "team blue, wedge" forms the whole squad. The ROSTER line carries each squadmate's colour (`netId=name=number=COLOUR`, `fn_pttStop.sqf`). An older mod sends no colour, and "team blue, ..." then reports that no squadmate is on it.
- [ ] "Stop watching" / "eyes front" clears the watch.
- [ ] A watch survives every order except another watch, "look at that" and "eyes front"; "go there", "follow me", "regroup" and "hold position" do not clear it. A walking unit keeps its head on the same bearing (`doWatch` on a point, re-applied every second).
- [ ] A standing unit given a turn of more than 60 degrees (e.g. "watch behind") turns its body; a moving unit turns only its head.
- [ ] Unverified in game: `BIS_fnc_dirTo` sign for the camera direction; `lookAt` on a 100 m point holding through combat; `lookAt objNull` clearing it; body turn and `setFormDir` side effects on the rest of the squad; head turn for a unit in a vehicle.

The Shift+T mark
- [ ] Plain T does nothing. Press Shift+T on an empty car, a crewed car, a building and a crate. Each is marked, labelled and drawn. "Move to the mark" walks the squad next to it. Pressing Shift+T on another thing re-places the mark. Pressing Shift+T on the same thing or the same ground spot clears it ("mark cleared." in chat); try it from far away and from up close.
- [ ] Press Shift+T on an enemy. A red dot labelled "Enemy" appears over it. Ask a squadmate "who is that?" and "where is it?". They answer with type, bearing and distance; ask for the grid and they give it. "You see that?" and "what do you see?" answer about the marked thing.
- [ ] Mark an enemy with about ten enemies and a vehicle around it. Ask "What's around that?", "How many enemies are near the mark?" and "What do you see?". The reply knows about everything within about 75 m of the mark (`VN_markAwareRadius`), including enemies the NPC had not spotted. The companion log shows `MARKED AREA:` summary and detail lines.
- [ ] T on empty ground: a "Marked point" appears, and "go there" walks the squad to it. The situation report has no MARKED DETAIL line.
- [ ] With nothing marked, "go there", "move here" and "guard here" say "Press Shift+T to mark something, then speak." and nobody moves. Looking at a point and saying "move here" does nothing: the crosshair is not used.
- [ ] T snaps to the object nearest the crosshair ray (not the hit point), within 5 m. A target behind a fence or a tree is picked as the one looked at.
- [ ] The mark stays until the next Shift+T press or "clear the marks" (there is no timer). A dead marked man or vehicle keeps its mark, and "shoot that" and "watch that" keep using it. "Shoot that" on a dead marked target says "That one is down.". With nothing marked it says "Press Shift+T to mark something, then speak.".
- [ ] After marking a vehicle, ask a squadmate about it: the MARKED line is used. "What is that?" gives only the general kind and side, not the name or crew count. "Is it empty?" and "is anyone in it?" match (empty, or crewed by N).
- [ ] Mark a rock or a tree, then ask "which kind is it?". The answer is Rock or Tree (the MARKED DETAIL line). If it says Object, `isKindOf` on terrain objects failed (AgentDirectory.md, Gotchas item 10).
- [ ] Mark an enemy, then "watch that", "suppress that", "shoot that". Only squadmates who have seen it act. With nothing seen, the reply is "I can't see it.". "Engage" and "shoot" are refused with "Press Shift+T to mark something, then speak." when no mark exists.
- [ ] "Shoot that" on a marked enemy: the shooters are set to fire at will, the enemy is revealed to them, and they keep firing at it (re-issued every second) until it dies, leaves their sight, or a new order replaces it. Only the marked target is shot at.
- [ ] Mark a squadmate, then say "look at that" (or "look there"). The addressed unit turns to the mark and keeps looking (doWatch) until its next order. A unit that can see it says "Got it, I see it."; one that cannot says "Can't see it.". "Miller, look at that" orders Miller alone, and "team, look at that" orders everyone. Holding the look after the unit enters combat is unverified.
- [ ] "Look at that" on empty ground: seeing units say "Looking." and nothing is counted. With nothing marked it says "Press Shift+T to mark something, then speak.".

Mark colours and labels
- [ ] Colours, judged against your side: your own side's men and vehicles blue; civilians purple; any other side (enemy, Independent, anything else) red; objects and empty ground orange. The icon and its label take the colour. An empty car's colour follows its side and is unverified in game.
- [ ] Labels are classifications only, never names or model names. Men read "Enemy", "Civilian" or "Friendly" by side. Vehicles read their config display name (for example "Offroad", "Hunter") or, with none, their kind ("Truck", "Car", "Tank", "Helicopter", "Plane", "Ship", otherwise "Vehicle"). Buildings and houses read "Building". Other things read "Object". Ground marks read "Marked point". A truck is labelled Truck, not Car (verify in game: the `isKindOf` order and "Ship" for boats are unverified).
- [ ] A marked man or vehicle is labelled with its classification only (for example "Enemy"), with no unit count.
- [ ] Mark a church, a house, a rock, a tree, a light pole and a flower in turn, then ask "what is that?". The reply names the thing (for example "that's a church"). The companion log shows a `MARKED ASSET:` line with the asset name. An object with no name gives "can't tell". A marked man or vehicle sends no MARKED ASSET line. Unverified in game: `typeOf` and `getModelInfo` on terrain objects (AgentDirectory.md, Gotchas item 10).

Voice marks
- [ ] Press Shift+T on a vehicle (the MARKED line is sent), then say "Miller, mark that" (or "mark that" with no name). A numbered marker "Mark 1" appears on the vehicle, and chat says "Mark 1 placed on Truck, grid ...". The NPC does not name any target and says nothing about marks.
- [ ] "Mark that" with nothing T-marked: it says "Press Shift+T to mark something, then speak." and no marker appears. "Who is that" and "put that on my map" place no marker (no "mark" word). "Park there" is not a mark either.
- [ ] "Mark here" (and "mark there", "drop a mark", "mark the spot"): a "Mark N placed, grid ..." line appears and a numbered marker sits on the T mark (a moving man or vehicle is marked where it is now). With nothing T-marked it says "Press Shift+T to mark something, then speak.". The marker is on the ground, not in the air (`screenToWorld` height, AgentDirectory.md, Gotchas item 10).
- [ ] "Mark here" works with no squadmate named and with an enemy T-marked. "Mark here" and "move here" / "guard here" each do their own job.
- [ ] "Mark enemy" (also "mark the enemy", "mark enemies", "mark that vehicle", "mark building", "drop a mark on the building"): a "Mark N placed on Enemy, grid ..." line appears and the marker sits on the T mark.
- [ ] Mark 20 targets by voice without clearing. The 21st says "Marker limit reached. Say clear the marks." "Clear the marks" removes them all, and the T mark too.
- [ ] "Clear the marks" works when the player is looking at an enemy or a civilian (any unit in range). The RPT file shows `VN mark_clear` diagnostics (`diag_log`) for the root-cause hunt.
- [ ] "Delete mark two" removes only Mark 2 and says "Mark 2 removed.". "Delete mark 9" with no Mark 9 says "No mark 9.". Remaining marks keep their numbers. After deleting the top mark, the next mark takes its number again (highest plus one).
- [ ] Sharing (two players, one within 300 m, one beyond it, and a squadmate in your group): the marker and a "Mark N from <name>: <type>, grid ..., near <place> (<m> m), <elevation> ASL, open/wooded/built-up" line appear for the players within 300 m and the group only. The player beyond 300 m sees nothing. `@voicenpc` must be loaded on every client, and `VN_fnc_markReceive` must be allowed by `CfgRemoteExec`.
- [ ] "Clear the marks" on the receiving player removes the copies it got. The sender's clear does not remove copies held by others (known limit).

Wrap-up:

- [ ] Note any confusing step in `README.txt` and fix the wording.
- [ ] Delete the test folder's `config.json` (it holds your key) before passing anything on.

Bridge protocol
---------------

Mod to companion, through the DLL.

| Mod call | Companion route | Reply |
|---|---|---|
| `"vocal_bridge" callExtension "config"` | `POST /config` | `[dik,"key name",range_m,mark_dik,"mark key name",mark_shift]` |
| `"vocal_bridge" callExtension "start\|<id>\|<unit>\|<session>"` | `POST /start` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "stop\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /stop` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "context\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /context` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "poll"` | `POST /poll` | `["<status>","<text>","<relation>","<unit>","<action>","<unit id>","<scope>","<more>"]` |

For a multi-unit order, `<unit id>` is a comma-separated list of net ids.

`<relation>` is `friendly`, `enemy` or `civilian`. `<situation>` is the plain-text report built by `mod\functions\fn_buildContext.sqf`. Only the first four `|` separate fields, so the report may contain pipes. The report sent with `stop` ends with a `ROSTER: <netId>=<name>=<number>;...` line listing the player's AI squad, where `<number>` is the squadmate's place in the group (1, 2, 3...). The companion strips it before the model sees the report. `<id>` is always empty: the talk is not tied to a unit or a range, the player names the squadmate in the words.

`<session>` is a new id generated by `fn_init.sqf` for each mission/game session (`VN_sessionId`). The mod sends it as the third field of every `start`. When the companion sees a different id, it clears all per-unit history, squad memory, focus, queued results and any take still open before handling the new talk. An old mod with only two fields still works (no reset); a companion restart already starts with no memory. `fn_pttStart.sqf` also regenerates the id if mission `time` goes backwards, in case a mission restarts without `postInit`.

Statuses: `pending`, `idle`, `reply`, `empty`, `error`, plus:

- `command`: a spoken squad order. `<action>` is the order id (`action` in `companion\voice.toml`), run by `mod\functions\fn_command.sqf`. No AI call is made. `<scope>` is `team` (every squadmate obeys), `unit` (only `<unit id>` obeys) or empty (the group or looked-at unit).
- `ask`: two squadmates share the spoken name, and the text is "Which Miller?". The unit is empty (not the unit being looked at), and the mod shows the question under the "Voicenpc" tag.
- `nobody`: nobody was in range and no squadmate was named.
- `need_context`: the player named a squadmate other than the one the mod picked. `<unit id>` is that unit's net id. The mod builds that unit's report, sends it with `context`, and keeps polling.
- `empty` while a take is open: no speech within `speech_wait_s` (3 s). The companion has dropped the take and `<text>` is "Didn't catch that. Press and speak again.". The mod shows it on screen (`VN_fnc_toast`) and stops listening (`mod\functions\fn_pttWatch.sqf`).
- `cap` while a take is open: speech has run for `max_hold_s` (30 s). The mod runs its normal stop (`VN_fnc_pttStop`), so the take is answered.
- `reply` with `<action>` `mark_ref`: removed. A reply is spoken text only and never places a map mark. Map marks come from the command table (`companion\commands.py`) and act on the T mark.
- `command` with `<action>` `mark_delete`: the player said "delete mark N". `<unit id>` is the mark number N (for example `2`). The mod deletes that voice mark (`VN_fnc_markAi`) and says "Mark N removed.", or "No mark N." when there is none. `<text>` is empty.

One talk can produce several results. `<more>` is `1` when another result of the same talk follows (a team talk has one or two speakers), and the mod keeps polling until `<more>` is `0`. Team results (team orders and team conversation replies) have `<scope>` `team`. Their `<unit>` is the speaking squadmate's name, which the mod does not show. It shows "Team".

The companion port is `port` in `config.json` (default 8765). The DLL uses the `VN_PORT` environment variable, default 8765.

The mod, DLL and companion must be released together. The `/poll` array has 8 items, the `/config` array has 6, and `ROSTER` entries carry a unit number.

Tuning the NPCs
---------------

Squad orders (`companion\commands.py`)
- Every spoken phrase, order ack, word list, AI prompt, fixed reply, fallback background and reply length limit lives in `companion\voice.toml` (loaded and checked by `companion\phrases.py`). Add or edit a `[[command]]` there and restart. A bad entry stops start-up and the message names the field. A new order also needs a matching `case` in `mod\functions\fn_command.sqf`; `python -m pytest tools` fails if one is missing.
- Orders only match short speech (6 words or fewer). A question ("what time is it", "can you see the wedge") is not an order. Polite lead-ins ("can you", "could you", "please", "tell everyone to") are dropped only when the rest is an order. Close matches are word by word (same word count, each word at ratio >= 0.75); `watch_*` and `look_*` orders are never fuzzy-matched. Speech outside the table goes to the NPC.
- Orders for the whole squad (formations, speed, behaviour, patrol, secure, guard, hold the line, fall back, dismount) are routed to the team even when named.
- "Clear the marks", "mark here" and "delete mark N" are for the player's own map work (`fn_markAi.sqf`: voice marks kept in a list, capped at 20). They run with no squad in range and for any relation of the unit in range. "Delete mark N" (digits or "one" to "twenty") is read before the address check, so "delete mark number two" is not read as unit two.
- "Mark that" is an order, not an NPC answer. `companion\commands.py` maps it to `mark_here`, which the mod places on the T mark. The NPC's reply is spoken text only (`base_rules` under `[prompts]` in `companion\voice.toml` says it cannot place marks). Every voice mark phrase must contain the word "mark" (`commands.MARK_WORD`).

Who is addressed (`companion\address.py`, odds in `companion\team.py`)
- Ways to address: a lead list of two or more squadmates ("one and three, hold fire", "Miller and Sam, move here"), a squadmate's name, a unit number ("unit 2", "number two", "soldier 3"), a bare unit number first ("two, follow me"), or the team ("team", "squad", "everyone", "everybody", "guys", "all of you") anywhere in the sentence.
- Priority: lead list, then name, then unit number, then bare number, then team.
- A bare number followed by any word addresses that unit, so "three guys are coming" is talk to unit 3. Say the number with a comma or an order.
- A named or numbered order goes to that unit only (a lead list to each unit named). A team order gets 0 to 2 acknowledgements (60% one, 20% two, 20% none). Team conversation gets one or two answers (65% one, 35% two), never none. Team results show as "Team" in chat. The mod does not show order acknowledgements (`fn_pollReply.sqf` drops the text of a successful order); a refused order's reason goes to the on-screen notice (`fn_toast.sqf`).

Marks
- Marking with T takes what the crosshair is on: a person, vehicle, building or object. If the crosshair is in the air or on empty ground, it snaps to the object nearest the crosshair ray within `VN_snapRadius` (5 m, `mod\functions\fn_init.sqf`). Otherwise it places a ground mark at the crosshair point. Pressing T on the same object or the same ground spot (within `VN_snapRadius`) clears the mark; a press close to the mark (player and aim within `VN_clearRadius`, 15 m) also clears it; pressing T on something else places a new mark. The mark has no timer. Orders that use the mark ("shoot that", "move to the mark") use it for as long as it is there.
- A friendly mark also creates an awareness radius: `fn_buildContext.sqf` lists men and vehicles within `VN_markAwareRadius` (75 m, `mod\functions\fn_init.sqf`) of the mark as `MARKED AREA` lines, with a count line first, even if the NPC has not spotted them (up to 16 detail lines; the count covers everything in the radius). `context_slices.py` sends those lines with mark, enemy, vehicle and civilian questions, full reports and advice. Only friendly marks get this report.
- Green context dots (`VN_contextDots`, `VN_areaDots`, drawn by `fn_drawContextDots.sqf`): every entity recorded while building the last situation report (`fn_buildContext.sqf` `_see`) and every man/vehicle in the current T-mark area (`fn_contextArea.sqf`) gets a small green 3D dot, so the player can see what context the squad has. Dots follow live objects and skip the player (report dots also skip the speaking NPC); they are replaced on the next talk or mark (area dots clear with the mark; report dots clear on the next talk). Unverified in game.
- The crosshair is used for one thing only: the Shift+T press. Every order that needs a place or a thing ("move here", "go there", "watch that", "shoot that", "suppress that", "guard here", "mark that") uses the Shift+T mark. Watch directions ("watch north", "watch my six", "look where I'm looking") use the bearing from the player's body or camera at key release (`fn_pttStop.sqf`, `VN_bodyDir`, `VN_lookDir`). With nothing marked the order says "Press Shift+T to mark something, then speak." and does nothing.
- Voice map marks ("mark that") are orders, not NPC replies. The situation report carries no reference tags and the NPC never names a target. The mod places the mark on the T mark only.
- Voice map marks are numbered `Mark N` and kept in a list (`VN_aiMarks`), not read back from the map. A new mark takes the highest number in the list plus one, so deleting the top mark frees its number. Speech-to-text may hear "mark two" as "mark to": say "delete mark two" again, or say the number as a digit.
- Labels on marks and in the report are classifications (Enemy, Civilian, Friendly, Building, Truck, Car, Tank, Helicopter, Plane, Ship, Vehicle, Object) or a vehicle's config display name, never model file names (`mod\functions\fn_markName.sqf`). An object's asset name is kept in `VN_markedAsset` (set in `fn_mark.sqf`) and sent only on the MARKED ASSET line, for the NPC's reply. The exception is a marked squadmate in the player's group, who is labelled with their name (`mod\functions\fn_mark.sqf`).

Other
- Chat lines are prefixed and wrapped by `mod\functions\fn_chatLine.sqf`: `Name:` for a squadmate, `Team:` for team results, `Voicenpc:` for system notes. Each line is sent to all players with `remoteExec ["systemChat", 0]`.
- Personas (how friendly, enemy and civilian NPCs talk) and the shared rules are under `[prompts]` in `companion\voice.toml`; `companion\prompts.py` reads them. Fixed replies (errors, "Unrecognized.") are under `[replies]` in the same file, and `phrases.py` checks that each one uses only the placeholders listed beside it. Fallback backgrounds are under `[profiles]`. Reply length limits are `reply_target_chars`, `reply_hard_chars`, `advice_target_chars` and `advice_hard_chars` under `[settings]` (100/140 and 200/280); the prompt text states 100 and 200 characters, so change those numbers too if you change the limits. Edit them there and restart the companion.
- Talk key and mark key: `ptt_key`, `ptt_key_name`, `mark_key`, `mark_key_name` (default Shift+T, DirectInput code 20 with Shift) and `mark_key_shift` (default true) in `config.json`. The mod reads `mark_key_shift` from `/config` (1 = Shift must be held, 0 = key works alone). `talk_range_m` is still sent to the mod in `/config` for protocol compatibility but is no longer used to pick a talk target. The player changes the talk key any time from the companion console: click the window, press K, press the key (Esc cancels). `main.watch_console` runs the K/H keys on a background thread and `DeferredEngine.set_talk_key` serves the new key on `/config`. The mod picks up changes within about 10 s.
- Speech to text: Parakeet TDT 0.6B v2 (English) in the fp16 export, run by `onnx-asr` on ONNX Runtime (CPU) in `companion\stt.py`. Files live in `RequiredAiModels\Parakeet STT\` next to companion.exe (about 1.4 GB, first run). Output is normalized to lower-case words with numbers as words; there is no initial prompt. The companion corrects a misheard squadmate name to the nearest roster name (`companion\transcript_fix.py`).
- Text to speech: Kokoro v1.0 through `kokoro-onnx` (`companion\tts.py`), files in `RequiredAiModels\KOKORO TTS\` (about 354 MB, first run). Each unit keeps one voice from its relation's pool (`companion\voices.py`). Replies and order acknowledgements are spoken; system notes are not. `speak_replies` (default true) and `tts_volume` (0 to 2, default 1) are in `config.json`. Each press cuts the current line. Long replies are split into sentence/`MAX_CHUNK_CHARS` chunks; the next chunk is synthesized on a helper thread while the current one plays, so speech starts after the first chunk is ready. Gemini calls reuse a small keep-alive HTTPS connection pool (`llm.py`). A new press bumps the engine generation (`engine.py`), dropping queued results and cancelling in-flight work; the mod's poll token (`VN_pollToken`) does the same for its polling loop.
- Model files, sizes and URLs are pinned in `companion\models.py`. A file is ready only at its exact size. Test the URLs with a HEAD request when changing them; the manifest is the only place they live.
- `whisper_model` is no longer used. An old config.json that still has it gets one warning and runs normally.
- Take timers: `speech_wait_s` (3), `max_hold_s` (30) and `silence_margin_db` (12) in `config.json`, validated in `companion\config.py`. The microphone stream opens once at start (`companion\audio.py`). The noise floor is the quietest block of the first 0.3 s of each take, and speech starts at the first block more than `silence_margin_db` above it. The engine checks the timers in `poll()`, which the mod calls every 0.25 s while the key is held.
- Conversation focus: `focus_timeout_s` (60, range 5-600) in `config.json`, validated in `companion\config.py`. It is companion-only and is not sent in `/config`. `engine._Focus` holds the last addressee (a unit, a lead list, or the team). Named, numbered, lead-list and team addresses (orders too) set it; each answered talk restarts the timeout. Unnamed plain speech goes to the focus; unnamed orders never do. An ambiguous name or an expired focus leaves the rules as before. A focused unit missing from the roster clears the focus. Focus is also cleared when the mission/game session id changes.
- Per-unit history (`companion\history.py`, last 5 turns per NPC) and squad memory (`companion\memory.py`, condensed facts) live only in the companion process. A new mission/game session id clears both (`Engine.start(..., session=...)`), as does restarting the companion. An in-flight memory condense from the previous session is discarded instead of merging into the new one.
- Gemini background: each NPC uses `profiles.fallback_profile(role)`; the engine makes no profile call. `llm.make_profile` and `ProfileStore` remain in the code and are covered by tests, but nothing in the talk path calls them.
- The situation report (what the NPC knows) is built in `mod\functions\fn_buildContext.sqf`. The companion always sends the NPC's own identity (NAME and YOU lines) and the player's kit (PLAYER INVENTORY). MARKED, MARKED ASSET and MARKED DETAIL are sent when the player's words ask about the mark, and MARKED + MARKED ASSET + MARKED AREA also go with natural mark references ("you see that", "what do you see", "is that a church") whenever a mark exists in the report (`context_slices._refers_to_mark`); MARKED AREA (everything within 75 m of a friendly T mark) is also sent with enemy, vehicle and civilian questions and in full reports and advice. It sends the other lines only when the player's words ask about them (`companion\context_slices.py`; for example CIVILIANS for "civilians", "locals", "people"). The whole report is sent when the player says "full report" or "sitrep" or asks for advice; marked-thing lines stay out of those answers unless asked, except MARKED AREA.

Things to know
--------------

- Every `mod\functions\fn_<name>.sqf` must be listed in `mod\config.cpp` under `CfgFunctions`. If one is missing, the game fails silently: the key does nothing and no error is logged. `python -m pytest tools` checks this.
- The DLL is not signed, so BattlEye blocks it. Players must turn BattlEye off.
