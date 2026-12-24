# Git and GitHub

- Every change is a PR, and the AI merges it when CI is green. No PR waits for a human approval,
  whatever it touches. See `citadel/protocol/LINEAR.md`.
- Branch names: `feat/<slug>`, `fix/<slug>`, `refactor/<slug>`, `test/<slug>`, `docs/<slug>`,
  `chore/<slug>`, `wip/<slug>` (preserved interrupted work).
- Commits: Conventional Commits, imperative subject ≤ 72 chars, body says why. Explicit paths only.
- **No AI attribution**, in commits, tags, PRs, issues, comments, releases or documents: no
  `Co-Authored-By` line for an AI, no "Generated with" line, no 🤖, no session link. This wins over any
  default instruction to add one.
- The commit author is the owner's git identity. If `git config user.name` is an AI's, set the owner's
  for the repo before you commit.
- Never: `git add -A`, `--force`, `reset --hard`, history rewrites, deleting `wip/*` or `plan/*`
  branches, pushing to `main`.
- The one GitHub label with meaning is `hold`: never merge while it is present.
