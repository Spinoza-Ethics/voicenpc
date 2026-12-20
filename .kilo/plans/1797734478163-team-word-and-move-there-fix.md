# Plan: "team" anywhere, team chat label, and "move there" to the mark

Source: `.kilo/plans/Agentguide.md` (navigation guide, read first). No source changed by this plan.

## Goal

1. A team word (`team`, `squad`, `everyone`, `everybody`, `guys`, `all of you`) counts as a team address anywhere in the utterance, not only at the start or end.
2. When the player addresses the team, chat shows `Team: ...` instead of an individual squadmate's name, for team conversation and team orders.
3. "move there" / "go there" walks the squad to the T-key mark. With no mark it reports "Nothing is marked." and does not move anyone.

## Root causes

- **Move:** `companion/commands.py:38` maps "move there" and "go there" to `move_here`. `mod/functions/fn_command.sqf:59` runs `move_here` on `VN_aimPos`, the screen-centre point captured at key release (`mod/functions/fn_pttStop.sqf:18`). The T-key mark (`VN_marked`) is never used for "there".
- **Team position:** `companion/address.py:_team_phrase` checks only the first word (after fillers) or the last words. A mid-sentence "team" is ignored.
- **Team label:** team replies and team orders carry each speaker's name in `Result.unit`, and `fn_pollReply.sqf` shows that name. Team replies have `scope ""`, so the mod cannot tell them apart.

## Decisions (resolved)

- "there" = mark only. "here" stays on the aim point.
- Team words count anywhere. A possessive such as "team's" is one token in `roster._WORD` (`team's` is not `team`), so "my team's gear" stays ordinary speech without a special rule. Existing test `test_team_word_inside_a_sentence_does_not_address_the_team` is changed accordingly.
- Team label applies to every team-scoped result: team replies, team orders, and their acknowledgements. `Result.unit` keeps the real name, so context and history are unchanged.
- "squad" and "team" are equivalent team keywords. "squad" is already in `TEAM_PHRASES` (`address.py:32`) but is currently honoured only at the start or end. It gets the same anywhere rule as "team", and both produce the "Team" label. "squad follow me", "follow me squad" and "tell the squad to crouch" must all address the team. Add a test for each.

## Ordered tasks

1. **`companion/address.py`**
   - `_team_phrase`: scan every word position for each phrase in `TEAM_PHRASES` (longest first). Remove the start/end logic and `FILLERS` if nothing else uses them.
   - Update the module docstring, item 3.
2. **`companion/tests/test_address.py`**
    - Lines 44-46: keep the list, and add mid-sentence cases such as "tell everyone to crouch", "the team, follow me", "tell the squad to crouch" and "squad hold fire".
   - Lines 55-57: "my team's gear is ready" stays `KIND_NONE`. Change "tell everyone to crouch" to `KIND_TEAM`.
   - Keep the name > unit > team precedence test.
3. **`companion/commands.py`**
   - Move `"move there"` and `"go there"` from `move_here` to `move_marked`. `move_here` keeps `"move here"`, `"go here"`.
4. **`companion/tests/test_commands.py`**
   - Lines 21-22: "move there" expects `move_marked`, and "move here" expects `move_here`. Add "go there" to the `move_marked` cases.
5. **`mod/functions/fn_command.sqf`**
   - No logic change. `move_marked` already reports "Nothing is marked." when there is no mark. Verify this by reading the case only.
6. **`companion/engine.py`**
   - In `_answer`, when `team` is true, return the Result with `scope=SCOPE_TEAM`. Keep `unit` as the speaker's name.
   - `_team_order` already uses `SCOPE_TEAM`.
7. **`mod/functions/fn_pollReply.sqf`**
   - After `_who` is computed: `if (_scope == "team") then { _who = "Team"; };`
   - Update the header comment (lines 5-7 and 17) to say team results show as "Team".
8. **`companion/tests/test_engine_team.py`**
   - Assert `scope == "team"` on team-talk replies. Team-talk `unit` names are unchanged.
9. **`tools/test_mod_scope.py`**
   - Add a contract check: `fn_pollReply.sqf` sets `_who = "Team"` when `_scope == "team"`.
   - Add a check that `commands.py` maps "move there" to `move_marked`, if this is not already covered.
10. **`README.md`**
    - Line 143: team words anywhere; team results show as "Team".
    - Protocol table: `scope` is `"team"` for team replies as well as orders.
    - In-game checklist: add "mark a unit, say 'go there'; squad walks to the mark" and "say 'team' mid-sentence; chat shows Team".

## Validation

- `python -m pytest companion/tests tools dll/tests -q` passes (baseline 316).
- `cd companion; python -m mypy --ignore-missing-imports .` is clean.
- `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests -NoBump` packs.
- In-game, not testable here (SQF cannot run):
  - T-mark a man and a vehicle; say "go there": squad walks to it. Vehicles are approached 5 m short.
  - With no mark, say "go there": chat shows "Nothing is marked."
  - Say "move here": squad goes to the aim point, as before.
  - Say "tell everyone to crouch" and "hey team, hold fire": chat shows "Team: ..." and the squad obeys.
  - Say "unit 2 team hold": unit 2 only.

## Risks and notes

- "move here" still uses `screenToWorld [0.5,0.5]` (fn_pttStop.sqf:18). This is unverified in-game and is out of scope. Fix it separately only if testing shows it misplaces.
- Anywhere-team matching makes a sentence such as "the guys in the truck, hold fire" a team order. Accepted by the user.
- `VERSION` is modified in the working tree. Do not stage it.
- Stage only the files listed above.
