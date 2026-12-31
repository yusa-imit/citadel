//! Checks what can be decided from the text of the Zig files of one repository: the rules of
//! `core/rules/tiger-style.md`, section 5, that need no reviewer.
//!
//! With `--since COMMIT` it tells only what the working tree has and that commit had not, so old
//! code needs no list of exceptions: a finding is new unless the same line was there before, in
//! any file, and a function is only told if it became longer than it was.
//!
//! This is the only copy. `scripts/ws.py tidy` runs it over the repositories.

const std = @import("std");
const Allocator = std.mem.Allocator;
const Ast = std.zig.Ast;
const Io = std.Io;
const assert = std.debug.assert;

const usage = "usage: tidy ROOT [--since COMMIT]\n";
const columns_max = 100;
const function_lines_max = 70;
const file_bytes_max = 32 * 1024 * 1024;

const Finding = struct {
    path: []const u8,
    line: usize,
    rule: []const u8,
    /// What makes it the same finding in another commit: the text of the line, or the function.
    what: []const u8,
    /// The lines of a function, otherwise 0.
    lines: usize = 0,
    advice: []const u8,
};

const Ban = struct {
    rule: []const u8,
    code: [:0]const u8,
    advice: []const u8,
    /// A comment on the same line or on the one before may say why it is right here.
    with_reason: bool = false,
    /// Tests, benchmarks, tools and `main.zig` may do it.
    only_library: bool = false,
};

const bans = [_]Ban{
    .{
        .rule = "unreachable",
        .code = "catch unreachable",
        .advice = "return the error, or say in a comment why it cannot happen",
        .with_reason = true,
    },
    .{
        .rule = "unreachable",
        .code = "else => unreachable",
        .advice = "name the other cases, or say in a comment why they cannot happen",
        .with_reason = true,
    },
    .{
        .rule = "panic",
        .code = "@panic(",
        .advice = "return an error, or say in a comment which mistake of the caller this is",
        .with_reason = true,
        .only_library = true,
    },
    .{
        .rule = "endless-loop",
        .code = "while (true)",
        .advice = "loop over a limit, or say in a comment what ends it",
        .with_reason = true,
        .only_library = true,
    },
    .{
        .rule = "print",
        .code = "std.debug.print(",
        .advice = "write to a writer that the caller gives",
        .only_library = true,
    },
    .{ .rule = "print", .code = "dbg(", .advice = "delete it" },
    .{
        .rule = "error-compared",
        .code = "== error.",
        .advice = "switch on the error, so that the compiler knows which there are",
    },
    .{
        .rule = "error-compared",
        .code = "!= error.",
        .advice = "switch on the error, so that the compiler knows which there are",
    },
    .{ .rule = "self", .code = "Self = @This()", .advice = "use the name of the type" },
    .{
        .rule = "own-io",
        .code = "Io.Threaded",
        .advice = "take an Io from the caller. Only main picks one",
        .only_library = true,
    },
    .{
        .rule = "own-io",
        .code = "debug_io",
        .advice = "take an Io from the caller. Only main picks one",
        .only_library = true,
    },
};

/// What a part of one repository must never name. The reasons are in its `docs/adr`.
const Boundary = struct {
    repository: []const u8,
    paths: []const []const u8,
    never: []const [:0]const u8,
};

const boundaries = [_]Boundary{
    .{
        .repository = "synod",
        .paths = &.{
            "src/raft.zig",     "src/raft/",     "src/membership.zig",
            "src/detector.zig", "src/clock.zig", "src/log.zig",
        },
        .never = &.{"std.Io"},
    },
    .{
        .repository = "synod",
        .paths = &.{ "src/sim.zig", "src/sim/" },
        .never = &.{
            "std.time", "std.fs",     "std.net",  "std.Thread", "std.process",   "std.posix",
            "std.os",   "std.crypto", "std.c.",   "std.Random", "Io.Clock",      "Io.Dir",
            "Io.File",  "Io.net",     "Io.Mutex", "Io.Group",   "Io.Threaded",   "io.sleep",
            "io.async", "io.random",  "io.now",   "@cImport",   "io.concurrent",
        },
    },
};

