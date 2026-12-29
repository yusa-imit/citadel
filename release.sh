#!/bin/bash
# strata, synod, sigil, zoltraak, silica의 태그와 릴리스를 만듭니다.
#
#   bash release.sh
#
# gh가 yusa-imit 계정으로 로그인되어 있어야 합니다(gh auth status). 중간에 멈추면 다시 실행하시면 됩니다.
# 이미 만든 태그와 릴리스는 건너뜁니다.
set -euo pipefail

# tag 저장소 버전 커밋: main에 있는 커밋에 태그를 붙입니다
tag() {
  local repo="repos/yusa-imit/$1" name="v$2" commit="$3" place object
  if gh api "$repo/git/ref/tags/$name" >/dev/null 2>&1; then
    echo "$1 $name: 태그가 이미 있습니다"
    return
  fi
  place=$(gh api "$repo/compare/$commit...main" --jq .status)
  if [ "$place" != identical ] && [ "$place" != ahead ]; then
    echo "$1: 커밋 $commit 이 main에 없어서 멈춥니다" >&2
    exit 1
  fi
  object=$(gh api "$repo/git/tags" -f tag="$name" -f message="Release $name" \
    -f object="$commit" -f type=commit --jq .sha)
  gh api "$repo/git/refs" -f ref="refs/tags/$name" -f sha="$object" >/dev/null
  echo "$1 $name: 태그를 붙였습니다"
}

# page 저장소 버전 제목: 표준 입력의 글로 릴리스를 만듭니다
page() {
  local repo="yusa-imit/$1" name="v$2" title="$3" text
  text=$(cat)
  if gh release view "$name" --repo "$repo" >/dev/null 2>&1; then
    echo "$1 $name: 릴리스가 이미 있습니다"
    return
  fi
  printf '%s\n' "$text" |
    gh release create "$name" --repo "$repo" --verify-tag --title "$title" --notes-file -
}

tag strata 0.7.0 e3cd8f0cc7626d0393a13947edfd037847b072a8
page strata 0.7.0 'v0.7.0' <<'END_OF_NOTES'
Two consumers use it now: silica keeps its databases in a `store`, and zoltraak and synod keep their logs in a `wal`. The formats of pages, logs and trees are those of v0.6.0 with additions, so files of v0.6.0 open. v0.6.0 cannot read files that use the new parts.

### Breaking
- **Zig 0.17.1** is required (was 0.16.0). A project on Zig 0.16 stays on v0.6.0.
- `wal.segment.Options` and `wal.writer.Options` have a new field without a default, `tail_rule`. `.every_frame` keeps the behaviour of v0.6.0.
- `PageManager.allocate` and `ensure_page_count` no longer write page 0; the next `sync` (or `close`) names the new pages. `AllocateError` and `FreeError` include the sync errors. A failed sync is final for the `PageManager`.
- `Tree.insert` and `Tree.delete` with a writer attached assert that the pool's WAL gate is on.
- `kv.Error` no longer has `NotImplemented`.

