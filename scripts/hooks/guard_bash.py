#!/usr/bin/env python3
"""PreToolUse guard for Bash in a citadel session (.claude/settings.json). Exit 2 blocks the call
before permission rules apply.

Blocks: force pushes; pushes that would land on main (explicit refspec, or a bare push while HEAD is
main); git add -A/--all/.; reset --hard; clean -f; history rewrites; deleting wip/* or plan/*
branches; merging PRs that are on hold, draft, from a fork or by another author; rm -rf of the
workspace or of a repo in it; AI attribution in what a git or gh command publishes. It protects data
and history. It does not ask for approvals: a session merges its own PRs (protocol/LINEAR.md).

The command is split into simple commands, and `cd` is followed, so quoted text and other commands on
the same line do not trigger a rule. It does not look inside "$(...)", eval or scripts: this is a
seat belt, not a sandbox.
"""
import json
import os
import re
import shlex
import subprocess
import sys

HOME = os.path.expanduser("~")
CITADEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
OWNER = "yusa-imit"

ATTRIBUTION = re.compile(
    r"co-authored-by:[^\n]*(claude|anthropic)|generated (with|by|using) \[?claude|\U0001F916"
    r"|claude\.com/claude-code|claude\.ai/code|claude-session:", re.IGNORECASE)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)??\s*\2(?=\s|$|\))", re.DOTALL)
# $(cat msg.txt), $(< msg.txt)
SUBSTITUTED_FILE = re.compile(r"\$\(\s*(?:cat\s+|<\s*)([^\s)]+)\s*\)")
GIT_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
MERGE_VALUE_FLAGS = {"-R", "--repo", "-b", "--body", "-F", "--body-file", "-t", "--subject", "-A",
                     "--author-email", "--match-head-commit"}
FILE_FLAGS = {"--file", "--body-file", "--notes-file", "--input"}
GH_PUBLISHES = {"create", "edit", "comment", "merge", "review", "close", "reopen"}
SHELL_WORDS = {"do", "then", "else", "{", "!", "time", "sudo", "command", "nohup"}
OPERATOR = re.compile(r"[;&|()<>\n]+")


def block(why):
    print(f"BLOCKED by kingdom guard: {why}. Command: {' '.join(CMD.split())[:200]}",
          file=sys.stderr)
    sys.exit(2)


