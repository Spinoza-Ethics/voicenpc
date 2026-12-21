# voicenpc for Arma 3

Hold Caps Lock, talk to your AI squadmate, and they answer in chat under their own name.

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
| Type check | `cd companion; python -m mypy --ignore-missing-imports config.py history.py llm.py engine.py server.py main.py audio.py stt.py keys.py prompts.py context_slices.py profiles.py commands.py roster.py address.py team.py transcript_fix.py` |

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
- [ ] Hold the talk key, ask a question, let go. The NPC answers within a few seconds, in chat as "[<real name>] text" (never the squad callsign). Long replies wrap onto indented lines under the tag.
- [ ] Say a squadmate's name ("Miller, what do you see?") while standing 150 m from them and not looking at them. Miller answers. Two squadmates with the same name make the NPC ask "Which Miller?".
- [ ] Say "hold fire", "open fire", "crouch", "stand up", "get down", "follow me", "regroup", "column", "wedge", "move here", "hold position". Each one runs at once and the companion log shows no Gemini request.
- [ ] "Team, follow me": everyone follows, with 0 to 2 acknowledgements.
- [ ] "Tell everyone to crouch" and "hey team, hold fire": the squad obeys; chat shows "[Team] ..." for the acknowledgements.
- [ ] Mark a unit with T, then say "go there": the squad walks to the mark. With nothing marked, "go there" and "move to the crosshair" walk the squad to the point the crosshair was on when you let go of the talk key.
- [ ] "Say 'move here'": the squad goes to the aim point, as before.
- [ ] "Unit 2, hold position" and "Miller, hold position": only that unit stops, and it always acknowledges. Unit numbers match the command bar (verify in game).
- [ ] "Miller, follow me" moves only Miller.
- [ ] "Two, follow me" moves only unit 2 (a bare number first). "Two hundred meters north" addresses nobody.
- [ ] "One and three, hold fire": units 1 and 3 change combat mode, unit 2 does not; one acknowledgement is heard. "Miller and Sam, move here" names both.
- [ ] "Assign red" to one unit, then "everyone blue": the unit's team colour changes (per unit; a squad order "everyone red" sets the whole squad). "Unassign" clears it. Check the colour shows in other clients: `assignTeam` may need a `remoteExec` in multiplayer (unverified). `unassignTeam _unit` is a unary command (confirmed from the RPT).
- [ ] "What team are you on?": the NPC answers from the TEAM line of its report.
- [ ] "Use a med kit" or "go fetch ammo": the NPC says "I can't do that." (not "Copy."). Real orders still get "Copy." or "Moving.". If the model still says "Copy." to an impossible order, the canned-line fallback is the next step.
- [ ] "Clear the marks" works when the player is looking at an enemy or a civilian (any unit in range). Check the companion log shows `VN mark_clear` diagnostics in the RPT file (`diag_log`) for the root-cause hunt.
- [ ] "Unit 2, wedge formation": the whole squad forms WEDGE (named group orders go to the team).
- [ ] "Stag column", "file formation", "diamond": each sets that formation for the squad.
- [ ] "Slow down", "normal speed", "full speed": the squad changes speed.
- [ ] "Relax", "stay alert", "go stealth", "combat ready": the squad's behaviour changes (verify each in game; ROE and behaviour names are unverified).
- [ ] Mark an enemy with T, then "watch that", "suppress that", "shoot that": only squadmates who have seen it act; with nothing seen, the reply is "I can't see it.". "Engage" and "shoot" are refused with "Nothing is marked." when no mark exists.
- [ ] "Patrol to the mark", "secure the mark", "guard here": the squad takes the matching waypoint (verify each in game).
- [ ] "Reload", "hold the line", "fall back", "get out": reload and dismount apply to the addressed unit or the squad; "hold the line" and "fall back" change the squad's retreat behaviour.
- [ ] Say "mark that" to a squadmate while an enemy vehicle is in the report (for example "you see anything?" first, so the ENEMY and VEHICLE lines are sent): the NPC says which one, and a numbered marker "Mark 1" appears on the map with the chat line "Mark 1 placed, grid ...". Pressing T on the vehicle and saying "mark that" marks the vehicle through the MARKED line.
- [ ] "Mark that" on an enemy the squad has never seen: the NPC says it does not know where that is, and no marker appears.
- [ ] Mark 20 targets by voice without clearing: the 21st says "Marker limit reached. Say clear the marks." "Clear the marks" removes them all, and the T mark too.
- [ ] "Mark here" (and "mark there", "drop a mark", "mark the spot"): a "Mark N placed, grid ..." line appears and a numbered marker sits at the point the crosshair was on when the key was released, even when the reply is a few seconds late. Check the marker is on the ground, not in the air (`screenToWorld` height, AgentDirectory section 7 item 10).
- [ ] "Mark enemy" (also "mark the enemy", "mark enemies", "mark that vehicle", "mark building", "drop a mark on the building"): a "Mark N placed on Enemy, grid ..." line appears and the marker sits where the crosshair was. "Mark that" alone still goes to the NPC.
- [ ] Sharing (two players, one within 300 m, one beyond it, and a squadmate in your group): the marker and a "Mark N from <name>: <type>, grid ..., near <place> (<m> m), <elevation> ASL, open/wooded/built-up" line appear for the players within 300 m and the group only. The player beyond 300 m sees nothing. Check `@voicenpc` is loaded on every client and `VN_fnc_markReceive` is allowed by `CfgRemoteExec`.
- [ ] "Clear the marks" on the receiving player removes the copies it got. The sender's clear does not remove copies held by others (known limit).
- [ ] "Mark here" works with no one in talk range and with an enemy in range.
- [ ] "Delete mark two" removes only Mark 2 and says "Mark 2 removed."; "delete mark 9" with no Mark 9 says "No mark 9.". Remaining marks keep their numbers.
- [ ] After deleting the top mark, the next mark takes its number again (highest plus one).
- [ ] "Mark here" and "move here" / "guard here" each do their own job (no overlap).
- [ ] "Team, how are you holding up?": one or two different squadmates reply; the second does not repeat the first.
- [ ] Unaddressed "crouch" and "follow me": same as before.
- [ ] Press T on an empty car, a crewed car, a building and a crate: each is marked, labelled and drawn. "Move to the mark" walks the squad next to it. Pressing T on another thing re-places the mark (there is no toggle-off).
- [ ] After marking a vehicle, ask a squadmate about it: the MARKED line is used.
- [ ] Mark a rock or a tree with T, then ask a squadmate "which kind is it?": the answer is Rock or Tree (the MARKED DETAIL line). If it says Object, `isKindOf` on terrain objects failed (AgentDirectory section 7, item 10).
- [ ] Mark an empty vehicle and a crewed vehicle with T, then ask "is it empty?" and "is anyone in it?": the answer matches (empty, or crewed by N).
- [ ] Mark a vehicle, then ask "what is that?": the answer gives only the general kind and side, not the name or crew count.
- [ ] Mark a ground point with T: the situation report has no MARKED DETAIL line and "go there" still walks the squad to it.
- [ ] Press T (the mark key) on an enemy: a red dot with its label ("Enemy") appears over it. Ask a squadmate "who is that?" and "where is it?": they answer with type, grid, bearing and distance. Pressing T again re-places the mark (there is no toggle-off).
- [ ] A squadmate's death is announced in chat as "[Name] Down.". Enemy deaths are not announced.
- [ ] An enemy vehicle the squad has not spotted does not appear in any VEHICLE line (ask "what vehicles are nearby?").
- [ ] Ask a squadmate "how are you holding up?" after being shot at: their answer reflects suppression, fatigue and wounds in the YOU line.
- [ ] Stand near a civilian and an enemy vehicle and ask "what do you see?" and "any civilians around?": the replies describe them, with weapon and crew where known.
- [ ] Mark colours and label, judged against your side: your own side's men and vehicles blue; civilians purple; any other side red; objects and empty ground orange. The icon and its label take the colour. Check an empty car as well: an unmanned vehicle's colour follows its side and is unverified in game.
- [ ] The T mark stays until the next T press or "clear the marks" (there is no timer). A dead marked man or vehicle keeps its mark. "Shoot that" and "watch that" keep using it. "Shoot that" on a dead marked target says "That one is down.". With nothing marked, "shoot that" says "Nothing is marked.".
- [ ] Labels are classifications only, never names or model names: men read "Enemy", "Civilian" or "Friendly" by side; vehicles read their config display name (for example "Offroad", "Hunter") or, with none, their kind ("Truck", "Car", "Tank", "Helicopter", "Plane", "Ship", otherwise "Vehicle"); buildings and houses read "Building"; other things read "Object". Check a truck is labelled Truck, not Car (verify in game: the `isKindOf` order and "Ship" for boats are unverified).
- [ ] Mark colours, judged against your side: your own side's men and vehicles blue; civilians purple; any other side (enemy, Independent, anything else) red. Objects and empty ground orange. The icon and its label take the colour.
- [ ] A marked man or vehicle is labelled with its classification only (for example "Enemy"), with no unit count. Ground marks read "Marked point".
- [ ] Mark a squadmate with T, then say "look at that" (or "look there"): the addressed unit turns to the mark and keeps looking (doWatch) until its next order. A unit that can see it says "Got it, I see it."; one that cannot says "Can't see it.". "Miller, look at that" orders Miller alone; "team, look at that" orders everyone. Holding the look after the unit enters combat is unverified.
- [ ] "Shoot that" on a marked enemy: the shooters are set to fire at will, the enemy is revealed to them, and they keep firing at it (re-issued every second) until it dies, leaves their sight, or a new order replaces it. Verify that only the marked target is shot at.
- [ ] T snaps to the object nearest the crosshair ray (not the hit point), within 5 m. Check a target behind a fence or a tree is picked as the one looked at.
- [ ] "Look at that" on empty ground: seeing units say "Looking." and nothing is counted. With nothing marked it says "Nothing is marked.".
- [ ] With a squadmate T-marked, a shared name ("Miller, what do you see?") goes to the marked Miller instead of asking "Which Miller?". A shared name with no marked Miller still asks.
- [ ] T on empty ground: a "Marked point" appears; "go there" walks the squad to it.
- [ ] Looking at Sam and saying "Miller, hold fire": only Miller's name appears in chat; no "Talking to Sam" line appears when you press the talk key.
- [ ] Two Millers, looking at one: "Which Miller?" is tagged Voicenpc, not with the unit you look at.
- [ ] Say a squadmate's name slightly wrong ("Millar, hold fire"): the companion log shows "Heard ..., read as ..." and the order runs.
- [ ] "Can you get down behind that wall" and "tell everyone to crouch" run as orders with no Gemini request in the log.
- [ ] Speed: say "hold fire" and "crouch" and time the reply. Each should act within about a second of letting go of the key. `--verbose` shows the speech time per command.
- [ ] Ask "what's the best attack?": the answer is one concrete action with cover and a bearing.
- [ ] Standing more than `talk_range_m` away from everyone, with no AI squadmate alive, and pressing the key says "no one close enough to talk to". With a squadmate alive, the key starts listening and a sentence naming nobody gets "No one to talk to."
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
| `"vocal_bridge" callExtension "config"` | `POST /config` | `[dik,"key name",range_m,mark_dik,"mark key name"]` |
| `"vocal_bridge" callExtension "start\|<id>\|<unit>"` | `POST /start` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "stop\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /stop` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "context\|<id>\|<unit>\|<relation>\|<situation>"` | `POST /context` | `ok` or `error\|<message>` |
| `"vocal_bridge" callExtension "poll"` | `POST /poll` | `["<status>","<text>","<relation>","<unit>","<action>","<unit id>","<scope>","<more>"]`; for a multi-unit order `<unit id>` is a comma-separated list of net ids |

