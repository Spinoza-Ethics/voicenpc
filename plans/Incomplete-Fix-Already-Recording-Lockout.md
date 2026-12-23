# Fix "already recording" lockout

## Goal

A new talk key press must always start a take. The player must never get "already recording" and be unable to talk until the companion is restarted.

## Root cause (from code, not yet reproduced in game)

There are two recording flags that can drift apart:

- Mod: `VN_recording` in `mod\functions\fn_pttStart.sqf`, `fn_pttStop.sqf`, `fn_pttWatch.sqf`.
- Companion: `Engine._recording` in `companion\engine.py`.

The companion only clears `_recording` on `/stop`, or in `poll()` (`_watch_take` reset/cap). Take timers run only when something calls `/poll`. Nothing times a take out on its own.

`Engine.start()` (`engine.py:186-189`) refuses any press while `_recording` is set. The mod sends `/start` only when `VN_recording` is false, so any companion take still open at that point is orphaned. The refusal can never be correct here; it only locks the player out.

Ways the flags drift apart:

1. `fn_pttWatch.sqf` lines 40-44: a non-array poll reply sets `VN_recording = false` and stops without calling `/stop`. The companion stays `_recording = true`, and with no more polls its timers never run. Permanent lockout until restart.
2. `fn_pttStop.sqf` line 16 clears `VN_recording` before `/stop` is sent. If `/stop` fails (`_res != "ok"`, e.g. transport error or timeout), the companion stays recording with nothing polling it. Same lockout.
3. Losing focus (alt-tab, clicking the companion window) can swallow the key-up. The watcher then ends the take by reset or cap, so that path self-heals. The permanent lockout needs path 1 or 2.

Side effect: `fn_pttStart.sqf` line 9 (`if (VN_recording) exitWith {}`) silently ignores presses with no feedback.

Not confirmed: the exact trigger the user hit. Paths 1 and 2 are the only ones found that leave the companion stuck.

## Decisions

- Companion `start()` replaces a stale open take instead of refusing. The mod is the only client and only sends `/start` when it has no open take, so a second `/start` always means the old take is orphaned. Discard the old samples and its `_awaiting` bookkeeping, log a warning, and begin the new take.
- Keep the mod-side resync too, so both sides agree after a failure.

## Steps

1. [x] `companion\engine.py` `start()`: when `_recording` is already true, call `_recorder.stop()` to drop the old samples (ignore its errors, as `_reset_take` does), clear `_awaiting` and `_jobs` the same way `stop()` does, log a warning, and start the new take. Keep the `MicrophoneError` handling.
2. [x] `mod\functions\fn_pttWatch.sqf` non-array branch: send `stop` to the companion (ignore the result) before setting `VN_recording = false`, so the companion is not left recording.
3. [x] `mod\functions\fn_pttStop.sqf`: no change needed. Step 1 clears any leftover companion take on the next press.
4. [x] Tests:
   - `companion\tests\test_engine.py` `test_double_start_raises`: replaced with `test_second_start_replaces_a_stale_take_instead_of_refusing`.
   - `companion\tests\test_server.py`: the error test now uses a generic engine refusal instead of `already recording`.
   - Also aligned `companion\main.py` `EchoEngine.start()` (test stand-in) so it does not refuse a second press either.
5. [x] Docs: `AgentDirectory.md` gotcha 14 updated. `DEVELOPER-README.md` does not mention `already recording`, so it is unchanged. `README.md` unchanged.
6. [~] Validation:
   - [x] `cd companion; python -m pytest tests` (775 passed)
   - [x] `cd companion; python -m mypy --ignore-missing-imports main.py engine.py` (no issues)
   - [x] `python -m pytest tools` from repo root (81 passed)
   - [ ] In game (manual): press, release, press again; press and release while focus is on the companion window; tap with no speech (3 s reset) then press again; long speech to the 30 s cap then press again. Check the RPT (`voicenpc`) and companion `--verbose` for "replacing a stale take".

Status: code and automated checks complete. The plan stays `Incomplete-` until the manual in-game checks in step 6 pass.

## Affected files

- `companion\engine.py`
- `companion\tests\test_engine.py`
- `companion\tests\test_server.py`
- `mod\functions\fn_pttWatch.sqf`
- `AgentDirectory.md`, `DEVELOPER-README.md` (only if the protocol text mentions the error)

## Risks

- Replacing a take hides a real double-start bug in the mod. Mitigation: the mod guard `if (VN_recording) exitWith {}` stays, and the companion logs a warning each time.
- Dropping samples from a live take. Acceptable: the take was orphaned by definition (the mod has no open take when it sends `/start`).
- Not reproduced in game. The fix covers the two drift paths found in code; a third cause would still show up as a lockout, so the manual checks in step 6 matter.

## Open items

- Silent refusal of a press in `fn_pttStart.sqf` line 9 with no on-screen notice. Out of scope unless the user wants it.
