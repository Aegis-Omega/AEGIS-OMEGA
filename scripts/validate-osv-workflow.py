#!/usr/bin/env python3
"""Static startup validator for the AEGIS OSV workflow and its local reusable scan."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

RECEIPT_KIND = "AEGIS_OSV_WORKFLOW_STARTUP_RECEIPT_V1"
LOCAL_REF = "./.github/workflows/osv-scan-local.yml"
EXPECTED_REFS = {"scan-scheduled": LOCAL_REF, "scan-pr": LOCAL_REF}
EXPECTED_MODES = {"scan-scheduled": "full", "scan-pr": "pr"}
# The organization's allowed-actions policy stops third-party actions at startup.
ALLOWED_USES = re.compile(r"^(actions|github)/[\w.-]+(/[\w./-]+)?@[\w.-]+$")


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def validate(path: Path) -> dict[str, Any]:
    violations: list[str] = []
    try:
        parsed = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        if not isinstance(parsed, dict):
            raise ValueError("workflow root is not a mapping")
        if parsed.get("name") != "OSV-Scanner":
            violations.append("workflow name must be OSV-Scanner")
        triggers = parsed.get("on")
        if not isinstance(triggers, dict):
            violations.append("on must be a mapping")
        else:
            for event in ("pull_request", "merge_group", "push", "schedule"):
                if event not in triggers:
                    violations.append(f"missing trigger: {event}")
        permissions = parsed.get("permissions")
        if not isinstance(permissions, dict):
            violations.append("top-level permissions missing")
        else:
            required_permissions = {
                "actions": "read",
                "security-events": "write",
                "contents": "read",
            }
            for name, expected in required_permissions.items():
                if permissions.get(name) != expected:
                    violations.append(f"permission {name} must be {expected}")
        jobs = parsed.get("jobs")
        if not isinstance(jobs, dict):
            violations.append("jobs must be a mapping")
            jobs = {}
        for job_name, expected_ref in EXPECTED_REFS.items():
            job = jobs.get(job_name)
            if not isinstance(job, dict):
                violations.append(f"missing job: {job_name}")
                continue
            actual_ref = job.get("uses")
            if actual_ref != expected_ref:
                violations.append(
                    f"{job_name} reusable workflow ref mismatch: expected {expected_ref}, got {actual_ref}"
                )
            mode = job.get("with", {}).get("mode") if isinstance(job.get("with"), dict) else None
            if mode != EXPECTED_MODES[job_name]:
                violations.append(f"{job_name} must pass mode {EXPECTED_MODES[job_name]}")
        violations.extend(_validate_local(path.parent / "osv-scan-local.yml"))
    except Exception as exc:
        violations.append(f"workflow parse failure: {type(exc).__name__}: {exc}")

    body: dict[str, Any] = {
        "schema_version": "1.0.0",
        "receipt_kind": RECEIPT_KIND,
        "outcome": "ADMITTED" if not violations else "DENIED",
        "workflow_path": path.as_posix(),
        "workflow_sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
        "pinned_refs": EXPECTED_REFS,
        "violation_count": len(set(violations)),
        "violations": sorted(set(violations)),
    }
    body["receipt_hash"] = hashlib.sha256(
        canonical_bytes({"domain": RECEIPT_KIND, "receipt": body})
    ).hexdigest()
    return body


def _validate_local(path: Path) -> list[str]:
    if not path.is_file():
        return [f"missing local scan workflow: {path.as_posix()}"]
    text = path.read_text(encoding="utf-8")
    parsed = yaml.load(text, Loader=yaml.BaseLoader)
    out: list[str] = []
    env = parsed.get("env") if isinstance(parsed, dict) else None
    if not (isinstance(env, dict) and re.fullmatch(r"v\d+\.\d+\.\d+", env.get("OSV_VERSION", ""))
            and re.fullmatch(r"[0-9a-f]{64}", env.get("OSV_SHA256", ""))):
        out.append("local scan must pin OSV_VERSION and OSV_SHA256")
    if "sha256sum -c" not in text:
        out.append("local scan must check the binary's SHA-256")
    jobs = parsed.get("jobs") if isinstance(parsed, dict) else None
    if not (isinstance(jobs, dict) and "osv-scan" in jobs):
        out.append("local scan must define job osv-scan (required context scan-pr / osv-scan)")
        jobs = {}
    for job in jobs.values():
        for step in (job.get("steps") or []) if isinstance(job, dict) else []:
            uses = step.get("uses") if isinstance(step, dict) else None
            if uses is not None and not ALLOWED_USES.match(uses):
                out.append(f"local scan uses a third-party action: {uses}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workflow", default=".github/workflows/osv-scanner.yml")
    parser.add_argument("--output", default="OSV_STARTUP_RECEIPT.json")
    args = parser.parse_args()

    receipt = validate(Path(args.workflow))
    Path(args.output).write_bytes(canonical_bytes(receipt))
    print(f"{receipt['outcome']} {receipt['receipt_hash']}")
    for violation in receipt["violations"]:
        print(f"DENIAL: {violation}", file=sys.stderr)
    return 0 if receipt["outcome"] == "ADMITTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
