# Plan: always read AgentDirectory.md first (root AGENTS.md + fallback skill)

## Goal

Every repo's agent reads its `AgentDirectory.md` before doing any work. Two parts:

1. **Root `AGENTS.md` per repo (the always-on trigger).** A short pointer file that coding agents load automatically at session start.
2. **Global skill `read-agent-directory` (fallback).** Fires by description match in repos where the root file was forgotten.

Neither part contains project-specific content. `AgentDirectory.md` holds the project content.

## Context

- `AgentDirectory.md` at the repo root is a navigation guide. Every repo uses the same section layout; content differs per project.
- Current repo (voicenpc) has no `AGENTS.md`. `AgentDirectory.md` section 1 refers to one that does not exist, so this plan creates it.
- Skills load only when their `description` matches the task. Root `AGENTS.md` is loaded every session.
- Global skills live in `C:\Users\black\.agents\skills\<name>\SKILL.md` with frontmatter (`name`, `description`).
- Unverified: that Kilo loads `AGENTS.md` automatically. Validate in step 5 below before relying on it.

## Decisions

1. **Root `AGENTS.md` content (2-3 lines, copied into every new repo):**
   ```
   Before doing any task in this repo, read AgentDirectory.md at the repo root in full, then follow its routing, commands and gotchas. If it is missing, incomplete or contradicts the code, follow the availability rules in the read-agent-directory skill.
   ```
   No other content. Do not put the directory's material in this file.
2. **Global skill:** `C:\Users\black\.agents\skills\read-agent-directory\SKILL.md`, single file, no scripts.
   - Frontmatter: `name: read-agent-directory`; `description` front-loads the trigger: "Read the repo's AgentDirectory.md before any task in a repo that has one: edits, reviews, questions, commands, planning."
    - Body (20-30 lines): locate `AgentDirectory.md` at the repo root (case-insensitive) and read it whole before any other tool call; use its "where things live" table instead of broad search; use its commands section; obey its contracts and gotchas. Then apply the availability states below.
3. **Availability states (both the skill and the pointer rely on these):**

   | State | Detection | Agent behaviour |
   |---|---|---|
   | Present and complete | File exists and has the section headings (orientation, where things live, commands) | Use it as the primary guide. |
   | Present but partial | File exists but lacks some sections (typical for a new project) | Use the sections it has. Explore normally for anything it lacks. Missing sections are not an error. |
   | Missing | No `AgentDirectory.md` at repo root (new project, or forgotten) | Do not stop or block. Explore normally. Mention once in the final response that the file is missing and where to create it. Do not create it unless asked. |
   | Stale | File contradicts the code (renamed files, changed commands) | Trust the code. Report the mismatch once. Do not edit the file unless asked. |

   A repo with no code yet (empty new project) is "missing" or "partial"; the agent proceeds with the user's request and needs nothing from the file.
4. **Voicenpc `AgentDirectory.md`:** no change in this plan. It already has the section layout.
5. **Out of scope:** writing or updating `AgentDirectory.md` content; a template generator for new repos; enforcing via any config file other than `AGENTS.md`.

## Ordered steps (for the implementing agent)

1. Create `AGENTS.md` at the repo root with the 3-line pointer from decision 1.
2. Create `C:\Users\black\.agents\skills\read-agent-directory\SKILL.md` per decision 2.
3. Run `python -m pytest companion/tests tools dll/tests -q` to confirm nothing else changed (expect 572 passing).
4. Confirm `AGENTS.md` is not ignored by `.gitignore`. Do not commit unless asked.
5. Validate the always-on trigger: start a new session in this repo, ask for a trivial read-only question, and confirm the agent reads `AgentDirectory.md` first (check tool-call order). If the agent does not read it, Kilo does not load `AGENTS.md`; report that, and fall back to the skill alone.
6. Validate the availability states in a temporary folder (delete afterwards):
   - No `AgentDirectory.md`, no `AGENTS.md`: skill appears in the skill list; agent proceeds, mentions the missing file once, creates nothing.
   - `AgentDirectory.md` with only a title line (partial): agent proceeds without error.
   - `AgentDirectory.md` naming a file that does not exist: agent reports the mismatch once and uses the code.

## Risks

- If Kilo does not auto-load `AGENTS.md`, decision 1 does nothing. Step 5 detects this.
- The skill description may not match every task; that is why the root file is primary.
- `AGENTS.md` and `agent.md` are different names. Use `AGENTS.md` only.

## Validation summary

- Step 5 passes: first tool call in a fresh session reads `AgentDirectory.md`.
- Step 6 passes: each availability state (missing, partial, stale) is handled as specified in decision 3, with no blocking and no file creation.
- Test suite still at 572 passing.

## Resolved decisions

- Enforcement: root `AGENTS.md` pointer per repo, plus the global skill as fallback. (User chose the skill-only option at the time; revised to this split on request.)
