#!/usr/bin/env python3
"""CLI boundary for delta packets (used by the MCP server and by humans).

  delta-packet.py verify     < packet-or-list.json   -> chain verification
  delta-packet.py reconcile  < list.json             -> claim reconciliation

Reads JSON on stdin, writes JSON on stdout. Exit 0 whenever it could answer
(a failed verification is an answer); exit 2 on unreadable input.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.sdk import a2a_adapter, delta_packet as dp  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("verify", "reconcile"):
        print("usage: delta-packet.py verify|reconcile < json", file=sys.stderr)
        return 2
    try:
        data = json.load(sys.stdin)
        out = a2a_adapter.process(data)
    except (ValueError, UnicodeDecodeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(out["chain"] if argv[1] == "verify" else out["reconciliation"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
