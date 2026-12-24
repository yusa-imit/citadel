# citadel — workspace instructions

citadel is the workspace for the nine Zig repos, checked out as submodules in `repos/`. How to work
across them is in `core/KINGDOM.md` ("Working across repos"), which loads through the symlink
`/Users/fn/codespace/CLAUDE.md`. This file covers citadel itself.

## Commands

```
python3 scripts/ws.py setup              after a fresh clone: check out submodules, set git config
python3 scripts/ws.py sync | status      update the repos | one row per repo
python3 scripts/ws.py test --affected    changed repos + consumers built against the change
python3 scripts/ws.py pins | bump <lib>  see | update dependency pins
python3 scripts/ws.py zig <repo> <args>  run the right Zig inside a repo
python3 scripts/tests/test_ws.py         tests for the tool
```

- Commit inside `repos/<repo>` first and push it, then commit the pointer in citadel. `setup` sets
  `push.recurseSubmodules=check`, so git refuses a citadel push that names an unpushed commit.
- Plain `git submodule update` checks out the recorded versions with a detached HEAD. Use it only
  to reproduce a recorded state; `ws.py sync` returns to `main`.
- Build output of failed tests is in `.ws/logs/<repo>.log`.

## Layout

```
repos/<repo>/            the nine Zig repos (git submodules, branch main)
scripts/ws.py            cross-repo tool: sync, status, test, pins, bump
core/KINGDOM.md          the core consciousness (loads everywhere)
core/CONTRACT.md         system-prompt hard rules (appended to every realm session)
core/rules/*.md          kingdom rules; tiger-style.md and zig-0.16.md are path-scoped to Zig
core/fleet-settings.json permissions + hooks for realm sessions (rendered per realm)
protocol/                CYCLE.md · GITHUB.md · DOCS.md · VERSIONING.md
.claude/agents/          planner · architect · zig-developer · test-writer · code-reviewer ·
                         tidy-auditor · migrator · git-manager · ci-cd · kingdom-architect
.claude/skills/          cycle · inbox · plan · implement · stabilize · review · release ·
                         report · migrate-zig · status · integrate · new-realm
realms/<repo>/           REALM.md · STATE.md · memory/ · settings.json · auto-memory/
workflows/               jobs.toml · prompts/ · system/ (source of truth for the cron server)
scripts/kingdom          launcher: kingdom cycle|shell|argv <realm>
scripts/jobs.py          render · export · plan · apply (cron server)
scripts/scaffold.py      new component repo from specs/ + templates/
docs/KINGDOM.md          map · docs/ROADMAP.md cross-repo order
```

## How a realm session is launched (dormant since 2026-12-24)

```
cd /Users/fn/codespace/<realm>
claude -p "/cycle <realm>" --add-dir /Users/fn/codespace/citadel \
  --settings citadel/realms/<realm>/settings.json --strict-mcp-config \
  --append-system-prompt-file citadel/realms/<realm>/system.md \
  --permission-mode bypassPermissions --permission-prompts none --effort high --model sonnet
```

What reaches the session, and how (each channel was probed on 2026-09-06):
- `core/KINGDOM.md` — via the symlink `/Users/fn/codespace/CLAUDE.md` (ancestor CLAUDE.md files
  load; ancestor `.claude/rules` do NOT, even with `--add-dir` + env flags).
- `core/CONTRACT.md` + all `core/rules/*.md` — rendered into `realms/<realm>/system.md` by
  `scripts/jobs.py render` and appended to the system prompt (≈ 38 KB). Re-run `render` after
  editing a rule or the contract; the cron job's `appendSystemPrompt` carries the same text.
- Agents and skills — `--add-dir citadel` (verified in the `system/init` event).
- Guard hooks, `zig fmt` hook, auto-memory dir — `--settings realms/<realm>/settings.json`.
`python3 scripts/jobs.py argv <realm>` is the single source of the flag list; `plan` fails on
drift.

## Operator rules

- Edit the brain here, never in a realm. After editing `core/rules/` or `core/CONTRACT.md`, run
  `python3 scripts/jobs.py render` (system prompts) and `jobs.py apply` (cron copies); KINGDOM.md,
  agents and skills are read live.
- After editing `workflows/`, run `python3 scripts/jobs.py render`, then `plan`. The permission
  surface (`protocol/GITHUB.md` "Grants") changes through a `grant` PR the human merges; the
  citadel cycle applies merged main. In an interactive session, `apply` only when the human
  asked for it in this session.
- Realm memory is written by realm cycles; the citadel cycle only compacts it.
- Foundation repo skeletons come from `templates/repo` (code and docs only, no AI files).
- Never push to `main` of a repo under `repos/`; open a PR in that repo.
