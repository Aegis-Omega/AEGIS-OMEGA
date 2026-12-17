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
EXPECTED_PERMISSIONS = {"actions": "read", "security-events": "write", "contents": "read"}
CHECKOUT_REF = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"
SARIF_REF = "github/codeql-action/upload-sarif@915412ff23e8b7659517e607487dbeae018f2934"
PR_IF = "${{ inputs.mode == 'pr' }}"
FULL_IF = "${{ inputs.mode == 'full' }}"
UPLOAD_IF = "${{ !cancelled() && inputs.mode == 'full' && steps.sarif.outcome == 'success' }}"
FULL_GATE_IF = "${{ !cancelled() && inputs.mode == 'full' && steps.scan.outcome == 'success' }}"
# Immutable first-party action refs preserve the branch pinning policy.
ALLOWED_USES = re.compile(r"^(actions|github)/[\w.-]+(/[\w./-]+)?@[0-9a-f]{40}$")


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
        if parsed.get("permissions") != EXPECTED_PERMISSIONS:
            violations.append("top-level permissions must match the startup contract")
        jobs = parsed.get("jobs")
        if not isinstance(jobs, dict):
            violations.append("jobs must be a mapping")
            jobs = {}
        if set(jobs) != set(EXPECTED_REFS):
            violations.append("caller must define exactly scan-scheduled and scan-pr")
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
            if job.get("with") != {"mode": EXPECTED_MODES[job_name]}:
                violations.append(f"{job_name} must pass only mode {EXPECTED_MODES[job_name]}")
            if job.get("permissions") != EXPECTED_PERMISSIONS:
                violations.append(f"{job_name} permissions must match the startup contract")
            if "continue-on-error" in job:
                violations.append(f"{job_name} must propagate failures")
            expected_if = (
                "${{ github.event_name == 'push' || github.event_name == 'schedule' }}"
                if job_name == "scan-scheduled" else
                "${{ github.event_name == 'pull_request' || github.event_name == 'merge_group' }}"
            )
            if job.get("if") != expected_if:
                violations.append(f"{job_name} must retain its event condition")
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
    if not isinstance(parsed, dict):
        return ["local scan workflow root is not a mapping"]
    if parsed.get("permissions") != EXPECTED_PERMISSIONS:
        out.append("local scan permissions must match the startup contract")
    triggers = parsed.get("on")
    if not isinstance(triggers, dict) or set(triggers) != {"workflow_call"}:
        out.append("local scan must only run through workflow_call")
    inputs = (triggers or {}).get("workflow_call", {}).get("inputs", {})
    if (not isinstance(inputs, dict) or set(inputs) != {"mode"}
            or inputs["mode"].get("type") != "string"
            or inputs["mode"].get("required") != "true"):
        out.append("local scan must require the mode string input")
    env = parsed.get("env") if isinstance(parsed, dict) else None
    if not (isinstance(env, dict) and env.get("OSV_VERSION") == "v2.3.0"
            and env.get("OSV_SHA256") == "e774e5770c31d60745c067be5f69bf3b46641b6d0e0ed87fd65e569cda35dc50"):
        out.append("local scan must retain the reviewed OSV_VERSION and OSV_SHA256")
    if "sha256sum -c" not in text:
        out.append("local scan must check the binary's SHA-256")
    jobs = parsed.get("jobs") if isinstance(parsed, dict) else None
    if not (isinstance(jobs, dict) and set(jobs) == {"osv-scan"}):
        return out + ["local scan must define only job osv-scan (required context scan-pr / osv-scan)"]
    job = jobs["osv-scan"]
    if not isinstance(job, dict):
        return out + ["local osv-scan job must be a mapping"]
    if any(key in job for key in ("if", "name", "continue-on-error")):
        out.append("local osv-scan must retain its context and propagate failures")
    steps = job.get("steps") or []
    if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
        return out + ["local scan steps must be a list of mappings"]
    named = {step.get("name"): step for step in steps}
    names = [
        "Validate scan mode", "Checkout head", "Checkout base",
        "Install osv-scanner (pinned, hash-checked)", "Scan",
        "Fail on vulnerabilities the change adds", "SARIF report",
        "Upload SARIF", "Fail on full-scan vulnerabilities",
    ]
    if list(named) != names or len(named) != len(steps):
        return out + ["local scan must retain its ordered validation, scan, report and failure steps"]
    for step in steps:
        if "continue-on-error" in step:
            out.append("local scan steps must propagate failures")
    for name, checkout_path in (("Checkout head", "head"), ("Checkout base", "base")):
        step = named[name]
        opts = step.get("with", {})
        if (step.get("uses") != CHECKOUT_REF or opts.get("path") != checkout_path
                or opts.get("persist-credentials") != "false"):
            out.append(f"{name} must use the reviewed SHA and disable persisted credentials")
    if (named["Checkout base"].get("if") != PR_IF
            or named["Checkout base"].get("with", {}).get("ref") !=
            "${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha }}"):
        out.append("base checkout must use the event's exact base SHA in PR mode")
    mode_env = {"SCAN_MODE": "${{ inputs.mode }}"}
    if (named["Validate scan mode"].get("env") != mode_env
            or 'pr|full)' not in named["Validate scan mode"].get("run", "")
            or 'exit 2' not in named["Validate scan mode"].get("run", "")):
        out.append("local scan must reject unsupported modes")
    scan = named["Scan"]
    scan_run = scan.get("run", "")
    if (scan.get("id") != "scan" or scan.get("env") != mode_env
            or 'scan source -r --format json "$1"' not in scan_run
            or 'if [ "$rc" -gt 1 ]' not in scan_run
            or 'exit "$rc"' not in scan_run or '"$2.exitcode"' not in scan_run
            or 'scan head "$RUNNER_TEMP/head.json"' not in scan_run
            or 'scan base "$RUNNER_TEMP/base.json"' not in scan_run):
        out.append("local scan must recursively scan both trees and reject scanner errors")
    pr_gate = named["Fail on vulnerabilities the change adds"]
    if (pr_gate.get("if") != PR_IF or pr_gate.get("run") !=
            'python3 head/scripts/osv-new-findings.py "$RUNNER_TEMP/base.json" "$RUNNER_TEMP/head.json"'):
        out.append("PR mode must fail on new vulnerability occurrences")
    sarif = named["SARIF report"]
    if (sarif.get("id") != "sarif" or sarif.get("if") != FULL_IF
            or 'scan source -r --format sarif head' not in sarif.get("run", "")
            or 'if [ "$rc" -gt 1 ]' not in sarif.get("run", "")
            or 'exit "$rc"' not in sarif.get("run", "")
            or '"$RUNNER_TEMP/sarif.exitcode"' not in sarif.get("run", "")):
        out.append("full mode must preserve SARIF while rejecting scanner errors")
    upload = named["Upload SARIF"]
    if upload.get("if") != UPLOAD_IF or upload.get("uses") != SARIF_REF:
        out.append("full mode must upload completed SARIF with the reviewed action SHA")
    full_gate = named["Fail on full-scan vulnerabilities"]
    gate_run = full_gate.get("run", "")
    if (full_gate.get("if") != FULL_GATE_IF
            or 'python3 head/scripts/osv-new-findings.py "$RUNNER_TEMP/empty-base.json" "$RUNNER_TEMP/head.json"' not in gate_run
            or 'test "$(cat "$RUNNER_TEMP/head.json.exitcode")" -eq 0' not in gate_run
            or 'test "$(cat "$RUNNER_TEMP/sarif.exitcode")" -eq 0' not in gate_run):
        out.append("full mode must retain fail-on-vuln semantics after report upload")
    for job in jobs.values():
        for step in (job.get("steps") or []) if isinstance(job, dict) else []:
            uses = step.get("uses") if isinstance(step, dict) else None
            if uses is not None and not ALLOWED_USES.fullmatch(uses):
                out.append(f"local scan action must use an immutable first-party ref: {uses}")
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
