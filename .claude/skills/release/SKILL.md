---
name: release
description: Release a realm after a milestone completes — version bump, CHANGELOG, tag, GitHub release, consumer repins.
argument-hint: <realm> <major|minor|patch>
---

Follow `protocol/VERSIONING.md` in citadel. Abort loudly on any failed gate.
1. Gates: `zig build test` green; CI green on main; known bugs listed in the changelog;
   `git tag -l 'v*' --sort=-v:refname | head -1` < new version; `build.zig.zon` version < new version.
2. PR `chore: release vX.Y.Z`: bump `build.zig.zon`, move `CHANGELOG.md` `[Unreleased]` into
   `## [X.Y.Z] - YYYY-MM-DD`. Merge when green.
3. `git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `git push origin vX.Y.Z`,
   `gh release create vX.Y.Z --title vX.Y.Z --notes-file <changelog section>`.
4. In citadel: `python3 scripts/ws.py sync`, then `python3 scripts/ws.py bump <realm>`. For each
   repinned consumer, adapt the code, test, and open its PR. For each consumer that `bump` skips,
   create one issue in its Linear project, unless one exists, with the API changes from CHANGELOG.
5. In one citadel PR: the moved `repos/*` pointers, `realms/<realm>/REALM.md` and the tag in
   `docs/KINGDOM.md`. In Linear, close the issues that the release finishes and put the release link on
   the milestone.
