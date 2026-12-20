# Plan v2: NPC names, knowledge of the scene, T-key marking, local squad commands

Status: plan only. No source was changed. Switch to an implementation-capable agent to execute.
Decisions were resolved by the planner (the user asked for automatic answers). Each one lists the adopted answer; change any before implementing.

## Findings (verified in code)

1. **Why the reply says "Alpha 1-1".** `mod/functions/fn_pollReply.sqf:35-36` sends friendly replies with `_npc sideChat _text`. Side chat has no name prefix, and Arma shows a unit's callsign (group ID) as the sender in side chat. This matches the symptom and the prompt rules, which already forbid the callsign as the name. Needs in-game confirmation. Civilians and enemies use `systemChat "%1: %2"` (line 38), so they show names.
2. **Name never reaches the reply text.** `companion/server.py:45-47` drops `Result.unit`. The model sees the name only inside the `YOU:` line.
3. **Context is thin for enemies, vehicles, civilians.** `fn_buildContext.sqf:153-181` lists only enemies the NPC `knowsAbout`, capped at 12. `VEHICLE` (lines 194-203) has no weapons or crew. Civilians are never listed. The NPC's own weapon and loadout are sent, but the weapon of a spotted enemy is not.
4. **Every talk goes to Gemini.** `companion/engine.py:195-207` always calls `GeminiClient.generate`. There is no local command path.
5. **T key.** PTT is `VN_pttKeys = [54]` (Right Shift, `fn_init.sqf:19`, `companion/config.py:16`). Key handling is `fn_init.sqf:29-42` (KeyDown/KeyUp on the display). T's DirectInput code is 20 (0x14). Whether T is bound by default in Arma 3 must be checked in game.
6. **No markers, no reveal, no draw3D** exist in the mod (grep: none). Confirmed.

## Decisions (adopted)

D1. **Reply channel.** All NPC replies use `systemChat "Name: text"`, the real NPC name, for every relation. Side chat is dropped for friendlies. This reverses the earlier channel decision, because side chat is the source of the callsign. Risk: lines are no longer side-chat styled.
D2. **Local commands bypass Gemini.** A new `companion/commands.py` matches the transcript against a phrase table (regex, whole words). A match returns `Result(status="command", text=ack, action=<id>)` without calling Gemini. Unmatched speech goes to Gemini as before.
D3. **Command execution is in SQF.** A new `mod/functions/fn_command.sqf` runs the action on the addressed NPC's group or unit, and `pollReply` handles `status == "command"`. Registered in `config.cpp`.
D4. **Scope of commands.** Group commands (formation, fire control, follow, regroup, move) apply to the addressed NPC's group. Stance commands (crouch, stand, prone) apply to the addressed NPC only.
D5. **Mark key.** `T` (DIK 20) is the default and is configurable as `mark_key` in `config.json`. Marks are local to the player's machine plus `reveal` for squad AI.
D6. **Mark effect.**
   - The marked unit is stored in `VN_marked` (one at a time; a new mark replaces the old).
   - A red circle is drawn above the unit with `addMissionEventHandler ["Draw3D", ...]` (`drawIcon3D` in red) while it lives and is in view.
   - Every alive squad member of the player's group calls `reveal [target, 4]` (full knowledge), so their `knowsAbout` includes it and it appears in their ENEMY list.
   - A `MARKED:` line is added to the situation report (see D8).
   - The mark is cleared when the unit dies or leaves the world.
D7. **Ask about a unit.** Targets are described with full detail: type, side, grid, distance and bearing from the NPC, altitude, primary weapon and magazines, rounds if visible, stance, in vehicle or not, cover, health, and what the NPC knows about it (identified or spotted).
D8. **Context additions.**
   - `CIVILIANS:` line group for civilians the NPC has seen (up to 8, nearest first, with grid and bearing).
   - `ENEMY:` lines add the enemy's primary weapon when identified.
   - `VEHICLE:` lines add crew count and side.
   - `MARKED:` line when a mark exists.
   - `YOU:` line stays; the callsign is labelled as group name only.
   - Context slicing: `MARKED` and `CIVILIANS` are always sent when present (they answer "who am I talking about" and "what's around"). Add `CIVILIANS` triggers: civilian, civvie, locals, villager, people.
D9. **Best attack.** Prompt gains a tactics rule: give one recommended action using cover, high ground, enemy weapon and numbers from the block, with a distance and bearing. Model choice is unchanged.
D10. **Name in prompt.** The rules already say "your name is in the YOU line". Also send `NAME: <name>` as the first context line so the model sees it without parsing.

## Name-addressed squadmates (added)

Scenario: the player says "Miller, what do you see?" while Miller is 150 m away and the player is not looking at him. Miller answers, no range check applies.

