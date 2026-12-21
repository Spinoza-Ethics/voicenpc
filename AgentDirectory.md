# Plan: voicenpc navigation and editing guide

Purpose: let a fresh agent find the right file, make a change safely, and validate it without re-exploring the repo. This is a reference plan; it changes no source.

## 1. Orientation (read first)

- `AGENTS.md`: issue tracker and skill pointers only. There are no coding standards documents.
- `README.md`: bridge protocol table, in-game checklist, tuning notes, "Things to know".
- Three layers talk over localhost:
  `Arma mod (SQF)` -> `vocal_bridge_x64.dll (C++)` -> `companion (Python, HTTP 127.0.0.1)`.
- Current baseline: 439 tests pass (companion, tools, dll); `mypy` clean; release build packs.

## 2. Where things live

| Concern | File(s) |
|---|---|
| Spoken order phrases (short speech, no AI) | `companion/commands.py` (`COMMANDS` table, `LEAD_INS`, fuzzy `resolve`) |
| Speech to text, whisper prompt, name correction | `companion/stt.py` (`WhisperTranscriber.transcribe(samples, prompt)`), `companion/transcript_fix.py` (`whisper_prompt`, `correct`) |
| Order execution in Arma | `mod/functions/fn_command.sqf` (`switch` on action, scope `""`/`unit`/`team`) |
| Who is addressed: name, unit number, team | `companion/address.py` (`resolve_address`) |
| Name matching and ROSTER parsing | `companion/roster.py` (`match_name`, `parse_roster`, `strip_phrase`) |
| Speaker odds (60/20/20 orders, 65/35 chat) | `companion/team.py` |
| Routing, talks, multi-result queue, need_context | `companion/engine.py` (`_route`, `_run_talk`, `_emit`, `provide_context`) |
| HTTP routes and result formatting | `companion/server.py` (`format_result`, `/poll` array) |
| NPC personas and shared rules | `companion/prompts.py` (`BASE_RULES`, `PERSONAS`) |
| Which report lines are sent for a question | `companion/context_slices.py` (`TRIGGERS`, `ALWAYS_LABELS`, `select_context`) |
| Gemini calls | `companion/llm.py` |
| Conversation memory | `companion/history.py` |
| Push-to-talk key handling and poll loop | `mod/functions/fn_init.sqf`, `fn_pttStart.sqf`, `fn_pttStop.sqf`, `fn_pollReply.sqf` |
| Situation report text for the NPC | `mod/functions/fn_buildContext.sqf` |
| Marking (T key), draw, approach point | `fn_mark.sqf` (target order: crosshair, else the object nearest the crosshair ray within `VN_snapRadius` (5 m), else ground; no timer), `fn_clearMark.sqf` (resets the mark state; called before a new mark), `fn_drawMarks.sqf` (side colour, label, every frame until replaced), `fn_markPos.sqf` (approach point), `fn_hasMark.sqf` (is there a usable mark), `fn_markName.sqf` (classification labels: Enemy, Truck, Building, a vehicle's config displayName...), `fn_vehicleKind.sqf` (general vehicle kind word: Truck, Car, Tank, Helicopter, Plane, Ship, Vehicle), `fn_objectFamily.sqf` (object family word for MARKED DETAIL: Rock, Tree, Bush, Wall, Fence, Barrel, Crate, Building, Object) |
| Voice-made map marks ("clear the marks", "mark here", "delete mark N", "mark that") | `fn_markAi.sqf` (numbered local markers kept in `VN_aiMarks`, cap 20, `mark_clear`, `mark_at` and `mark_delete`); "mark here" is `fn_command.sqf` `mark_here` (crosshair point `_aimPos`); "delete mark N" is `fn_pollReply.sqf` (number in the unit id field); "mark that" is answered by the NPC and placed by `fn_markRef.sqf` from the ref table |
| NPC-named targets for a mark (`[ref X]` / `[MARK:X]`) | `mod/functions/fn_buildContext.sqf` (writes `VN_markRefs`), `fn_markRef.sqf`; companion `companion/mark_refs.py` |
| Chat line tags and wrapping | `fn_chatLine.sqf` (all squad and system chat goes through it) |
| Mark colour, friendly-death callout | `fn_init.sqf` (`VN_markColor`, `EntityKilled`) |
| Function registry (required for every SQF function) | `mod/config.cpp` (`CfgFunctions`) |
| DLL bridge | `dll/vocal_bridge.cpp`; integration tests `dll/tests/test_bridge.py` |
| Build and release | `build.ps1`, `tools/pack_pbo.py`, `tools/bump_version.py` |
| Mod contract tests | `tools/test_mod_config.py`, `tools/test_mod_scope.py` |

## 3. Data contracts (change these only together)

1. **ROSTER line** (mod `fn_pttStop.sqf` -> companion `roster.py`): `ROSTER: netId=name=number;...`. Number is 1-based index in `units group player`. Old `netId=name` must still parse.
2. **Poll array** (companion `server.format_result` -> mod `fn_pollReply.sqf` -> DLL passthrough): `["status","text","relation","unit","action","unitId","scope","more"]`. `more` is the string `"1"` or `"0"`. Eight fields, positional. For `action` = `mark_ref` the sixth field is the ref (`E1`, `V1`, `C1` or `M`), not a net id. For a command with scope `"unit"` naming several squadmates ("one and three, hold fire") the sixth field is a comma-separated list of net ids; `fn_pollReply.sqf` splits it and passes the units to `VN_fnc_command` as `_picked`. For `action` = `mark_delete` the sixth field is the mark number (`"2"`), read by `fn_pollReply.sqf` and passed to `VN_fnc_markAi`.
3. **Result** (`engine.py`): `status, text, unit, relation, action, unit_id, scope, more`. Statuses: `pending, idle, reply, empty, error, command, ask, nobody, need_context`. Scopes: `""`, `"unit"`, `"team"`.
4. **Talk rules**: every result of a talk except the last has `more=True`, including `need_context`. The job count is released only by the final result (`_emit(final=True)`).
5. **Config and context routes**: unchanged (`/config` 5 fields, `/context` takes `id|name|relation|report`).

Any change to 1 to 3 needs: the companion test, the mod parser, the `tools/test_mod_scope.py` contract check, and a README protocol row.

## 4. Common edits (step lists)

**A. Add a spoken order (no AI)**
1. `companion/commands.py`: add a `Command(action, ack, phrases)` to `COMMANDS`.
2. `mod/functions/fn_command.sqf`: add `case "<action>"`. Use `_movers` for per-unit-capable orders, `_addressed` for stances, `_combat` for fire control.
3. Run `python -m pytest tools` (checks every action has a case).
4. If it must be refused for units (like formations), add the guard near the top of `fn_command.sqf`.

**B. Add a new SQF function**
1. Create `mod/functions/fn_<name>.sqf` with a header comment.
2. Add `class <name> {};` under `CfgFunctions` in `mod/config.cpp`.
3. Call it as `VN_fnc_<name>`. `python -m pytest tools` fails if the file is missing or unregistered.

**C. Add a poll status**
1. `companion/engine.py`: add a `STATUS_*` constant and emit it.
2. `mod/functions/fn_pollReply.sqf`: add a `case`. Decide whether it sets `_done`; respect `_last`.
3. `tools/test_mod_config.py` checks every status the engine sends has a case.

**D. Change what the NPC knows or says**
- Report line: edit `fn_buildContext.sqf` (label prefix matters: `context_slices.py` keys off `LABEL:`).
- Slice trigger words: `context_slices.py` `TRIGGERS` / `ALWAYS_LABELS`. Add tests in `test_context_slices.py`.
- Tone and rules: `prompts.py`. Tests in `test_prompts.py` assert some exact phrases ("240 characters", "never recite"); update them with the wording.

**E. Change addressing or team behaviour**
- Address word rules: `address.py`. Precedence lead list > name > unit keyword > bare number > team is fixed by `test_address.py`.
- Odds: only `team.py`. Tests use a seeded RNG; statistical tests tolerate ±0.02.
- Routing: `engine.py._route`. Tests: `test_engine_team.py` (uses a `drive()` helper that answers `need_context`).

**F. Change the DLL**
- Edit `dll/vocal_bridge.cpp`, rebuild with `dll\build.bat` (the release build also does it). `CopyOut` truncates to Arma's buffer. Integration tests skip if the DLL is not built.

## 5. Commands (PowerShell, from repo root unless noted)

- All Python tests: `python -m pytest companion/tests tools dll/tests -q`
- One file: `python -m pytest companion/tests/test_engine_team.py -q`
- Types: `cd companion; python -m mypy --ignore-missing-imports .` (must be `.`; file globs fail on Windows PowerShell).
- Release build without tests and without bumping the version: `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests -NoBump`. Output: `dist\voicenpc\` and `dist\voicenpc-v<ver>.zip`.
- Build kills a running `companion.exe` and locks mod files; close Arma first.

## 6. Gotchas that cost time before

- **Do not build SQF strings with PowerShell `.Replace` and nested quotes.** The quoting broke repeatedly. Use the edit tool with exact text, or write the whole file.
- **Edit and Write tools need a prior Read of the same file** in the session.
- **`VERSION` is modified in the working tree and was not authored by the feature work.** Never stage it. `build.ps1` bumps it unless `-NoBump` is passed.
- **`rg` is not installed.** Use `Select-String` or the grep tool.
- **Git warnings about LF/CRLF are noise.** They do not indicate a failed commit.
- **SQF cannot be executed here.** Validate by: `tools` contract tests, the PBO pack step, and brace-balance reading. Behaviour is verified only by the README in-game checklist.
- **Named-order behaviour changed:** `Miller, follow me` now moves only Miller. Tests cover the companion side only.
- Arma's `parseSimpleArray` is used for the poll array; keep values quoted strings (no bare booleans) to stay safe.

## 7. Known open items (do not assume they are done)

1. `setUnitCombatMode` for per-unit fire control is unverified in-game. No fallback exists yet.
2. Object marker icon height uses bounding box top with a 1 m floor (`fn_drawMarks.sqf`), not the centre the plan wording suggested.
3. `engine._awaiting` is a single slot, not a queue. Works for the current single-talk-at-a-time flow.
4. `Address` duplicates the `NameMatch` shape (`roster.py` vs `address.py`).
5. Scope and kind are stringly typed in SQF and Python (`"unit"`, `"team"`, `"man"`, `"vehicle"`, `"object"`).
6. Result construction for the job's unit is repeated in `engine.py`; a small helper would cut it.
7. `t_stt` logs as 0.0 for resumed (context-waiting) talks.
8. Plan files under `.kilo/plans/` are tracked in git; the new plan here is untracked until committed.
9. In-game unverified SQF from the feature plan: behaviour and ROE names (`setBehaviour`, `setUnitCombatMode`), `action ["Reload", unit]`, `moveOut` for dismount, the `CYCLE`/`SAD`/`GUARD` waypoints (which replace the group's waypoints, the player's group included), and `setMarkerTypeLocal` with `"hd_dot"`. Checklist rows exist in `README.md`.
10. T-mark feature, unverified in game: the crosshair point comes from `screenToWorld [0.5, 0.5]`, the same call as the existing aim point (`VN_aimPos`), not `terrainIntersectASL` as the plan said. If a ground mark appears in the air, switch `fn_mark.sqf` to `terrainIntersectASL`. Also unverified: `nearestObjects` and `nearestTerrainObjects` return types for the snap, the crosshair-ray snap ordering (`_offRay` in `fn_mark.sqf`), `isKindOf` on terrain base classes ("Tree", "Bush", "Rock", "Wall", "House", used by `fn_objectFamily.sqf` for MARKED DETAIL; a miss gives "Object"), `drawIcon3D` at the original size 1 and 0.035 label text, `doSuppressiveFire` with a position, and `knowsAbout` > 0 for squadmates. Mark labels: `isKindOf` order for Truck, Car, Tank, Helicopter, Plane, Ship (boats) in `fn_vehicleKind.sqf`, that a vehicle's config displayName reads sensibly, and that an empty vehicle's `side` gives a sensible classification.
12. Plan features unverified in game (see README checklist): `assignTeam` locality in multiplayer (`unassignTeam` is unary: `unassignTeam _unit`, an infix form fails to compile and breaks all of `fn_command.sqf`); `doWatch` holding through combat; `doTarget`/`doFire` loop on a non-visible target; the "clear the marks" root cause (`diag_log` lines `VN mark_clear` and `VN command` in `fn_markAi.sqf` and `fn_command.sqf` are temporary instrumentation to read in the RPT file).
13. Known gaps left by the plan implementation: the snap candidates are still gathered within `VN_snapRadius` of the ground hit point, and only re-ordered by distance from the crosshair ray (an object on the ray far from the hit point is not a candidate). `fn_pttStop.sqf` sends `MARKED_UNIT` only for a living marked man, so a dead marked squadmate is not named to the companion. The bare number rule addresses unit N for any following word (the plan's wording), so "three guys are coming" is talk to unit 3. Team colour phrases use "colour" instead of "team" (the plan's own rule: "team" is an address word).
11. Whisper initial prompt: not used on the hot path any more (it was removed to restore speed; `WhisperTranscriber.transcribe` still accepts an optional prompt). Name correction (`transcript_fix.correct`) runs after transcription. Model default is `base.en` again (`config.DEFAULT_WHISPER_MODEL`).

## 8. Validation before handing back

- Tests green (section 5), `mypy` clean, `build.ps1 -SkipTests -NoBump` succeeds.
- `git status` shows only intended files; `VERSION` unstaged.
- If the bridge protocol changed: README protocol table and the "released together" note updated.
