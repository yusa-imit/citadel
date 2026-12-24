---
paths: ["**/*.zig", "**/build.zig", "**/build.zig.zon", "**/.github/workflows/*.yml"]
---

# Zig 0.17.1 rules

All nine repos are on Zig **0.17.1** (since 2026-12-24): `minimum_zig_version = "0.17.1"`, toolchain
`/Users/fn/.zr/toolchains/zig/0.17.1/zig`, or `ws.py zig <repo> <args>`. Plain `zig` on PATH is
0.15.2 and fails. What you remember of Zig is probably older than this. Check signatures in
`~/.zr/toolchains/zig/0.17.1/lib/std` instead of guessing.

## std.Io

`std.Io` is a runtime vtable value. Whatever can block, race or be canceled takes an `io: Io`:
`Io.Dir`/`Io.File`, `Io.net`, `Io.Clock`/`Io.Timestamp`,
`Io.Mutex`/`Condition`/`Event`/`Group`/`Queue`. `std.net`, `std.time` clocks, most of `std.fs` and
the `std.Thread` locks are gone.

**The kingdom convention**
- `io: Io` is the first parameter after the receiver on every function that touches files, network,
  clock, sleep, locks or processes.
- A long-lived owner (server, storage, database) may cache `io` once in `init`. An object that can
  outlive its creator (a global registry) takes it per call.
- `main(init: std.process.Init)` passes `init.io` down. Libraries never construct an `Io`, and never
  use `Io.Threaded.global_single_threaded`. A C FFI shim may build one, because its callers cannot.
- Tests use `std.testing.io`. Outside tests it does not compile.

**Choices that compile and are still wrong**
- **Clock**: `.real` for every value that is stored, sent, shown or compared with an absolute time.
  `.awake` only for durations and timeouts.
- **Locks**: `lock(io)` can return `error.Canceled`. Use `lockUncancelable` where failure is not an
  option (deinit, an invariant held halfway).
- **Cancelation**: `error.Canceled` (one `l`) is propagated, never swallowed by `else =>` or `catch
  {}`. A `catch` that deletes or resets state returns it first. `io.swapCancelProtection(.blocked)`
  keeps multi-step I/O whole.
- **Concurrency**: `io.async` may run inline. Work that must progress on its own (accept loop,
  heartbeat, background saver) needs `io.concurrent` or `std.Thread.spawn`.
- **Flush**: `writer(io, &buf)` is buffered. Flush on every path: before exit, close and sync, and
  before the peer is expected to answer.
- **Offsets**: `File.writer` is positional, so with `>>` it overwrites the file. Use
  `writerStreaming` for stdout and stderr. `Io.File` cannot seek: append with `writePositionalAll`
  at `file.length(io)`.

## 0.15 names → now

- `argsAlloc` → `init.minimal.args.toSlice(arena)`. `GeneralPurposeAllocator` →
  `heap.DebugAllocator`.
- `fs.cwd().openFile(p, .{})` → `Io.Dir.cwd().openFile(io, p, .{})`. `getEndPos` → `length`,
  `makePath` → `createDirPath`, `pread` → `readPositional`, `realpath` → `realPathFile`.
- `ArrayList(T){}` → `.empty`. `list.writer()` → `list.print(gpa, ...)` or `Io.Writer.Allocating`.
- `mem.indexOf*` → `find*`, `lastIndexOf` → `findLast`. The old names still compile.
- `std.meta.Int` → `@Int`; `meta.fields` → `@typeInfo(T).@"struct".field_names`; `meta.intToEnum` →
  `enums.fromInt` (an optional); `meta.TagPayload` → `@FieldType(U, "tag")`; `dupeZ` →
  `dupeSentinel`.
- `@enumFromInt`/`@intFromEnum` → `@fromBackingInt`/`@backingInt`. `zig fmt` adds an `@intCast`;
  drop it where the operand already has the backing type, or the line passes 100 columns.
- `std.crypto.random` → a `seed: u64` or `std.Random` parameter. `std.hash.crc.Crc32Iscsi` →
  `@"CRC-32/ISCSI"`.
- `std.posix` lost the environment, `kqueue`, `inotify`, `close` and `shutdown`: use `std.Io`,
  `std.c` or `std.os.linux`. `std.DynLib` has no Windows version.