`<relation>` is `friendly`, `enemy` or `civilian`. `<situation>` is the plain-text report built by `mod\functions\fn_buildContext.sqf`. Only the first four `|` separate fields, so the report may contain pipes. The report sent with `stop` ends with a `ROSTER: <netId>=<name>=<number>;...` line listing the player's AI squad, where `<number>` is the squadmate's place in the group (1, 2, 3...); the companion strips it before the model sees the report. `<id>` is empty when nobody was in talk range (the player is addressing a squadmate by name).

Statuses: `pending`, `idle`, `reply`, `empty`, `error`, plus:

- `command`: a spoken squad order. `<action>` is the order id (`companion\commands.py`), run by `mod\functions\fn_command.sqf`. No AI call is made. `<scope>` is `team` (every squadmate obeys), `unit` (only `<unit id>` obeys) or empty (the older group or looked-at behaviour).
- `ask`: two squadmates share the spoken name; the text is "Which Miller?". The unit is empty (not the unit being looked at), and the mod shows the question under the "Voicenpc" tag.
- `nobody`: nobody was in range and no squadmate was named.
- `need_context`: the player named a squadmate other than the one the mod picked. `<unit id>` is that unit's net id. The mod builds that unit's report, sends it with `context`, and keeps polling.
- `reply` with `<action>` `mark_ref`: the NPC named a target for a map mark. `<unit id>` is the reference (`E1`, `V2`, `C1` or `M`) from the report, and `<text>` is what the NPC said with the tag removed. The mod places a local marker on that target (`mod\functions\fn_markRef.sqf`), or replaces the text with a refusal ("That one is gone." or "I can't find that one."). The reference table is rebuilt each time a report is built, so it belongs to the most recent report.
- `command` with `<action>` `mark_delete`: the player said "delete mark N". `<unit id>` is the mark number N (for example `2`). The mod deletes that voice mark (`VN_fnc_markAi`) and says "Mark N removed.", or says "No mark N." when there is none. `<text>` is empty.

