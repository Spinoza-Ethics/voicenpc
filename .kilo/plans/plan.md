# Plan: voicenpc fixes, multi-select, and team colours

Reference: `AgentDirectory.md` (file map, contracts, validation). Source is not changed by this plan. SQF cannot run here, so every SQF item is verified only by the tools tests, the PBO pack, and the in-game checklist in `README.md`.

## Decisions taken (user dismissed the open question)

- **Issue 4 (unsupported order)**: LLM prompt rule (recommended option). The canned-line alternative was not chosen. Revisit if the model still says "Copy." in game.
- **Issue 5 vehicles**: every vehicle uses its config `displayName` (e.g. "Offroad", "Hunter"), falling back to the kind word only if the name is empty.
- **Issue 2 dead target**: a marked man or vehicle that dies keeps its mark (no auto-clear); it is replaced only by a new T press or cleared by "clear the marks". Confirm in game.
- **Multi-select**: by voice. Orders only; talk still goes to one unit.

## 1. Clear map markers ("clear the marks") — root cause not confirmed

Reading shows the path looks correct: `commands.py` `mark_clear` -> `pollReply` "command" -> `fn_command` `case "mark_clear"` -> `fn_markAi` deletes every `vn_mark_*` marker. The defect must be in routing or in a runtime value, so instrument first.

Steps:
1. `fn_command.sqf`: `diag_log` the action, scope, and `count allMapMarkers` on entry to `mark_clear`. `fn_markAi.sqf`: log `count _live` before deleting.
2. Check `fn_pollReply.sqf` reaches `VN_fnc_command` for `mark_clear` when the unit id is empty and scope is "team".
3. Check `engine._route`: a "clear the marks" with a hostile or civilian addressee is not a command (`job.relation == "friendly"` gate, `engine.py:338`). Make the mark commands run for any relation.
4. Fix what the logs show. Add a test in `companion/tests/test_engine.py` for the relation case.
5. Also: `fn_markAi._markerNumber` uses `_name select [8]` (string select without a count). Replace with `(_name select [8, count _name - 8])` so numbering never errors.

Acceptance: in game, place 3 "mark that" markers, say "clear the marks", all `vn_mark_*` markers disappear and the NPC/chat confirms "Marks cleared."

## 2. T mark never times out

- `fn_mark.sqf`: remove the `spawn` timer block (lines 67-73) and the `sleep 8`. Keep `VN_markShownAt` only if still used; otherwise drop it.
- `fn_drawMarks.sqf`: remove `if (time - VN_markShownAt > 8) exitWith {};`.
- `fn_clearMark.sqf`: now called only by a new T press (before storing the new mark) and "clear the marks" if extended. Update its header (currently says the 8 s timer calls it).
- Remove the "N units see this." count block (issue 5) and `VN_markCount`/`VN_markCountAt` if unused.
- `fn_hasMark.sqf`: man/vehicle mark valid while the object exists (dead is allowed, per decision above). Update header comment.
- Tests to change in `tools/test_mod_scope.py`: lines 63, 80-91, 100, 109 (assert the timer is gone and the count text is gone).
- Docs: `README.md` lines 115-118 and 176; `PLAYER-README.txt` line 61; `AgentDirectory.md` section 2 row "Marking (T key)" and section 7 item 10.
Also, lower the snapping distance when I'm using Press T. 

## 3. Talk to a unit by its number alone

Current: `address.py` `_UNIT_PHRASE` only matches "unit|number|soldier|man" + number, so "two, hold fire" addresses nobody and `engine` falls back to the unit in talk range (the bug).

Change `address.py`:
- Accept a bare number 1-9 (digit or word) as the first word of the utterance, followed by a comma or a further word. Keep the existing distance lookahead so "two hundred meters" is not unit two. A bare number later in a sentence is not an address.
- Precedence unchanged: name > unit number > team.

Tests (`companion/tests/test_address.py`): "two, follow me" -> unit 2; "two hundred meters north" -> no address; "unit two" still works; "Miller two" still name-first.

## 4. Multi-select

Voice selection, orders only:
- `address.py`: return several entries when the utterance names more than one unit: "one and three, hold fire", "Miller and Sam, move here", "units one and two". Only at the start of the utterance. Use a small shared helper for the lead number/name list.
- `engine.py` `_route`: for a multi-unit address that is a command, emit one `STATUS_COMMAND` result with all the unit ids, scope `"unit"`. A talk to several units uses the first named only (out of scope to change).
- Contract change (data contract 2): the poll array field 6 (`unitId`) becomes a comma-separated list of net ids when scope is "unit" and several are addressed. Only the mark_ref case uses the field as a ref. Update: `server.format_result`, `fn_pollReply.sqf` (split on ","; build `_addressed` array with `objectFromNetId`), `tools/test_mod_scope.py`, companion tests, and the README protocol row.
- One acknowledgement (from the first unit), so the chat is not spammed.
- `fn_command.sqf`: `_addressed` is the array of addressed units; `_movers` already uses it. Drop the `isNull _npc` special case only where a list is passed.

Acceptance: "one and three, hold fire" changes combat mode for units 1 and 3 only.

## 5. Team colours (assignTeam)

Add to `companion/commands.py` (a `Command` per action, phrases chosen so they do not collide with the "team" address word; a phrase containing "team" is an address word, so prefer "assign red", "join red", "switch to red", "go red"):

