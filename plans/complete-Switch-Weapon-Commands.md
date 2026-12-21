# Plan: Voice Commands for Switching Weapons

Status: steps 1-4 done (code, tests, docs). Stays Incomplete until the in-game checklist in `DEVELOPER-README.md` passes.

- [x] 1. Companion: four `Command` entries in `companion/commands.py`
- [x] 2. Mod: `switch_*` cases in `mod/functions/fn_command.sqf`
- [x] 3. Tests: `companion/tests/test_commands.py`, `test_engine.py`, `tools/test_mod_scope.py`
- [x] 4. Docs: `README.md`, `DEVELOPER-README.md`
- [ ] 5. In-game verification (manual checklist below)

## Goal

Add squad orders that switch an NPC's weapon by voice:

- "switch weapons" toggles between primary (rifle) and secondary (launcher). Said again, it toggles back.
- "switch to handgun" / "switch to pistol" selects the handgun.
- Several phrasings per action, all going through the existing command table.

## Decisions (resolved)

- **Toggle rule (per unit, decided in SQF from the unit's own current weapon):**
  - holding the primary and a launcher is carried: switch to the launcher.
  - holding anything else (launcher, handgun, nothing): switch to the primary.
- **No-op cases** are reported, not silent: "No launcher." when toggling from the rifle to a unit with no launcher; "No pistol." / "No rifle." for the explicit orders when the unit has none.
- **Scope:** weapon switches are per unit, so they are not group-level. "Miller, switch weapons" goes to Miller (`unit` scope). "Switch weapons" with no name goes to the team, and each unit toggles from its own weapon, so a mixed squad stays mixed rather than being forced into lockstep.
- **Toggle state lives in the game, not in the companion.** The companion sends one action id; SQF reads `currentWeapon`. No state is stored in Python.
- **Problem reporting for team scope:** the "No launcher." / "No pistol." / "No rifle." text is shown only when no unit in the affected group could switch. Otherwise the order is acknowledged.

## Approach

### 1. Companion: `companion/commands.py`

Add four `Command` entries to `COMMANDS` (not group-level, so do not touch `GROUP_LEVEL_ACTIONS`):

| action | ack | phrases (initial set) |
|---|---|---|
| `switch_weapon` | "Switching weapons." | switch weapons, switch weapon, swap weapons, swap weapon, change weapons, change weapon, switch your weapon, switch your weapons |
| `switch_primary` | "Switching to primary." | switch to primary, switch to primary weapon, switch to rifle, switch to your rifle, rifle up, back to rifle |
| `switch_secondary` | "Switching to launcher." | switch to secondary, switch to secondary weapon, switch to launcher, switch to your launcher, launcher up |
| `switch_handgun` | "Switching to pistol." | switch to handgun, switch to handguns, switch to pistol, switch to pistols, switch to your pistol, switch to sidearm, pistols out, draw your pistol |

Constraints to respect:
- `switch to red` is already `team_red`. Keep the new phrases distinct. Exact matches are tried before fuzzy ones, so typos such as "switch to rife" must still land on `switch_primary`, not `team_red` (test this).
- Do not add a bare "rifle" or "pistol" phrase. They are one-word phrases and would match ordinary speech.

### 2. Mod: `mod/functions/fn_command.sqf`

Add cases (the parity test fails if they are missing). Logic, per unit `_x` in `_movers`:
- `_prim = primaryWeapon _x`, `_sec = secondaryWeapon _x`, `_cur = currentWeapon _x`
- toggle target: `if (_cur == _prim && {_prim != ""} && {_sec != ""}) then {_sec} else {_prim}`; the "from rifle with no launcher" case reports "No launcher." when `_cur == _prim` and `_sec == ""`.
- explicit orders: `switch_primary` -> `_prim`, `switch_secondary` -> `_sec`, `switch_handgun` -> `handgunWeapon _x`. An empty target means the unit has no such weapon.
- Apply with `_x selectWeapon _target` only when `_target != ""`.
- Track `_switched` count and the reason for the first failure; set `_problem` only when `_switched == 0`.

Put the shared logic in one local `_switchTo` closure in the file to avoid four copies.

Do not use `_x selectWeapon (primaryWeapon _x)` with an empty string; `selectWeapon ""` has no defined effect.

### 3. Tests

- `companion/tests/test_commands.py`:
  - Parametrised phrase -> action cases for all four actions (including every phrase above).
  - "switch to red" still resolves to `team_red`; "switch to rifle" does not.
  - Typo case: "switch to rife" -> `switch_primary`.
  - `switch_*` actions are not `is_group_level`.
  - Named-unit form: "Miller, switch weapons" routes as `unit` scope (engine test in `test_engine.py` if an existing pattern fits).
- `tools/test_mod_scope.py` (or a new small test in `tools/`): assert `case "switch_weapon"` etc. exist in `fn_command.sqf` and that the handler calls `selectWeapon`. The existing `test_mod_config.py` parity test covers the case presence automatically.
- Run: `cd companion; python -m pytest tests`, `python -m pytest tools` from the project root.

### 4. Docs

- `README.md` (player guide): add the new weapon phrases if the file lists voice orders. It is shipped as `README.txt`.
- `DEVELOPER-README.md`: add the in-game checklist items below.
- `AgentDirectory.md`: no file structure change. Update only if a new file is added (none planned).

## Affected files

- `companion/commands.py`
- `mod/functions/fn_command.sqf`
- `companion/tests/test_commands.py`
- `tools/test_mod_scope.py` (or new test in `tools/`)
- `README.md`, `DEVELOPER-README.md`

## Risks

- Fuzzy matching could pull "switch to ..." utterances from other orders (mitigated by tests above).
- `selectWeapon` timing: the unit may need a moment to swap. The order returns immediately; verify in game that the weapon is actually held after a few seconds.
- A unit mid-animation, in a vehicle, or unconscious may ignore `selectWeapon`. Not handled; verify in game.
- Unverified in game: whether `secondaryWeapon` returns "" for units with no launcher on all factions (the answer to the toggle question relies on it).

## Manual in-game checklist (add to DEVELOPER-README.md)

- [ ] "Switch weapons" with a rifle and launcher carried: the unit holds the launcher; said again, it holds the rifle.
- [ ] "Switch to pistol" / "switch to handgun": the unit holds the handgun.
- [ ] A unit with no launcher hears "No launcher." when toggled from the rifle.
- [ ] "<name>, switch weapons" changes only that unit.
- [ ] "Switch to red" still assigns the team colour.

## Open questions

None. All design questions are resolved above; the remaining risks are verify-in-game items.