One talk can produce several results. `<more>` is `1` when another result of the same talk follows (a team talk has one or two speakers), and the mod keeps polling until `<more>` is `0`. Team results (team orders and team conversation replies) have `<scope>` `team`; their `<unit>` is the speaking squadmate's name, which the mod does not show: it shows "Team".

The companion port is `port` in `config.json` (default 8765). The DLL uses the `VN_PORT` environment variable, default 8765.

## Tuning the NPCs

- Squad orders (`companion\commands.py`): the spoken phrases for each order. A new order needs a `Command` there and a `case` in `mod\functions\fn_command.sqf`; `python -m pytest tools` fails if one is missing. Orders for the whole squad (formations, speed, behaviour, patrol, secure, guard, hold the line, fall back, dismount) are routed to the team even when named. "Clear the marks", "mark here" and "delete mark N" are orders for the player's own map work (`fn_markAi.sqf`: voice marks kept in a list, capped at 20). They run with no squad in range and for any relation of the unit in range. "Mark here" (and "mark there", "drop a mark", "mark the spot" and similar) places a voice mark at the point the crosshair was on when the key was released. "Delete mark N" (digits or "one" to "twenty") is read before the address check, so "delete mark number two" is not read as unit two. "Mark that" is not an order: the NPC answers it, names a target from its report with a `[MARK:<ref>]` tag, and `companion\mark_refs.py` and `fn_markRef.sqf` place the marker.
- Chat lines are tagged and wrapped by `mod\functions\fn_chatLine.sqf`: `[Name]` for a squadmate, `[Team]` for team results, `[Voicenpc]` for system notes.
- Personas (how friendly, enemy and civilian NPCs talk) and the shared rules are in `companion\prompts.py`. Edit them in your editor and restart the companion.
- Talk key, mark key and talk range: `ptt_key`, `ptt_key_name`, `mark_key`, `mark_key_name` (default T, DirectInput code 20) and `talk_range_m` in `config.json`. The companion asks for a new talk key at each start. The mod picks up changes within about 10 s.
- Spoken squad orders are a phrase table in `companion\commands.py`. Add a phrase there, and a matching `case` in `mod\functions\fn_command.sqf`; `python -m pytest tools` checks every order has a case. Orders only match short speech (6 words or fewer) that is not a question.
- Who is addressed (`companion\address.py`, odds in `companion\team.py`). A lead list of two or more squadmates at the start ("one and three, hold fire", "Miller and Sam, move here"), a squadmate's name, a unit number ("unit 2", "number two", "soldier 3"), a bare unit number first ("two, follow me"), or the team ("team", "squad", "everyone", "everybody", "guys", "all of you") anywhere in the sentence. Lead list beats name, which beats unit number, which beats a bare number, which beats team. A bare number followed by any word addresses that unit, so "three guys are coming" is talk to unit 3; say the number with a comma or an order. A named or numbered order goes to that unit only (a lead list to each unit named); a team order gets 0 to 2 acknowledgements (60% one, 20% two, 20% none); team conversation gets one or two answers (65% one, 35% two), never none. Team results show as "Team" in chat, not as the squadmate's name. Unaddressed speech behaves as before.
- Marking (T) takes what the crosshair is on: a person, vehicle, building or object. If the crosshair is in the air or on empty ground, it snaps to the object nearest the crosshair ray within `VN_snapRadius` (5 m, `mod\functions\fn_init.sqf`); otherwise it places a ground mark at the crosshair point. A T press always places a new mark. The mark has no timer: it stays until the next T press. Orders that use the mark ("shoot that", "move to the mark") use it for as long as it is there.
- Voice map marks ("mark that") name a target the NPC can see in its report. The situation report tags each target the NPC knows about with `[ref X]` (`mod\functions\fn_buildContext.sqf`: `E` enemy, `V` vehicle, `C` civilian, `M` the T-key mark). The NPC is told to end its reply with `[MARK:X]`. The companion checks the ref against the refs it sent (`companion\mark_refs.py`), and the mod places the marker from its own table (`fn_markRef.sqf`). A ref that is unknown or whose target is gone is refused. Known limit: the mod keeps the refs of the most recent report only. A reply that is still in flight when a newer report is built (for example a second talk started before the first reply arrived) resolves its ref against the newer report.
- Voice map marks are numbered `Mark N` and kept in a list (`VN_aiMarks`), not read back from the map. A new mark takes the highest number in the list plus one, so deleting the top mark lets its number be used again; the other marks keep their numbers. "Mark here" (crosshair point) and "mark that" (NPC-named target) both use this numbering. Speech-to-text may hear "mark two" as "mark to": say "delete mark two" again, or say the number as a digit.
- Labels on marks and in the report are classifications (Enemy, Civilian, Friendly, Building, Truck, Car, Tank, Helicopter, Plane, Ship, Vehicle, Object) or a vehicle's config display name, never model file names (`mod\functions\fn_markName.sqf`). The exception: a marked squadmate (in the player's group) is labelled with their name (`mod\functions\fn_mark.sqf`).
- Speech: `whisper_model` defaults to `base.en` (about 150 MB on the first run), the fast model. Set `small.en` in `config.json` for better recognition at the cost of latency on every command. The companion corrects a misheard squadmate name to the nearest roster name (`companion\transcript_fix.py`).
- Orders in plain speech: polite lead-ins ("can you", "please", "tell everyone to") are dropped and close matches to order phrases are accepted (`companion\commands.py`). Speech outside the table still goes to the NPC.
- The situation report (what the NPC knows) is built in `mod\functions\fn_buildContext.sqf`. The companion always sends the NPC's own identity (NAME and YOU lines), the unit the player marked (MARKED) and the player's kit (PLAYER INVENTORY), and sends the other lines only when the player's words ask about them (`companion\context_slices.py`; for example CIVILIANS for "civilians", "locals", "people"). The whole report is sent only when the player says "full report" or "sitrep".

## Things to know

- Every `mod\functions\fn_<name>.sqf` must be listed in `mod\config.cpp` under `CfgFunctions`. If one is missing, the game fails silently: the key does nothing and no error is logged. `python -m pytest tools` checks this.
- The DLL is not signed, so BattlEye blocks it. Players must turn BattlEye off.
- Arma logs are in `%LOCALAPPDATA%\Arma 3\*.rpt`. Search for `voicenpc`.
- The mod, DLL and companion must be released together: the bridge protocol changed in 0.2, again with squad orders and name addressing (new `/context` route, 6-item `/poll` array, 5-item `/config` array), and again with unit numbers and team talk (`ROSTER` entries carry a number, and the `/poll` array has 8 items: `scope` and `more` added). A multi-unit order ("one and three, hold fire") sends a comma-separated list of net ids in the `/poll` unit id field. A `mark_delete` command sends the mark number in the same unit id field (as `mark_ref` sends its ref), so the array is still 8 items.
