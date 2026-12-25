---
name: implement
description: Implement one Linear issue or bug fix for a realm with TDD, open the PR, merge when green, update the issue.
argument-hint: <realm> <issue id or description>
---

Realm and item from `$ARGUMENTS`. Repo `repos/<realm>` in citadel; other paths are relative to citadel.
Protocol: `protocol/LINEAR.md`. Find the issue in the realm's Linear project and move it to
`In Progress`; if there is none, create it.

1. Branch `feat|fix|refactor|test|docs/<slug>` from fresh `main`.
2. Design note (text): files, public API, error set, assertions to add, limits, tests.
   Interface, on-disk or wire format change → call `architect` (opus) first and add an ADR.
3. Red: `test-writer` (sonnet) writes failing tests from the contract, including negative
   space and every new error variant. Confirm they fail. A bug gets a regression test that fails
   before the fix.
4. Green: `zig-developer` (sonnet) implements the minimum. Tiger Style applies
   (`core/rules/tiger-style.md`).
5. Refactor with tests green. `zig fmt`. Tests: use the realm's `test_command` from `REALM.md`
   when the full suite exceeds 5 minutes (targeted `--test-filter`); CI runs the full suite.
   A library change: `python3 scripts/ws.py test --affected`.
6. `code-reviewer` (sonnet). Fix CRITICAL and WARNING.
7. Update `CHANGELOG.md` `[Unreleased]`.
8. Commit with explicit paths and a message that says why. Push. `gh pr create` with a title
   `<type>: <subject>` and a body that says what changes, why, how it was tested, and the issue id.
   No AI attribution anywhere.
9. `gh pr checks <n> --watch --interval 30`. Green and no `hold` → `gh pr merge <n> --squash
   --delete-branch`, then move the issue to `Done`. Red → fix on the branch; after two failed attempts
   leave the PR open and write on the issue what fails, under `### 작업 기록`.
10. Something durable that the code does not show goes in `realms/<realm>/memory/`, in a citadel PR.