### Added
- `store.Store`: pages that change in transactions, for consumers with data structures of their own, such as an SQL database (ADR-0006). A `Snapshot` sees one commit from beginning to end and never waits; one `Transaction` writes at a time, may be larger than memory, and leaves nothing behind when it is rolled back, wholly or to a savepoint; a commit takes one sync. A closed store is one file, and one whose log is missing says `LogMissing`. A failed sync is made up for by the next `begin_write`. There is a store without a disk as well (`open_memory`). `Snapshot.copy_to` makes a backup while others read and write, and `Snapshot.counts` says how many pages there are and how many are free.
- What another store needs to have the same pages (ADR-0007): `Transaction.write_changes` tells what a transaction has changed, a few hundred bytes for one row, and `apply_changes` does the same elsewhere, or says `Corrupted` if that store was not the same before. `Snapshot.write_to` and `Transaction.replace_all` carry over all of it. `Transaction.note_set` puts 32 bytes of the caller into a commit.
- `store.Options.is_commit_synced`: without it a commit does not wait for the disk, for a caller that has the changes in a log of its own. `Store.sync` makes durable what has been committed, beside whoever writes. After a power cut the store is as some commit since the last sync made it.
- `kv.Db`, a key-value engine in a directory (ADR-0005): `open`, `put`, `get`, `delete`, `scan`, `checkpoint`, `close`, and `kv.WriteBatch` for changes that belong together. A write returns when it is durable per `SyncPolicy`. After a crash, `open` has every write that returned, and none in part. `Db.free_list_state` says whether it had to rebuild the free list.
- A log can stand alone, without a page file, and still let go of its past: `Reclaim.checkpoint` names in the log the frame at which a replay starts, and deletes the segments before it. `Writer.start_segment` makes room for that and `Recovery.find_start` finds the start again. The same steps repair a log after a failed sync without reopening it (ADR-0003 section 10).
- `TailRule`, how a reader tells a tail that a power cut has torn from damage. `.synced_frames` is for a log that is synced now and then, or while its caller goes on appending: after a sync the writer notes in the log how far it got (WAL frame `synced`, type 5), and `Writer.settle` writes the note early. `.commit_frames` is for a log whose batches end with a `commit` frame (type 4). ADR-0003 sections 8 and 9 have both.
- `Writer.commit` may overlap an `append`, so one thread goes on writing while others wait for the disk. `Writer.durable` reads how far the log is durable from any thread.
- Records longer than a frame, which is at most 1 MiB: `wal.long_record.append` writes them in `part` frames (type 6) and `wal.Joiner` returns them whole from a replay (ADR-0003 section 6).
- `Recovery.truncate_after` cuts a log back to a frame, `CommitScan` finds the last commit point of a replay, `Recovery.sync_log` makes a log durable before redo builds on it, and `Checkpoint.adopt` lets a reopened log finish a reclaim that a crash cut short.
- `PageManager.sync_writes` (one file sync, page 0 left as it is), `create_unfinished`, `detach_log`, `sync_again` and `write_image`, `wal.Writer.Options.start_lsn`, and `freelist.is_full`, which `store` is built on. The file header has a field `log_start_lsn` at offset 48, 0 in every file but a store's, and there is a page type 3, `store_meta`.
- `testing.power_cut` and `testing.FaultIo` for consumers that test their own files: every sector, length and name since the last sync is kept or lost on its own, syncs can fail, and `crash()` forgets what was not synced.

### Changed
- `wal.Reader` reads ahead 64 KiB: a replay of a 1 GiB log takes 0.35 s and took 5.2 s.
- The software path of `codec.crc32c` takes eight bytes per step, which is five times as fast: about 2 GB/s in place of 0.4. It is what a build for a baseline CPU runs. The values are the same.
- A `Writer` whose write failed is no longer latched: the next `append` takes the same place, so a log goes on when a full disk has room again. Only a failed sync, or a file that cannot be deleted, latches the writer.
- `version` is the one of `build.zig.zon`. It said 0.3.0 in v0.6.0.

### Fixed
What a power cut or a killed process could do to a log and a page file:
- A log that was reopened after a failed sync called frames durable that only the kernel had. The undecided end of the log is written once more before it is synced (ADR-0003 section 9).
- After a killed process, recovery built on log frames, and on a segment's name, that no sync had covered: a power cut soon after could lose acknowledged writes or mix old and new pages. Both are made durable first.
- A process killed right after it had written the header of a log segment left one that no sync covered, and the next one appended behind it. A power cut could then take the header alone, and the log did not open. `Writer.init` now syncs a segment without frames too.
- Deleting several log segments at one checkpoint could leave a hole in the log, which `open` refuses. Each deletion is now durable before the next.
- A checkpoint cut short before it deleted old segments could leave a full log, and the first write after the next `open` then stopped on an assertion. That write now finishes the deletion.
- A new log segment whose header never reached the disk made `open` fail when the file system showed other bytes in its place.
- A free list that reached the page file only in part made every write that needs a page fail with `Corrupted`, and page 0 could name pages beyond the end of the file.

### Known issues
- On macOS, only the policy `full_fsync` waits until the drive has written its cache. With the others a power cut can take commits that were reported as durable.
- `lsm`, `snapshot` and `file.mmap` ship nothing yet.

