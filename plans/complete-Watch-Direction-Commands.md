# Plan: Watch Direction Voice Commands

Status: not started. Stays Incomplete until the in-game checklist in `DEVELOPER-README.md` passes.

- [x] 1. Companion: new `Command` entries and phrases in `companion/commands.py`
- [x] 2. Mod: `VN_aimDir`-style capture of the player's facing at key release (`fn_pttStop.sqf`, default in `fn_init.sqf`)
- [x] 3. Mod: watch cases in `mod/functions/fn_command.sqf`
- [x] 4. Tests: `companion/tests/test_commands.py`, `tools/` parity still green
- [x] 5. Docs: `README.md` phrase list (if it lists orders), `DEVELOPER-README.md` checklist
- [ ] 6. In-game verification (checklist below)

## Goal

Let the player direct where squadmates watch, by voice:

- Compass: "watch north", "watch north east", ... all 8 points.
- Relative to the player: "watch my six" / "watch behind", "watch left", "watch right", "look where I'm looking".
- Cancel: "eyes front", "stop watching", "cancel watch".
- More phrasings for the existing "watch that" / "look at that" family.

## Decisions (resolved)

- **Protocol unchanged.** One discrete action id per direction (`watch_north`, `watch_behind`, ...). No parameter is added to `/poll` or `fn_pollReply.sqf`.
- **Direction watches ignore the T mark.** The T-mark-else-crosshair rule stays on the "that / there" phrases only (`watch_marked`). Compass and relative phrases always use their own bearing. (Assumption from the user's answer; confirm in review if a T mark should ever override a direction.)
- **Compass bearings are absolute.** The watch point is 100 m from each addressed unit along the bearing.
- **Relative bearings are captured at key release**, like `VN_aimPos`, because the reply arrives seconds later:
  - `six`, `behind`, `left`, `right` use the player's body direction (`getDir player`) + 180 / 0 / -90 / +90.
  - `where I'm looking` uses the camera direction: `[player, VN_aimPos] call BIS_fnc_dirTo`.
- **Watch uses `doWatch` only.** No `commandWatch` (the companion already acknowledges, so radio chatter would double up). No `lookAt` / `glanceAt`: `lookAt` reveals targets to the unit, which the mod already does explicitly in `fn_lookMarked.sqf`, and its behaviour is unverified here.
- **Not adopted from the reference text:**
  - `setDir` / `setFormDir`: they turn the body, are a separate "face" feature, and the "keeps AI within ±30°" claim is unverified. Out of scope; a future plan can add "face north".
  - `_unit getPos [100, 90]`: not relied on. Use explicit vector maths (below), which only uses `getPosATL`, `sin`, and `cos`.
- **Cancel** ("eyes front", "stop watching") maps to `watch_cancel`. The top of `fn_command.sqf` already runs `doWatch objNull` for addressed units, so the case body is empty.
- **Scope:** all direction and cancel orders are per unit (not group-level). "Miller, watch north" goes to Miller; "watch north" goes to the team.

## Approach

### 1. Companion: `companion/commands.py`

Add `Command` entries (none in `GROUP_LEVEL_ACTIONS`):

| action | ack | phrases (initial set) |
|---|---|---|
| `watch_north` | "Watching north." | watch north, look north, watch to the north, look to the north, eyes north |
| `watch_north_east` | "Watching north east." | watch north east, watch northeast, look north east, look northeast |
| `watch_east` | "Watching east." | watch east, look east, watch to the east, look to the east, eyes east |
| `watch_south_east` | "Watching south east." | watch south east, watch southeast, look south east, look southeast |
| `watch_south` | "Watching south." | watch south, look south, watch to the south, look to the south, eyes south |
| `watch_south_west` | "Watching south west." | watch south west, watch southwest, look south west, look southwest |
| `watch_west` | "Watching west." | watch west, look west, watch to the west, look to the west, eyes west |
| `watch_north_west` | "Watching north west." | watch north west, watch northwest, look north west, look northwest |
| `watch_behind` | "Watching behind." | watch behind, watch behind us, look behind, look behind us, watch my six, watch our six, watch six, watch my back, watch our back, watch the rear, watch our rear |
| `watch_left` | "Watching left." | watch left, look left, watch to the left, look to the left, eyes left, watch the left |
| `watch_right` | "Watching right." | watch right, look right, watch to the right, look to the right, eyes right, watch the right |
| `watch_facing` | "Watching where you look." | watch where i'm looking, look where i'm looking, watch where i am looking, look where i am looking, watch where i look, look where i look, watch what i'm looking at |
| `watch_cancel` | "Eyes front." | eyes front, eyes forward, stop watching, stop looking, cancel watch, cancel the watch, watch nothing |
| `watch_marked` (extra phrases) | "Watching." | watch over there, watch there, eyes on that, keep an eye on that, watch that spot, watch that position |

Constraints:
- `resolve()` tries the longest phrase first, so "watch north west" wins over "watch north". Test it.
- No one-word phrases (a bare "north", "left", "front" would match ordinary speech).
- `_WORD` drops digits, so "watch my 6" never matches. Add digit handling: `resolve()` maps the token "6" to "six" before matching. Test "watch my 6" -> `watch_behind`.
- Keep `MAX_WORDS` in mind: the longest new phrase is 6 words ("watch where i am looking" is 5).
- The existing phrases "look at that", "look there", "look over there", "watch that", "cover that" keep their actions. Test each still resolves to `look_marked` / `watch_marked`.

### 2. Mod: capture facing at key release

- `mod/functions/fn_pttStop.sqf`, next to `VN_aimPos` (line 19):
  - `VN_bodyDir = getDir player;`
  - `VN_lookDir = [player, VN_aimPos] call BIS_fnc_dirTo;`
- `mod/functions/fn_init.sqf` (near line 21): default both to `0`, following the `VN_aimPos` pattern.
- `fn_command.sqf` reads them with `isNil` fallbacks to the live `getDir player`, as `VN_aimPos` does.

### 3. Mod: `mod/functions/fn_command.sqf`

- Build one bearings map before the `switch`:
  - `_bearings = createHashMapFromArray [["watch_north", 0], ["watch_north_east", 45], ..., ["watch_behind", _body + 180], ["watch_left", _body - 90], ["watch_right", _body + 90], ["watch_facing", _look]]` (all wrapped mod 360).
- Per-unit watch point, in a local closure:
  - `_dist = 100`
  - `_p = getPosATL _unit`
  - `[(_p select 0) + _dist * sin _b, (_p select 1) + _dist * cos _b, (_p select 2) + 1.5]`
- Cases use stacked labels (the existing `case "follow_me"; case "regroup": {...}` pattern), so the parity test in `tools/test_mod_config.py` still finds every action id:
  - `case "watch_north"; case "watch_north_east"; ...; case "watch_facing": { { _x doWatch (_point call ...) } forEach _addressed; };`
  - `case "watch_cancel": {};` (the top-of-file `doWatch objNull` already does the work)
- The existing `watch_marked` case is unchanged.
- `_addressed` and `_movers` are reused exactly as the other orders use them (direction and cancel use `_addressed`).

### 4. Tests

- `companion/tests/test_commands.py`:
  - Parametrised phrase -> action for every phrase in the table above.
  - "watch north west" -> `watch_north_west`, not `watch_north`.
  - "watch my 6" -> `watch_behind`.
  - Collisions: "look at that" -> `look_marked`; "watch that" -> `watch_marked`; "look left" -> `watch_left`, not `look_marked`; "stop" alone -> `hold_position`; "stop watching" -> `watch_cancel`.
  - Typo: "watch nroth" fuzzy-matches `watch_north` (if the fuzzy rules allow it; otherwise drop this case).
  - No watch action is `is_group_level`.
- `companion/tests/test_engine.py` (if an existing pattern fits): "Miller, watch north" routes with `unit` scope.
- `tools/test_mod_config.py` parity: runs automatically; must pass with the new ids.
- `tools/test_mod_scope.py`: optionally assert the bearings map and `BIS_fnc_dirTo` in `fn_pttStop.sqf`.
- Run: `cd companion; python -m pytest tests` and `python -m pytest tools` from the project root.

### 5. Docs

- `README.md`: add a short "Looking and watching" phrase list if it lists orders. It ships as `README.txt`.
- `DEVELOPER-README.md`: add the checklist below.
- `AgentDirectory.md`: no file added or moved. Only update the `fn_pttStop` / `fn_command` descriptions if they change meaning.

## Affected files

- `companion/commands.py`
- `companion/tests/test_commands.py` (and maybe `test_engine.py`)
- `mod/functions/fn_command.sqf`
- `mod/functions/fn_pttStop.sqf`
- `mod/functions/fn_init.sqf`
- `tools/test_mod_scope.py` (optional)
- `README.md`, `DEVELOPER-README.md`

## Risks

- **Phrase collisions** with existing orders (mitigated by the collision tests above).
- **Whisper output for "6"**, "northeast" as one word, and "I'm" vs "I am": covered by the phrase variants and the digit mapping. Anything else falls through to the AI reply, which is the existing failure mode.
- **Watch point 100 m away** may be across water or inside a building; `doWatch` still turns the head there. Verify in game.
- **Unverified in game:** `BIS_fnc_dirTo` sign and result for the camera direction; `doWatch` holding a far point through combat; whether a unit in a vehicle turns its head toward a ground point.
- **Facing captured at release:** if the player turns between release and the reply, the bearing is still the release-time one (intended, same as "move here").

## Manual in-game checklist (add to DEVELOPER-README.md)

- [ ] "Watch north" with a squadmate standing: the head turns to the north point; "eyes front" clears it.
- [ ] "Watch north east" and "watch southwest" (one word) both resolve to the right compass point.
- [ ] "Watch my six" / "watch behind": the unit faces away from the player's body direction.
- [ ] "Watch left" / "watch right" relative to the player's body.
- [ ] "Look where I'm looking" with the crosshair on a ridge: the unit watches that point.
- [ ] "Watch that" still uses the T mark, or the crosshair when nothing is marked.
- [ ] "Miller, watch north" moves only Miller's head.
- [ ] "Stop watching" / "eyes front" clears the watch.

## Addendum: team colour assignment by voice

Status: not executed in this pass. Only the Watch Direction plan above was implemented.


Goal: every variation of "assign team <colour>" works, addressed to one unit, several units, a name, or the whole squad.

Examples that must work: "2, 3 assign team red", "two and three assign team blue", "Miller assign team green", "assign the squad yellow", "make everyone white", "set the team to red", "put them in blue", "dress the squad green", "assign colour red", "assign team color red" (American spelling), "everyone assign team red", "assign all of you red", "clear team colour", "remove the squad colour", "unassign everyone".

Current gaps (checked in code):
- `companion/commands.py` only has exact phrases such as "assign red", so "assign team red", "assign the squad red", "make them red" fall through to the AI.
- `companion/commands.py` spells "colour" only, so "color" fails.
- `companion/address.py` `_lead_list` needs "and" between numbers, so "2, 3 assign ..." (commas are dropped by the tokenizer) is not a list and falls through to the bare-number rule (unit 2 only).

Decisions:
- **Colour parser instead of more table phrases.** A `resolve_colour_order(words)` in `commands.py` builds the order from three parts: a colour word, an optional verb (assign, join, make, set, put, switch, change, turn, dress, paint, get), and an optional object word (team, teams, squad, everyone, everybody, all, all of you, guys, them, the, my, our, whole). Words such as "is", "are", "be" are not allowed, so "the team is red" stays ordinary speech. An order needs a verb or an object word, so a bare "red" or "the red truck" is not an order (a bare colour stays a team order through `resolve_team_order`, as today).
- **Colour words:** white (team_main), red, green, blue, yellow. These are the five colours the game has (MAIN, RED, GREEN, BLUE, YELLOW). "color", "colors", "colours" all normalise to "colour".
- **Clear:** "unassign", or the word "colour" with one of clear / remove / reset / no. Maps to team_clear.
- **Scope is unchanged.** Unit scope comes from the address (name, number, lead list). Team scope comes from team words. The mod's `team_*` cases already use `_movers`, so no SQF change is needed.
- **Number lists without "and".** `address.py` `_lead_list` accepts adjacent unit numbers ("2 3", "2, 3", "two three") as a list. Names are not joined this way, so "Miller Sam" is not a list.
- **Single-word colour alone** is not a parser order; the existing bare-colour team rule in `resolve_team_order` is kept.

Steps:
- [ ] A1. `companion/commands.py`: add `resolve_colour_order`, normalise color/colors/colours, call it from `resolve()` after the question check and filler strip, before the table loop. Table entries stay as they are.
- [ ] A2. `companion/address.py`: `_lead_list` continues across adjacent number items with no joiner. Keep "and" joining for names and mixed items.
- [ ] A3. Tests:
  - `companion/tests/test_commands.py`: generated matrix of verb x object x colour (plus "to" variants), each -> the correct team_* action; "color" spelling; clear variants; negatives ("the team is red", "the red truck", "is the squad red", "what colour is the squad").
  - `companion/tests/test_address.py`: "2, 3 assign team red" and "2 3 assign team red" -> KIND_UNIT with 2 entries; "two hundred meters" still not a list; "Miller Sam" not a number list.
  - `companion/tests/test_engine.py`: "2, 3 assign team red" yields a STATUS_COMMAND with scope unit and two unit ids; "assign team red" with no address yields scope team.
- [ ] A4. Docs: list the colour phrasings in `README.md` (if it lists orders), and add the in-game checks to `DEVELOPER-README.md`.
- [ ] A5. In-game check: "2, 3 assign team red" changes only those two units' team colour; "assign team blue" changes all; "clear team colour" resets.

Affected files (addendum): `companion/commands.py`, `companion/address.py`, `companion/tests/test_commands.py`, `companion/tests/test_address.py`, `companion/tests/test_engine.py`, `README.md`, `DEVELOPER-README.md`. No SQF change.

Risks (addendum):
- A broad parser could catch ordinary talk that contains a colour and "the team" ("the team wears red" is blocked by "wears"; "the team's red" by the possessive rule). Mitigated by the negative tests above.
- Adjacent number items: "two three" in normal speech is rare. A number followed by "hundred" or "meters" is still a distance, not a unit.
- Unverified in game: `assignTeam` on a unit in a vehicle or dead unit (already handled by the mod's existing `_movers`).

## Open questions

None. Assumptions above (T mark ignored for compass and relative phrases; 100 m distance; eye height +1.5 m) are verify-in-game items and can be changed in one place each.
