# Plan: fix `VN_fnc_command` compile error and the `fn_pollReply` "_problem undefined" errors

## Root cause (confirmed from the RPT, `Arma3_x64_2026-12-20_18-46-36.rpt`)

1. Load time, lines 593-606:
   `Error Missing ;` at `fn_command.sqf` line 216: `case "team_clear": { { _x unassignTeam; } forEach _movers; };`
   `unassignTeam` is a **unary** command (`unassignTeam _unit`), so the infix form `_x unassignTeam` does not parse. The whole file fails to compile, so `VN_fnc_command` is nil/empty.
2. Run time, every voice command (lines 678-750):
   `Undefined variable in expression: _problem` at `fn_pollReply.sqf` lines 101 and 104.
   `_problem = [...] call VN_fnc_command;` assigns nil (the broken function returns nothing), which leaves `_problem` undefined, so `_problem != ""` errors. Fixing (1) removes the trigger; the guard in step 2 stops any future nil return from spamming errors.

All other `fn_command.sqf` syntax was checked by reading and looks valid (`assignTeam` is a valid binary command, `checkVisibility`, `doWatch`, `moveOut`, etc.).

## Steps

1. `mod/functions/fn_command.sqf` line 216: change to
   `case "team_clear": { { unassignTeam _x; } forEach _movers; };`
2. `mod/functions/fn_pollReply.sqf` line 99: make the result nil-safe:
   ```
   private _res = [_target, _action, _scope, _picked] call VN_fnc_command;
   _problem = if (isNil "_res") then { "" } else { _res };
   ```
   Keeps lines 100-105 unchanged. (If the function ever fails to compile again, the order is silently skipped instead of throwing an error every poll; the RPT still shows the original compile error.)
3. `tools/test_mod_scope.py` line 303: update the asserted string to `case "team_clear": { { unassignTeam _x; } forEach _movers; };`. Add a test that `fn_pollReply.sqf` guards the `VN_fnc_command` result with `isNil`.
4. Docs: `README.md` line 97 and `AgentDirectory.md` line 113 say the `unassignTeam` syntax is unverified; replace with "`unassignTeam _unit` (unary), confirmed from the RPT".
5. Optional cleanup: the temporary `diag_log` lines (`VN command:` in `fn_command.sqf` line 34, `VN mark_clear:` in `fn_markAi.sqf` line 31) can stay until "clear the marks" is verified in game.

## Validation

- `python -m pytest companion/tests tools dll/tests -q`
- `powershell -ExecutionPolicy Bypass -File build.ps1 -SkipTests -NoBump` (repack PBO).
- In game, then check a fresh RPT: no `Error Missing ;` at load, no `_problem` errors; test "hold fire", "follow me", "assign red", "unassign" and "clear the marks".

## Out of scope / unverified

- `assignTeam` locality in multiplayer (unchanged risk from the earlier plan).
