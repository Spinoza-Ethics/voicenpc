# Plan: team / unit addressing, team chat, mark anything

## Goal
1. Say "team" and every squadmate carries out the order. Say a unit number or a first/last name and only that unit carries it out.
2. When you say "team", only 1 or 2 squadmates sometimes speak back (not always, never everyone).
3. Talk to the whole team for conversation and info, not just orders.
4. The T mark key also marks vehicles (empty or crewed), objects and buildings.

## Facts found in the code (today)
- No team, unit-number or callsign addressing exists. Only real names, matched in `companion/roster.py` (`match_name`: full, last, first).
- A named order is run by `fn_command.sqf` on the **whole group** for group orders (follow, move, fire control, formation, hold). Only stance orders go to one unit. So "Miller, follow me" currently moves everyone. This plan changes that.
- The engine returns one `Result` per talk (`companion/engine.py`), and `fn_pollReply.sqf` stops polling after the first final result. Several speakers need a multi-result protocol.
- `need_context` fetches one unit's report at a time (`_awaiting` holds one talk).
- Mark (`fn_mark.sqf`) accepts only `CAManBase`. A vehicle under the crosshair becomes its commander, and an empty vehicle gives "nothing to mark".
- `VN_marked` is used by `fn_drawMarks.sqf` (`eyePos`), `fn_buildContext.sqf:172-194` (weapon, stance and similar, men only), `fn_command.sqf` (`move_marked`) and `companion/prompts.py` ("the unit").
- No `GLOSSARY.md` or ADRs exist; proceed without them.

## Decisions (grill questions, answered automatically)
| # | Question | Decision |
|---|----------|----------|
| Q1 | Which words mean the whole team? | "team", "squad", "everyone", "everybody", "all of you", "guys". |
| Q2 | How is a unit number spoken, and what does it map to? | A keyword plus a number: "unit 2", "number two", "soldier 3". Digits and words one to nine. It is the unit's place in `units group player`, counting from 1 (as in the command bar). The mod sends it in the ROSTER line. Verify in-game that it matches the HUD numbers. |
| Q3 | Precedence if several address words appear? | Name, then unit number, then team (most specific wins). Several names in one sentence stay out of scope. |
| Q4 | An order with no address word? | Unchanged legacy behaviour (no regression): stance goes to the looked-at unit, or all if nobody; group orders go to the whole group. |
| Q5 | Order given to one unit: which orders work? | follow, regroup, move here, move marked, hold position, stances and fire control apply to that unit only. Formations are group-wide, so a single unit answers "Formations are for the whole team." |
| Q6 | Do named or numbered units always acknowledge? | Yes, the addressed unit always acknowledges. |
| Q7 | Team order acknowledgements? | Everyone obeys. Speakers are random: 60% one speaker, 20% two, 20% silence. Constants live in one place and the random source is injectable for tests. |
| Q8 | Team conversation: who answers? | Random 1 or 2 squadmates (65% one, 35% two), never silence, never everyone. Each answers in its own persona with its own history. |
| Q9 | Do the two speakers hear each other? | Yes. Sequential: the second speaker is given the first reply and told not to repeat it. |
| Q10 | "team" but not an order? | Goes to team conversation. The SQUAD slice is always added for team talks. |
| Q11 | What can T mark? | `cursorObject` of any kind: man, vehicle (empty or crewed, the vehicle itself, no longer its commander), building, static object. Then `cursorTarget` if it is a man. Then the nearest enemy man or crewed enemy vehicle within 150 m. Excluded: the player, other players, the player's own vehicle, dead units. |
| Q12 | Marked-thing name when there is no displayName? | Use `displayName`, else the model name from `getModelInfo`, else "object". |
| Q13 | Multiple marks? | Out of scope. One mark, replaced by a new one, cleared by pressing T on it again. |

## Tasks

### A. Address resolution (companion)
1. Extend `companion/roster.py` (or add `companion/address.py` and keep `roster.py` for parsing) with `resolve_address(transcript, roster) -> Address(kind NONE|UNIT|TEAM|AMBIGUOUS, entries, phrase)` and `Address.remove_from(text)` that strips the address words so the rest reads as an order.
   - `RosterEntry` gets an optional `number`. ROSTER line becomes `netId=name=number;...`; the parser must still accept the old `netId=name`.
   - Unit-number regex needs a keyword ("unit", "number", "soldier", "man") so "move two meters" is not an address.
   - Team words only count as a team address at the start or end of the utterance or next to the order. Do not let "my team's gear" trigger an order (conversation still works).
2. Tests: names, unit numbers (digits and words), team words, precedence, ambiguous names, old roster format.

