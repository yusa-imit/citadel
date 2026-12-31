#!/usr/bin/env python3
"""Work across the nine Zig repos under repos/ (git submodules) from one place.

    scripts/ws.py setup                      # init submodules, put each on main, set safe git config
    scripts/ws.py status                     # one row per repo: branch, dirty, ahead/behind, version, zig
    scripts/ws.py sync                       # fetch all; fast-forward clean repos that are on main
    scripts/ws.py pins [--check]             # who pins which kingdom library; --check exits 1 on a violation
    scripts/ws.py bump <lib> [tag] [--only a,b]   # repin consumers to a release tag (default: newest)
    scripts/ws.py test <repo>... [--local]   # zig build test; --local builds against repos/ instead of the pins
    scripts/ws.py test --affected            # changed repos, plus their consumers built against the change
    scripts/ws.py tidy [repo]... [--all]     # the rules of tiger-style.md, over what differs from origin/main
    scripts/ws.py zig <repo> <args>...       # run the Zig version that repo needs, inside that repo

Dependencies are read from each build.zig.zon; nothing here duplicates them. `--local` uses
`zig build --fork`, which needs Zig 0.16 and one single pin of each library in the build graph.
"""
import argparse
import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys
from collections import namedtuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOGS = ROOT / ".ws" / "logs"
OWNER_URL = "https://github.com/yusa-imit"
FORK_MIN = (0, 16)

Manifest = namedtuple("Manifest", "version zig deps")  # deps: {name: Pin}
Pin = namedtuple("Pin", "kind ref")                    # kind: tag | git | path | other


# ── pure helpers (covered by tests/test_ws.py) ───────────────────────────────
def parse_version(text):
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def parse_pin(body):
    path = re.search(r'\.path\s*=\s*"([^"]*)"', body)
    if path:
        return Pin("path", path.group(1))
    url = re.search(r'\.url\s*=\s*"([^"]*)"', body)
    if not url:
        return Pin("other", "?")
    url = url.group(1)
    tag = re.search(r"/archive/refs/tags/(.+)\.tar\.gz$", url)
    if tag:
        return Pin("tag", tag.group(1))
    if url.startswith("git+"):
        return Pin("git", url.rpartition("#")[2][:9])
    return Pin("other", url)