All versions are in the [changelog](https://github.com/yusa-imit/strata/blob/v0.7.0/CHANGELOG.md).
END_OF_NOTES

tag sigil 0.7.0 f4b0d2b40229f29a49b122593d0806e67089fba0
page sigil 0.7.0 'v0.7.0' <<'END_OF_NOTES'
### Changed

- **Zig 0.17.1** is required (`minimum_zig_version`), up from 0.16.0. The public API is unchanged; a project still on Zig 0.16 stays on v0.6.0.

### Fixed

- `UnknownField` points at the unknown key in TOML, and at its value in JSON, CBOR and MessagePack. It pointed at the table or object around it, which for a misspelled key at the top of a file is line 1. The message is unchanged.

### Known issues

- JSONPath has no `match` and no `search`.
- `yaml`, `proto`, `csv` and `config` ship nothing yet.

All versions are in the [changelog](https://github.com/yusa-imit/sigil/blob/v0.7.0/CHANGELOG.md).
END_OF_NOTES

tag synod 0.6.0 761b0f634adff8ddf351c3e82c12002a80e6326d
page synod 0.6.0 'v0.6.0' <<'END_OF_NOTES'
synod can run a program on several machines now: it has a network, a disk, and a host that runs a node for a whole program. silica and zoltraak use it to go on when one of three servers is gone. The core has snapshots, changes of the members, and reads that see every write.

### Breaking

- **Zig 0.17.1** is required (`minimum_zig_version`), up from 0.16.0. A project on Zig 0.16 stays on v0.5.0.
- `raft.Config` has the fields `snapshot_entries_min` and `snapshot_trailing`, and `raft.Restore` has `snapshot`: `.zero` for a node that never had one.
- `raft.Input` and `raft.Effect` have more members, and so have the error sets `InitError`, `ReceiveError`, `StepError` and `Driver.Fault`. A `switch` that names all of them needs the new ones.
- `Driver.init` fails with `Driver.InitError`. It gives the state machine the snapshot of the store, and only the entries after it. It allocates `message_limits.snapshot_bytes_max` more bytes.
- `Driver.propose` returns where the proposal stands in the log (`Driver.Proposed`: index and term) instead of nothing, so that a caller can tell later whether it was committed or lost.
- `StateMachine.SnapshotError` has `SnapshotLater`.
- `log.Log.term_at` can fail with `LogCompacted`. `raft.election.majority` and `quorum_reached` are gone: see `raft/membership.zig`.

### Added

- `synod.host.Host` runs a node in a task of its own for all tasks of a program: `append` a record, `wait` until a majority has it, `read_barrier` before a read. What is appended while the disk is busy goes down together (`docs/adr/0012-host.md`). There are three kinds of applications:
  - one that does what the log says,
  - one that does something first and appends what it has changed then, as a database has to (`Options.ahead`, `docs/adr/0013-ahead-and-files.md`),
  - one that keeps its data on a disk itself and starts again from there (`Application.Keep`, `docs/adr/0014-application-with-a-disk.md`).
- `synod_strata.DiskLog` keeps votes, log and snapshot on a disk, in the write-ahead log of [strata](https://github.com/yusa-imit/strata) v0.7.0. It is a module of its own: a program that uses it adds the import of strata (`docs/adr/0010-strata-disk-log.md`), and `synod` still depends on nothing.
- `synod.tcp.Transport` sends messages to other machines over TCP. `send` never waits, a connection that has ended or fallen silent is made again, and bytes that are no messages end their connection and nothing else. `synod.wire` turns a message into bytes and back, with a version and a checksum (`docs/adr/0011-messages-on-a-wire.md`).
- Snapshots and a log that lets go of its past. A node that has fallen behind the log gets the snapshot. A state machine may take its time with one (`SnapshotLater`, `Driver.snapshot_finish`, `snapshot_abandon`), and those of a host are files, as long as they need to be, that go over a connection of their own (`interfaces.FileTransport`).
- Changes of the members by joint consensus: `Driver.conf_change`, and `Host.members_want`, which says of which nodes the cluster should consist, and whoever leads sees to it. A new node becomes a voter when it has caught up, and no step is made that a majority could not commit (`docs/adr/0009-phase4-node-contract.md`).
- `synod.group` is what a replicated server does about the servers of its group: their list as a part of the data, with their addresses, and how one comes or goes (`docs/adr/0015-servers-of-a-group.md`).
- `Driver.read_index` for reads that see every write that was acknowledged before. It asks the quorum at once and takes one round trip.
- `Host.leadership`, `leadership_wait`, `peers_progress`, `append_in` for a node that has led since a given term, `begin` for the log of a cluster whose first member has data already, and `Driver.resign`.
- `examples/journal.zig`, a journal on three machines, and `zig build test-kill`, which kills the leader of three processes 100 times while clients write.
- The simulator takes and installs snapshots, changes the members, reads by ReadIndex, and can end a run by mending everything and asking for a leader and for members that hold its whole log (`Simulation.settle`). `zig build sim` uses all CPUs, reports the lowest failing seed, and sweeps with the settings of zoltraak with `-Dlike=zoltraak`.

### Changed

- A commit costs no `sync` of its own. The driver used to sync the store whenever the commit index moved, so every write waited for the disk twice on each node.

### Fixed

- A leader that was cut off from the others went on leading, and took proposals that it could never commit, until it heard from them again. It steps down when no quorum has answered it for an election timeout (thesis §6.2).
- A cluster whose log had run full stopped for good: a new leader found no slot for the first entry of its term, without which it commits nothing. Proposals leave an eighth of the slots free now (`ProposeLogFull` comes that much earlier), and that entry is tried again on every tick.
- A follower with room for some of a batch, but not for all of it, took nothing. It takes and acknowledges what fits, and one without any room still takes its commit index.
- A leader whose messages took longer than a heartbeat to come back never got further than its election, and committed nothing: it threw away the answers to all but its last question.
- A leader took one round trip for every entry that a follower's log was shorter than its own, only to find out where to go on: seconds or minutes for one that had been away. A follower says now where its log ends (`Conflict`), and the leader goes there at once.
- A peer whose window was full heard nothing from its leader meanwhile and could call an election. It gets heartbeats now.

### Known issues

- Nothing on the wire is encrypted, and nobody has to say who they are. Keep the nodes in a network of their own.
- There are no lease reads. `membership` (SWIM), `detector`, `clock` and the adapter on sirocco are stubs.

All versions are in the [changelog](https://github.com/yusa-imit/synod/blob/v0.6.0/CHANGELOG.md).
END_OF_NOTES

tag zoltraak 0.3.0 57f7405f4b700a850dcb0828227f882f922067e2
page zoltraak 0.3.0 'v0.3.0 (experimental)' <<'END_OF_NOTES'
**This version is experimental.** Do not keep data in it that you have nowhere else, and expect its files to change again. The [README](https://github.com/yusa-imit/zoltraak/blob/v0.3.0/README.md) says how it differs from Redis 7.0.

**Version 0.2.14 and older ones lose data**: after a restart, everything was gone that `INCR`, `MSET`, `EXPIRE`, `XADD` and many other commands had written. Before you start this version on data of theirs:

1. Keep a copy of `appendonly.aof` and `dump.rdb`. The first start converts them and keeps the old files as `*.v1`, but an older version cannot read the new ones.
2. Keys that were not in database 0 come into database 0, unless they are in `dump.rdb`: the old log did not say to which database a command belonged.
3. The server does not start if a file is damaged, and says where. It started without the data before.
4. **Add places again with `GEOADD`.** The numbers of those that are there already mean other places now: Seoul would be found some 230 km too far south. The server cannot tell places from other scores.
5. If other machines connect and there is no password, set one with `requirepass`. They are refused otherwise, unless `protected-mode` is `no`.
6. A script that sets settings with `CONFIG SET` can get errors now, for those that have no effect here.

What is new, in short:

- Data survives a restart and a killed server, whatever command has written it. The log is that of [strata](https://github.com/yusa-imit/strata).
- Many clients at once. Before, the second one waited until the first one was gone.
- [Three servers](https://github.com/yusa-imit/zoltraak/blob/v0.3.0/README.md#three-servers) can hold the same data, and go on when one is gone without losing a write that a client got a reply for.
- Commands answer as those of Redis 7.0 do. CI compares the two with 40,000 random commands.
- A file with settings, and settings that do what they say.

### Known issues

- There is no TLS and no Redis Cluster. Three servers that take each other's place work in another way, see [Three servers](https://github.com/yusa-imit/zoltraak/blob/v0.3.0/README.md#three-servers). Nothing protects the port on which they talk.
- After a power failure, about the last second of writes can be missing, unless `appendfsync` is `always` or the server is one of three.
- `FT.CREATE` makes a search index that is gone after a restart.
- It is slower than Redis: about 60 % of its writes per second with 50 clients.
- A replica that was cut off gets all data anew, and not only what it has missed.
- While the table of keys grows to twice its size, all commands wait, about half a second for three million keys.
- CI runs on Linux. macOS is not tested, and Windows is not supported.

All changes are in the [changelog](https://github.com/yusa-imit/zoltraak/blob/v0.3.0/CHANGELOG.md), and the [README](https://github.com/yusa-imit/zoltraak/blob/v0.3.0/README.md) says how to build it.
END_OF_NOTES

# silica는 태그가 붙으면 GitHub Actions가 여섯 플랫폼의 파일을 만들어 릴리스를 올립니다
tag silica 2.0.0 98ce9f714e484d9fdfcb544d80b60817d3a76495

echo
echo "끝났습니다. silica의 파일은 몇 분 뒤에 올라옵니다: https://github.com/yusa-imit/silica/actions/workflows/release.yml"
