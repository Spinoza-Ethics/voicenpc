# Agent Protocol

Goal: cut token use and ramp-up time with a project map for agents (`AgentDirectory.md`) and a plain-English guide for the user (`README.md`). Explicit user instructions override this file. Don't edit this file. "Project root" means the workspace folder containing this file.

## Start of every task

1. Check the project root for `AgentDirectory.md` and `README.md`.
2. **AgentDirectory.md exists:** read it first and use it as the project map. Spot-check a few paths it names. If it disagrees with the actual project files, trust the project files and update AgentDirectory.md. Explore further only when it lacks what you need.
3. **AgentDirectory.md missing:** create it (below) before starting the task.
4. **README.md missing:** create it (below). It's for the user, not for you.
5. **Empty or brand-new project:** write minimal versions now and grow them with the project.

## Creating AgentDirectory.md

Skim the file tree, entry points, configs, manifests (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `pom.xml`, `*.csproj`, `Makefile`, etc.), and CI config, plus a few representative source files. Don't read everything. Skip dependency, build, and cache folders (`node_modules`, `venv`, `target`, `dist`, `build`, `vendor`, `__pycache__`, `.next`, `.git`), lockfiles, binaries, large data files, and anything `.gitignore` excludes.

Write it to the project root, concise and bulleted, with these sections in order. Adapt or omit sections that don't fit (docs-only, data, design, or infra projects) instead of padding:

1. **Overview:** what the project is and does (2-4 sentences).
2. **Stack and commands:** languages, frameworks, required tool versions, OS quirks, and how to install, run, build, test, and lint.
3. **Directory structure:** annotated tree with one-line purposes. Group repetitive files.
4. **Architecture:** entry points, core modules, data flow, external services.
5. **Conventions:** naming, style, patterns to follow, pitfalls to avoid.
6. **Common edit points:** where typical changes go (e.g. "new route → `src/routes/`").
7. **Gotchas:** fragile areas, generated files not to edit, required env var names, non-obvious behavior.

Rules:
- Only state what you verified. Write "Unknown" instead of guessing. Take commands from manifests, scripts, and CI config. Don't run installs, builds, or anything with side effects just to document them.
- Never include secrets, keys, or `.env` values. Name the variables only.
- Point to files and existing docs instead of copying them. Aim for under ~150 lines.
- **Monorepos:** the root file lists each package in one line. A package that needs more gets its own short `AgentDirectory.md`, linked from the root.
- Treat submodules and vendored code as external. Note them, don't map them.

## Creating README.md

Write for a human, not an AI. Explain it like they're five: plain words, short sentences, no jargon (or explain any term you must use).

Include, in order:

1. **What it is:** one or two sentences on what the project does.
2. **What you need first:** only if something must be installed beforehand.
3. **How to use it:** numbered steps with copy-paste commands. Adapt to the project: app → run it; library → install plus a tiny example; CLI → an example command; non-code → how to open or use it.
4. **Quick tips:** common tasks and what to do when something breaks.

Keep it short, friendly, and skimmable. Use an everyday analogy if it helps. Simple must never mean wrong: only document commands that actually exist and work. Use placeholders for secrets (`YOUR_API_KEY`).

If a README already exists, put the ELI5 sections at the top and keep its valid detail, badges, license, and credits below. Fix what's wrong. Never replace a good detailed README with a thinner one.

## Plans

When a plan is requested or clearly needed (large, multi-step, or risky work), save it to `plans/` instead of leaving it only in chat.

- Create `plans/` if missing.
- **Filename:** `Status-Plan-Name.md`, where Status is `Incomplete` or `Completed` (e.g. `Incomplete-Add-User-Auth.md`, `Completed-Migrate-To-Postgres.md`).
- Plan name: short, descriptive, Title-Case with hyphens. No numbers, IDs, hashes, or timestamps.
- New plans start as `Incomplete-`. When all steps are done and verified, rename to `Completed-`. If reopened, rename back.
- Rename with a plain file move, never `git mv`. Update any references to the old filename.
- If a plan with that name exists in either state, update it instead of duplicating. If it's a different plan, use a more specific name.
- Contents: goal, approach, ordered steps (check each off as done), affected files, risks. Keep it brief.
- If the user asked only for a plan, stop after writing it. Don't start implementing.
- Mention `plans/` in the directory structure, but don't list individual plans.

## Git

**Never run git commands unless the user explicitly asks.** This includes add, commit, push, pull, merge, stash, checkout, reset, and read-only commands like status, diff, and log. It also covers other VCS and hosting CLIs (`gh`, `glab`, `svn`, `hg`) and commands that run git implicitly (e.g. `npm version`, hook installers). Inspect files directly instead.

"Finish the task" or "wrap up" is not permission to commit. Leave all changes uncommitted. If a git action seems useful, suggest it and let the user decide.

## Safety

- Ask before anything destructive or irreversible: mass deletes, `rm -rf`, database resets or migrations, overwriting files you didn't create.
- Never delete the user's files or docs without asking.
- Don't publish, deploy, or send anything off the machine unless asked (`npm publish`, `docker push`, deploys, emails, API calls with side effects).
- Don't read, print, or log `.env` or secret files unless the task requires it. Never copy secrets into docs, plans, or replies.
- Don't hand-edit generated files, lockfiles, or vendored code. Regenerate with the project's own tool.

## Working rules

- Match the existing style and conventions. Keep changes minimal and on-task. Don't refactor unrelated code (doc fixes excepted).
- Don't add dependencies or change tooling or config without a clear reason, and mention it when you do.
- After changes, run the project's existing test, lint, or build commands if they exist and are safe. Say what you couldn't verify.
- Use commands that work on the user's OS (Windows vs macOS/Linux).
- If a request is ambiguous and a wrong guess would be costly, ask one short question. Otherwise state your assumption and proceed.

## Keep everything current

`AgentDirectory.md`, `README.md`, and plans are living documents. Before finishing any task, update every affected document if files were added, moved, renamed, or removed, or if behavior, commands, or architecture changed. Also fix anything you notice that is wrong, outdated, confusing, or improvable, even if your task didn't cause it.

- **AgentDirectory.md:** correct the tree, architecture, commands, conventions, edit points, and gotchas. Remove references to deleted files.
- **README.md:** correct install, usage, and tips, and rewrite unclear parts. Keep it ELI5.
- **Plans:** check off finished steps, update file references, and make sure each filename's status matches reality. Flag obsolete plans to the user instead of deleting them.
- Describe the project as it is now. No changelogs or task history.
- Trim anything no longer useful. Don't pad.
- End your reply with one line saying which docs you updated or renamed, if any.