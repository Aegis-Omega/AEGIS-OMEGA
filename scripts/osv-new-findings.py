#!/usr/bin/env python3
"""Fail when the head scan has vulnerabilities the base scan does not.

A finding is (ecosystem, package, vulnerability id), counted per occurrence. Paths are left
out, so moving a lockfile does not count as new; spreading a known finding to one more
lockfile does. Usage: osv-new-findings.py BASE.json HEAD.json
"""
import json
import sys
from collections import Counter


def findings(path: str) -> Counter:
    with open(path) as f:
        data = json.load(f)
    return Counter((p["package"].get("ecosystem", ""), p["package"]["name"], v["id"])
                   for r in data.get("results") or [] for p in r.get("packages") or []
                   for v in p.get("vulnerabilities") or [])


def main(base: str, head: str) -> int:
    old, new = findings(base), findings(head)
    added = new - old
    print(f"base {sum(old.values())} · head {sum(new.values())} · added {sum(added.values())}"
          f" · fixed {sum((old - new).values())}")
    for (eco, name, vid), n in sorted(added.items()):
        print(f"NEW {vid} {eco}/{name} +{n}")
    return 1 if added else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
