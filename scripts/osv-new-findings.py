#!/usr/bin/env python3
"""Fail when the head scan has vulnerabilities the base scan does not.

A finding is (ecosystem, package, vulnerability id), counted per occurrence. Paths are left
out, so moving a lockfile does not count as new; spreading a known finding to one more
lockfile does. Usage: osv-new-findings.py BASE.json HEAD.json
"""
import json
import sys
from collections import Counter


def _array(value, field: str) -> list:
    # OSV v2.3.0 serializes nil slices as null and omits empty vulnerabilities.
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field} must be an array or null")
    return value


def findings(path: str) -> Counter:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "results" not in data:
        raise ValueError("scan must be an object with results")
    counted = Counter()
    for result in _array(data["results"], "results"):
        if not isinstance(result, dict) or "packages" not in result:
            raise ValueError("each result must be an object with packages")
        for item in _array(result["packages"], "packages"):
            if not isinstance(item, dict) or not isinstance(item.get("package"), dict):
                raise ValueError("each package entry must have a package object")
            package = item["package"]
            if not all(isinstance(package.get(key), str) for key in ("ecosystem", "name")):
                raise ValueError("package ecosystem and name must be strings")
            for vuln in _array(item.get("vulnerabilities"), "vulnerabilities"):
                if not isinstance(vuln, dict) or not isinstance(vuln.get("id"), str) or not vuln["id"]:
                    raise ValueError("each vulnerability must have a nonempty string id")
                counted[(package["ecosystem"], package["name"], vuln["id"])] += 1
    return counted


def main(base: str, head: str) -> int:
    old, new = findings(base), findings(head)
    added = new - old
    print(f"base {sum(old.values())} · head {sum(new.values())} · added {sum(added.values())}"
          f" · fixed {sum((old - new).values())}")
    for (eco, name, vid), n in sorted(added.items()):
        print(f"NEW {vid} {eco}/{name} +{n}")
    return 1 if added else 0


if __name__ == "__main__":
    try:
        if len(sys.argv) != 3:
            raise ValueError("usage: osv-new-findings.py BASE.json HEAD.json")
        raise SystemExit(main(*sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"Invalid scan input: {exc}", file=sys.stderr)
        raise SystemExit(2)
