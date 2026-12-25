# citadel 🏰

> The workspace of the Zig kingdom. Nine Zig repos live here as git submodules under `repos/`, with
> the tooling and rules to develop them together. Each repo still builds and ships on its own.

```
SERVICES     silica · zoltraak
TOOLING      zr
LIBRARIES    sailor · zuda
FOUNDATION   sigil · sirocco · strata · synod
```

Map and graph: [docs/KINGDOM.md](docs/KINGDOM.md)

## Start

```bash
git clone https://github.com/yusa-imit/citadel && cd citadel
python3 scripts/ws.py setup             # check out the nine repos on main
python3 scripts/ws.py status            # one row per repo
python3 scripts/ws.py test --affected   # test what changed, and what depends on it
python3 scripts/ws.py pins              # which repo pins which library version
```

A citadel commit records one commit of every repo: a set of versions that work together.

## Harness

Sessions are opened by hand in this directory; nothing runs on a schedule.

- `core/KINGDOM.md` is symlinked to `/Users/fn/codespace/CLAUDE.md`, so every Claude Code session under
  that directory loads it. `.claude/` adds rules, agents, skills and hooks to a session opened here.
- Roadmaps, bugs and decisions are in Linear, one project per repo
  ([protocol/LINEAR.md](protocol/LINEAR.md)). The AI merges its own PRs when CI is green; the `hold`
  label stops a merge.
- Repos contain no AI files ([protocol/DOCS.md](protocol/DOCS.md)); what a session needs to know about a
  repo lives in `realms/<repo>/` (REALM.md, STATE.md, memory/).
- Engineering law: Tiger Style adapted for libraries (`core/rules/tiger-style.md`); Zig 0.17.1
  kingdom-wide (`core/rules/zig.md`).

## License

MIT