pub fn main(init: std.process.Init) !u8 {
    const arena = init.arena.allocator();
    const args = try init.minimal.args.toSlice(arena);
    var buffer: [4096]u8 = undefined;
    var stdout = Io.File.stdout().writer(init.io, &buffer);
    const out = &stdout.interface;
    const options = parse_args(args[1..]) orelse {
        try out.writeAll(usage);
        try out.flush();
        return 2;
    };
    const failed = try run(arena, init.io, options, out);
    try out.flush();
    return @intFromBool(failed);
}

const Options = struct { root: []const u8, since: ?[]const u8 };

fn parse_args(args: []const []const u8) ?Options {
    if (args.len == 1) return .{ .root = args[0], .since = null };
    if (args.len != 3 or !std.mem.eql(u8, args[1], "--since")) return null;
    return .{ .root = args[0], .since = args[2] };
}

/// Whether something was found.
fn run(arena: Allocator, io: Io, options: Options, out: *Io.Writer) !bool {
    const git: Git = .{ .arena = arena, .io = io, .root = options.root };
    const top = std.mem.trim(u8, try git.output(&.{ "rev-parse", "--show-toplevel" }), "\n");
    const repository = std.fs.path.basename(top);
    var now: std.ArrayList(Finding) = .empty;
    var before: std.ArrayList(Finding) = .empty;
    for (try git.files(options.since)) |path| {
        if (try git.file_now(path)) |text| try check(arena, repository, path, text, &now);
        const commit = options.since orelse continue;
        if (try git.file_at(commit, path)) |text| try check(arena, repository, path, text, &before);
    }
    const new = try only_new(arena, now.items, before.items);
    for (new) |finding| {
        try out.print("{s}:{d}: {s}: ", .{ finding.path, finding.line, finding.rule });
        if (finding.lines > 0) {
            try out.print("{s} has {d} lines. ", .{ finding.what, finding.lines });
        }
        try out.print("{s}\n", .{finding.advice});
    }
    try out.print("{s}: {d} found\n", .{ repository, new.len });
    return new.len > 0;
}

const Git = struct {
    arena: Allocator,
    io: Io,
    root: []const u8,

    fn output(git: Git, args: []const []const u8) ![]const u8 {
        const result = try git.start(args);
        if (result.term == .exited and result.term.exited == 0) return result.stdout;
        std.log.err("git {s}: {s}", .{ args[0], result.stderr });
        return error.GitFailed;
    }

    fn start(git: Git, args: []const []const u8) !std.process.RunResult {
        const start_of_all: []const []const u8 = &.{ "git", "-C", git.root };
        const argv = try std.mem.concat(git.arena, []const u8, &.{ start_of_all, args });
        return std.process.run(git.arena, git.io, .{ .argv = argv });
    }

    /// All Zig files, or those that are not as they were in `since`, new and deleted ones too.
    fn files(git: Git, since: ?[]const u8) ![]const []const u8 {
        const zig = "*.zig";
        const known = if (since) |commit|
            try git.output(&.{ "diff", "--name-only", "--no-renames", "-z", commit, "--", zig })
        else
            try git.output(&.{ "ls-files", "-z", "--", zig });
        const new = try git.output(&.{ "ls-files", "-z", "-o", "--exclude-standard", "--", zig });
        var paths: std.ArrayList([]const u8) = .empty;
        for ([_][]const u8{ known, new }) |names| {
            var it = std.mem.tokenizeScalar(u8, names, 0);
            while (it.next()) |path| try paths.append(git.arena, path);
        }
        return paths.items;
    }

    fn file_now(git: Git, path: []const u8) !?[:0]const u8 {
        const whole = try std.fs.path.join(git.arena, &.{ git.root, path });
        const limit: Io.Limit = .limited(file_bytes_max);
        const cwd = Io.Dir.cwd();
        return cwd.readFileAllocOptions(git.io, whole, git.arena, limit, .of(u8), 0) catch |e| {
            return switch (e) {
                error.FileNotFound => null,
                else => e,
            };
        };
    }

    fn file_at(git: Git, commit: []const u8, path: []const u8) !?[:0]const u8 {
        const name = try std.fmt.allocPrint(git.arena, "{s}:{s}", .{ commit, path });
        const result = try git.start(&.{ "show", name });
        if (result.term != .exited or result.term.exited != 0) return null;
        return try git.arena.dupeSentinel(u8, result.stdout, 0);
    }
};

