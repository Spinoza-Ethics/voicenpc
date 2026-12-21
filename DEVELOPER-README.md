voicenpc: developer guide
=========================

Developer documentation. For the player guide, see [README.md](README.md). It ships in the release zip as `README.txt`. A file-by-file map for AI agents is in [AgentDirectory.md](AgentDirectory.md).

How it works
------------

```
Arma 3 mod  --callExtension-->  vocal_bridge_x64.dll  --HTTP 127.0.0.1:8765-->  companion
                                                                                 mic -> Whisper (on your PC) -> Gemini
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
- `dist\voicenpc-v<version>.zip`: the file you give players

Notes:
- Close Arma 3 first. It locks the mod files.
- It refuses to finish if `config.json` or your API key would end up in the release.
- `-SkipTests` builds faster. `-NoBump` rebuilds the same version number.
- Every build bumps `VERSION` first: 1.0, 1.1, ... 1.9, 2.0. A failed build still uses up its number.

Every build also records a request for a GitHub Release `v<version>`. When you push `main`, the `pre-push` hook (`tools\release_on_push.ps1`, needs the `gh` CLI) waits for the push to land, then publishes the release with the zip attached. If the zip is missing the push is cancelled. If that version already has a release, nothing new is made. Progress is logged in `build\release-on-push.log`.

Tests
-----

| What | Command |
|---|---|
| Companion | `cd companion; python -m pytest tests` |
| DLL (build it first) | `cd dll; python -m pytest tests` |
| Mod function list and PBO packer | `python -m pytest tools` |
| Type check | `cd companion; python -m mypy --ignore-missing-imports config.py history.py llm.py engine.py server.py main.py audio.py stt.py keys.py prompts.py context_slices.py profiles.py commands.py roster.py address.py team.py transcript_fix.py mark_refs.py` |

Release test checklist
----------------------

Run this on the built zip before sharing it, ideally on a PC or Windows user account that has never run it.

Install:

- [ ] Unzip `dist\voicenpc-v<version>.zip` to a new folder. It contains `companion.exe`, `README.txt`, `@voicenpc\` and no `config.json`.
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
- [ ] Companion start shows the talk key. Press a key, choose F, and within about 10 s chat says "talk key is now F" and F works.
- [ ] Hold the talk key, ask a question, let go. The NPC answers within a few seconds, in chat as "[<real name>] text" (never the squad callsign). Long replies wrap onto indented lines under the tag.
- [ ] Tap the talk key without speaking. After about 3 s chat says "Didn't catch that. Press and speak again." Letting go after that does nothing, and pressing again listens.
- [ ] Hold the talk key and speak within 3 s, then let go. The reply arrives as before (the take is not reset).
- [ ] Hold the talk key, speak, and keep holding past 30 s. The take is answered at 30 s without releasing the key; releasing afterwards does nothing more.
- [ ] Alt-tab out during a silent hold. The take resets within about 3 s, so the mic is not left listening.
- [ ] Speech timing: for about 10 identical phrases, note the `speech` and `AI` times in `--verbose` before and after this change. Beam search may add time to `speech`; if it costs more than it gains, set `SAMPLING_GREEDY` in place of `SAMPLING_BEAM_SEARCH` in `_load` in `companion\stt.py`.
- [ ] Close the companion and press the key. You get "companion is not running".
- [ ] Turn BattlEye on and restart. Pressing the key says the DLL did not load.
- [ ] Stand more than `talk_range_m` from everyone, with no AI squadmate alive, and press the key. It says "no one close enough to talk to". With a squadmate alive, the key starts listening and a sentence naming nobody gets "No one to talk to."
- [ ] Two NPCs in range: looking at one talks to that one.
- [ ] `--verbose` shows the situation report is not cut off in a busy mission, and there is no stutter on key release.

Conversation
- [ ] "Where are the enemies?" gets direction, distance and grid that match what you see. "How many rounds have you got?" matches the magazine.
- [ ] "What time is it? Where are we?" is correct. "How should we take that hill?" uses the real terrain.
- [ ] "What's the best attack?" gives one concrete action with cover and a bearing.
- [ ] An enemy answers evasively and a civilian answers in plain words.
- [ ] Ask a follow-up that depends on the last answer. The reply makes sense.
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
- [ ] "Unit 2, hold position" and "Miller, hold position": only that unit stops, and it always acknowledges. Unit numbers match the command bar (verify in game).
- [ ] "Two, follow me" moves only unit 2 (a bare number first). "Two hundred meters north" addresses nobody.
- [ ] "One and three, hold fire": units 1 and 3 change combat mode, unit 2 does not, and one acknowledgement is heard. "Miller and Sam, move here" names both.
- [ ] "Team, follow me": everyone follows, with 0 to 2 acknowledgements.
- [ ] "Tell everyone to crouch" and "hey team, hold fire": the squad obeys, and chat shows "[Team] ..." for the acknowledgements.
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
- [ ] "Reload", "hold the line", "fall back", "get out": reload and dismount apply to the addressed unit or the squad. "Hold the line" and "fall back" change the squad's retreat behaviour.
- [ ] "Use a med kit" or "go fetch ammo": the NPC says "I can't do that." (not "Copy."). Real orders still get "Copy." or "Moving.". If the model still says "Copy." to an impossible order, the canned-line fallback is the next step.
- [ ] "Assign red" to one unit, then "everyone blue": the unit's team colour changes (per unit; "everyone red" sets the whole squad). "Unassign" clears it. Check the colour shows on other clients: `assignTeam` may need a `remoteExec` in multiplayer (unverified). `unassignTeam _unit` is a unary command (confirmed from the RPT).
- [ ] "Switch weapons" with a rifle and launcher carried: the unit holds the launcher; said again, it holds the rifle.
- [ ] "Switch to pistol" / "switch to handgun": the unit holds the handgun.
- [ ] A unit with no launcher hears "No launcher." when toggled from the rifle.
- [ ] "<name>, switch weapons" changes only that unit.
- [ ] "Switch to red" still assigns the team colour; "switch to rifle" switches to the rifle.
- [ ] Weapon switches: check the unit holds the weapon a few seconds after the order (selectWeapon timing), and that secondaryWeapon is "" for units with no launcher on every faction (unverified).

Squad equipment (lasers, flashlights, silencers)
- [ ] A new squadmate with a rifle gets a laser on the rail within 5 s of the mission starting, with no voice command. The player's own rifle is not changed.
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
- [ ] "Look where I'm looking" with the crosshair on a ridge: the unit watches that point.
- [ ] "Watch that" still uses the T mark, or the crosshair when nothing is marked.
- [ ] "Miller, watch north" moves only Miller's head. "Watch north" with no name turns the whole team.
- [ ] "Stop watching" / "eyes front" clears the watch.
- [ ] Unverified in game: `BIS_fnc_dirTo` sign for the camera direction; `doWatch` holding a 100 m point through combat; head turn for a unit in a vehicle.

The T mark
- [ ] Press T on an empty car, a crewed car, a building and a crate. Each is marked, labelled and drawn. "Move to the mark" walks the squad next to it. Pressing T on another thing re-places the mark (there is no toggle-off).
- [ ] Press T on an enemy. A red dot labelled "Enemy" appears over it. Ask a squadmate "who is that?" and "where is it?". They answer with type, grid, bearing and distance.
- [ ] T on empty ground: a "Marked point" appears, and "go there" walks the squad to it. The situation report has no MARKED DETAIL line.
- [ ] With nothing marked, "go there" and "move to the crosshair" walk the squad to the point the crosshair was on when you let go of the talk key. "Say 'move here'" goes to the aim point too.
- [ ] T snaps to the object nearest the crosshair ray (not the hit point), within 5 m. A target behind a fence or a tree is picked as the one looked at.
- [ ] The T mark stays until the next T press or "clear the marks" (there is no timer). A dead marked man or vehicle keeps its mark, and "shoot that" and "watch that" keep using it. "Shoot that" on a dead marked target says "That one is down.". With nothing marked it says "Nothing is marked.".
- [ ] After marking a vehicle, ask a squadmate about it: the MARKED line is used. "What is that?" gives only the general kind and side, not the name or crew count. "Is it empty?" and "is anyone in it?" match (empty, or crewed by N).
- [ ] Mark a rock or a tree, then ask "which kind is it?". The answer is Rock or Tree (the MARKED DETAIL line). If it says Object, `isKindOf` on terrain objects failed (AgentDirectory.md, Gotchas item 10).
- [ ] Mark an enemy, then "watch that", "suppress that", "shoot that". Only squadmates who have seen it act. With nothing seen, the reply is "I can't see it.". "Engage" and "shoot" are refused with "Nothing is marked." when no mark exists.
- [ ] "Shoot that" on a marked enemy: the shooters are set to fire at will, the enemy is revealed to them, and they keep firing at it (re-issued every second) until it dies, leaves their sight, or a new order replaces it. Only the marked target is shot at.
- [ ] Mark a squadmate, then say "look at that" (or "look there"). The addressed unit turns to the mark and keeps looking (doWatch) until its next order. A unit that can see it says "Got it, I see it."; one that cannot says "Can't see it.". "Miller, look at that" orders Miller alone, and "team, look at that" orders everyone. Holding the look after the unit enters combat is unverified.
- [ ] "Look at that" on empty ground: seeing units say "Looking." and nothing is counted. With nothing marked it says "Nothing is marked.".

Mark colours and labels
- [ ] Colours, judged against your side: your own side's men and vehicles blue; civilians purple; any other side (enemy, Independent, anything else) red; objects and empty ground orange. The icon and its label take the colour. An empty car's colour follows its side and is unverified in game.
- [ ] Labels are classifications only, never names or model names. Men read "Enemy", "Civilian" or "Friendly" by side. Vehicles read their config display name (for example "Offroad", "Hunter") or, with none, their kind ("Truck", "Car", "Tank", "Helicopter", "Plane", "Ship", otherwise "Vehicle"). Buildings and houses read "Building". Other things read "Object". Ground marks read "Marked point". A truck is labelled Truck, not Car (verify in game: the `isKindOf` order and "Ship" for boats are unverified).
- [ ] A marked man or vehicle is labelled with its classification only (for example "Enemy"), with no unit count.

Voice marks
- [ ] "Mark that" to a squadmate while an enemy vehicle is in the report (ask "you see anything?" first, so the ENEMY and VEHICLE lines are sent). The NPC says which one, a numbered marker "Mark 1" appears on the map, and chat says "Mark 1 placed, grid ...". Pressing T on the vehicle and saying "mark that" marks the vehicle through the MARKED line.
- [ ] "Mark that" on an enemy the squad has never seen: the NPC says it does not know where that is, and no marker appears.
- [ ] "Mark here" (and "mark there", "drop a mark", "mark the spot"): a "Mark N placed, grid ..." line appears and a numbered marker sits at the point the crosshair was on when the key was released, even when the reply is a few seconds late. The marker is on the ground, not in the air (`screenToWorld` height, AgentDirectory.md, Gotchas item 10).
- [ ] "Mark here" works with no one in talk range and with an enemy in range. "Mark here" and "move here" / "guard here" each do their own job.
- [ ] "Mark enemy" (also "mark the enemy", "mark enemies", "mark that vehicle", "mark building", "drop a mark on the building"): a "Mark N placed on Enemy, grid ..." line appears and the marker sits where the crosshair was. "Mark that" alone still goes to the NPC.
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
| `"vocal_bridge" callExtension "config"` | `POST /config` | `[dik,"key name",range_m,mark_dik,"mark key name"]` |
| `"vocal_bridge" callExtension "start\|<id>\|<unit>"` | `POST /start` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "stop\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /stop` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "context\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /context` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "poll"` | `POST /poll` | `["<status>","<text>","<relation>","<unit>","<action>","<unit id>","<scope>","<more>"]` |

