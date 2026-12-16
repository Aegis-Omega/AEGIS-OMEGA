#!/usr/bin/env python3
"""Fail when the head scan has vulnerabilities the base scan does not.

A finding is (ecosystem, package, vulnerability id). Paths are left out, so moving a
lockfile does not count as new. Usage: osv-new-findings.py BASE.json HEAD.json
"""
import json
import sys


def findings(path: str) -> set[tuple[str, str, str]]:
    with open(path) as f:
        data = json.load(f)
    return {(p["package"].get("ecosystem", ""), p["package"]["name"], v["id"])
            for r in data.get("results") or [] for p in r.get("packages") or []
            for v in p.get("vulnerabilities") or []}


def main(base: str, head: str) -> int:
    old, new = findings(base), findings(head)
    added = sorted(new - old)
    print(f"base {len(old)} · head {len(new)} · added {len(added)} · fixed {len(old - new)}")
    for eco, name, vid in added:
        print(f"NEW {vid} {eco}/{name}")
    return 1 if added else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