/// Leave out of `now` what was there before.
fn only_new(arena: Allocator, now: []const Finding, before: []const Finding) ![]const Finding {
    var old: std.StringHashMapUnmanaged(struct { count: usize, lines: usize }) = .empty;
    for (before) |finding| {
        const slot = try old.getOrPut(arena, try key(arena, finding));
        if (!slot.found_existing) slot.value_ptr.* = .{ .count = 0, .lines = 0 };
        slot.value_ptr.count += 1;
        slot.value_ptr.lines = @max(slot.value_ptr.lines, finding.lines);
    }
    var new: std.ArrayList(Finding) = .empty;
    for (now) |finding| {
        if (old.getPtr(try key(arena, finding))) |same| {
            if (same.count > 0 and finding.lines <= same.lines) {
                same.count -= 1;
                continue;
            }
        }
        try new.append(arena, finding);
    }
    return new.items;
}

fn key(arena: Allocator, finding: Finding) ![]const u8 {
    return std.fmt.allocPrint(arena, "{s} {s}", .{ finding.rule, finding.what });
}

/// Add what is wrong with the file to `found`.
fn check(
    arena: Allocator,
    repository: []const u8,
    path: []const u8,
    text: [:0]const u8,
    found: *std.ArrayList(Finding),
) !void {
    const tree = try Ast.parse(arena, text, .{});
    var lines: std.ArrayList([]const u8) = .empty;
    var ends: std.ArrayList(usize) = .empty;
    var it = std.mem.splitScalar(u8, text, '\n');
    while (it.next()) |line| {
        try lines.append(arena, std.mem.trimEnd(u8, line, "\r"));
        try ends.append(arena, it.index orelse text.len);
    }
    const file: File = .{
        .arena = arena,
        .path = path,
        .tree = &tree,
        .lines = lines.items,
        .ends = ends.items,
        .found = found,
    };
    try file.check_lines();
    try file.check_nodes();
    const tests = try file.test_tokens();
    for (bans) |ban| {
        if (!ban.only_library) {
            try file.check_ban(ban, &.{});
        } else if (is_library(path)) {
            try file.check_ban(ban, tests);
        }
    }
    for (boundaries) |boundary| {
        if (!std.mem.eql(u8, boundary.repository, repository)) continue;
        if (!is_under(path, boundary.paths)) continue;
        for (boundary.never) |code| try file.check_ban(.{
            .rule = "boundary",
            .code = code,
            .advice = "this part of the repository must not know it, see docs/adr",
        }, &.{});
    }
}

fn is_library(path: []const u8) bool {
    return std.mem.startsWith(u8, path, "src/") and !std.mem.endsWith(u8, path, "main.zig");
}

fn is_under(path: []const u8, places: []const []const u8) bool {
    for (places) |place| {
        if (std.mem.eql(u8, path, place)) return true;
        if (std.mem.endsWith(u8, place, "/") and std.mem.startsWith(u8, path, place)) return true;
    }
    return false;
}

fn order(a: usize, b: usize) std.math.Order {
    return std.math.order(a, b);
}

const Range = struct { first: Ast.TokenIndex, last: Ast.TokenIndex };

