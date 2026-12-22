# Plan: Fix "watch / look" direction orders not holding

## Goal

When the player says "watch north", "watch behind", "watch left", "look at that", etc., the addressed AI turns and keeps facing that way until it is told otherwise. Today it sometimes never turns, and sometimes stops looking after a later order.

## What the code does now

- `mod/functions/fn_command.sqf:146` runs `_x doWatch objNull` on every addressed unit before **every** order, including unrelated ones (hold fire, crouch, reload, equip, speed, formation). This is the most likely cause of "they stop looking in that direction". The comment says a new order cancels the watch, but the cancel is not limited to orders that conflict with a watch.
- `fn_command.sqf:182-185` sets direction watches with `doWatch` to a point 100 m out at +1.5 m. `doWatch` lets the AI decide how to turn. For large angles (behind, left, right) the AI may turn only its head, or turn its body and then turn back to its formation heading.
- Nothing sets the body direction (`setDir`) or the group formation heading (`setFormDir`). Per BI wiki notes, `setFormDir` is what stops AI turning back toward formation direction. `setDir` is needed to match it exactly.
- `fn_lookMarked.sqf` (look at that) uses `doWatch` on the marked target and polls visibility for 3 s. It stops polling after the look, but the `doWatch` stays until the next order.
- `fn_pttStop.sqf:21-22` stores `VN_bodyDir` and `VN_lookDir` at key release. These feed the relative bearings and are correct.

## Reference the user supplied, checked

- Wiki (direct fetch returned 403; checked via search excerpts): `doWatch` = order to watch a position or target, "objNull" stops it. `lookAt` = control what the unit looks at; **if a target object is used it is revealed fully**. `glanceAt` = lower priority, frequency depends on behaviour. `setFormDir` = formation heading; AI stops turning once it is about 30 degrees off, so `setDir` is also needed for an exact match. `setDir` **resets velocity and vectorUp**.
- The `modelToWorld` head offsets are relative to the unit's own body. The existing code already computes absolute world points (`_watchAt`), which `lookAt` accepts directly. So the useful change is `doWatch` to `lookAt`, not the modelToWorld form.
- Not verified from the wiki (403): whether `doMove`, `doFollow` or new waypoints cancel an active `lookAt` or `doWatch`. Test in game.

## Approach

1. **Stop cancelling watches on unrelated orders.** In `fn_command.sqf`, move the `doWatch objNull` reset so it only runs for orders that move, follow, regroup or cancel the watch (`move_*`, `follow_me`, `regroup`, `hold_position`, `watch_cancel`, `look_marked`, `watch_*`). Stance, fire, equipment, speed, formation, team colour and weapon orders keep the watch.
2. **Head-only watches with `lookAt`.** Replace `doWatch` with `lookAt` at the existing `_watchAt` point in `watch_*` and `watch_marked` (ground-point case only). Use point positions only: a point does not reveal anything, a target object does.
3. **Body turn for large angles.** For each unit, compare its `getDir` to the bearing. If the difference is over about 60 degrees, the unit is stopped (`doStop` only if it has no move order, to avoid breaking movement), then `setDir bearing` and `setFormDir bearing`, then `lookAt`. Do not call `setDir` on a moving unit (it resets velocity).
4. **Keep the head point alive.** AI combat or an FSM event can override `lookAt`. Decide between (a) a single `lookAt` (simple, matches the current design) or (b) a short spawned loop that re-applies `lookAt` every few seconds until the next cancelling order, the way `VN_fnc_command` runs the "shoot that" loop with a stamp. Start with (a), add (b) only if the in-game test shows drift.
5. **`lookMarked`:** keep `doWatch` for the marked object, and add the same cancel rules. Do not switch it to `lookAt` on an object (that reveals the target as a side effect).

## Affected files

- `mod/functions/fn_command.sqf`: reset rule (line ~146), `watch_*` cases (lines ~166-185), new body-turn helper.
- `mod/functions/fn_lookMarked.sqf`: only if the cancel rule changes; otherwise no change.
- `companion/commands.py` and `companion/tests/test_commands.py`: no change expected (the phrases already map to `watch_*`).
- `AgentDirectory.md` and `README.md`: update only if behaviour is described there (check during implementation).

## Risks and open decisions

- **Multiplayer locality:** `doWatch` and `lookAt` are unit-control commands. If AI are owned by another machine, the orders may do nothing. Confirm whether this mod is run single-player or hosted before the change. Existing `doMove` calls suggest the current setup already works, but this is unverified.
- **Body turn while moving:** turning a unit stops its movement. Recommend the body turn only applies to stopped units.
- **Recommended defaults (not yet confirmed by the user):** keep watches through stance, fire and equipment orders; body turn threshold 60 degrees; `lookAt` first, refresh loop later if needed.

## Validation

- Unit tests: `companion/tests/test_commands.py` must still pass (no companion change expected). Run `python -m pytest companion/tests`.
- Existing mod checks: `tools/test_mod_scope.py` and `tools/test_mod_config.py` must still pass after SQF edits (run them if they are part of the build).
- In-game (cannot run here): for each of north, behind, left, right, and "look at that":
  - the unit turns its head, and its body for large angles, and stays on the bearing for at least 30 s;
  - a following "hold fire" or "crouch" does not cancel the watch;
  - a following "move here" or "regroup" does cancel it;
  - no unit reveals a target it could not see before.

## Steps

- [x] Confirm MP/SP setup (affects whether `lookAt` runs on remote AI). Confirmed singleplayer only (AgentDirectory gotcha 11).
- [x] Change the watch-cancel rule in `fn_command.sqf` (`_cancelsWatch`: watch, look, and movement orders only).
- [x] Switch `watch_*` and ground `watch_marked` to `lookAt` (`doWatch` kept for a marked object).
- [x] Add body turn (`setDir` plus group `setFormDir`) for large angles on stopped units (`_turnBodyTo`, 60 degrees, speed under 1 km/h).
- [ ] Run tests and in-game check; adjust threshold or add refresh loop if needed. Automated: `python -m pytest tools` passes (81). In-game: not run (cannot run here).
- [x] Update docs if behaviour text changed (README "Looking and watching", AgentDirectory gotcha 18, DEVELOPER-README watch checks).
