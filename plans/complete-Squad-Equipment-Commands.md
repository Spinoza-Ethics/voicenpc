# Plan: Squad Equipment Voice Commands (Lasers, Flashlights, Silencers)

Status: code and tests done (steps 1-5). Stays Incomplete until the in-game checklist below passes.

- [x] 1. Companion: equipment `Command` entries and phrases in `companion/commands.py`
- [x] 2. Mod: equipment helpers in `mod/functions/fn_equip.sqf` (new) and `case` entries in `mod/functions/fn_command.sqf`
- [x] 3. Mod: default kit applied to squad units in `mod/functions/fn_init.sqf` (spawned loop)
- [x] 4. Tests: `companion/tests/test_commands.py`, `test_engine_team.py`, `tools/test_mod_config.py` (621 + 75 passing)
- [x] 5. Docs: `README.md` order table, `DEVELOPER-README.md` checklist, `AgentDirectory.md`
- [ ] 6. In-game verification (checklist below)

Deviations from the approach below (made while implementing):
- `compatibleItems` is called with the 1-argument form (`compatibleItems _weapon`), then filtered by classname. The 2-argument `PointerSlot` form is unverified, so it was not used.
- Classname filters: laser = laser, pointer, peq, dbal (`acc_pointer_IR` matches "pointer"); flashlight = flashlight, light; silencer = snds, suppress.
- "Lasers off" / "flashlights off" turn the beam or light off and keep the attachment. "Put away" removes the attachments.
- The default only attaches to an empty rail, so a rail item from the loadout is kept.
- The player's own unit is excluded from the default loop.
- `put away` is an order only as the whole utterance, so "put away your weapon" goes to the AI.
- `VN_kit` is set inside `fn_equip.sqf` ("default", "away" or "manual"), not in `fn_init`.


## Goal

Voice control of attachments for the player's squad, at team or unit scope:

- Lasers are the default. Every squadmate starts with an IR laser on the rail and beams enabled, until the player says put away.
- Flashlights replace the laser on the rail when asked.
- Silencers (muzzle slot) on and off.
- "Put away" removes rail and muzzle attachments and turns the beams off, and stops the default from re-attaching.

## Decisions (resolved)

- **One rail slot.** Lasers and flashlights share `PointerSlot` (index 1 of `primaryWeaponItems` / `handgunItems`). "Flashlights on" removes the laser first. "Lasers on" removes the flashlight first.
- **Default is forced, not assumed.** Most squadmates spawn with no rail or muzzle attachment, so the mod attaches the laser itself. It is not expected to come from the loadout.
- **Default tracked per unit** with `setVariable ["VN_kit", ...]`:
  - unset: the default has not been applied yet.
  - `"default"`: default applied (laser on rail).
  - `"away"`: player said put away. The default is never re-applied to this unit.
  - Any manual command sets `"manual"` (also blocks the default).
