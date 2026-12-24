# Versioning

- Semantic versioning. Versions only go up. Check `build.zig.zon` and the latest `git tag`
  before every bump; a lower or skipped version is a stop.
- Release requires: `zig build test` green on all CI targets, `CHANGELOG.md` section written,
  `build.zig.zon` bumped in the same PR. Before writing "no API change", compare the public
  declarations with the last tag. Open bugs do not block a release; the changelog lists the ones a
  user can hit under "Known issues".
- **PATCH**: fixes only. **MINOR**: a milestone with additive features. **MAJOR**: breaking
  public API, or a Zig toolchain major/minor bump that changes the public API (sailor and
  zuda take a MAJOR for every toolchain bump, since their consumers must move with them). Exemption: a service or
  tool with no in-kingdom consumers and no published package (zr, silica, zoltraak) may ship a
  toolchain migration as MINOR; its wire protocols and file formats are the compatibility surface.
- Foundation repos stay `0.x` until two consumers depend on them; MINOR may break during `0.x`.
- Consumers pin foundation and library dependencies by tag URL + hash. `git+…?ref=main` is
  forbidden. Consumers converge on the newest tag of each kingdom dependency;
  `scripts/ws.py pins` lists every pin and `pins --check` fails when they differ.
- Tagging: `git tag -a vX.Y.Z -m "Release vX.Y.Z"`, `gh release create` with the changelog
  section. Then `scripts/ws.py bump <repo>` repins the consumers, one PR each, in the same
  session. Open a `migration` issue (label `from:<repo>`) only for a consumer that cannot take
  the release yet, and list the API changes it must absorb.