Current gate: `fn_pttStart.sqf:14-17` refuses to start unless `fn_findTarget` finds someone within `VN_talkRange`. Name matching can only happen after speech is transcribed, which is after the key is released, so the gate must move.

D11. **Name addressing overrides proximity.** If the transcript contains a squadmate's name, that squadmate is the addressee, at any distance, and the reply comes from them.
D12. **Start gate.** `fn_pttStart` starts recording when either (a) a unit is in talk range (today's behaviour), or (b) the player has at least one live squadmate in their group. Case (b) sets the target to "unresolved". At stop, if no name matched and no target was in range, the reply is "No one to talk to" from SQF.
D13. **Roster.** Stop sends the roster of the player's group as `ROSTER: <netId>=<name>;...` inside the context string, so the companion can match names without a DLL change. The companion strips this line before the model sees the report.
D14. **Matching.** Case-insensitive whole-word match on full name, then last name, then first name. Two squadmates matching the same word (e.g. "Miller" twice) returns status "ask": the reply is "Which Miller?" from the NPC asked, with no Gemini call.
D15. **Context for a named unit.** The context was built for the cursor/range target, not the named one. Two-step flow (recommended): the companion returns status `need_context` with the named unit's netId. SQF builds `fn_buildContext` for that unit and posts it with `vocal_bridge callExtension "context|<netId>|<text>"`; the companion then runs the normal pipeline with that unit's history, profile and relation. Alternative (rejected): build contexts for every squad member at stop, which costs CPU and request size.
D16. **Reply and history follow the named unit.** Its name is used in the chat line (D1), its history key is its netId, and its profile is its own.
D17. **Out of scope.** Addressing units not in the player's group, and voice-activated "all squad" commands beyond the phrase table in D2.

Tasks added to the ordered list:
- T-A. `fn_pttStart.sqf`: implement D12 gate.
- T-B. `fn_pttStop.sqf`: append ROSTER line (D13) to the context string.
- T-C. `companion/roster.py`: parse ROSTER, strip it from the report, match names (D14).
- T-D. `companion/engine.py`: name-match step before commands/Gemini; `need_context` and `ask` statuses (D14, D15).
- T-E. `server.py` + `fn_pollReply.sqf`: handle `need_context` (build context for netId, post it back, keep polling) and `ask`.
- T-F. Tests: `test_roster.py` (match, ambiguity, stripping), `test_engine.py` (named unit overrides the original target, no Gemini call for `ask`).
- T-G. In-game check: start a talk 150 m from a squadmate by name; reply comes from that squadmate.

Open risk: the two-step round trip adds one poll cycle (about 0.5 s). Acceptable for speech.

## Ordered tasks

1. **Reply channel (D1, D10).** `mod/functions/fn_pollReply.sqf`: replace the side-chat branch with `systemChat format ["%1: %2", name _npc, _text]` for all relations. Keep `_rel` only for the styling note. Update `PLAYER-README.txt` and `README.md` if they mention side chat.
2. **Commands module (D2).** `companion/commands.py`: a table of action id to phrases, for example `hold_fire`, `open_fire`, `crouch`, `stand`, `prone`, `follow_me`, `regroup`, `move_here`, `move_marked`, `formation_column`, `formation_line`, `formation_wedge`, `formation_vee`, `formation_echelon_left`, `formation_echelon_right`. Include "fire", "hold fire", "cease fire", "fire at will", "stand up", "get down", "on your feet", "hold position", "stop". Plus `resolve(transcript) -> Command | None`, longest phrase first so "hold fire" beats "fire".
3. **Engine hook (D2).** `companion/engine.py` `_run_pipeline`: before `role_from_context` and `generate`, call `commands.resolve`. On a match return `Result(STATUS_COMMAND, ack, job.name, job.relation, action)`. Add `action: str = ""` to `Result`.
4. **Server (D1).** `companion/server.py`: include `action` in the poll JSON. Result `unit` is already available; add it to the poll array as a fourth element.
5. **SQF command handler (D3, D4).** `mod/functions/fn_command.sqf`, params `[npc, action]`:
   - `hold_fire`: `setCombatMode "GREEN"` on group. `open_fire`: `"RED"`.
   - `crouch`/`stand`/`prone`: `npc setUnitPos "MIDDLE" | "UP" | "DOWN"` (single unit).
   - `follow_me`/`regroup`: `{_x doFollow player} forEach units _grp`.
   - `move_here`: `_grp move (screenToWorld [0.5,0.5])` (aim point, fallback player position); `move_marked`: to `VN_marked` position.
   - `formation_*`: `_grp setFormation "COLUMN" | "LINE" | "WEDGE" | "VEE" | "ECH LEFT" | "ECH RIGHT"`.
   - `hold_position`: `{doStop _x} forEach units _grp`.
   Use a `switch` on the action id. Add `fn_command` to `config.cpp` `class Core`.
6. **Poll handling (D2, D3).** `fn_pollReply.sqf`: on `status == "command"`, call `[_npc, _action] call VN_fnc_command` and show the ack via the same `systemChat` name format. Stop polling.
7. **Mark key (D5, D6).**
   - `fn_init.sqf`: add a second KeyDown handler branch for `VN_markKey` (default 20) that calls `VN_fnc_mark`. Guard against auto-repeat like `VN_keyDown`.
   - `fn_mark.sqf`: target = `cursorObject` if a person, else `cursorTarget`, else nearest enemy-side person within 150 m. Set `VN_marked`. Reveal to group members: `{_x reveal [_target, 4]} forEach (units group player)`; plus any alive friendly unit nearby.
   - `fn_drawMarks.sqf`: draws `drawIcon3D ["\A3\ui_f\data\map\markers\military\dot_CA.paa", [1,0,0,1], pos, 1, 1, 0, name, 2]` for `VN_marked` when alive. Register the Draw3D handler once in `fn_init.sqf`.
   - `config.py` / `config.example.json` / `syncConfig`: add `mark_key` (DIK), read by `fn_syncConfig.sqf` like the talk key.
8. **Context (D7, D8, D10).** `fn_buildContext.sqf`:
   - `NAME:` line first.
   - `MARKED:` line when `VN_marked` is alive: type, side, grid, bearing and distance from the NPC, weapon, stance, in vehicle or not, health.
   - Enemy lines add `primary weapon` (`primaryWeapon _t`, displayName) when `knowsAbout >= 2`.
   - `CIVILIANS:` section: civilian-side units within 300 m that the NPC `knowsAbout` or can see (`_npc knowsAbout _x > 0`), up to 8, with grid, bearing and stance.
   - `VEHICLE:` adds crew count.
9. **Context slices (D8).** `companion/context_slices.py`: `ALWAYS_LABELS` gains `"NAME"` and `"MARKED"`. Add `CIVILIANS` trigger set. Update `README.md` context section.
10. **Prompt (D9).** `companion/prompts.py`: add a tactics rule (one recommended action, cite cover/high ground/enemy weapon, bearing and distance). Keep the 240-char cap.
11. **Tests.**
    - `companion/tests/test_commands.py`: every phrase maps to its action; "fire" vs "hold fire" vs "cease fire" are distinct; unknown speech returns None.
    - `test_engine.py`: a command transcript returns status "command" and does not call `llm.generate`.
    - `test_context_slices.py`: NAME and MARKED always included; CIVILIANS triggered by civilian words.
    - `test_prompts.py`: tactics rule present.
    - `tools/test_mod_config.py` confirms new fn registrations.
12. **Typecheck and run.** `python -m mypy` on changed companion modules after each step; `python -m pytest companion/tests/<file>` per file; full `pytest companion/tests`, `pytest tools`, and `build.ps1` at the end.

## Failure modes and handling

- Command transcript misheard by Whisper: falls through to Gemini, which answers in text. Acceptable.
- Ambiguous phrase ("fire" in a question): commands are matched only when the transcript is short (<= 6 words). Longer speech goes to Gemini.
- No group leader or no group: command does nothing and acks "No squad to order." from SQF.
- `VN_marked` unit dies: clear the mark in the `Draw3D` handler and drop the MARKED line.
- Reveal with no line of sight: AI knows of the unit but may not see it; acceptable.
- Mark key collides with a game binding: configurable `mark_key`; verify default in game.

## Risks and open items

- Side-chat callsign theory is not confirmed in game. If replies still show a callsign after D1, the sender is coming from elsewhere and task 1 must be re-diagnosed.
- Formations and stance names must be checked against Arma 3 command names (`setFormation` accepts "COLUMN", "STAG COLUMN", "WEDGE", "ECH LEFT", "ECH RIGHT", "VEE", "LINE", "FILE", "DIAMOND"); verify in game.
- Commands are fixed phrases; the user's "there's more" list is open. Phrase table is data, so additions are cheap. Extra actions beyond the list above are out of scope for this plan.
- No SQF runtime tests exist; in-game checks are required (see validation).

## Validation

- Automated: companion tests and mypy per task; tools tests.
- In game:
  1. Talk to a friendly: the line reads "<real name>: ..." and never a callsign.
  2. Say "hold fire", "crouch", "stand up", "prone", "follow me", "regroup", "column", "move here": each executes, no Gemini request in the companion log.
  3. Press T on an enemy: red circle above its head; ask a squadmate "who am I talking about" and "where is it": they name it with grid and bearing.
  4. Talk to a squadmate near a civilian and an enemy vehicle: replies describe them with weapon and position.
  5. Ask "what's the best attack": answer gives one concrete action with cover and bearing.
