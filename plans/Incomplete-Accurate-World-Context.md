# Incomplete — Accurate World Context

Goal: stop the NPC guessing about ownership, sides, weather, terrain, positions, weapons and counts by
making the SITUATION report explicit and complete, and by tightening the trigger slices and prompts.

Steps:
- [x] Rewrite `mod/functions/fn_buildContext.sqf` with:
  - explicit side/faction helpers (no unknown/empty side defaulted to Enemy)
  - per-unit weapon text (squad, player, enemies, civilians, marked, marked area)
  - explicit count lines and truncation notes for ENEMY, SQUAD, CIVILIANS, VEHICLE, MARKED AREA, CASUALTIES
  - vehicle crew/owner/faction/empty/damage/speed details
  - CASUALTIES section for dead men and wrecked vehicles
  - weather additions: date, temperature, humidity, gusts, lightnings, visibility
  - terrain additions: slope, surface, water depth, buildings, named places, nearest road, low ground
  - count note explaining vehicle crews are counted once in the men totals
  - fixed SQF `format` calls to stay within 9 placeholders (the old YOU line used %10-%14)
- [x] Update `companion/voice.toml` trigger words for ownership/side/count/weapon/weather/terrain/casualty questions.
- [x] Update `[prompts]` base_rules and advice_rules to treat count lines as authoritative and use side/faction/unknown wording.
- [x] Add companion and mod contract tests; run pytest (903 + 97 passed) and mypy (clean).
- [x] Fix men being treated as vehicles: `Man` inherits from `AllVehicles`, so MARKED AREA, ENEMY and
      CASUALTIES now check men first / use `_isVehicle` (`LandVehicle`/`Air`/`Ship`). ENEMY counts
      unique contacts (men including crew once + vehicles); MARKED AREA notes how many counted men
      are vehicle crew. `fn_mark.sqf` allows a dead man to be marked again.
- [x] Tighten prompts: counts must come from the count line of the section asked about (around the
      mark = MARKED AREA only; known enemies = ENEMY only), never add/swap totals, use crew counts,
      and do not answer every mark question from the MARKED line alone.
- [ ] Verify in game: new SQF commands (`surfaceNormal`, `surfaceType`, `ambientTemperature`, `humidity`,
      `gusts`, `lightnings`, `faction`, `nearestTerrainObjects` building types, `nearestLocations` types),
      report length/detail caps, and that the new trigger words still route well with real speech.
- [ ] Verify in game: enemy/marked-area counts match the scene (men vs vehicles, crew counted once).

Affected files: `mod/functions/fn_buildContext.sqf`, `mod/functions/fn_mark.sqf`, `companion/voice.toml`,
`companion/tests/test_context_slices.py`, `tools/test_mod_scope.py`, `AgentDirectory.md`, `README.md`.
Risks: SQF has no local test runner; report is capped at 12000 chars and new detail lines may crowd it.
Unverified in game (see AgentDirectory gotcha 10): the new SQF commands and the 9-placeholder `format`
split; if `lightnings`/`gusts`/`humidity`/`ambientTemperature` differ in the game build, weather compile
fails and the report is empty.