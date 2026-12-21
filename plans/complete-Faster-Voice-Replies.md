# Faster, More Accurate Voice Replies

## Goal

- Cut press-to-reply time (key release to reply in chat).
- Improve recognition accuracy with the existing `base.en` model.
- Stop a hold that catches nothing: after 3 s with no speech, the take resets so the player can talk again.
- Squad orders keep skipping the AI call. Assumption: "commands are slow" means the same press-to-reply delay.

## Decisions (from interview)

| Topic | Decision |
|---|---|
| 3 s rule | Timer starts on key press. No speech detected within 3 s: discard the take, release the mic, reset. |
| Speech detection | Loudness threshold vs a noise floor calibrated from the first ~0.3 s. No new dependency. |
| After speech starts | Record until key release, hard cap 30 s. At the cap the take is processed, not discarded. |
| Reset feedback | Shown while still holding: "Didn't catch that. Press and speak again." Mod stops listening; player releases and presses again. |
| Whisper model | Keep `base.en`. Improve accuracy by tuning decoding and passing the squad prompt. |
| NPC background | Remove the Gemini profile call. Use `fallback_profile(role)`. |
| Mic stream | Open once at companion start and keep it open. A press only starts buffering. |
| Startup delay | Not in scope. The complaint is press-to-reply. |

## Approach

1. **Remove the profile round trip.** `engine._profile_for` no longer calls `llm.make_profile`; it returns `fallback_profile(role)`. Keep `ProfileStore` and `make_profile` code only if still referenced by tests, otherwise delete. Known trade-off: every soldier (and every civilian) gets the same background text.
2. **Use the squad prompt.** `engine._pipeline` calls `transcribe(samples)` with no prompt, so `transcript_fix.whisper_prompt()` is never used. Pass it through `Transcriber.transcribe(samples, prompt=...)`.
3. **Tune decoding.** In `stt.py`, use beam search (beam size about 5) instead of greedy. Verify the installed pywhispercpp version's `transcribe` signature before writing the call.
4. **Persistent mic and speech detection (`audio.py`).** Open the `InputStream` once and keep it alive. Each callback computes block RMS. While armed, a press starts buffering; the first block over threshold marks speech start. Threshold = noise floor * margin, with a minimum absolute floor.
5. **Timers in the engine (`engine.py`).** Use the injected clock.
   - No speech by `speech_wait_s` (3 s): discard buffer, set recording off, emit a result with status `empty` and text "Didn't catch that. Press and speak again."
   - Speech started and elapsed reaches `max_hold_s` (30 s): stop capture and process the take as a normal stop.
   - A later `/stop` after an auto-reset returns `ok` as a no-op.
6. **Mod watcher (`fn_pttStart.sqf`).** After `/start` succeeds, spawn a loop that polls `/poll` every ~0.25 s while `VN_recording` is true. On a result with status `empty` from the timeout, show it and set `VN_recording = false`. If the cap fires, hand off to `VN_fnc_pollReply` so the reply is shown. Use a separate flag from `VN_polling`.
7. **Faster poll (`fn_pollReply.sqf`).** Change `sleep 0.5` to about 0.15 s.
8. **Gemini latency (`llm.py`).** Check whether the model accepts `generationConfig.thinkingConfig` with a zero budget. If it does, set it to cut reasoning time. Otherwise leave as is.
9. **Config (`config.py`, `main.py` TEMPLATE, `config.example.json`).** Add `speech_wait_s` (3), `max_hold_s` (30), and optional `silence_margin_db`. Validate ranges in `parse_config`.

## Affected files

