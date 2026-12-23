#!/usr/bin/env python3
"""PostToolUse audit trail.

One entry per mutating tool call (Bash, Write, Edit, ...) in the hash-chained, gitignored
log .claude/metacog/chain.jsonl (chain.mjs: tamper-evident; `certify` re-walks it).
Records tool, outcome and target. Command text is truncated and obvious secrets are masked.
Never blocks the agent: any failure exits 0.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MASKS = [
    (re.compile(r"(?i)(authorization\s*[:=]\s*)[^\"'\n]+"), r"\1***"),
    (re.compile(r"(?i)(bearer\s+)\S+"), r"\1***"),
    (re.compile(r"(?i)((?:token|secret|password|passwd|api[_-]?key)\w*\s*[=:]\s*)\S+"), r"\1***"),
    (re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})\b"), "***"),
]


def redact(text: str) -> str:
    for pattern, repl in MASKS:
        text = pattern.sub(repl, text)
    return text


def entry(payload: dict) -> str:
    tool = payload.get("tool_name", "?")
    ti = payload.get("tool_input") or {}
    tr = payload.get("tool_response")
    target = redact(str(ti.get("command", ""))) if tool == "Bash" else str(ti.get("file_path", ""))
    ok = not (isinstance(tr, dict) and (tr.get("is_error") or tr.get("interrupted")))
    return f"tool:{tool} ok:{str(ok).lower()} target:{target[:200]}".replace("\n", " ")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
        chain = repo / ".claude" / "metacog" / "chain.mjs"
        if chain.is_file():
            subprocess.run(["node", str(chain), "observe", "EXECUTIVE", "T2", entry(payload)],
                           capture_output=True, timeout=8, check=False)
    except Exception:  # noqa: BLE001 - auditing must never block the agent
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
