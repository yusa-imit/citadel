# The Zig Kingdom — Map

> 아홉 개의 레포, 네 개의 층. 아래층은 위층을 모른다.

```
┌──────────────────────────────────────────────────────────────────────┐
│  SERVICES         silica (RDBMS, PG wire)     zoltraak (Redis-compat) │
├──────────────────────────────────────────────────────────────────────┤
│  TOOLING          zr (task runner · toolchains · monorepo · MCP/LSP)  │
├──────────────────────────────────────────────────────────────────────┤
│  LIBRARIES        sailor (TUI/CLI)            zuda (DS/algos/scicomp) │
├──────────────────────────────────────────────────────────────────────┤
│  FOUNDATION       sigil      sirocco      strata      synod           │
│                   (formats)  (net/async) (storage)   (consensus)      │
└──────────────────────────────────────────────────────────────────────┘
                   ▲ Zig std only — no kingdom dependencies ▲
```

## Components

| Repo | Layer | One line | Latest tag |
|---|---|---|---|
| [sigil](https://github.com/yusa-imit/sigil) | Foundation | Value IR + comptime reflection; JSON/TOML/YAML/MessagePack/CBOR/Protobuf/CSV; layered config | v0.6.0 |
| [sirocco](https://github.com/yusa-imit/sirocco) | Foundation | Production `std.Io.VTable` implementation (kqueue/epoll/io_uring), powering std net/http/tls | v0.5.0 |
| [strata](https://github.com/yusa-imit/strata) | Foundation | File I/O abstraction, pages + buffer pool, segmented WAL + recovery, B+Tree, LSM, KV engine, snapshots | v0.6.0 |
| [synod](https://github.com/yusa-imit/synod) | Foundation | Pure-state-machine Raft, joint consensus, SWIM, φ-accrual, HLC, deterministic simulator | v0.5.0 |
| [zuda](https://github.com/yusa-imit/zuda) | Library | ~60 containers, 24 algorithm families, 209 distributions, NDArray/linalg/stats/FFT/optimize, ML (461k LOC) | v3.0.0 |
| [sailor](https://github.com/yusa-imit/sailor) | Library | TUI framework, 140 widgets, CLI toolkit (150k LOC) | v4.0.0 |
| [zr](https://github.com/yusa-imit/zr) | Tooling | Task runner + toolchain manager + monorepo + MCP/LSP server (112k LOC) | v1.114.0 |
| [silica](https://github.com/yusa-imit/silica) | Service | Experimental. Relational database in one file, as a library or behind the PostgreSQL protocol | v1.0.1 |
| [zoltraak](https://github.com/yusa-imit/zoltraak) | Service | Experimental. Store in memory with the commands of Redis 7.0, one server with replicas to read | v0.2.14 |

All nine are on Zig 0.17.1 since 2026-12-24. Roadmaps, open bugs and decisions: Linear, team `KOZ`, one
project per repo.

## Dependency graph

```mermaid
graph BT
  sigil[sigil]
  sirocco[sirocco]
  strata[strata]
  synod[synod]
  zuda[zuda]
  sailor[sailor]
  zr[zr]
  silica[silica]
  zoltraak[zoltraak]

  synod -.->|adapter| strata
  zr --> sailor
  zr --> zuda
  zr -.-> sigil
  silica --> sailor
  silica --> zuda
  silica -.-> strata
  silica -.-> synod
  zoltraak --> sailor
  zoltraak --> zuda
  zoltraak -.-> sigil
  zoltraak -.-> sirocco
  zoltraak -.-> strata
  zoltraak -.-> synod
```

Solid = dependency that exists today in `build.zig.zon`. Dotted = decided on 2026-12-25 and not
there yet. The foundation repos exist to be used by the layers above, and are connected in this order:

1. **sigil** reads the config files of zr, then the one of zoltraak.
2. **strata** takes the log of zoltraak, then the storage layer of silica's server.
3. **synod** replicates zoltraak on three nodes, then silica. All data goes through its log.
4. **sirocco** comes last, under zoltraak, if a measurement shows that it does better than the threads
   of std.

A connection waits for the layer above it: silica and zoltraak have to be right on one machine first.
The whole order with its reasons is in Linear, in the document "방향과 순서 (2026-12-25)" of the
project `citadel`.

## Rules of the realm

1. **Foundation repos depend on Zig std only.** Kingdom integrations live in `src/adapters/` and are opt-in.
2. **Dependencies point down.** A library never imports a service; a foundation never imports a library.
3. **One version of each dependency across the kingdom.** Pin the same tag in every `build.zig.zon`; `scripts/ws.py pins --check` verifies it.
4. **Every repo has the same shape.** Code, `docs/` (`PRD.md`, `plans/`, `adr/`, `guides/`), `.github/`. No `CLAUDE.md`, no `.claude/` — the brain is `citadel/core/KINGDOM.md`, loaded through `/Users/fn/codespace/CLAUDE.md`. Policy: `protocol/DOCS.md`.
5. **Every repo is developed from citadel.** The repos are submodules in `repos/`; one session may change several of them, with one PR per repo. Nothing runs on a schedule.
6. **Zig 0.17.1 everywhere.** One toolchain for all nine repos (`core/rules/zig.md`); they move to the next version together.

## Names

| Name | Why |
|---|---|
| sigil | 의미를 새긴 기호 — 바이트에 의미를 새기는 직렬화 |
| sirocco | 함대를 밀어주는 바람 — sailor의 배를 움직이는 네트워크 |
| strata | 지층 — silica(광물) 아래 켜켜이 쌓인 저장 계층 |
| synod | 회의 — 노드들이 모여 합의에 이르는 곳 |
| citadel | 성채 — 왕국의 지휘소 |