def braces(text, start):
    """Text inside the brace that opens at or after `start`."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i + 1:j]
    raise ValueError("unbalanced braces")


def parse_manifest(text):
    # Only whole-line comments are stripped: URLs contain "//".
    text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("//"))

    def field(name):
        m = re.search(r"\.%s\s*=\s*\"([^\"]*)\"" % name, text)
        return m.group(1) if m else None

    deps = {}
    m = re.search(r"\.dependencies\s*=\s*\.", text)
    if m:
        block = braces(text, m.end())
        for d in re.finditer(r'\.(?:@"([^"]+)"|(\w+))\s*=\s*\.\{([^{}]*)\}', block):
            deps[d.group(1) or d.group(2)] = parse_pin(d.group(3))
    return Manifest(field("version"), field("minimum_zig_version"), deps)


def kingdom_deps(name, manifests):
    return {d: p for d, p in manifests[name].deps.items() if d in manifests}


def consumers_of(names, manifests):
    """Every repo that reaches one of `names` through kingdom dependencies, excluding `names`."""
    found, frontier = set(), set(names)
    while frontier:
        frontier = {r for r in manifests if set(kingdom_deps(r, manifests)) & frontier} - found - set(names)
        found |= frontier
    return found


def dep_closure(name, manifests):
    seen, todo = set(), [name]
    while todo:
        for d in kingdom_deps(todo.pop(), manifests):
            if d not in seen:
                seen.add(d)
                todo.append(d)
    return seen


def pin_problems(manifests):
    """Violations of `core/rules/00-kingdom.md`: tag pins only, one version per library."""
    out, by_lib = [], {}
    for repo in sorted(manifests):
        for lib, pin in kingdom_deps(repo, manifests).items():
            by_lib.setdefault(lib, {})[repo] = pin
            if pin.kind != "tag":
                out.append(f"{repo} pins {lib} by {pin.kind} ({pin.ref}); use a release tag")
    for lib, pins in sorted(by_lib.items()):
        if len(set(pins.values())) > 1:
            out.append(f"{lib} is pinned to different versions: "
                       + ", ".join(f"{r}={p.ref}" for r, p in sorted(pins.items())))
    return out


def fork_conflicts(name, manifests):
    """Libraries that `name` would reach through more than one pin; --fork fails on those."""
    pins = {}
    for repo in {name} | dep_closure(name, manifests):
        for lib, pin in kingdom_deps(repo, manifests).items():
            pins.setdefault(lib, set()).add(pin)
    return sorted(lib for lib, p in pins.items() if len(p) > 1)


def pick_zig(minimum, available):
    """Newest toolchain with the same major.minor as `minimum`. available: {version: path}."""
    need = parse_version(minimum)
    fits = [v for v in available if need and v[:2] == need[:2] and v >= need]
    return available[max(fits)] if fits else None


# ── environment ──────────────────────────────────────────────────────────────
def git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed in {cwd}:\n{r.stderr.strip()}")
    return r.stdout.strip()


def repo_paths():
    out = git(ROOT, "config", "-f", ".gitmodules", "--get-regexp", r"^submodule\..*\.path$")
    paths = [ROOT / line.split(" ", 1)[1] for line in out.splitlines()]
    return {p.name: p for p in sorted(paths)}


def load():
    repos = repo_paths()
    missing = [n for n, p in repos.items() if not (p / "build.zig.zon").is_file()]
    if missing:
        sys.exit(f"not checked out: {', '.join(missing)} — run: python3 scripts/ws.py setup")
    return repos, {n: parse_manifest((p / "build.zig.zon").read_text()) for n, p in repos.items()}


def toolchains():
    home = pathlib.Path.home()
    found = [shutil.which("zig")] + [str(p) for p in home.glob(".zr/toolchains/zig/*/zig")]
    out = {}
    for path in filter(None, found):
        v = parse_version(subprocess.run([path, "version"], capture_output=True, text=True).stdout)
        if v:
            out.setdefault(v, path)
    return out


def zig_for(name, manifests, available):
    path = pick_zig(manifests[name].zig, available)
    if not path:
        have = ", ".join(".".join(map(str, v)) for v in sorted(available)) or "none"
        sys.exit(f"{name} needs Zig {manifests[name].zig}; installed: {have}")
    return path


def newest_tag(path):
    tags = [t for t in git(path, "tag", "-l", "v*").splitlines() if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
    return max(tags, key=parse_version) if tags else None


def changed_repos(repos):
    """Dirty, or checked out at a commit other than the one citadel records."""
    out = set()
    for name, path in repos.items():
        entry = git(ROOT, "ls-tree", "HEAD", str(path.relative_to(ROOT))).split()
        recorded = entry[2] if entry else None
        if git(path, "status", "--porcelain") or git(path, "rev-parse", "HEAD") != recorded:
            out.add(name)
    return out


def select(names, repos):
    unknown = [n for n in names if n not in repos]
    if unknown:
        sys.exit(f"unknown repo: {', '.join(unknown)} (have: {', '.join(repos)})")
    return names


# ── commands ─────────────────────────────────────────────────────────────────
def cmd_setup(_):
    git(ROOT, "submodule", "update", "--init")
    # Refuse to push a citadel commit that points at a repo commit GitHub does not have yet.
    git(ROOT, "config", "push.recurseSubmodules", "check")
    git(ROOT, "config", "diff.submodule", "log")
    cmd_sync(None)


def cmd_status(_):
    repos, manifests = load()
    changed = changed_repos(repos)
    print(f"{'repo':9} {'branch':32} {'dirty':>5} {'ahead/behind':>12} {'version':>9} {'zig':>7}  citadel pointer")
    for name, path in repos.items():
        branch = git(path, "branch", "--show-current") or "(detached)"
        dirty = len(git(path, "status", "--porcelain").splitlines())
        behind, ahead = git(path, "rev-list", "--left-right", "--count", "origin/main...HEAD").split()
        m = manifests[name]
        print(f"{name:9} {branch[:32]:32} {dirty:5} {ahead + '/' + behind:>12} {m.version:>9} {m.zig:>7}  "
              + ("moved" if name in changed else "ok"))


def sync_one(name, path):
    git(path, "fetch", "-q", "origin")
    if git(path, "status", "--porcelain"):
        return f"{name}: left alone (uncommitted changes)"
    branch = git(path, "branch", "--show-current")
    if not branch:
        merged = subprocess.run(["git", "-C", str(path), "merge-base", "--is-ancestor", "HEAD", "origin/main"])
        if merged.returncode != 0:
            return f"{name}: left alone (detached at a commit that is not on origin/main)"
        git(path, "switch", "-q", "main")
    elif branch != "main":
        return f"{name}: left alone (on {branch})"
    before = git(path, "rev-parse", "HEAD")
    if subprocess.run(["git", "-C", str(path), "merge", "-q", "--ff-only", "origin/main"],
                      capture_output=True).returncode != 0:
        return f"{name}: left alone (main has diverged from origin/main)"
    count = git(path, "rev-list", "--count", f"{before}..HEAD")
    return f"{name}: up to date" if count == "0" else f"{name}: +{count} commits"


def cmd_sync(_):
    repos = repo_paths()
    with concurrent.futures.ThreadPoolExecutor(len(repos)) as pool:
        for line in pool.map(lambda kv: sync_one(*kv), repos.items()):
            print(line)


def cmd_pins(args):
    repos, manifests = load()
    libs = sorted({d for n in manifests for d in kingdom_deps(n, manifests)})
    for lib in libs:
        print(f"{lib} (newest {newest_tag(repos[lib])})")
        for repo in repos:
            pin = kingdom_deps(repo, manifests).get(lib)
            if pin:
                print(f"  {repo:9} {pin.ref if pin.kind == 'tag' else pin.kind + ':' + pin.ref}")
    problems = pin_problems(manifests)
    for p in problems:
        print("!", p)
    if args.check and problems:
        sys.exit(1)


def cmd_bump(args):
    repos, manifests = load()
    select([args.lib], repos)
    tag = args.tag or newest_tag(repos[args.lib])
    if not tag or not git(repos[args.lib], "tag", "-l", tag):
        sys.exit(f"{args.lib} has no tag {tag}; run sync, or release it first")
    needs = parse_manifest(git(repos[args.lib], "show", f"{tag}:build.zig.zon")).zig
    only = select(args.only.split(","), repos) if args.only else list(repos)
    available, failed = toolchains(), False
    for name in only:
        pin = kingdom_deps(name, manifests).get(args.lib)
        if pin is None:
            continue
        if pin == Pin("tag", tag):
            print(f"{name}: already on {tag}")
        elif parse_version(needs)[:2] > parse_version(manifests[name].zig)[:2]:
            print(f"{name}: skipped, {args.lib} {tag} needs Zig {needs} and {name} is on {manifests[name].zig}")
        elif git(repos[name], "status", "--porcelain", "build.zig.zon"):
            print(f"{name}: skipped, build.zig.zon has uncommitted changes")
        else:
            url = f"{OWNER_URL}/{args.lib}/archive/refs/tags/{tag}.tar.gz"
            r = subprocess.run([zig_for(name, manifests, available), "fetch", f"--save={args.lib}", url],
                               cwd=repos[name], capture_output=True, text=True)
            failed |= r.returncode != 0
            print(f"{name}: {pin.ref} -> {tag}" if r.returncode == 0 else f"{name}: FAILED\n{r.stderr.strip()}")
    sys.exit(1 if failed else 0)


def fork_args(name, repos, manifests):
    if parse_version(manifests[name].zig)[:2] < FORK_MIN:
        return None, f"on Zig {manifests[name].zig}, --fork needs 0.16"
    clash = fork_conflicts(name, manifests)
    if clash:
        return None, f"different pins of {', '.join(clash)} in its build graph; run bump first"
    return [f"--fork={repos[d]}" for d in sorted(dep_closure(name, manifests))], None


def cmd_test(args):
    repos, manifests = load()
    if args.affected == bool(args.repos):
        sys.exit("give repo names or --affected, not both")
    if args.affected:
        changed = changed_repos(repos)
        plan = [(n, False) for n in sorted(changed)] + [(n, True) for n in sorted(consumers_of(changed, manifests))]
        if not plan:
            print("nothing changed")
            return
    else:
        plan = [(n, args.local) for n in select(args.repos, repos)]
    available, jobs, skipped = toolchains(), [], 0
    for name, local in plan:
        extra = []
        if local:
            extra, why = fork_args(name, repos, manifests)
            if extra is None:
                print(f"SKIP {name}: {why}", flush=True)
                skipped += 1
                continue
        jobs.append((name, [zig_for(name, manifests, available), "build", "test", *extra]))
    LOGS.mkdir(parents=True, exist_ok=True)

    def run(job):
        name, argv = job
        log = LOGS / f"{name}.log"
        with log.open("w") as f:
            code = subprocess.run(argv, cwd=repos[name], stdout=f, stderr=subprocess.STDOUT).returncode
        return name, code, log, any(a.startswith("--fork") for a in argv)

    failed = 0
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for done in concurrent.futures.as_completed([pool.submit(run, j) for j in jobs]):
            name, code, log, local = done.result()
            print(f"{'ok  ' if code == 0 else 'FAIL'} {name}{' (local libraries)' if local else ''}", flush=True)
            if code != 0:
                failed += 1
                print("\n".join("    " + l for l in log.read_text(errors="replace").splitlines()[-25:]))
                print(f"    full log: {log.relative_to(ROOT)}", flush=True)
    print(f"{len(jobs) - failed} passed, {failed} failed, {skipped} skipped")
    # A skipped consumer is untested, so an explicit --local request must not look green.
    sys.exit(1 if failed or (skipped and not args.affected) else 0)


def tidy(path, tool, everything):
    """(found something, what the checker says) for what the checkout has and origin/main has not."""
    since = [] if everything else ["--since", git(path, "merge-base", "origin/main", "HEAD")]
    r = subprocess.run([tool, str(path), *since], capture_output=True, text=True)
    return r.returncode != 0, r.stdout + r.stderr


def build_tidy(zig):
    tool = LOGS.parent / "tidy"
    tool.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([zig, "build-exe", ROOT / "scripts" / "tidy.zig", f"-femit-bin={tool}"], check=True)
    return tool


def cmd_tidy(args):
    repos, manifests = load()
    names = select(args.repos, repos) or list(repos)
    tool = build_tidy(zig_for(names[0], manifests, toolchains()))
    with concurrent.futures.ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda n: tidy(repos[n], tool, args.all), names))
    for _, text in results:
        print(text, end="")
    sys.exit(1 if any(found for found, _ in results) else 0)


def cmd_zig(args):
    repos, manifests = load()
    select([args.repo], repos)
    zig = zig_for(args.repo, manifests, toolchains())
    os.chdir(repos[args.repo])
    os.execv(zig, [zig, *args.args])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("setup", cmd_setup), ("status", cmd_status), ("sync", cmd_sync)):
        sub.add_parser(name).set_defaults(fn=fn)
    s = sub.add_parser("pins")
    s.add_argument("--check", action="store_true")
    s.set_defaults(fn=cmd_pins)
    s = sub.add_parser("bump")
    s.add_argument("lib")
    s.add_argument("tag", nargs="?")
    s.add_argument("--only", metavar="REPO,REPO")
    s.set_defaults(fn=cmd_bump)
    s = sub.add_parser("test")
    s.add_argument("repos", nargs="*")
    s.add_argument("--affected", action="store_true")
    s.add_argument("--local", action="store_true")
    s.add_argument("--jobs", type=int, default=2)
    s.set_defaults(fn=cmd_test)
    s = sub.add_parser("tidy")
    s.add_argument("repos", nargs="*")
    s.add_argument("--all", action="store_true", help="old findings too")
    s.set_defaults(fn=cmd_tidy)
    s = sub.add_parser("zig")
    s.add_argument("repo")
    s.add_argument("args", nargs=argparse.REMAINDER)
    s.set_defaults(fn=cmd_zig)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