const File = struct {
    arena: Allocator,
    path: []const u8,
    tree: *const Ast,
    lines: []const []const u8,
    /// Where the next line begins.
    ends: []const usize,
    found: *std.ArrayList(Finding),

    fn add(file: File, line: usize, rule: []const u8, advice: []const u8) !void {
        try file.found.append(file.arena, .{
            .path = file.path,
            .line = line + 1,
            .rule = rule,
            .what = std.mem.trim(u8, file.lines[line], " \t"),
            .advice = advice,
        });
    }

    fn check_lines(file: File) !void {
        const in_src = std.mem.startsWith(u8, file.path, "src/");
        if (in_src and !std.mem.startsWith(u8, file.lines[0], "//!")) {
            try file.add(0, "header", "say on the first line, after //!, what the file is for");
        }
        for (file.lines, 0..) |line, i| {
            const columns = std.unicode.utf8CountCodepoints(line) catch line.len;
            // An address cannot be broken.
            if (columns > columns_max and std.mem.find(u8, line, "://") == null) {
                try file.add(i, "line-length", "break the line, 100 columns are the limit");
            }
            const comment = std.mem.find(u8, line, "// ") orelse continue;
            if (std.mem.startsWith(u8, line[comment + 3 ..], "FIXME")) {
                try file.add(i, "fixme", "fix it, or make an issue of it");
            }
        }
    }

    fn check_nodes(file: File) !void {
        const tree = file.tree;
        for (0..tree.nodes.len) |i| {
            const node: Ast.Node.Index = @fromBackingInt(@as(u32, @intCast(i)));
            if (tree.nodeTag(node) == .fn_decl) {
                try file.check_length(node);
            } else {
                try file.check_errors(node);
                try file.check_layout(node);
            }
        }
    }

    fn check_length(file: File, node: Ast.Node.Index) !void {
        var buffer: [1]Ast.Node.Index = undefined;
        const function = file.tree.fullFnProto(&buffer, node).?;
        // It stands for a container. What is in it is measured by itself.
        if (file.returns(function, "type")) return;
        const first = file.line_of(function.firstToken());
        const lines = file.line_of(file.tree.lastToken(node)) - first + 1;
        if (lines <= function_lines_max) return;
        try file.found.append(file.arena, .{
            .path = file.path,
            .line = first + 1,
            .rule = "function-length",
            .what = file.tree.tokenSlice(function.name_token.?),
            .lines = lines,
            .advice = "split it, 70 lines are the limit",
        });
    }

    fn check_errors(file: File, node: Ast.Node.Index) !void {
        var buffer: [1]Ast.Node.Index = undefined;
        const function = file.tree.fullFnProto(&buffer, node) orelse return;
        if (function.visib_token == null or !file.returns(function, "anyerror")) return;
        const line = file.line_of(function.firstToken());
        try file.add(line, "any-error", "name the errors, so that callers can switch on them");
    }

    fn returns(file: File, function: Ast.full.FnProto, kind: []const u8) bool {
        const returned = function.ast.return_type.unwrap() orelse return false;
        return std.mem.eql(u8, file.tree.tokenSlice(file.tree.firstToken(returned)), kind);
    }

    /// The bytes of an `extern` or `packed` struct leave the program, and usize is not the same
    /// size everywhere.
    fn check_layout(file: File, node: Ast.Node.Index) !void {
        var buffer: [2]Ast.Node.Index = undefined;
        const tree = file.tree;
        const container = tree.fullContainerDecl(&buffer, node) orelse return;
        if (container.layout_token == null) return;
        for (container.ast.members) |member| {
            const field = tree.fullContainerField(member) orelse continue;
            const kind = field.ast.type_expr.unwrap() orelse continue;
            if (!std.mem.eql(u8, tree.tokenSlice(tree.firstToken(kind)), "usize")) continue;
            try file.add(file.line_of(tree.firstToken(member)), "layout", "take u32 or u64");
        }
    }

    fn line_of(file: File, token: Ast.TokenIndex) usize {
        const start = file.tree.tokenStart(token);
        return std.sort.upperBound(usize, file.ends, @as(usize, start), order);
    }

    fn test_tokens(file: File) ![]const Range {
        const tree = file.tree;
        var ranges: std.ArrayList(Range) = .empty;
        for (0..tree.nodes.len) |i| {
            const node: Ast.Node.Index = @fromBackingInt(@as(u32, @intCast(i)));
            if (tree.nodeTag(node) != .test_decl) continue;
            const range: Range = .{ .first = tree.firstToken(node), .last = tree.lastToken(node) };
            try ranges.append(file.arena, range);
        }
        return ranges.items;
    }

    fn check_ban(file: File, ban: Ban, except: []const Range) !void {
        const parts = try file.parts_of(ban.code);
        const tokens = file.tree.tokens;
        if (tokens.len < parts.len) return;
        next: for (0..tokens.len - parts.len) |i| {
            const token: Ast.TokenIndex = @intCast(i);
            for (parts, 0..) |part, j| {
                const other = file.tree.tokenSlice(token + @as(Ast.TokenIndex, @intCast(j)));
                if (!std.mem.eql(u8, part, other)) continue :next;
            }
            for (except) |range| if (range.first <= token and token <= range.last) continue :next;
            const line = file.line_of(token);
            if (ban.with_reason and file.has_reason(line)) continue;
            try file.add(line, ban.rule, ban.advice);
        }
    }

    fn parts_of(file: File, code: [:0]const u8) ![]const []const u8 {
        var parts: std.ArrayList([]const u8) = .empty;
        var tokenizer: std.zig.Tokenizer = .init(code);
        while (true) {
            const token = tokenizer.next();
            if (token.tag == .eof) return parts.items;
            try parts.append(file.arena, code[token.loc.start..token.loc.end]);
        }
    }

    fn has_reason(file: File, line: usize) bool {
        if (std.mem.find(u8, file.lines[line], "// ") != null) return true;
        if (line == 0) return false;
        return std.mem.startsWith(u8, std.mem.trimStart(u8, file.lines[line - 1], " \t"), "// ");
    }
};

