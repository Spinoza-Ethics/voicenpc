# Plan: voicenpc mod improvements (STT, natural commands, T marker, chat targeting)

Source of truth for file locations: `AgentDirectory.md`. Read its section 6 (gotchas) before editing SQF.

## Decisions (resolved with the user)

| # | Topic | Decision |
|---|---|---|
| D1 | Natural-language orders | Local only: synonyms, filler stripping and fuzzy phrase matching. **No Gemini call for orders.** |
| D2 | STT | `whisper_model` default `small.en` (medium.en rejected: too slow on CPU). Add a Whisper initial prompt with squad names and order words. Fuzzy-correct transcript words against the roster and command phrases. |
| D3 | Crosshair fallback | Every place order (move to, go there, patrol, secure, guard, watch, suppress, shoot at ground) uses the crosshair point when no T mark is active. Enemy-specific orders ("shoot that", "suppress that") still need a spotted enemy. |

## Current state (verified in code)

- T key: `mod/functions/fn_mark.sqf` stores one object in `VN_marked` (+ `VN_markedKind`, `VN_markedLabel`). Pressing T on the same object clears it. It falls back to the nearest enemy within 150 m. It cannot mark empty ground.
- 3D draw: `mod/functions/fn_drawMarks.sqf`: `drawIcon3D` with icon scale 1, text size 0.035, colour `VN_markColor` (`fn_init.sqf`, blue `[0,0.4,1,1]`). Label = `VN_markedLabel` = config `displayName`, else the model file name (this is where raw names like `f_biscus_l` leak through). No fade.
- Crosshair: `fn_pttStop` stores `VN_aimPos` at key release. Only `move_here` and `guard_here` use it. `move_marked` and the others say "Nothing is marked." with no mark.
- AI map marks: `fn_markAi.sqf` (`vn_mark_<n>`, `ColorBlue`). These are NOT the T marker and keep their colour.
- Chat targeting:
  - `fn_pttStart.sqf` prints "Talking to <looked-at unit>" before the transcript is known.
  - `engine._route` (ambiguous name): `asked = RosterEntry(job.unit_id, job.name)`, so "Which Miller?" is attributed to the unit being looked at.
  - `fn_pollReply.sqf` falls back to `_npc` (looked-at unit) for any result without a unit id.
- STT: `companion/stt.py` `WhisperTranscriber.transcribe` has no prompt and no correction. Model name comes from `config.py` default, `main.py:51`, `config.example.json`.
- Commands: `companion/commands.py` `resolve()`: exact whole-word phrase, max 6 words, first word not a question word, one-word phrases only when the utterance has at most 2 words.

## Ordered tasks

Phase A: companion only (no SQF), fully unit-testable.

1. **Item 4 engine fix** (`companion/engine.py`): for the ambiguous case, emit `unit_id=""` and `unit=""` so the chat shows "Voicenpc" (not the looked-at unit). Keep `status=ask`.
2. **Item 2 natural commands** (`companion/commands.py`):
   - Add a filler-strip step before matching: drop lead-ins such as "can you", "could you", "would you", "will you", "please", "go ahead and", "I want you to", "let's" and "hey".
   - Add synonyms for existing actions (for example "get your heads down" → prone, "keep your heads down" → prone, "pick it up" → stand, "lock and load" → open_fire, "cease fire" stays). Add a list of spoken-form variants per action.
   - Add fuzzy phrase matching: `difflib.SequenceMatcher` ratio ≥ 0.85 on multi-word phrases only. Never fuzzy-match one-word phrases.
   - Keep the guards: question-word start rejected, one-word phrase needs ≤ 2 words, and `MAX_WORDS` applies after filler removal.
   - Add a positive and negative utterance table (for example "is that a line of trees" → None, "stop the truck" → None, "can you get down behind that wall" → prone, "tell everyone to crouch" → crouch).
