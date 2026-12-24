# Documentation placement

Repos contain code and `docs/`; never `CLAUDE.md`, `.claude/` (exceptions need a Linear issue), session
logs, audits, scratch files, release notes in root, generated docs, or vendored tarballs.
`docs/PRD.md` (design), `docs/adr/`, `docs/guides/`, `docs/internals/`, `docs/releases/`.
Plans are in Linear; `docs/plans/` is history and gets no new files. `CONTRIBUTING.md`/`SECURITY.md` under
`.github/`. README must not claim what the code does not do. 100-column markdown.
Full policy: `citadel/protocol/DOCS.md`.
