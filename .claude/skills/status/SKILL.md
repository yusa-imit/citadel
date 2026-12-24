---
name: status
description: Show kingdom or realm status — git, CI, open PRs, current milestone and open decisions in Linear.
argument-hint: [realm]
---

If a realm is given: in `repos/<realm>`, `git log -3`, dirty state, `gh run list --limit 3`,
`gh pr list`; in Linear, the project's current milestone with its open issues and the `[결정]` issues
without an answer; the owner's comments on recent PRs that nobody has handled. Otherwise run `python3 scripts/ws.py status` and `python3 scripts/ws.py pins`, and
add for each repo: CI on main, open PRs, current milestone, open decisions. Lead with what waits on the
owner.