- `companion/audio.py`: persistent stream, RMS speech onset, buffer control. New `companion/tests/test_audio.py`.
- `companion/engine.py`: skip profile call, pass prompt, reset and cap timers.
- `companion/stt.py`: prompt and beam search. Tests in `test_stt.py`.
- `companion/config.py`, `companion/main.py`, `companion/config.example.json`: new settings.
- `companion/llm.py`: optional thinking config (only after verification).
- `companion/server.py`: no protocol change (reset reuses `empty`).
- `mod/functions/fn_pttStart.sqf`: watcher loop.
- `mod/functions/fn_pollReply.sqf`: poll interval.
- `mod/functions/fn_pttStop.sqf`: no change expected; it already exits when not recording.
- `mod/config.cpp`: add any new SQF function (`VN_fnc_<name>`) to `CfgFunctions`.
- Tests: `companion/tests/test_engine.py` (fake clock for 3 s reset, 30 s cap, no-op stop after reset, no profile call); `companion/tests/test_stt.py` (prompt passed).
- Docs: `README.md` (player-facing: 3 s reset, 30 s cap); `DEVELOPER-README.md` (checklist); `AgentDirectory.md` (gotchas and architecture); `config.example.json`.

## Risks

- **Loudness false triggers or misses** in noisy Arma audio. Mitigation: calibrate noise floor, tune margin with `--verbose` logs, cover with unit tests using synthetic blocks.
- **Beam search may cost time** on slow CPUs and cancel the speed gain. Mitigation: measure before and after with the existing `speech`/`AI` timing log; fall back to greedy if slower.
- **Initial prompt can leak** into transcripts (whisper sometimes repeats the prompt on silence). Mitigation: the existing `strip_non_speech` plus a test with silent input.
- **Keeping the mic open** means Windows shows mic in use while the companion runs. Player-visible; document it.
- **Mod watcher races**: the watcher, `pttStart`, `pttStop`, and `pollReply` all touch `VN_*` globals. Use separate flags and verify in game.
- **In-game behaviour is not testable here** (Arma 3 not run). Per AgentDirectory gotcha 10, mark it "verify in game".

## Validation

1. `cd companion; python -m pytest tests`
2. `cd companion; python -m mypy --ignore-missing-imports <modules>` (module list in `DEVELOPER-README.md`)
3. `python -m pytest tools` (checks new SQF functions are in `config.cpp`)
4. Timing: record `speech` and `AI` log times for ~10 identical phrases before and after. Expect the first-talk-per-unit delay to drop by one Gemini round trip.
5. Manual checklist (DEVELOPER-README): silent hold shows reset after 3 s; speaking then releasing gets a reply; 30 s hold gets processed; key release after reset does nothing; alt-tab during hold does not leave the mic on.

## Steps

- [x] 1. Remove profile LLM call from `engine._profile_for`; use fallback.
- [x] 2. Pass `whisper_prompt` through `Transcriber.transcribe`.
- [x] 3. Beam search in `stt.py` (verify API first).
- [x] 4. Persistent stream and RMS onset in `audio.py`.
- [x] 5. Reset (3 s) and cap (30 s) in `engine.py`.
- [x] 6. Config fields and validation.
- [x] 7. Mod watcher in `fn_pttStart.sqf` and `config.cpp`.
- [x] 8. Poll interval in `fn_pollReply.sqf`.
- [x] 9. Verify Gemini thinking config; apply only if supported. Checked Google's thinking docs: `gemini-3.5-flash-lite` is already minimal-by-default and the zero budget field is not documented for it. Not applied.
- [x] 10. Tests and mypy pass.
- [ ] 11. Timing comparison and in-game checklist. Not run: no Arma 3 or timing harness in this environment.
- [x] 12. Update `README.md`, `DEVELOPER-README.md`, `AgentDirectory.md`, `config.example.json`.

## Notes from implementation

- `profiles.py` and `llm.make_profile` are kept because tests still cover them. The talk path no longer calls them. Delete both in a follow-up if no other use appears.
- Cap handling: the engine flags `cap` on poll and the mod runs its normal stop. The engine does not end a capped take itself, because it has no situation report until the mod sends one.
- Beam search: `Model(params_sampling_strategy=1, beam_search={"beam_size": 5})`. The installed pywhispercpp 1.5.1 accepts this. Its speed was not measured (step 11).

## Open items

- Exact RMS margin and floor values need tuning on the player's own mic and room (defaults chosen during implementation).
- The model choice is `base.en`. If accuracy is still poor after tuning, a larger model is a separate decision.