const testing = std.testing;

inline fn times(comptime text: []const u8, comptime count: usize) []const u8 {
    comptime {
        var all: []const u8 = "";
        for (0..count) |_| all = all ++ text;
        return all;
    }
}

/// The rules that `text` breaks as `path`, one to a line, with the line.
fn expect_found(
    expected: []const u8,
    repository: []const u8,
    path: []const u8,
    text: [:0]const u8,
) !void {
    var arena: std.heap.ArenaAllocator = .init(testing.allocator);
    defer arena.deinit();
    var found: std.ArrayList(Finding) = .empty;
    try check(arena.allocator(), repository, path, text, &found);
    var actual: Io.Writer.Allocating = .init(arena.allocator());
    for (found.items) |finding| {
        try actual.writer.print("{d} {s}\n", .{ finding.line, finding.rule });
    }
    try testing.expectEqualStrings(expected, actual.written());
}

test "a file that is fine" {
    try expect_found("", "zr", "src/a.zig",
        \\//! Adds numbers.
        \\const std = @import("std");
        \\
        \\pub fn add(a: u32, b: u32) u32 {
        \\    // The caller has checked both.
        \\    return std.math.add(u32, a, b) catch unreachable;
        \\}
        \\
        \\test add {
        \\    std.debug.print("{d}", .{add(1, 2)});
        \\    while (true) break;
        \\}
        \\
    );
}

test "what is banned in code may stand in a text and in a comment" {
    try expect_found("", "zr", "src/a.zig",
        \\//! Says `catch unreachable`.
        \\const a = "catch unreachable";
        \\const b =
        \\    \\ std.debug.print("a")
        \\;
        \\
    );
}