## 0.17 changes

- **Removed**: `a ** n`, `@cImport` (write the `extern` declarations), `errdefer |err|`, `void{}`,
  `b.args` (`run.addPassthruArgs()`), `b.pathFromRoot` (`run.addDirectoryArg2(b.path("."), .{
  .make_absolute = true })`).
- **Repeating**: `const pad: [n]u8 = @splat(' ')`; as a slice `&@as([n]u8, @splat('x'))`. For a
  pattern `const a: [n][m]u8 = @splat(text[0..m].*)` and `@ptrCast(&a)`.
- **Reflection** is struct-of-arrays: `field_names`, `field_types`, `field_attrs`, `param_types`,
  `error_set.error_names`, `attrs.@"const"`, `mode == .exhaustive`.
- **Optimize modes** are `.debug .safe .fast .small`. `-Doptimize=ReleaseSafe` still works; the old
  names go after 0.18.

**Silent changes**
1. `@bitCast` with an array or vector joins logical bits from element 0. For the memory meaning use
   `@ptrCast` or an extern union.
2. `@hasDecl(T, "x")` is false for a decl that is not `pub`, even in the same file. An optional hook
   then stops being called.
3. `mem.containsAtLeastScalar` swapped its last two parameters. `mem.eql` on floats: NaN is not
   equal to itself.
4. `hash.crc.@"CRC-32/ISCSI"` is another type on x86-64 with SSE4.2: its `crc` field holds the
   finished value, not the raw register. Never assign that field. Resume with `h.crc ^= prev` after
   `init()`. This would have made silica drop every existing WAL frame. An arm64 Mac does not show
   it.
5. Error names moved: `FileTooBig` → `StreamTooLong`, `NoSpaceLeft` → `WriteFailed`, socket
   `Timeout` → `ConnectionTimedOut`, and end of file is `error.EndOfStream`. A switch on `anyerror`
   hides this.
6. exec and chdir errors come from `spawn`, not from `wait`.

## Traps in std 0.17.1

- `SO_RCVTIMEO` on a socket that std reads panics in Debug (`EAGAIN` counts as a bug). Use
  `io.operateTimeout`. A connect with a timeout is `@panic("TODO")`.
- Reading or closing a closed descriptor also panics in Debug. Shut down, join the threads, then
  close.
- `listen(.{ .reuse_address = true })` also sets `SO_REUSEPORT`, so a second server on the port
  starts.
- `spawn` with `.inherit` fails if that standard stream is closed. Open `/dev/null` on it in `main`.
- The environment is captured at start; a later `setenv` is invisible to children.
- `realPathFileAlloc` returns `[:0]u8`; freed as `[]u8` it has the wrong length.
- `zig fetch <url>` outside a package can leave a bad archive in `~/.cache/zig/p` ("hash mismatch
  ... N-V-"). Delete that file, or use `ws.py bump`.

## Building and testing

- **Lazy analysis**: a green build does not cover unreferenced functions or other systems. For a
  library run `zig test -fno-emit-bin -target <t> src/root.zig` for each target. `zig build
  -Dtarget` only covers the CLI.
- Cached steps are missing from the `--summary all` count. Use a fresh `--cache-dir` for real
  numbers.
- On an arm64 Mac, Debug tests can be 3 to 6 times slower than on 0.15 (the test allocator unwinds
  the stack, `mem.eql` is slower). It is not a hang. Linux CI is not affected.
- Check what a suite does to `$HOME`, `/tmp` and fixed ports before the first run. zr's suite once
  deleted the owner's `~/.zr`.
- CI uses `mlugg/setup-zig@v2` without `version:`; it reads `minimum_zig_version`.
- Heavy parallel builds have crashed this Mac: two builds at a time, `-j4`.

## Next toolchain bump

The migration of 2026-12-24 went foundation → sailor and zuda (tagged) → consumers, one PR per repo
with an independent review. What found the real bugs: the old binary kept for comparing files and
wire bytes in both directions, a scratch root that references every declaration on both versions,
and CI on x86-64. Deprecated names still
in the code: `std.builtin.OptimizeMode` and `.ReleaseFast` (removed after 0.18), `mem.indexOf*`.
