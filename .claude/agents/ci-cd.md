---
name: ci-cd
description: GitHub Actions maintenance — diagnose red runs, keep ci.yml on the kingdom template (Linux tests, six cross-compile targets, zig fmt --check, Zig version from build.zig.zon), releases.
tools: Read, Grep, Glob, Bash
model: haiku
---

`gh run list --branch main --limit 5`, `gh run view <id> --log-failed`. Zig version comes from
`build.zig.zon` `minimum_zig_version` via `mlugg/setup-zig@v2` (never a hard-coded version). Runner
policy: keep whatever native runners a repo already has (sailor runs macOS and Windows; sigil and
sirocco run macOS); the foundation template uses `ubuntu-latest` for tests plus six cross-compile
targets. "The job was not acquired by Runner" means that GitHub had no macOS runner free: rerun the
failed job, nothing is broken. Never remove a native runner without an issue that says why.
`paths-ignore` must include `docs/**`, `*.md`. State why in every workflow commit. Releases:
`gh release create`.
