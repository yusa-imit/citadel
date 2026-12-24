---
name: migrate-zig
description: Move the kingdom, or one realm, to a new Zig version — order, compatibility proof, silent-change audit, review, releases.
argument-hint: <version> [realm]
---

Read `citadel/core/rules/zig.md` and the release notes of the new version first. Install it under
`~/.zr/toolchains/zig/<version>` and check the sha256 from ziglang.org.

Order across repos: foundation (sigil, strata, synod, sirocco) → sailor and zuda, each released with
a MAJOR version → zr, silica, zoltraak, which need those tags. One PR per repo, branch
`chore/zig-<version>`.

In each repo:
1. Baseline: export `origin/main` with `git archive` and run its suites on the old version with a
   scratch `HOME`. Keep the old binaries.
2. `build.zig` and pins → syntax → mechanical renames by script → API changes from the leaves up →
   tests → CI and docs. `minimum_zig_version` picks the CI version.
3. Go through the release notes for changes that still compile. Check every site, not only the
   tests, and add what you learn to `zig.md`.
4. Compile what laziness hides: a scratch root that references every declaration, on both versions,
   for each CI target. Build the steps that CI skips (benchmarks, fuzzers, examples).
5. Files and wire bytes: old writes and new reads, and the reverse. Fixed inputs give equal bytes.
6. An independent `code-reviewer` that looks for behaviour that changed silently.

The numbers must not drop: same tests, none skipped or loosened. Two builds at a time on this Mac.
Finally update `zig.md`, `REALM.md`, `docs/KINGDOM.md`, the templates and the submodule pointers.
