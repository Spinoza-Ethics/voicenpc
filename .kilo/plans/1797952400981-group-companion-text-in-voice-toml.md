# Plan: Group all NPC and fallback text in companion\voice.toml

## Goal

Everything the NPC reads, and every text a developer may want to tune, lives in `companion\voice.toml`. That includes fallback backgrounds, reply length limits, and the prompt text that is currently hard-coded in Python. Python keeps only logic.

Out of scope (stays where it is): SQF strings in `mod\functions\`, console text in `main.py`, settings in `config.json`, token caps and temperature in `llm.py`, and `ProfileStore` in `profiles.py` (it has tests and is not on the talk path; removal is a separate cleanup).

## Current state (verified in code)

- `voice.toml` already has `[settings]`, `[[command]]`, `[address]`, `[mark_delete]`, `[context]`, `[prompts]` (base_rules, advice_rules, profile_rules, personas), and `[replies]`. `phrases.py` loads and validates it as `PHRASES`.
- Still hard-coded in Python:
  - `profiles.py` lines 13-16: `FALLBACK_PROFILES` (soldier, civilian).
  - `llm.py` lines 25-30: `TARGET_REPLY_CHARS` 240, `HARD_REPLY_CHARS` 320, `ADVICE_TARGET_CHARS` 400, `ADVICE_HARD_CHARS` 520. Tests import these names.
  - `llm.py` line 145: `"SITUATION:\n{situation}\n\nPLAYER SAYS: {user_text}"`.
  - `llm.py` lines 173-178: the "Invent a short life..." profile request template (used by `make_profile`, which the talk path does not call).
  - `prompts.py` line 39: `"\n\nBackground, only if the player asks about you: {profile}"`.
  - `engine.py` lines 560-568: `_team_note()` and `_chat_note()` text sent to the model.
- Prompt text in `[prompts]` states "240" and "400" characters. These numbers must match the limits.

## Decisions

1. Fallback backgrounds go in `[profiles]` with keys `soldier` and `civilian`.
2. The four reply limits go in `[settings]` as `reply_target_chars`, `reply_hard_chars`, `advice_target_chars`, `advice_hard_chars`. Each has a comment giving its character count.
3. Model-facing framing text goes in `[prompts]` as `background_note`, `situation_frame`, `team_note`, `team_chat_note`, and `profile_request`. Placeholders are `{profile}`, `{situation}`, `{user_text}`, `{lines}`, `{name}`, `{relation}`, `{role}`. Each placeholder is documented beside its key.
4. Header comment above `[prompts]`: "base_rules and advice_rules state 240 and 400 characters. If you change the limits in [settings], change those numbers too."

## Affected files

- `companion\voice.toml`: new `[profiles]`, four limits in `[settings]`, five new `[prompts]` keys, comments.
- `companion\phrases.py`: add the new setting keys to `_SETTING_KEYS`; validate limits (whole numbers, 1 or more, target not above hard), `[profiles]` (exactly soldier and civilian, non-empty), and new prompt keys with the placeholder check used for `[replies]`. Expose `PHRASES.profiles` and the limits on `Phrases`.
- `companion\profiles.py`: `FALLBACK_PROFILES = PHRASES.profiles`. Keep `fallback_profile` and `ROLE_*` imports.
- `companion\llm.py`: limit constants read from `PHRASES` (same names). `build_body` uses `situation_frame`. `make_profile` uses `profile_request`.
- `companion\prompts.py`: `system_instruction` uses `background_note`.
- `companion\engine.py`: `_team_note` and `_chat_note` read from `PHRASES.prompts`.
- `companion\tests\test_phrases.py`: new tests (below).
- `AgentDirectory.md`: section 4 (`phrases.py` line), section 6 (edit points), gotcha 22 (what the file holds). `DEVELOPER-README.md`: the personas and "Every spoken phrase" bullets.

## Steps

1. Save a snapshot of the current text of every key being moved (fallback texts, the four limits, the five prompt strings) to a temp file outside the repo.
2. Add `[profiles]`, the limits in `[settings]`, and the new `[prompts]` keys to `voice.toml`, with comments.
3. Update `phrases.py` for the new keys and validation, and expose them on `PHRASES`.
4. Rewire `profiles.py`, `llm.py`, `prompts.py`, `engine.py` to read from `PHRASES`. Names and behaviour stay the same.
5. Add tests to `test_phrases.py`:
   - the shipped file has both profile keys;
   - a limit with target above hard is refused;
   - a non-integer limit is refused;
   - each new prompt key with a wrong placeholder is refused;
   - the numbers "240" and "400" in `base_rules` and `advice_rules` equal the limits in `[settings]`.
6. Do not edit the existing tests. `test_reply_length.py`, `test_llm.py`, `test_profiles.py`, `test_prompts.py`, and `test_engine_team.py` must pass unchanged.
7. Update the docs listed under Affected files.

## Risks

- **Limit and prompt drift.** A changed limit without a changed prompt number. Mitigation: the test in step 5 and the header comment.
- **Silent text change.** Mitigation: snapshot comparison in step 1, every key.
- **Placeholder mismatch** at reply time. Mitigation: the loader checks placeholders against the list declared in code.
- **Start-up failure** from a bad TOML entry. Same as now: the companion stops and names the key.

## Validation

1. `cd companion; python -m pytest tests -q` (750 passing before this change; must be 750 plus the new tests, all passing).
2. `python -m pytest tools -q` (77 passing).
3. `cd companion; python -m mypy --ignore-missing-imports phrases.py profiles.py llm.py prompts.py engine.py`.
4. Snapshot comparison for every moved key: equal text.
5. `cd companion; python main.py --echo --verbose` starts and `http://127.0.0.1:8765/health` answers `ok`.
6. In game, not verifiable here: order a squadmate, ask a question, and check the reply length.

## Open items

- The plan files `plans\Incomplete-Consolidate-Companion-Text.md` and `plans\Incomplete-Object-Asset-Names.md` are no longer in `plans\`. This plan does not depend on them. Restore them or confirm they are obsolete before the next plan is saved.
- The in-game checks from the earlier consolidation work remain open.
