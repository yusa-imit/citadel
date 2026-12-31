# citadel — workspace instructions

citadel is the workspace for the nine Zig repos, checked out as submodules in `repos/`, and the harness
they share. How to work across them is in `core/KINGDOM.md` ("Working across repos"), which loads
through the symlink `/Users/fn/codespace/CLAUDE.md`. This file covers citadel itself.

## Commands

```
python3 scripts/ws.py setup              after a fresh clone: check out submodules, set git config
python3 scripts/ws.py sync | status      update the repos | one row per repo
python3 scripts/ws.py test --affected    changed repos + consumers built against the change
python3 scripts/ws.py pins | bump <lib>  see | update dependency pins
python3 scripts/ws.py tidy               the rules of tiger-style.md, over what the repos changed
python3 scripts/ws.py zig <repo> <args>  run the right Zig inside a repo
python3 -m unittest discover -s scripts/tests    tests for the tool and the hooks
```

- Commit inside `repos/<repo>` first and push it, then commit the pointer in citadel. `setup` sets
  `push.recurseSubmodules=check`, so git refuses a citadel push that names an unpushed commit.
- Plain `git submodule update` checks out the recorded versions with a detached HEAD. Use it only
  to reproduce a recorded state; `ws.py sync` returns to `main`.
- Build output of failed tests is in `.ws/logs/<repo>.log`.

## Layout

```
repos/<repo>/            the nine Zig repos (git submodules, branch main)
core/KINGDOM.md          the core instructions (loads in every session under codespace/)
core/rules/*.md          kingdom rules, linked as .claude/rules; tiger-style.md and zig.md load
                         when a Zig file is touched
protocol/                LINEAR.md · DOCS.md · VERSIONING.md
.claude/settings.json    permissions, hooks, attribution off
.claude/agents/          planner · architect · zig-developer · test-writer · code-reviewer ·
                         tidy-auditor · migrator · git-manager · ci-cd · kingdom-architect
.claude/skills/          plan · implement · stabilize · review · release · migrate-zig ·
                         status · integrate · new-realm
realms/<repo>/           REALM.md · STATE.md · memory/ (what the code does not show)
scripts/ws.py            cross-repo tool: sync, status, test, tidy, pins, bump
scripts/tidy.zig         the checker behind `ws.py tidy`; the CI of each repo runs it from here
scripts/hooks/           guard_bash.py (before Bash) · zig_fmt.py (after an edit)
scripts/scaffold.py      new component repo from specs/ + templates/
docs/KINGDOM.md          map; the roadmap is in Linear (protocol/LINEAR.md)
```

## What a session loads

| Session opened in | Gets |
|---|---|
| `citadel/` | Everything: KINGDOM.md, this file, rules, agents, skills, hooks, settings |
| `citadel/repos/<repo>/` | KINGDOM.md and this file only. Rules, hooks and skills do not cross a repo boundary |

So open sessions in `citadel/`. Nothing runs on a schedule: no job, no launcher, no session without the
owner.

## Rules for citadel

- Edit the harness here, never in a repo under `repos/`.
- A change to `scripts/` comes with a test in `scripts/tests/`. citadel has no CI, so run them before a
  merge.
- Foundation repo skeletons come from `templates/repo` (code and docs only, no AI files).
- Never push to `main`, here or in a repo under `repos/`; open a PR.