| Action | Phrases (examples) | SQF |
|---|---|---|
| `team_main` | "assign white", "join white", "default team" | `assignTeam "MAIN"` |
| `team_red` | "assign red", "join red", "switch to red" | `assignTeam "RED"` |
| `team_green` | "assign green", "join green" | `assignTeam "GREEN"` |
| `team_blue` | "assign blue", "join blue" | `assignTeam "BLUE"` |
| `team_yellow` | "assign yellow", "join yellow" | `assignTeam "YELLOW"` |
| `team_clear` | "unassign", "reset team", "no team colour" | `unassignTeam` |

Rules:
- Named unit or multi-select: scope "unit". Whole squad ("everyone red"): scope "team".
- `fn_command.sqf`: new cases, each `{ _x assignTeam "RED" } forEach _addressed;` for unit scope, `_men` for team scope. Use `unassignTeam` for `team_clear`. Group-level flag: team colour is per unit, so it is NOT in `is_group_level`.
- Membership guard: only units in `group player` (already enforced by `_men`).
- Initialisation: the command runs only after the poll is live (already true).
- MP: `assignTeam` may need `remoteExec` to the unit's owner. Verify in game; if the command is not global, send `[_x, "RED"] remoteExec ["assignTeam", _x]`.
- Read-back: `fn_buildContext.sqf` adds one line `TEAM: <assignedTeam _npc>` so the NPC can answer "what team are you on". Keep the label short; add it to `context_slices.py` TRIGGERS if slices are used.
- Tests: `test_commands.py` (each phrase resolves to its action; "red team" as an address is not a command; "assign red" is a command); `tools/test_mod_scope.py` (every new action has an `fn_command` case).

## 6. Unsupported order says "Copy." (issue 4)

- `prompts.py` `BASE_RULES` (line ~58): replace the blanket "acknowledge it ... 'Copy.'" with: acknowledge only orders the unit can carry out; if the player gives an order the unit cannot carry out (e.g. "use a med kit", "go fetch ammo"), answer briefly that it can't, e.g. "I can't do that."
- Only the prompt changes. Keep the ack for real orders, which bypass the AI anyway.
- Tests: `test_prompts.py` asserts exact phrases; update them and add an assertion for "I can't do that".
- Risk: the model may still say "Copy." sometimes. If so, the fallback option (companion canned line) is the next step.

## 7. Target and look (issue 6)

`fn_command.sqf` and `fn_lookMarked.sqf`:
- "Look at that" (`look_marked`): replace the one-shot `lookAt` with a persistent `doWatch` on the target (`_x doWatch _lookTo`). `doWatch` keeps the head on the target until the next order; a new order (or `doWatch objNull`) cancels it. Keep the 3 s seen/not-seen report.
- "Shoot that" (`fire_marked`): before `doTarget`, `reveal` the target to the shooter (knowsAbout >= 1). Set the unit's combat mode to RED for the order. Use `doTarget` + `doFire` and re-issue them every ~1 s from a spawned loop until the target is dead, out of sight, or a new order replaces the loop (store a stamp, same pattern as the old mark timer).
- Mark selection (contributes to "shoots other things"): `fn_mark.sqf` snaps to the object nearest the crosshair's ground hit point. Change the snap to the object nearest the crosshair ray (closest point on the line `screenToWorld` ray). Verify in game.
- Tests: `test_mod_scope.py` line 121-124 style asserts for the new `doWatch` and the loop.

Unverified in game (say so in the README checklist): `doWatch` holding after the unit is in combat; `doTarget` on a non-visible target; the snap ray.

## 8. Labels (issue 5, the rest)

- `fn_markName.sqf`: `_kind == "object"` -> `"Building"` when `_obj isKindOf "Building"` or `_obj isKindOf "House"`; otherwise `"Object"`. Terrain houses from `nearestTerrainObjects` use "House".
- Vehicle: `getText (configOf _obj >> "displayName")`; fallback to the current kind word when empty.
- Keep "Enemy", "Civilian", "Friendly".
- Remove the count text (see section 2).
- Tests: `test_mod_scope.py` line 133 (`'"Object"' in names`) updated; add `"Building"`.

## Order of work

1. Section 1 instrumentation and fix (independent).
2. Sections 2 and 8 (mark timer, labels, count removal).
3. Section 3 (bare number) then section 4 (multi-select), since 4 depends on 3's address shape.
4. Section 5 (team colours) after 4, so unit lists are shared.
5. Sections 6 and 7 (prompt, target/look).

## Validation

- `python -m pytest companion/tests tools dll/tests -q` (baseline 439 pass; update counts).
- `cd companion; python -m mypy --ignore-missing-imports .`
- `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests -NoBump` (pack succeeds).
- In game (README checklist, add rows): clear marks; T mark stays; "two, follow me"; "one and three, hold fire"; "assign red" on one unit and "everyone blue"; "use a med kit" refusal; "look at that" holds; "shoot that" targets the marked unit only; building/car labels.
- `git status`: only intended files; `VERSION` unstaged.

## Risks and open items

- Multi-select changes the poll contract: mod and companion must ship together (README "released together" note).
- `assignTeam` locality in MP is unverified.
- `doWatch` persistence and snap ray behaviour are unverified in game.
- Issue 1 root cause is not yet confirmed; section 1 step 1 decides the fix.

