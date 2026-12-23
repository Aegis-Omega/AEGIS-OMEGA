#!/bin/bash
# PreToolUse: same frozen-file and secret guard as the repository root.
# The hook input arrives as JSON on stdin and passes straight through.
exec bash "$(dirname "${BASH_SOURCE[0]}")/../../../.claude/hooks/pre-write-tier.sh"