3. **Item 1 STT** (`companion/stt.py`, `config.py`, `main.py`, `config.example.json`, `companion/tests/test_stt.py`):
   - Default `whisper_model` → `small.en` in `config.py` (`DEFAULT`, `parse_config`), `main.py:51`, `config.example.json`. Existing user `config.json` files keep their value; say so in the release notes.
   - Before coding, confirm in the installed `pywhispercpp` source that `Model.transcribe` accepts `initial_prompt`. If it does not, skip the prompt and keep the correction only.
   - Build the prompt from the roster names plus a fixed list of order words (only the words the table uses). Pass it per call (`WhisperTranscriber.transcribe(samples, prompt=...)`). The prompt is supplied by the engine, which knows the roster only after the mod sends it; so the engine passes the roster names into the transcriber call. Keep the `Transcriber` protocol signature compatible (the fake in tests must still work).
   - Post-correction (new pure function in `companion/transcript_fix.py`): for each transcript word not already in the vocabulary, replace it with the best vocabulary word when `SequenceMatcher` ratio ≥ 0.8. Vocabulary = roster name parts + command phrase words. Never change words of length ≤ 2.
   - Tests: a fake model that returns "Melar hold fire" plus roster ["Miller"] → "Miller hold fire"; a correct word is unchanged; the correction is skipped with an empty roster.
4. **Item 4 engine tests** (`companion/tests/test_engine*.py`): named unit while looking at another unit → result names the named unit; ambiguous name → unit "" (system tag); unnamed order → looked-at unit (unchanged).

Phase B: mod (SQF). Items 3 and 4 touch `fn_command.sqf` and `fn_pollReply.sqf`, so do them together.

5. **Item 4 mod** (`fn_pttStart.sqf`, `fn_pollReply.sqf`):
   - Replace "Talking to %1" with "Listening." when a unit is in range. The looked-at unit is only the default addressee for unnamed speech; do not announce it as the recipient.
   - `pollReply`: `case "ask"` posts through the "Voicenpc" tag, not the addressee.
6. **Item 3 marker model** (`fn_mark.sqf`, `fn_drawMarks.sqf`, `fn_buildContext.sqf`, `fn_command.sqf`, `fn_markAi.sqf`, `fn_markPos.sqf`, `fn_init.sqf`):
   - New state: `VN_marked` (object or objNull), `VN_markPos` (always set), `VN_markedKind` in {`man`,`vehicle`,`object`,`ground`}, `VN_markedLabel`, `VN_markShownAt` (`time`).
   - T press always places a new mark, replacing the old one. No toggle-off. Pressing T on the same object simply re-places it.
   - Target order: `cursorObject` if it is a valid target. Else `terrainIntersectASL` on the crosshair ray, then the nearest object (`nearestObjects` and `nearestTerrainObjects`) within `VN_snapRadius = 10` m of that hit point. Else a ground mark at the hit point.
   - Remove the 150 m nearest-enemy fallback (the snap rule replaces it). Flag this in the release notes.
   - Ground marks: `fn_markPos` returns the point. `fn_buildContext` writes a `MARKED:` line for `ground` (grid, bearing, distance; no object details). `fn_command` uses `VN_markPos` for all place orders.
   - Crosshair fallback (D3): when `_hasMark` is false, place orders use `VN_aimPos` (already captured at key release). `move_marked`, `patrol_marked`, `secure_marked`, `watch_marked`, `suppress_marked` and `fire_marked` use the point; suppress and fire on a point use `doSuppressiveFire` with the position and skip the `knowsAbout` check. Object targets keep the existing `knowsAbout` check.
   - Chat line in `fn_mark`: "marked <name>, grid <grid>" (drop the side).
7. **Item 3 visuals** (`fn_init.sqf`, `fn_drawMarks.sqf`):
   - `VN_markColor = [1, 0.5, 0, 1]` (orange). `fn_markAi.sqf` keeps `ColorBlue`. Fix the `fn_init.sqf` comment that says the two colours are shared.
   - `drawIcon3D` width/height 1 → 0.5; text size 0.035 → 0.0175.
   - Fade: draw only while `time - VN_markShownAt <= 5`. The mark stays in `VN_marked`/`VN_markPos`, so AI replies and commands still use it.
   - Label: `<plain name> (<n>)`, where `n` = alive non-player squadmates with `knowsAbout > 0` for the mark. Refresh `n` every 0.5 s (cache in a variable) to avoid per-frame cost. Ground marks show "Marked point" with no count.
