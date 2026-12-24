---
name: status
description: Show kingdom or realm status — git, CI, open PRs/issues, plan and milestone state, cron jobs, migration progress.
argument-hint: [realm]
---

If a realm is given: repo git log -3, dirty state, `gh run list --limit 3`, `gh pr list`,
`gh issue list`, current plan (`ls docs/plans`), open milestone issue, `STATE.md` headline,
`memory/context.md` last block. Otherwise run `python3 scripts/ws.py status` and
`python3 scripts/ws.py pins`, and add CI, open plan PR and milestone for each repo.