- **Apply loop, not one-shot.** A spawned loop in `fn_init.sqf` runs every 5 s over `units group player`. It applies the default to living squadmates with no `VN_kit` flag and a primary or handgun. This also covers squadmates who join later. Skipped while a unit is in a vehicle? (Decision: apply anyway; attachments do not need the unit on foot. Verify in game.)
- **Default covers primary and handgun.** Each weapon gets a laser if it has a compatible `PointerSlot` item. A weapon with none is skipped silently.
- **Silencer default: none.** Silencers are only changed by command.
- **Scope:** per unit like the weapon switch orders. Not group-level. "Watch / lasers on" with no name goes to the team (`_men`, as every team order does).
- **Beam visibility:** AI show IR beams only in AWARE or COMBAT (user's note; not verified here). Put away / on are still applied in SAFE, so the beam appears when behaviour changes.

## Approach

### 1. Companion: `companion/commands.py`

Add `Command` entries (none in `GROUP_LEVEL_ACTIONS`). Phrases must not collide with existing ones ("switch", "fire", "hold fire", "stop").

| action | ack | phrases (initial set) |
|---|---|---|
| `lasers_on` | "Lasers on." | lasers on, laser on, turn on lasers, turn on the lasers, lasers up, IR lasers on |
| `lasers_off` | "Lasers off." | lasers off, laser off, turn off lasers, turn off the lasers, lasers down |
| `lights_on` | "Flashlights on." | flashlights on, flashlight on, lights on, turn on flashlights, turn on the flashlight, weapon lights on |
| `lights_off` | "Flashlights off." | flashlights off, flashlight off, lights off, turn off flashlights, turn off the flashlight |
| `silencers_on` | "Silencers on." | silencers on, silencer on, suppressors on, suppressor on, put on silencers, fit silencers |
| `silencers_off` | "Silencers off." | silencers off, silencer off, suppressors off, take off silencers, remove silencers |
| `put_away_kit` | "Putting it away." | put away, put away lasers, put away lights, put away the lasers, put away silencers, unequip lasers, unequip lights, unequip silencers, take off the lasers |

Constraints:
- No one-word phrases except where a whole utterance is the order. "lights" alone is not an order.
- "put away" alone is a 2-word phrase; check it does not match "put away your weapon" (no such action; should fall to AI).
- Test each phrase against existing collisions: "hold fire", "stop", "fire", "switch to rifle", "move here".

### 2. Mod: equipment helpers and cases

Put the helpers in a new file `mod/functions/fn_equip.sqf` (one function per file; add `class equip {};` to `mod/config.cpp` `CfgFunctions`). Signature: `[unit, mode]` where mode is `"laser" | "light" | "muzzle" | "away"`.

- Weapons: `_primary = primaryWeapon _unit`, `_handgun = handgunWeapon _unit`.
- Rail slot: `_items = primaryWeaponItems _unit` / `handgunItems _unit`, rail = `_items param [1, ""]`.
- Muzzle slot: index 0.
- Candidates: `compatibleItems [_weapon, "PointerSlot"]` (as in the user's reference). **Unverified signature**: the BIS wiki form for `compatibleItems` takes a weapon/item. The first step in-game is to `diag_log` the raw array for a rifle and a pistol before relying on the 2-arg form. Fallback if the form is wrong: `compatibleItems _weapon` then filter by config `ItemInfo` slot type, or by classname.
- Classname filters (from the reference, to verify):
  - laser: `"laser"`, `"peq"`, `"dbal"`
  - flashlight: `"flashlight"`, `"light"` (flashlight matched before laser where both are present)
  - silencer: `"snds"`, `"suppress"` in the classname (verify on the muzzle candidates).
- Attaching: `addPrimaryWeaponItem` / `addHandgunItem` on the unit. Removing: `removePrimaryWeaponItem` / `removeHandgunItem` with the current item. Do not call remove with "".
- Beam control: `enableIRLasers true/false` for lasers; `enableGunLights "ForceOn"/"ForceOff"` for flashlights. Lasers on = `enableIRLasers true`; flashlights on = `enableGunLights "ForceOn"`.
- "away": remove the rail item and the muzzle item on each weapon, `enableIRLasers false`, `enableGunLights "ForceOff"`, `setVariable ["VN_kit", "away"]`.

`fn_command.sqf` cases (stacked labels, each calls `[_x, mode] call VN_fnc_equip` for each unit in `_movers`):
- `case "lasers_on"`, `case "lasers_off"`, `case "lights_on"`, `case "lights_off"`, `case "silencers_on"`, `case "silencers_off"`, `case "put_away_kit"`.
- Set `VN_kit` to `"manual"` on any manual command so the loop does not re-attach.
- If the unit has no primary and no handgun, set the reason: "No weapon." (same pattern as `_switchReason`).

### 3. Mod: default kit loop in `mod/functions/fn_init.sqf`

- Spawned once after `postInit`:
  - `while {true} do { { if (alive _x && {isNil {_x getVariable "VN_kit"}}) then { [_x, "default"] call VN_fnc_equip; _x setVariable ["VN_kit", "default", true]; }; } forEach (units group player); sleep 5; };`
- `"default"` mode = laser on the rail of each weapon that has a compatible laser, plus `enableIRLasers true`. It never attaches flashlights or silencers.
- Units not in the player's group are not touched.

### 4. Tests

- `companion/tests/test_commands.py`: parametrised phrase -> action for each row above; collision cases; "put away your weapon" not an equipment order.
- `tools/test_mod_config.py`: parity runs automatically (all new action ids need a case in `fn_command.sqf`).
- `tools/test_mod_scope.py`: optional check that `fn_init.sqf` contains the default loop and that `fn_equip` writes `VN_kit`.
- `companion/tests/test_engine.py`: "lasers on" to the team yields scope team; "Miller, put away silencers" yields scope unit.
- Run: `cd companion; python -m pytest tests` and `python -m pytest tools` from the project root.

### 5. Docs

- `README.md`: add the equipment phrase list if the file lists orders.
- `DEVELOPER-README.md`: add the checklist below.
- `AgentDirectory.md`: add `fn_equip.sqf` to the mod function list in section 4 (Architecture), and mention the default loop in `fn_init` description.

## Affected files

- `companion/commands.py`
- `companion/tests/test_commands.py`, `companion/tests/test_engine.py`
- `mod/functions/fn_equip.sqf` (new)
- `mod/functions/fn_command.sqf`
- `mod/functions/fn_init.sqf`
- `mod/config.cpp` (`CfgFunctions`: `class equip {};`)
- `tools/test_mod_scope.py` (optional)
- `README.md`, `DEVELOPER-README.md`, `AgentDirectory.md`

## Risks

- **`compatibleItems` signature and classname filters are unverified.** Wrong filters attach the wrong item or nothing. Log the raw arrays first.
- **Attachments not in inventory.** `addPrimaryWeaponItem` may not need the item in the unit's inventory; verify in game.
- **Default loop cost.** Every 5 s over at most a dozen units; the per-unit flag makes it a no-op after the first pass.
- **Units that switch weapons** (switch_weapon) pick up a weapon with no laser. Only the currently held primary and handgun are attached on default; a later weapon is not. Accepted; the player can say "lasers on".
- **AI beams invisible in SAFE.** Lasers can be on and still not visible until behaviour changes.
- **Silencers change weapon noise.** Attaching a silencer mid-fight is allowed; no check.

## Manual in-game checklist (add to DEVELOPER-README.md)

- [ ] A new squadmate with a rifle gets a laser on the rail within 5 s of the mission starting, with no voice command.
- [ ] "Flashlights on" swaps the laser for a flashlight on that unit only when scoped to the unit; "flashlights on" to the team swaps all.
- [ ] "Put away lasers" removes the rail item and turns beams off, and the default does not re-attach after 10 s.
- [ ] "Silencers on" fits a silencer to the rifle; "silencers off" removes it.
- [ ] "Put away" with no weapon: reply says "No weapon." for that unit, others are done.
- [ ] Raw `compatibleItems` output for a rifle and a pistol is logged in the RPT (`diag_log`) and matches the filters.

## Open questions

None. The default-on-spawn behaviour is implemented as the spawned loop above; verify in game.