For a multi-unit order, `<unit id>` is a comma-separated list of net ids.

`<relation>` is `friendly`, `enemy` or `civilian`. `<situation>` is the plain-text report built by `mod\functions\fn_buildContext.sqf`. Only the first four `|` separate fields, so the report may contain pipes. The report sent with `stop` ends with a `ROSTER: <netId>=<name>=<number>;...` line listing the player's AI squad, where `<number>` is the squadmate's place in the group (1, 2, 3...). The companion strips it before the model sees the report. `<id>` is empty when nobody was in talk range (the player is addressing a squadmate by name).

Statuses: `pending`, `idle`, `reply`, `empty`, `error`, plus:

- `command`: a spoken squad order. `<action>` is the order id (`companion\commands.py`), run by `mod\functions\fn_command.sqf`. No AI call is made. `<scope>` is `team` (every squadmate obeys), `unit` (only `<unit id>` obeys) or empty (the group or looked-at unit).
- `ask`: two squadmates share the spoken name, and the text is "Which Miller?". The unit is empty (not the unit being looked at), and the mod shows the question under the "Voicenpc" tag.
- `nobody`: nobody was in range and no squadmate was named.
- `need_context`: the player named a squadmate other than the one the mod picked. `<unit id>` is that unit's net id. The mod builds that unit's report, sends it with `context`, and keeps polling.
- `empty` while a take is open: no speech within `speech_wait_s` (3 s). The companion has dropped the take and `<text>` is "Didn't catch that. Press and speak again.". The mod shows it and stops listening (`mod\functions\fn_pttWatch.sqf`).
- `cap` while a take is open: speech has run for `max_hold_s` (30 s). The mod runs its normal stop (`VN_fnc_pttStop`), so the take is answered.
- `reply` with `<action>` `mark_ref`: the NPC named a target for a map mark. `<unit id>` is the reference (`E1`, `V2`, `C1` or `M`) from the report, and `<text>` is what the NPC said with the tag removed. The mod places a local marker on that target (`mod\functions\fn_markRef.sqf`), or replaces the text with a refusal ("That one is gone." or "I can't find that one."). The reference table is rebuilt each time a report is built, so it belongs to the most recent report.
- `command` with `<action>` `mark_delete`: the player said "delete mark N". `<unit id>` is the mark number N (for example `2`). The mod deletes that voice mark (`VN_fnc_markAi`) and says "Mark N removed.", or "No mark N." when there is none. `<text>` is empty.

