#!/bin/bash
# SessionStart (startup|resume|compact): short, factual orientation for the agent.
# Replaces the per-prompt ritual text and the post-compact skill dump.
set -uo pipefail
REPO="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"

BRANCH=$(git -C "$REPO" branch --show-current 2>/dev/null || echo "?")
DIRTY=$(git -C "$REPO" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
HASHES="unchecked"
if [ -f "$REPO/sovereign-omega-v2/scripts/verify-hashes.mjs" ]; then
  if (cd "$REPO/sovereign-omega-v2" && node scripts/verify-hashes.mjs >/dev/null 2>&1); then HASHES="ok"; else HASHES="FAILED"; fi
fi
AUDIT="none"
[ -f "$REPO/.claude/metacog/chain.mjs" ] && AUDIT=$(node "$REPO/.claude/metacog/chain.mjs" certify 2>/dev/null | python3 -c '
import json, sys
try:
    c = json.load(sys.stdin); print("%s entries, valid=%s" % (c.get("entry_count", 0), str(c.get("is_valid")).lower()))
except Exception:
    print("unreadable")')

BRANCH="$BRANCH" DIRTY="$DIRTY" HASHES="$HASHES" AUDIT="$AUDIT" python3 -c '
import json, os
e = os.environ
ctx = ("AEGIS session context | branch %s | uncommitted %s | frozen-file hashes %s | audit log %s\n"
       % (e["BRANCH"], e["DIRTY"], e["HASHES"], e["AUDIT"]) +
       "Rules: AGENTS.md (working model, push path, merge gate). Never push to main; "
       "merge only on scripts/merge_gate.py ADMIT.")
if e["HASHES"] == "FAILED":
    ctx += "\nT0_ABORT: verify-hashes.mjs failed; a frozen constitutional file differs. Stop and report."
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))'
exit 0
