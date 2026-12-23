#!/bin/bash
# PreToolUse Write|Edit: hard denies only, no advisory text.
#  - frozen constitutional files (SHA-256 anchored; change only with /guardian APPROVED)
#  - .env files and private keys (never committed, never written by an agent)
set -uo pipefail

FILE_PATH=$(python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
except Exception:
    print("")
' 2>/dev/null)
[ -z "$FILE_PATH" ] && exit 0

REASON=""
if echo "$FILE_PATH" | grep -qE '(^|/)python/(gate|dna|router)\.py$'; then
  REASON="$(basename "$FILE_PATH") is a frozen constitutional file (SHA-256 anchored). Change it only with /guardian APPROVED; check with: cd sovereign-omega-v2 && node scripts/verify-hashes.mjs"
elif echo "$FILE_PATH" | grep -qE '(^|/)\.env(\.[A-Za-z0-9_-]+)?$' && ! echo "$FILE_PATH" | grep -qE '\.env\.(example|sample|template)$'; then
  REASON="$(basename "$FILE_PATH") holds secrets. Agents never write .env files; put the variable name in .env.example and ask the operator."
elif echo "$FILE_PATH" | grep -qE '\.(pem|key|p12|pfx)$|(^|/)id_(rsa|ed25519|ecdsa)$'; then
  REASON="$(basename "$FILE_PATH") looks like a private key. Agents never write key material."
fi

[ -z "$REASON" ] && exit 0
REASON="$REASON" python3 -c '
import json, os
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
      "permissionDecision": "deny", "permissionDecisionReason": os.environ["REASON"]}}))'
exit 0