def tokens_of(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:  # unbalanced quote
        return re.findall(r"[;&|()<>\n]+|[^\s;&|()<>]+", command)


def path_in(base, path):
    return os.path.join(base, os.path.expanduser(path.replace("$HOME", HOME)))


def simple_commands(command, cwd):
    """Yields (argv, stdin_file, directory) for each simple command, following `cd`."""
    argv, stdin, skip_as = [], None, None
    for token in tokens_of(HEREDOC.sub(r" \3\n", command.replace("\\\n", " "))) + ["\n"]:
        if skip_as is not None and not OPERATOR.fullmatch(token):
            stdin = token if skip_as == "<" else stdin
            skip_as = None
        elif OPERATOR.fullmatch(token) and token[0] in "<>" or token in ("&>", "&>>"):
            if argv and argv[-1].isdigit():
                argv.pop()  # the 2 of 2>&1
            skip_as = token
        elif OPERATOR.fullmatch(token):
            while argv and (argv[0] in SHELL_WORDS or re.match(r"\w+=", argv[0])):
                argv.pop(0)
            if argv:
                yield argv, stdin, cwd
                if argv[0] in ("cd", "pushd") and len(argv) > 1:
                    cwd = path_in(cwd, argv[1])
            argv, stdin, skip_as = [], None, None
        else:
            argv.append(token)


def positionals(args, value_flags=()):
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in value_flags:
            skip = True
        elif not a.startswith("-") or a == "-":
            out.append(a)
    return out


def has_flag(args, short, *long):
    """True for -f, a cluster like -xdf, or one of the long forms (with or without =value)."""
    cluster = rf"-[a-zA-Z]*[{short}][a-zA-Z]*" if short else r"(?!)"
    return any(a.split("=")[0] in long or re.fullmatch(cluster, a) for a in args)


# ── AI attribution ─────────────────────────────────────────────────────────────
def check_attribution(args, stdin, directory):
    """The text it publishes: the whole call, and every file the message is read from."""
    names = [stdin] if stdin else []
    names += SUBSTITUTED_FILE.findall(CMD)
    for flag, value in zip(args, args[1:]):
        if flag in FILE_FLAGS or re.fullmatch(r"-[a-zA-Z]*F", flag):
            names.append(re.sub(r"^\w+=@", "", value))
    names += [a.split("=", 1)[1] for a in args if a.split("=")[0] in FILE_FLAGS and "=" in a]
    text = [CMD]
    for name in names:
        path = path_in(directory, name.strip("'\""))
        if os.path.isfile(path) and os.path.getsize(path) <= 1 << 20:
            with open(path, errors="replace") as f:
                text.append(f.read())
    if ATTRIBUTION.search("\n".join(text)):
        block("no AI attribution in commits, tags, PRs, issues or releases; remove that line")


# ── git ────────────────────────────────────────────────────────────────────────
def current_branch(directory):
    result = subprocess.run(["git", "-C", directory, "symbolic-ref", "--short", "HEAD"],
                            capture_output=True, text=True, timeout=10)
    return result.stdout.strip() or "main"  # fail closed


def check_push(args, directory):
    refs = positionals(args, {"-o", "--push-option", "--receive-pack", "--exec", "--repo"})[1:]
    if has_flag(args, "f", "--force", "--force-with-lease") or any(r[0] == "+" for r in refs):
        block("force push is forbidden")
    targets = [r.split(":")[-1].replace("refs/heads/", "") for r in refs]
    if any(re.match(r"(wip|plan)/", t) for r, t in zip(refs, targets)
           if r[0] == ":" or has_flag(args, "d", "--delete")):
        block("wip/* and plan/* branches are never deleted by the AI")
    if "main" in targets or has_flag(args, "", "--all", "--mirror"):
        block("pushing to main is forbidden; open a PR")
    if (not refs and not has_flag(args, "", "--tags")) or "HEAD" in targets:
        if current_branch(directory) == "main":
            block("pushing the checked-out main is forbidden; push a branch by its name")


def check_git(argv, stdin, directory):
    i = 1
    while i < len(argv) and argv[i].startswith("-"):
        if argv[i] == "-C" and i + 1 < len(argv):
            directory = path_in(directory, argv[i + 1])
        i += 2 if argv[i] in GIT_VALUE_FLAGS else 1
    if i >= len(argv):
        return
    sub, args = argv[i], argv[i + 1:]
    if sub in ("commit", "tag", "notes", "merge"):
        check_attribution(args, stdin, directory)
    elif sub == "push":
        check_push(args, directory)
    elif sub == "add" and (has_flag(args, "A", "--all") or {".", "./"} & set(args)):
        block("git add -A / . is forbidden; add explicit paths")
    elif sub == "reset" and "--hard" in args:
        block("git reset --hard is forbidden")
    elif sub == "clean" and has_flag(args, "f", "--force"):
        block("git clean -f is forbidden")
    elif sub in ("filter-branch", "filter-repo"):
        block("history rewriting is forbidden")
    elif sub == "branch" and has_flag(args, "dD", "--delete"):
        if any(re.match(r"(wip|plan)/", a) for a in args):
            block("wip/* and plan/* branches are never deleted by the AI")


# ── destructive rm ─────────────────────────────────────────────────────────────
def check_rm(args, directory):
    if not has_flag(args, "rR", "--recursive"):
        return
    repos = f"{CITADEL}/repos"
    for target in positionals(args):
        t = os.path.realpath(path_in(directory, re.sub(r"/?\*$", "", target) or
                                     ("/" if target.startswith("/") else ".")))
        roots = ("/", HOME, os.path.dirname(CITADEL), CITADEL, repos)
        if t in roots or os.path.dirname(t) == repos:
            block("refusing to remove the workspace or a repository in it")


# ── gh ─────────────────────────────────────────────────────────────────────────
def check_merge(args, directory):
    selector = positionals(args, MERGE_VALUE_FLAGS)[:1]
    repo = [b for a, b in zip(args, args[1:]) if a in ("-R", "--repo")]
    repo += [a.split("=", 1)[1] for a in args if a.startswith("--repo=")]
    view = ["gh", "pr", "view", *selector, "--json",
            "labels,isDraft,isCrossRepository,author,number"] + (["-R", repo[0]] if repo else [])
    try:
        out = subprocess.run(view, capture_output=True, text=True, timeout=25, cwd=directory).stdout
        info = json.loads(out or "{}")
    except Exception as e:
        block(f"cannot inspect PR ({e})")
    if not info.get("number"):
        block("cannot identify the PR to merge")
    held = any(label["name"] == "hold" for label in info.get("labels", []))
    if held or info.get("isDraft") or info.get("isCrossRepository"):
        block(f"PR #{info['number']} is on hold, a draft or from a fork")
    if (info.get("author") or {}).get("login") != OWNER:
        block("PR author is not the kingdom account")


def check_gh(argv, stdin, directory):
    words = positionals(argv[1:], {"-R", "--repo"})
    if words[:1] == ["api"] or len(words) > 1 and words[1] in GH_PUBLISHES:
        check_attribution(argv[1:], stdin, directory)
    if words[:2] == ["pr", "merge"]:
        args = argv[1:]
        args.remove("pr")
        args.remove("merge")
        check_merge(args, directory)


data = json.load(sys.stdin)
CMD = (data.get("tool_input") or {}).get("command", "") or ""
for command_argv, command_stdin, where in simple_commands(
        CMD, os.path.realpath(data.get("cwd") or os.getcwd())):
    name = os.path.basename(command_argv[0])
    if name == "git":
        check_git(command_argv, command_stdin, where)
    elif name == "gh":
        check_gh(command_argv, command_stdin, where)
    elif name == "rm":
        check_rm(command_argv[1:], where)
sys.exit(0)