One talk can produce several results. `<more>` is `1` when another result of the same talk follows (a team talk has one or two speakers), and the mod keeps polling until `<more>` is `0`. Team results (team orders and team conversation replies) have `<scope>` `team`. Their `<unit>` is the speaking squadmate's name, which the mod does not show. It shows "Team".

The companion port is `port` in `config.json` (default 8765). The DLL uses the `VN_PORT` environment variable, default 8765.

The mod, DLL and companion must be released together. The `/poll` array has 8 items, the `/config` array has 5, and `ROSTER` entries carry a unit number.

Tuning the NPCs
---------------

Squad orders (`companion\commands.py`)
- Spoken phrases for each order live in a phrase table. A new order needs a `Command` there and a matching `case` in `mod\functions\fn_command.sqf`. `python -m pytest tools` fails if one is missing.
- Orders only match short speech (6 words or fewer) that is not a question. Polite lead-ins ("can you", "please", "tell everyone to") are dropped, and close matches to order phrases are accepted. Speech outside the table goes to the NPC.
- Orders for the whole squad (formations, speed, behaviour, patrol, secure, guard, hold the line, fall back, dismount) are routed to the team even when named.
- "Clear the marks", "mark here" and "delete mark N" are for the player's own map work (`fn_markAi.sqf`: voice marks kept in a list, capped at 20). They run with no squad in range and for any relation of the unit in range. "Delete mark N" (digits or "one" to "twenty") is read before the address check, so "delete mark number two" is not read as unit two.
- "Mark that" is not an order. The NPC answers it and names a target from its report with a `[MARK:<ref>]` tag. `companion\mark_refs.py` and `fn_markRef.sqf` place the marker.