### B. Engine routing and multi-result delivery
1. `Result` gains `scope` ("" legacy, "unit", "team") and `more` (bool). `_deliver`/`_jobs` accounting must decrement once per talk, on the last result.
2. `_route`:
   - UNIT + command: `Result(command, scope="unit", unit_id=target)` and the unit's ack.
   - TEAM + command: `Result(command, scope="team")` carrying a speaker's ack, followed by an optional second speaker (`more=True`). With no speaker the text is empty and the mod shows nothing.
   - TEAM + not a command: team conversation (below).
   - NONE: current behaviour.
3. Speaker picker `pick_speakers(roster, mode, rng)` where mode is `order` or `chat`, using the Q7/Q8 odds.
4. Team conversation: for each chosen speaker, request that unit's report (`need_context`, one at a time) unless it is the unit the mod already sent. `_awaiting` becomes a small queue. After the first reply, the second prompt includes "TEAM CHAT SO FAR". Each reply is stored in that unit's history.
5. `server.py` `format_result` adds `scope` and `more`. Check the DLL poll buffer size in `dll/vocal_bridge.cpp` still fits.
6. Prompt tweak in `companion/prompts.py`: team talk rules (short, in character, do not repeat a squadmate).
7. Tests: routing for each case, deterministic speaker odds with a seeded `random.Random`, `more` and `_jobs` accounting, `format_result`, back-compat for unaddressed orders.

### C. Mod: order scope and multi-result polling
1. `fn_pttStop.sqf`: ROSTER entries include the unit number (index in `units group player` plus 1).
2. `fn_pollReply.sqf`: parse `scope` and `more` with defaults; keep polling while `more`; run the command only once (first command result); show each speaker with their own name.
3. `fn_command.sqf`: signature `[npc, action, scope]`.
   - `team`: every living squadmate does the order, stances included.
   - `unit`: only that unit. Per-unit fire control (confirm the command in-game: `setUnitCombatMode`, with `disableAI` or `setBehaviour` as the fallback), per-unit `doFollow`, `doMove` and `doStop`, formations refuse (Q5).
   - `""`: today's code path, untouched.
4. `tools/test_*.py`: keep the checks that every order has a `case`; add the new `scope` handling.

### D. Mark anything
1. `fn_mark.sqf`: replace `_isMan` with a `_markable` check (Q11). Compute `VN_markedLabel` with the Q12 fallback. Store `VN_markedKind` ("man", "vehicle", "object"). Only call `reveal` when the target is a man or vehicle (`AllVehicles`).
2. `fn_drawMarks.sqf`: icon position by kind (men: `eyePos`; others: object centre plus height from `boundingBoxReal`). Clear when null or not alive.
3. `fn_buildContext.sqf` MARKED line: split by kind.
   - man: unchanged.
   - vehicle: type, side, empty or crewed (crew count), speed, damage, distance and direction, grid, altitude difference, in cover or open.
   - object or building: type, distance and direction, grid, altitude difference, cover.
4. `companion/prompts.py` and `context_slices.py`: describe MARKED as "the thing the player marked", not "the unit".
5. `fn_command.sqf` `move_marked`: works for any object. For a building or vehicle, move next to it (a position a few metres short) rather than into it.

### E. Docs
Update `README.md` (new spoken phrases, team talk, what T can mark). No GLOSSARY or ADR needed.

## Validation
- `cd companion; python -m pytest tests`
- `python -m pytest tools` (every `fn_*.sqf` registered, every order has a `case`, every poll status handled)
- `cd dll; python -m pytest tests`
- mypy on the companion modules.
- Build: `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests` (from `build command.txt`).
- In-game checklist (SQF is not unit-testable):
  1. "Team, follow me": everyone follows; 0 to 2 acks.
  2. "Unit 2, hold position" and "Miller, hold position": only that unit stops; it always acks.
  3. "Miller, follow me" now moves only Miller (behaviour change from before).
  4. "Unit 2, wedge formation": refused with the group-only message.
  5. "Team, how are you holding up?": 1 or 2 different squadmates reply, the second not repeating the first.
  6. Unaddressed "crouch" and "follow me": same as before.
  7. T on an empty car, a crewed car, a building, a crate: marked, labelled, drawn; "move to the mark" works; T again clears it.
  8. After marking a vehicle, ask a squadmate about it: the MARKED line is used.

## Risks
- Behaviour change: named group orders now affect only that unit.
- Unit numbering may differ from the Arma command bar after deaths or leader changes; verify.
- Team chat costs 1 to 2 Gemini calls plus a context round trip per speaker; latency grows with the second speaker.
- "team" and "squad" are common words; the position rule in A.1 limits false team orders.
- `setUnitCombatMode` availability must be confirmed in-game (the wiki page could not be fetched); fallback listed in C.3.
- Terrain clutter (trees, rocks) is markable via `cursorObject`; acceptable ("objects if possible").
