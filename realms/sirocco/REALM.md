# sirocco — Realm

| | |
|---|---|
| Layer | foundation |
| Path | `/Users/fn/codespace/citadel/repos/sirocco` |
| GitHub | `yusa-imit/sirocco` |
| Version | 0.5.0 (`build.zig.zon`) · latest tag v0.5.0 |
| Zig | 0.17.1 (`minimum_zig_version`; CI reads it from there) since 2026-12-24, PR #88 |
| Depends on | none — Zig std only (`build.zig.zon` `.dependencies = .{}`) |
| Consumers | sailor, zr, silica, zoltraak (planned, dotted in `KINGDOM.md`) · synod (adapter) |
| blocked_by | — |
| periodic_stabilization | off — overrides `protocol/CYCLE.md` §0.2 (`n % 5 == 0`); a |
| | scheduled sweep would audit stubs while plan 001 is still in flight. Red CI and an open |
| | OWNER `bug` issue still force STABILIZATION. |
| CI | Linux tests + 6 cross-compile targets (`.github/workflows/ci.yml`) |

## What it is

sirocco is a zero-dependency implementation of `std.Io.VTable` (kqueue on macOS, epoll on Linux) with
fibers, a timing wheel and an offload pool, meant to run silica, zoltraak, sailor, zr and synod. Slots
it does not serve natively are forwarded to an embedded `Io.Threaded`, and every slot is tested against
that baseline. `sirocco.Runtime` is the only public API. No consumer pins it yet. Plans 001-004 are
complete; `docs/PRD.md` has the design and `docs/plans/` the progress.

## Build and test

```bash
zig build              # library + CLI
zig build test         # unit tests (~1s — 7 stub "module compiles" tests, no real I/O yet)
zig fmt --check src build.zig
```

Local-only: `zig build`, `zig build test`. CI-only: cross-compile, benchmarks, fuzz.
No servers or ports to start or kill — the runtime has no daemon yet and the CLI only
prints `version`/`--help`. Build and test are both near-instant given the current stub-only
codebase; this will change once Phase 1 (event loop, backends) lands.

## Realm-specific rules

Per `docs/adr/0001-std-io-vtable.md` (2026-09-08, plan 001 item 7): sirocco's public surface
is `std.Io` — one `Runtime.io()` call — not a parallel `io -> net -> tls -> http/ws` API.
Backends (kqueue/epoll/...) and net/file slot implementations are internal, one file per
concern, assembled only in `src/runtime.zig`.

- Completions are std's: `Io.Operation`/`Io.Operation.Storage` (caller-owned, intrusive) and
  `Io.Batch`. sirocco implements the `operate`/`batchAwaitAsync`/`batchAwaitConcurrent`/
  `batchCancel` slots, not its own completion queue type.
- Every blocking op takes its deadline via `Io.Timeout` (`.none | .duration | .deadline`)
  through `batchAwaitConcurrent`.
- Buffers are caller-owned; `net*`/`file*` read/write are vectored (`[]const []u8`) — the
  runtime never copies user buffers.
- Cancellation is std's vocabulary: `Io.Cancelable`, `error.Canceled` (one `l`, not
  `Cancelled`), `recancel`, `swapCancelProtection`, `checkCancel`. sirocco defines no
  cancellation type of its own.
- Backend isolation: only `src/backend/*` may touch OS APIs; every other file sees fibers,
  `Io.Operation`, and completions.
- The declared hybrid (`dir*`, `process*`/`child*`, `random`/`randomSecure`,
  `progressParentFile` — 40 of 109 vtable slots) forwards to an embedded `Io.Threaded` until
  each is implemented natively; `Options.unimplemented` makes the forwarding set visible and
  testable, never a hidden stopgap.
- Every vtable slot is differential-tested against `Io.Threaded` from one `Runtime`
  (`rt.io()` vs `rt.baselineIo()`).
- Servers shut down gracefully: stop accepting -> drain in-flight -> force close, in order.
- File size cap: 800 lines, one concept per file (stricter than the kingdom's per-function
  line-count rule).
- `docs/plans/000-inherited.md` carries a per-item supersession table against the ADR;
  `docs/plans/NNN-*.md` (plan 002+) is the source of truth for what's actually being built
  next, not `000-inherited.md`'s original checklists.

## Layout

| File | Lines | Role |
|---|---|---|
| `src/root.zig` | 23 | Library root — re-exports io/net/tls/http/ws/task, version 0.1.0 |
| `src/main.zig` | 73 | Minimal CLI: `version` and `--help` only |
| `src/stdx.zig` | 14 | Shared `assert`/`maybe` (Tiger Style helpers) |
| `src/io.zig` | 25 | Stub: event loop, completions, timers, cancellation (no backend yet) |
| `src/net.zig` | 23 | Stub: TCP/UDP/Unix sockets, address parsing, DNS, connection pool |
| `src/tls.zig` | 21 | Stub: TLS 1.3 client/server on `std.crypto.tls` |
| `src/http.zig` | 23 | Stub: HTTP/1.1 parser/client/server, HTTP/2 (HPACK) |
| `src/ws.zig` | 20 | Stub: WebSocket (RFC 6455) client/server framing |
| `src/task.zig` | 22 | Stub: thread pool, bounded channel, wait group, scheduler |

Planned per-module sub-files (`io/backend/{kqueue,epoll,io_uring,iocp}.zig`, `net/*.zig`,
`tls/*.zig`, `http/*.zig`, `http/h2/*.zig`, `ws/*.zig`, `task/*.zig`) do not exist yet — see
`docs/PRD.md` for the sketch, `docs/milestones.md` for the checklist. `tests/` and
`examples/` currently hold only `.gitkeep`; `bench/main.zig` is a scaffold.

## Known gaps (from STATE.md)

- Tiger Style counters (`catch unreachable`, `@panic`, `debug.print`, unbounded `while
  (true)`, files > 800 lines) are all 0 — still evidence of no functional code yet, not
  discipline; `main.zig` does carry real asserts (5 `assert`/`maybe` across 2 functions).
  Re-check the ratio once Phase 1 lands.
- No real test coverage: mostly trivial "module compiles" tests for the six stub modules;
  no loopback I/O, no fuzzing, no property tests. `tests/`/`examples/` are empty
  placeholders. `tools/tidy_test.zig` is the one substantial suite (mechanical checks).
- No preserved `wip/*` branch — foundation repos (sigil, sirocco, strata, synod) have none;
  working tree stays clean cycle over cycle.
- External dependency timelines on sirocco (silica, zoltraak, sailor, zr, synod) are
  currently unfounded — the runtime they'd depend on does not exist yet.