Who is addressed (`companion\address.py`, odds in `companion\team.py`)
- Ways to address: a lead list of two or more squadmates ("one and three, hold fire", "Miller and Sam, move here"), a squadmate's name, a unit number ("unit 2", "number two", "soldier 3"), a bare unit number first ("two, follow me"), or the team ("team", "squad", "everyone", "everybody", "guys", "all of you") anywhere in the sentence.
- Priority: lead list, then name, then unit number, then bare number, then team.
- A bare number followed by any word addresses that unit, so "three guys are coming" is talk to unit 3. Say the number with a comma or an order.
- A named or numbered order goes to that unit only (a lead list to each unit named). A team order gets 0 to 2 acknowledgements (60% one, 20% two, 20% none). Team conversation gets one or two answers (65% one, 35% two), never none. Team results show as "Team" in chat.

Marks
- Marking with T takes what the crosshair is on: a person, vehicle, building or object. If the crosshair is in the air or on empty ground, it snaps to the object nearest the crosshair ray within `VN_snapRadius` (5 m, `mod\functions\fn_init.sqf`). Otherwise it places a ground mark at the crosshair point. A T press always places a new mark, and the mark has no timer. Orders that use the mark ("shoot that", "move to the mark") use it for as long as it is there.
- Voice map marks ("mark that") name a target the NPC can see in its report. The situation report tags each known target with `[ref X]` (`mod\functions\fn_buildContext.sqf`: `E` enemy, `V` vehicle, `C` civilian, `M` the T-key mark). The NPC ends its reply with `[MARK:X]`. The companion checks the ref against the refs it sent, and the mod places the marker from its own table. A ref that is unknown or whose target is gone is refused. Known limit: the mod keeps the refs of the most recent report only, so a reply still in flight when a newer report is built resolves against the newer report.
- Voice map marks are numbered `Mark N` and kept in a list (`VN_aiMarks`), not read back from the map. A new mark takes the highest number in the list plus one, so deleting the top mark frees its number. Speech-to-text may hear "mark two" as "mark to": say "delete mark two" again, or say the number as a digit.
- Labels on marks and in the report are classifications (Enemy, Civilian, Friendly, Building, Truck, Car, Tank, Helicopter, Plane, Ship, Vehicle, Object) or a vehicle's config display name, never model file names (`mod\functions\fn_markName.sqf`). The exception is a marked squadmate in the player's group, who is labelled with their name (`mod\functions\fn_mark.sqf`).