test "each ban" {
    try expect_found(
        \\3 unreachable
        \\5 unreachable
        \\7 panic
        \\8 endless-loop
        \\9 print
        \\10 error-compared
        \\11 error-compared
        \\2 self
        \\12 own-io
        \\
    , "zr", "src/a.zig",
        \\//! Bad.
        \\const Self = @This();
        \\const a = b catch unreachable;
        \\const c = switch (d) {
        \\    else => unreachable,
        \\};
        \\fn e() void { @panic("f"); }
        \\fn g() void { while (true) {} }
        \\fn h() void { std.debug.print("", .{}); }
        \\const i = j == error.K;
        \\const l = m != error.N;
        \\const o: std.Io.Threaded = undefined;
        \\
    );
}

test "a test program and main may print, panic and pick an Io" {
    const text =
        \\//! Runs.
        \\const o: std.Io.Threaded = undefined;
        \\fn e() void { @panic("f"); }
        \\fn h() void { std.debug.print("", .{}); }
        \\
    ;
    for ([_][]const u8{ "tests/a.zig", "bench/a.zig", "build.zig", "src/main.zig" }) |path| {
        try expect_found("", "zr", path, text);
    }
}

test "the first line, long lines and FIXME" {
    const long = "// " ++ times("a", 97);
    const wide = "// " ++ times("가", 97);
    const address = "// https://example.com/" ++ times("a", 97);
    const text = long ++ "\n" ++ wide ++ "\n" ++ long ++ "a\n" ++ address ++
        "\n// " ++ "FIXME later\n";
    try expect_found("1 header\n3 line-length\n5 fixme\n", "zr", "src/a.zig", text);
    try expect_found("", "zr", "tests/a.zig", "const a = 1;\n");
}

test "a function has 70 lines at most" {
    const start = "//! A.\nfn a() void {\n";
    const right = start ++ times("    b();\n", 68) ++ "}\n";
    const long = start ++ times("    b();\n", 69) ++ "}\n";
    try expect_found("", "zr", "src/a.zig", right);
    try expect_found("2 function-length\n", "zr", "src/a.zig", long);
    const fields = times("        a: T,\n", 80);
    const of_type = "//! A.\nfn A(T: type) type {\n    return struct {\n" ++ fields ++
        "    };\n}\n";
    try expect_found("", "zr", "src/a.zig", of_type);
}

test "errors and layouts that others see" {
    try expect_found("2 any-error\n6 layout\n", "zr", "src/a.zig",
        \\//! A.
        \\pub fn a() anyerror!void {}
        \\fn b() anyerror!void {}
        \\const c = struct { d: usize };
        \\const e = extern struct {
        \\    f: usize,
        \\    g: u64,
        \\};
        \\
    );
}

test "a boundary holds in its own repository, also in the tests of the file" {
    const text = "//! A.\nconst Io = std.Io;\ntest { _ = std.Io; }\n";
    try expect_found("2 boundary\n3 boundary\n", "synod", "src/raft/node.zig", text);
    try expect_found("", "synod", "src/driver.zig", text);
    try expect_found("", "zr", "src/raft/node.zig", text);
}

test "only what was not there before is told" {
    var arena: std.heap.ArenaAllocator = .init(testing.allocator);
    defer arena.deinit();
    const line: Finding = .{
        .path = "a",
        .line = 1,
        .rule = "panic",
        .what = "@panic()",
        .advice = "",
    };
    const function: Finding = .{
        .path = "a",
        .line = 1,
        .rule = "function-length",
        .what = "run",
        .lines = 90,
        .advice = "",
    };
    var longer = function;
    longer.lines = 91;
    var moved = line;
    moved.path = "b";
    const before = [_]Finding{ line, function };
    const same = try only_new(arena.allocator(), &.{ function, moved }, &before);
    try testing.expectEqual(0, same.len);
    const one_more = try only_new(arena.allocator(), &.{ line, moved }, &before);
    try testing.expectEqual(1, one_more.len);
    const new = try only_new(arena.allocator(), &.{ longer, line }, &before);
    try testing.expectEqual(1, new.len);
    try testing.expectEqual(91, new[0].lines);
}
