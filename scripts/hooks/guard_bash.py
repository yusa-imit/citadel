#!/usr/bin/env python3
"""PreToolUse guard for Bash in a citadel session (.claude/settings.json). Exit 2 blocks the call
before permission rules apply.

Blocks: force pushes; pushes that would land on main (explicit refspec, or a bare push while HEAD is
main); git add -A/--all/.; reset --hard; clean -f; history rewrites; deleting wip/* or plan/*
branches; merging PRs that are on hold, draft, from a fork or by another author; rm -rf of the
workspace or of a repo in it; AI attribution in what a git or gh command publishes. It protects data
and history. It does not ask for approvals: a session merges its own PRs (protocol/LINEAR.md). This is
a text matcher, not a policy engine.
"""
import json
import os
import re
import subprocess
import sys

data = json.load(sys.stdin)
cmd = (data.get("tool_input") or {}).get("command", "") or ""
cwd = os.path.realpath(data.get("cwd") or os.getcwd())
flat = " ".join(cmd.split())
HOME = os.path.expanduser("~")
CITADEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def block(why):
    print(f"BLOCKED by kingdom guard: {why}. Command: {flat[:200]}", file=sys.stderr)
    sys.exit(2)


# ── AI attribution ─────────────────────────────────────────────────────────────
ATTRIBUTION = re.compile(
    r"co-authored-by:[^\n]*(claude|anthropic)|generated (with|by) \[?claude|\U0001F916"
    r"|claude\.com/claude-code|claude\.ai/code|claude-session:", re.IGNORECASE)
PUBLISHES = re.compile(r"\bgit\b[^|;&]*\b(commit|tag|notes)\b|\bgh\s+(pr|issue|release|api|gist)\b")
# -F msg.txt, --file=msg.txt, --body-file msg.md, --notes-file msg.md, -F body=@msg.md
TEXT_FILE = re.compile(r"(?:\s-F|--file|--body-file|--notes-file|--input)[\s=]+(?:\w+=@)?(\S+)")


def published_text(command):
    """The command itself plus every readable file it takes its message from."""
    parts = [command]
    bases = [cwd] + [os.path.join(cwd, os.path.expanduser(d))
                     for d in re.findall(r"(?:\bcd|\s-C)\s+([^\s;&|]+)", command)]
    for name in TEXT_FILE.findall(command):
        name = os.path.expanduser(name.strip("'\""))
        for base in bases:
            path = os.path.join(base, name)
            if os.path.isfile(path) and os.path.getsize(path) <= 1 << 20:
                with open(path, errors="replace") as f:
                    parts.append(f.read())
                break
    return "\n".join(parts)


if PUBLISHES.search(flat) and ATTRIBUTION.search(published_text(cmd)):
    block("no AI attribution in commits, tags, PRs, issues or releases; remove that line and retry")

# ── git ────────────────────────────────────────────────────────────────────────
GIT = r"\bgit\b(?:\s+-C\s+\S+)?[^|;&]*?"
if re.search(GIT + r"\bpush\b[^|;&]*(\s--force\b|\s--force-with-lease\b|\s-f\b|\s\+\S)", flat):
    block("force push is forbidden")
# explicit refspec whose destination is main
if re.search(GIT + r"\bpush\b(?:\s+-\S+)*(?:\s+\S+)?\s+\+?(?:\S+:)?(?:refs/heads/)?main(?:\s|$)", flat):
    block("pushing to main is forbidden; open a PR")
# bare push (no refspec, or HEAD) while the checked-out branch is main
pm = re.search(GIT + r"\bpush\b(.*?)(?:$|[|;&])", flat)
if pm:
    toks = [t for t in pm.group(1).split() if not t.startswith("-")]
    dest = toks[1] if len(toks) > 1 else "HEAD"
    if dest == "HEAD" or ":" not in dest and dest == "":
        where = cwd
        for d in re.findall(r"(?:^|[;&|(]\s*)cd\s+([^\s;&|]+)", flat[:pm.start()] + " "):
            where = os.path.join(where, os.path.expanduser(d.strip("'\"")))
        target = re.search(r"\bgit\s+-C\s+(\S+)[^|;&]*?\bpush\b", pm.group(0))
        if target:
            where = os.path.join(where, os.path.expanduser(target.group(1).strip("'\"")))
        branch = "main"  # fail closed
        try:
            branch = subprocess.run(["git", "-C", where, "symbolic-ref", "--short", "HEAD"],
                                    capture_output=True, text=True, timeout=10).stdout.strip() or "main"
        except Exception:
            pass
        if branch == "main":
            block("pushing the checked-out main is forbidden; work on a branch and open a PR")
if re.search(GIT + r"\badd\b[^|;&]*(\s-A\b|\s--all\b|\s\.(\s|$))", flat):
    block("git add -A / . is forbidden; add explicit paths")
if re.search(GIT + r"\breset\b[^|;&]*--hard", flat):
    block("git reset --hard is forbidden")
if re.search(GIT + r"\bclean\b[^|;&]*\s-[a-zA-Z]*f", flat):
    block("git clean -f is forbidden")
if re.search(GIT + r"\b(filter-branch|filter-repo)\b", flat):
    block("history rewriting is forbidden")
if re.search(GIT + r"\bbranch\b[^|;&]*\s-[dD]\b[^|;&]*\b(wip|plan)/", flat) or re.search(GIT + r"\bpush\b[^|;&]*(--delete[^|;&]*\b(wip|plan)/|\s:(wip|plan)/)", flat):
    block("wip/* and plan/* branches are never deleted by the AI")

# ── destructive rm ────────────────────────────────────────────────────────────
for target in re.findall(r"\brm\b[^|;&]*\s-[a-zA-Z]*[rR][a-zA-Z]*\s+((?:\S+\s*)+)", flat):
    for tok in target.split():
        if tok.startswith("-"):
            continue
        t = os.path.expanduser(tok.replace("$HOME", HOME)).rstrip("/") or "/"
        t = os.path.realpath(t if t.startswith("/") else os.path.join(cwd, t))
        repos = f"{CITADEL}/repos"
        if t in ("/", HOME, os.path.dirname(CITADEL), CITADEL, repos) or os.path.dirname(t) == repos:
            block("refusing to remove the workspace or a repository in it")

# ── gh pr merge, any form ─────────────────────────────────────────────────────
if re.search(r"\bgh\s+pr\s+merge\b", flat):
    tail = flat.split("pr merge", 1)[1]
    repo_m = re.search(r"(?:-R|--repo)\s+(\S+)", tail)
    toks = [t for t in tail.split() if not t.startswith("-") and (not repo_m or t != repo_m.group(1))]
    selector = toks[0] if toks else None
    fields = "labels,isDraft,isCrossRepository,author,number"
    args = ["gh", "pr", "view"] + ([selector] if selector else []) + ["--json", fields]
    if repo_m:
        args += ["-R", repo_m.group(1)]
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=25, cwd=cwd).stdout
        info = json.loads(out or "{}")
    except Exception as e:
        block(f"cannot inspect PR ({e})")
    if not info.get("number"):
        block("cannot identify the PR to merge")
    held = any(l["name"] == "hold" for l in info.get("labels", []))
    if held or info.get("isDraft") or info.get("isCrossRepository"):
        block(f"PR #{info['number']} is on hold, a draft or from a fork")
    if (info.get("author") or {}).get("login") != "yusa-imit":
        block("PR author is not the kingdom account")
sys.exit(0)