Other
- Chat lines are tagged and wrapped by `mod\functions\fn_chatLine.sqf`: `[Name]` for a squadmate, `[Team]` for team results, `[Voicenpc]` for system notes.
- Personas (how friendly, enemy and civilian NPCs talk) and the shared rules are in `companion\prompts.py`. Edit them and restart the companion.
- Talk key, mark key and talk range: `ptt_key`, `ptt_key_name`, `mark_key`, `mark_key_name` (default T, DirectInput code 20) and `talk_range_m` in `config.json`. The companion offers a new talk key at each start. The mod picks up changes within about 10 s.
- Speech: `whisper_model` defaults to `base.en` (about 150 MB on the first run). It decodes with beam search (size 5) and is given the squad names and order words as its initial prompt (`companion\stt.py`, `companion\transcript_fix.py`). Set `small.en` in `config.json` for better recognition at the cost of latency on every command. The companion corrects a misheard squadmate name to the nearest roster name.
- Take timers: `speech_wait_s` (3), `max_hold_s` (30) and `silence_margin_db` (12) in `config.json`, validated in `companion\config.py`. The microphone stream opens once at start (`companion\audio.py`). The noise floor is the quietest block of the first 0.3 s of each take, and speech starts at the first block more than `silence_margin_db` above it. The engine checks the timers in `poll()`, which the mod calls every 0.25 s while the key is held.
- Gemini background: each NPC uses `profiles.fallback_profile(role)`; the engine makes no profile call. `llm.make_profile` and `ProfileStore` remain in the code and are covered by tests, but nothing in the talk path calls them.
- The situation report (what the NPC knows) is built in `mod\functions\fn_buildContext.sqf`. The companion always sends the NPC's own identity (NAME and YOU lines), the unit the player marked (MARKED) and the player's kit (PLAYER INVENTORY). It sends the other lines only when the player's words ask about them (`companion\context_slices.py`; for example CIVILIANS for "civilians", "locals", "people"). The whole report is sent only when the player says "full report" or "sitrep".

Things to know
--------------

- Every `mod\functions\fn_<name>.sqf` must be listed in `mod\config.cpp` under `CfgFunctions`. If one is missing, the game fails silently: the key does nothing and no error is logged. `python -m pytest tools` checks this.
- The DLL is not signed, so BattlEye blocks it. Players must turn BattlEye off.