8. **Item 3 clean names** (new `mod/functions/fn_markName.sqf`, registered in `mod/config.cpp`):
   - Men: `[unit] call VN_fnc_unitName`.
   - Vehicles: config `displayName` (no descriptors).
   - Objects: a classname table (for example `f_biscus` → "Bush") with a fallback by terrain type: TREE → "Tree", BUSH → "Bush", ROCK → "Rock", HOUSE → "Building", WALL → "Wall", else "Object". Never return the model file name or a `displayName` containing adjectives (this is the source of "abandoned").
   - Only the object's simple name is returned.
9. **Item 2 SQF**: no SQF change is needed for the new phrases (same action ids). Add a `tools` test confirming every `COMMANDS` action still has a `case` (already exists).

Phase C: docs and checks.

10. Update `README.md` (in-game checklist rows for: orange mark, half size, 5 s fade, count label, ground mark, crosshair move, named chat target, "Which Miller?" attribution), `PLAYER-README.txt` (T key behaviour, small.en first-run download size), and the "Tuning" section of `README.md` (snap radius, model name). Update `AgentDirectory.md` section 2 (new `fn_markName.sqf`, `transcript_fix.py`) and section 7 (in-game unverified items below).

## Data contracts

- Poll array, status set, scope values and ROSTER line are unchanged. No bridge protocol change.
- Only new internal state: `VN_markPos`, `VN_markShownAt`, `VN_snapRadius`, `"ground"` mark kind (mod-only; the companion sees it as the MARKED text).
- If `small.en` is used, the release zip grows by the model download on first run, not in the zip.

## Failure modes and edge cases

- Looking at enemy NPC A, saying "Miller, what do you see?": the report for A is built (wasted but harmless), Miller answers, chat shows "[Miller]".
- Looking at enemy A, saying unaddressed "crouch": goes to A's persona (existing behaviour). Keep, but test it.
- Two squadmates share "Miller" and the player is looking at one: "Which Miller?" is shown as "Voicenpc".
- Fuzzy commands: "stop the truck", "is that a line of trees", "fire the flare" must not fire orders. Covered by the negative table.
- Fuzzy name correction must not rewrite unrelated words ("mill" → "Miller" only if the ratio ≥ 0.8 and the word is ≥ 3 letters).
- A dead marked man or vehicle still clears the mark (existing `drawMarks` rule); ground marks never clear by death.
- `knowsAbout` per frame: throttled to 0.5 s.
- Marker cap: AI marks unchanged (20).

## Validation

- Companion: `cd companion; python -m pytest tests -q`, then `python -m mypy --ignore-missing-imports .` (must be clean).
- Tools: `python -m pytest tools -q` (checks every new SQF function is registered and every command action has a case).
- Build: `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests -NoBump` packs the PBO.
- In-game (SQF is not executable here; add these rows to `README.md`):
  - Orange 3D mark, half-size circle and text, label "<name> (n)" with no adjectives.
  - Mark fades after 5 s; a new T press places a new mark; AI still uses the faded mark ("watch that").
  - T on empty ground: ground mark; "go there" walks to it.
  - No mark + "move to the crosshair" / "go there": squad walks to the aim point.
  - Looking at Sam, saying "Miller, hold fire": only Miller's name appears in chat; no "Talking to Sam" line.
  - Two Millers, looking at one: "Which Miller?" tagged Voicenpc.
  - Speech with a misheard squadmate name is corrected (companion log shows corrected transcript).
  - `--verbose` shows speech time for small.en; confirm acceptable latency on the target PC.

## Unverified in-game (must be checked, not assumed)

- `terrainIntersectASL`, `nearestTerrainObjects` return types and `typeOf` for terrain objects; the exact classname of the bush `f_biscus_l`.
- `drawIcon3D` scale and text-size behaviour with 0.5 / 0.0175.
- `doSuppressiveFire` with a position argument.
- `knowsAbout` values for squadmates (> 0 used as "sees or knows").

## Risks

- small.en raises latency; if too slow on the target PC, the `whisper_model` config key lets the player switch back to base.en. No code change needed.
- Local fuzzy matching can misfire on everyday speech; mitigated by the negative table and the one-word guard.
- Removing the 150 m enemy fallback changes what T marks when the crosshair is in the air; note in release notes.
