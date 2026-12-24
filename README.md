# citadel 🏰

> The workspace of the Zig kingdom. Nine Zig repos live here as git submodules under `repos/`, with
> the tooling and rules to develop them together. Each repo still builds and ships on its own.

```
SERVICES     silica · zoltraak
TOOLING      zr
LIBRARIES    sailor · zuda
FOUNDATION   sigil · sirocco · strata · synod
```

Map and graph: [docs/KINGDOM.md](docs/KINGDOM.md) · cross-repo order: [docs/ROADMAP.md](docs/ROADMAP.md)

## Start

```bash
git clone https://github.com/yusa-imit/citadel && cd citadel
python3 scripts/ws.py setup             # check out the nine repos on main
python3 scripts/ws.py status            # one row per repo
python3 scripts/ws.py test --affected   # test what changed, and what depends on it
python3 scripts/ws.py pins              # which repo pins which library version
```

A citadel commit records one commit of every repo: a set of versions that work together.

## Unattended cycles (paused since 2026-12-24)


- `core/KINGDOM.md` is symlinked to `/Users/fn/codespace/CLAUDE.md`, so every Claude Code session
  in any kingdom repo loads it. `core/CONTRACT.md` and `core/rules/` are rendered into each realm's
  system prompt (`realms/<realm>/system.md`) because rules do not cross repo boundaries.
- A realm session is `cd <repo> && claude -p "/cycle <repo>" --add-dir citadel …`
  (`scripts/kingdom cycle <repo> -p`). The `/cycle` skill runs preflight → inbox → plan or
  implement or stabilize → report ([protocol/CYCLE.md](protocol/CYCLE.md)).
- The AI merges its own PRs when CI is green; nothing waits for an approval. The human steers
  through issues (`bug`, `directive`, `question`), PR comments, and the `hold` label
  ([protocol/GITHUB.md](protocol/GITHUB.md)).
- Repos contain no AI files ([protocol/DOCS.md](protocol/DOCS.md)); realm-specific knowledge lives
  in `realms/<repo>/` (REALM.md, STATE.md, memory/).
- Engineering law: Tiger Style adapted for libraries (`core/rules/tiger-style.md`); Zig 0.16
  kingdom-wide (`core/rules/zig-0.16.md`).

### Commands

```bash
scripts/kingdom shell silica            # interactive session in silica with the brain attached
scripts/kingdom cycle sigil -p          # run one unattended cycle now
python3 scripts/jobs.py plan            # drift between workflows/ and the cron server
python3 scripts/jobs.py apply           # push job definitions (asks first)
```

## License

MIT
