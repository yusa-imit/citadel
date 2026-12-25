---
name: new-realm
description: Bootstrap a new kingdom component repo from citadel specs and templates, register it as a realm, and create its repository and Linear project.
argument-hint: <name>
---

1. `kingdom-architect` confirms layer, consumers, and that no realm already owns this. A repo without a
   first consumer is not started.
2. Write `specs/<name>.PRD.md` and `specs/<name>.json`;
   `python3 scripts/scaffold.py <name> --out <dir>`; `cd <dir>/<name> && zig build test`.
3. After the owner's yes: `gh repo create yusa-imit/<name> --public --source . --push`, then in citadel
   `git submodule add -b main <url> repos/<name>`.
4. `realms/<name>/REALM.md` from `realms/_template/`; add the repo to `zr-repos.toml` and
   `docs/KINGDOM.md`.
5. Create the Linear project with the concept and the first milestone (`/plan <name>`).
