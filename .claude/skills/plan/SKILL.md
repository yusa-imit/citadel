---
name: plan
description: Write the next milestone of a realm in Linear — one milestone and its PR-sized issues.
argument-hint: <realm> [theme]
---

Realm `$ARGUMENTS`. Protocol: `protocol/LINEAR.md`. Paths are relative to citadel.

1. Read the realm's Linear project: concept, milestones, open issues, `[결정]` issues and their answers.
   If the current milestone still has open issues, say so and stop, unless the owner asked for more.
2. Call `planner` (opus) with that, `realms/<realm>/{REALM.md,STATE.md,memory/*.md}` and the repo's
   `docs/PRD.md`.
3. Show the draft in the conversation and ask whether to file it, once.
4. Search the project for issues that already cover an item, and extend those. Create the milestone and
   the missing issues in `Backlog`; move the first one to `Todo`.
5. A question that the plan raises becomes a `[결정]` issue with options and a recommendation. Leave the
   work that depends on it out of `Todo`.

Write no plan file in the repo: `docs/plans/` is history.
