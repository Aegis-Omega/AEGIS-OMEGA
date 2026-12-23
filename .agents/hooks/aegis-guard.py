#!/usr/bin/env python3
"""Lightweight PreToolUse guard for Antigravity in AEGIS-OMEGA.

Mirrors the hard repository boundaries in AGENTS.md and .claude/settings.json
with zero external dependencies:
  - Blocks writes to frozen constitutional files, generated manifests,
    .claude/ permission/hook configs, scripts/claude-authority-guard.py,
    and secret .env files (template files remain allowed).
  - Blocks direct git pushes to main/master and force/mirror pushes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

PROTECTED_REL_PATHS = {
    "sovereign-omega-v2/python/gate.py",
    "sovereign-omega-v2/python/dna.py",
    "sovereign-omega-v2/python/router.py",
    ".claude.json",
    "skill-hashes.sha256",
    ".claude/settings.json",
    ".claude/settings.local.json",
    "scripts/claude-authority-guard.py",
}

PROTECTED_REL_PREFIXES = (
    ".claude/hooks/",
)

ALLOWED_ENV_NAMES = {
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.dist",
}

GIT_VALUE_OPTS = {"-c", "-C", "--git-dir", "--work-tree", "--namespace"}

FORCE_FLAGS = {"-f", "--force", "--force-with-lease", "--force-if-includes", "--mirror"}
PROTECTED_BRANCHES = {
    "main",
    "master",
    "refs/heads/main",
    "refs/heads/master",
    "origin/main",
    "origin/master",
}


def allow() -> dict[str, Any]:
    return {"decision": "allow"}


def deny(reason: str) -> dict[str, Any]:
    return {"decision": "deny", "reason": reason}


def check_target_file(target: str) -> dict[str, Any]:
    if not target:
        return allow()

    path = Path(target)
    if not path.is_absolute():
        path = REPO_ROOT / path
    resolved = path.resolve(strict=False)
    base = resolved.name

    if (base == ".env" or base.startswith(".env.")) and base not in ALLOWED_ENV_NAMES:
        return deny(f"Blocked write to secret environment file: {base}")

    try:
        rel = resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return allow()

    if rel in PROTECTED_REL_PATHS:
        return deny(f"Blocked write to protected file ({rel}). Requires explicit operator approval.")

    for prefix in PROTECTED_REL_PREFIXES:
        if rel.startswith(prefix):
            return deny(f"Blocked write inside protected directory ({prefix}).")

    return allow()


def _split_shell_segments(cmd: str) -> list[str]:
    """Split a shell command on unquoted separators (;, &, |, newline) in O(n)."""
    segments: list[str] = []
    buf: list[str] = []
    for ch in cmd:
        if ch in ";\n&|":
            if buf:
                segments.append("".join(buf))
                buf.clear()
        else:
            buf.append(ch)
    if buf:
        segments.append("".join(buf))
    return segments


def _push_args_from_segment(segment: str) -> list[str] | None:
    """Return arguments after `git [opts] push`, or None if segment is not a git push."""
    tokens = segment.split()
    if not tokens or Path(tokens[0]).name.casefold() != "git":
        return None
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == "--":
            i += 1
            break
        if tok in GIT_VALUE_OPTS:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    if i < len(tokens) and tokens[i].casefold() == "push":
        return tokens[i + 1 :]
    return None


def check_command(cmd: str) -> dict[str, Any]:
    if not cmd:
        return allow()

    for segment in _split_shell_segments(cmd):
        args = _push_args_from_segment(segment)
        if not args:
            continue
        for tok in args:
            if tok in FORCE_FLAGS or tok.startswith("--force="):
                return deny(f"Blocked force/mirror git push flag: {tok}")
            if tok.startswith("-"):
                continue
            if tok.startswith("+"):
                return deny(f"Blocked force refspec in git push: {tok}")
            src, sep, dst = tok.partition(":")
            target = (dst if sep else src).strip().casefold()
            if target in PROTECTED_BRANCHES:
                return deny(f"Blocked direct push to protected branch: {tok}")

    return allow()


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps(allow()))
        return 0

    tool_call = payload.get("toolCall") or {}
    name = (tool_call.get("name") or "").strip()
    args = tool_call.get("args") or {}

    if name in {"write_to_file", "replace_file_content"}:
        result = check_target_file(str(args.get("TargetFile") or ""))
    elif name == "run_command":
        result = check_command(str(args.get("CommandLine") or ""))
    else:
        result = allow()

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
