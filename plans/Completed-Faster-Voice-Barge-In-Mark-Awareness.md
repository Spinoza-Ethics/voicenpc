# Faster Voice, Barge-In And Mark Awareness

## Goal

1. Cut the delay between letting go of the talk key and hearing the reply.
2. Let a new press interrupt a reply still being worked on or spoken, dropping the old talk.
3. Make pressing T on the same mark clear it.
4. Give the NPC context for everything within a large radius around the T mark.

## Approach

- Latency: sentence-chunked Kokoro synthesis with next-chunk lookahead, persistent HTTP connection pool for Gemini, keep chat visible while audio starts earlier.
- Barge-in: an engine generation token drops old workers and queued results on a new press; the mod cancels the old poll loop and allows a new take while one is pending.
- T mark: after picking the target, a press on the same object (or ground point) clears the mark.
- Awareness: `fn_buildContext.sqf` adds `MARKED AREA` lines for men and vehicles near the marked position (`VN_markAwareRadius`); `context_slices.py` sends them with mark/enemy/vehicle/civilian questions, full reports and advice; prompts explain the lines.

## Steps

- [x] Add engine generation cancellation and barge-in tests.
- [x] Update `fn_pttStart.sqf` / `fn_pollReply.sqf` / `fn_init.sqf` for barge-in.
- [x] Add sentence-chunked speech with lookahead in `tts.py` and tests.
- [x] Add keep-alive HTTP connection pool in `llm.py`.
- [x] Add same-spot T toggle in `fn_mark.sqf` and source tests.
- [x] Add marked-area context in `fn_buildContext.sqf`, `fn_init.sqf`, `voice.toml`, `context_slices.py`, tests.
- [x] Run pytest, mypy, tools tests.
- [x] Update README, DEVELOPER-README and AgentDirectory.

## Verification

- Companion: `python -m pytest tests` (875 passed).
- Types: `mypy` (21 files clean).
- Mod/tools: `python -m pytest tools` (86 passed).
- Still needs in-game checks (listed in `DEVELOPER-README.md`): talking over a pending reply or speech, T toggle from far away, and the `MARKED AREA` radius lines around a marked enemy.

## Affected Files

- `companion/engine.py`, `companion/tts.py`, `companion/llm.py`, `companion/context_slices.py`, `companion/voice.toml`
- `companion/tests/test_engine_speech.py`, `companion/tests/test_tts.py`, `companion/tests/test_context_slices.py`, `companion/tests/test_team_colour.py`
- `mod/functions/fn_init.sqf`, `fn_pttStart.sqf`, `fn_pttStop.sqf`, `fn_pollReply.sqf`, `fn_mark.sqf`, `fn_buildContext.sqf`
- `tools/test_mod_scope.py`
- `README.md`, `DEVELOPER-README.md`, `AgentDirectory.md`
