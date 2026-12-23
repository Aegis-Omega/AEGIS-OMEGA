#!/usr/bin/env python3
"""Merge gate: decides who may merge a pull request, from evidence.

Replaces the keyword veto ("merge only on an explicit phrase") with a rule that
can be checked by a machine and re-run by anyone:

  ADMIT           an agent may merge. Every condition below holds on the exact head.
  NEEDS_OPERATOR  evidence is fine but the change touches an authority, deploy,
                  payment or policy surface (operator_paths). Stop and report once.
  DENY            do not merge. Reasons say why.

Conditions for ADMIT (all on the same head SHA, re-resolved just before merging):
  not draft · targets the protected base · mergeable · no unresolved review threads
  · no reviewer still requesting changes · every commit status on the head successful
  · not in never_merge · touches no frozen path · at least `min_fresh_checks` check
  runs on the exact head, all successful, every required check present.
A check run for a different head is STALE and is ignored, never counted as a pass.

The gate only decides. It does not merge, and GitHub branch protection still applies.

  merge_gate.py < snapshot.json          evaluate a snapshot
  merge_gate.py --pr OWNER/REPO#N        build the snapshot with `gh`, then evaluate against the
                                         policy on the PR's base commit
With --pr the policy and this evaluator are both taken from the PR's base commit: when the local copy
differs from the base's, the base's copy runs instead; with no gate on the base, ADMIT becomes
NEEDS_OPERATOR. That hand-off only helps a trusted copy: a copy from the PR checkout is the candidate's
and can print ADMIT itself, so load this file from the base branch (AGENTS.md has the command).
Exit codes: 0 ADMIT, 10 NEEDS_OPERATOR, 11 DENY, 2 unusable input.
"""
from __future__ import annotations

import base64
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Optional

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "harness" / "policies" / "merge-policy.v1.json"
GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
NOT_FAILING = {"success", "neutral", "skipped"}  # an optional check may be skipped or neutral


def load_policy(path: Path = POLICY_PATH) -> dict:
    return json.loads(path.read_text())


def policy_digest(policy: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, p) for p in patterns)


def evaluate(pr: Mapping[str, Any], policy: Optional[Mapping[str, Any]] = None) -> dict:
    policy = policy or load_policy()
    deny: list[str] = []
    operator: list[str] = []

    head = pr.get("head_sha")
    if not (isinstance(head, str) and GIT_SHA.match(head)):
        return _result("DENY", ["HEAD_SHA_MISSING"], pr, policy)
    if pr.get("live_head_sha") != head:
        deny.append("HEAD_MOVED_SINCE_SNAPSHOT")

    repo = pr.get("repo")
    repo = repo.lower() if isinstance(repo, str) else None  # GitHub repo names are case-insensitive
    for rule in policy["never_merge"]:
        if repo == rule["repo"].lower() and pr.get("number") == rule["number"]:
            deny.append("NEVER_MERGE_LANE:" + rule["reason"])
    if pr.get("draft") is not False:
        deny.append("DRAFT_OR_UNKNOWN")
    if pr.get("base") != policy["protected_base"]:
        deny.append("BASE_IS_NOT_PROTECTED_BASE")
    if pr.get("mergeable") is not True:
        deny.append("NOT_MERGEABLE_OR_UNKNOWN")
    threads = pr.get("unresolved_threads")
    if not (isinstance(threads, int) and not isinstance(threads, bool)):
        deny.append("REVIEW_THREADS_UNKNOWN")
    elif threads > 0:
        deny.append(f"UNRESOLVED_REVIEW_THREADS:{threads}")

    requested = pr.get("changes_requested")
    if not (isinstance(requested, int) and not isinstance(requested, bool)):
        deny.append("REVIEW_DECISIONS_UNKNOWN")
    elif requested > 0:
        deny.append(f"CHANGES_REQUESTED:{requested}")
    # Commit statuses (e.g. CircleCI, Vercel) are a separate API from check runs.
    statuses = pr.get("statuses")
    if not isinstance(statuses, list):
        deny.append("STATUSES_UNKNOWN")
    else:
        for s in statuses:
            if not isinstance(s, dict) or s.get("state") != "success":
                s = s if isinstance(s, dict) else {}
                deny.append(f"STATUS_NOT_PASSING:{s.get('context')}:{s.get('state')}")

    files = pr.get("files")
    if not isinstance(files, list) or not files:
        deny.append("FILE_LIST_MISSING")
        files = []
    for f in files:
        if _matches(f, policy["frozen_paths"]):
            deny.append(f"FROZEN_PATH:{f}")
        elif _matches(f, policy["operator_paths"]):
            operator.append(f"OPERATOR_SURFACE:{f}")

    checks = [c for c in pr.get("checks") or [] if isinstance(c, dict)]
    fresh = [c for c in checks if c.get("head_sha") == head]
    # A rerun of the same check by the same app supersedes the earlier run (e.g. one cancelled
    # because the PR body was edited); runs without an id are never treated as superseded.
    latest: dict = {}
    for c in fresh:
        if c.get("id") is not None:
            key = (c.get("app"), c.get("name"))
            if key not in latest or c["id"] > latest[key]["id"]:
                latest[key] = c
    fresh = [c for c in fresh if c.get("id") is None or latest[(c.get("app"), c.get("name"))] is c]
    if len(checks) != len(fresh):
        deny_note = f"STALE_CHECKS_IGNORED:{len(checks) - len(fresh)}"
    else:
        deny_note = ""
    if len(fresh) < policy["min_fresh_checks"]:
        deny.append("NO_CHECKS_ON_EXACT_HEAD")
    for c in fresh:
        if c.get("conclusion") not in NOT_FAILING:
            deny.append(f"CHECK_NOT_PASSING:{c.get('name')}:{c.get('conclusion')}")
    # A required check counts only when it actually ran, succeeded, and came from the pinned publisher:
    # another app can post a check run with the same name on the same head.
    publisher = policy.get("required_check_app_id")
    names = {c.get("name") for c in fresh if c.get("conclusion") == "success"
             and publisher is not None and c.get("app_id") == publisher}
    for need in policy["required_checks"]:
        if need not in names:
            deny.append(f"REQUIRED_CHECK_MISSING:{need}")

    outcome = "DENY" if deny else ("NEEDS_OPERATOR" if operator else "ADMIT")
    reasons = deny + operator + ([deny_note] if deny_note else [])
    return _result(outcome, reasons, pr, policy)


def _result(outcome: str, reasons: list[str], pr: Mapping[str, Any], policy: Mapping[str, Any]) -> dict:
    return {"schema": "AEGIS_MERGE_GATE_V1", "outcome": outcome, "reasons": reasons,
            "repo": pr.get("repo"), "number": pr.get("number"), "head_sha": pr.get("head_sha"),
            "policy_digest": policy_digest(policy)}


def _gh(*args: str) -> Any:
    out = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:300])
    return json.loads(out.stdout)


def snapshot_from_gh(repo: str, number: int) -> dict:
    """Build a snapshot with the gh CLI. Anything gh cannot supply stays None, which the gate denies."""
    pr = _gh("api", f"repos/{repo}/pulls/{number}")
    head = pr["head"]["sha"]
    # Every page: an unread page could hide a failing check run or an operator path.
    pages = _gh("api", "--paginate", "--slurp", f"repos/{repo}/pulls/{number}/files?per_page=100")
    listed = sum(len(page) for page in pages)
    # GitHub lists at most 3000 files: a short list could hide an operator or frozen path.
    if listed != pr.get("changed_files"):
        raise RuntimeError(f"file list incomplete: {listed} of {pr.get('changed_files')}")
    # A rename moves a path away from its old location: both paths are gated.
    files = sorted({p for page in pages for f in page
                    for p in (f["filename"], f.get("previous_filename")) if p})
    pages = _gh("api", "--paginate", "--slurp", f"repos/{repo}/commits/{head}/check-runs?per_page=100")
    runs = [r for page in pages for r in page["check_runs"]]
    if len(runs) != pages[0]["total_count"]:
        raise RuntimeError(f"check runs incomplete: {len(runs)} of {pages[0]['total_count']}")
    # Combined status: the latest state of each context on the head.
    pages = _gh("api", "--paginate", "--slurp", f"repos/{repo}/commits/{head}/status?per_page=100")
    statuses = [{"context": s["context"], "state": s["state"]} for page in pages for s in page["statuses"]]
    if len(statuses) != pages[0]["total_count"]:
        raise RuntimeError(f"statuses incomplete: {len(statuses)} of {pages[0]['total_count']}")
    pages = _gh("api", "--paginate", "--slurp", f"repos/{repo}/pulls/{number}/reviews?per_page=100")
    # Oldest first. A later comment does not withdraw a reviewer's verdict; approval or dismissal does.
    verdicts = {(r.get("user") or {}).get("login"): r["state"] for page in pages for r in page
                if r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")}
    changes_requested = sum(1 for v in verdicts.values() if v == "CHANGES_REQUESTED")
    threads: Optional[int] = None
    try:
        owner, name = repo.split("/")
        q = ("query($o:String!,$n:String!,$p:Int!,$c:String){repository(owner:$o,name:$n){pullRequest(number:$p)"
             "{reviewThreads(first:100,after:$c){nodes{isResolved} pageInfo{hasNextPage endCursor}}}}}")
        count, cursor = 0, None
        while True:  # every page: a later unresolved thread must not be missed
            args = ["api", "graphql", "-f", f"query={q}", "-F", f"o={owner}", "-F", f"n={name}", "-F", f"p={number}"]
            if cursor:
                args += ["-f", f"c={cursor}"]
            rt = _gh(*args)["data"]["repository"]["pullRequest"]["reviewThreads"]
            count += sum(1 for n in rt["nodes"] if not n["isResolved"])
            if not rt["pageInfo"]["hasNextPage"]:
                break
            cursor = rt["pageInfo"]["endCursor"]
        threads = count
    except Exception:  # noqa: BLE001 - unknown stays None and is denied
        try:  # REST mirror of review threads where GraphQL is refused (Claude Code cloud sessions)
            pages = _gh("api", "--paginate", "--slurp", f"repos/{repo}/pulls/{number}/ccr/review_threads?per_page=100")
            nodes = [n for page in pages for n in (page.get("review_threads", []) if isinstance(page, dict) else page)]
            threads = sum(1 for n in nodes if not (n.get("resolved") or n.get("isResolved")))
        except Exception:  # noqa: BLE001
            pass
    # Read the head last, after every piece of evidence: a push while threads or checks were read
    # leaves live_head_sha != head_sha, which the gate denies.
    live = _gh("api", f"repos/{repo}/pulls/{number}")["head"]["sha"]
    return {"repo": pr["base"]["repo"]["full_name"], "number": number, "base": pr["base"]["ref"], "draft": pr["draft"],
            "head_sha": head, "base_sha": pr["base"]["sha"], "live_head_sha": live, "mergeable": pr.get("mergeable"),
            "unresolved_threads": threads, "changes_requested": changes_requested, "statuses": statuses,
            "files": files,
            "checks": [{"name": r["name"], "head_sha": r["head_sha"], "conclusion": r["conclusion"],
                        "id": r.get("id"), "app": (r.get("app") or {}).get("slug"),
                        "app_id": (r.get("app") or {}).get("id")} for r in runs]}


def policy_from_base(repo: str, base_sha: str) -> dict:
    """The policy as it stands on the PR's base commit: a PR cannot relax the policy that judges it."""
    if not GIT_SHA.match(base_sha):
        raise RuntimeError("base sha missing")
    blob = _gh("api", f"repos/{repo}/contents/harness/policies/merge-policy.v1.json?ref={base_sha}")
    return json.loads(base64.b64decode(blob["content"]))


def evaluator_from_base(repo: str, base_sha: str) -> Optional[bytes]:
    """This script as it stands on the PR's base commit, or None when the base has no gate yet."""
    if not GIT_SHA.match(base_sha):
        raise RuntimeError("base sha missing")
    try:
        blob = _gh("api", f"repos/{repo}/contents/scripts/merge_gate.py?ref={base_sha}")
    except RuntimeError as exc:
        if "404" in str(exc) or "Not Found" in str(exc):
            return None
        raise
    return base64.b64decode(blob["content"])


def run_base_evaluator(code: bytes, argv: list[str]) -> int:
    """Run the base commit's gate instead of this copy: a PR cannot change the code that judges it."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "merge_gate.py"
        path.write_bytes(code)
        env = dict(os.environ, AEGIS_MERGE_GATE_FROM_BASE="1")
        return subprocess.run([sys.executable, "-I", str(path), *argv[1:]], env=env).returncode


def main(argv: list[str]) -> int:
    try:
        if len(argv) == 3 and argv[1] == "--pr":
            m = re.fullmatch(r"([\w.-]+/[\w.-]+)#(\d+)", argv[2])
            if not m:
                raise ValueError("expected OWNER/REPO#N")
            snap = snapshot_from_gh(m.group(1), int(m.group(2)))
            base_code = evaluator_from_base(snap["repo"], snap["base_sha"])
            own_code = Path(__file__).read_bytes()
            if base_code is not None and base_code != own_code:
                if os.environ.get("AEGIS_MERGE_GATE_FROM_BASE"):
                    raise RuntimeError("base evaluator differs from itself")
                return run_base_evaluator(base_code, argv)
            if base_code is None:
                # Bootstrap: no gate on the base to check this copy against. The base may not carry the
                # policy either; then judge with the local one, and never above NEEDS_OPERATOR.
                try:
                    policy = policy_from_base(snap["repo"], snap["base_sha"])
                except RuntimeError as exc:
                    if "404" not in str(exc) and "Not Found" not in str(exc):
                        raise
                    policy = load_policy()
                result = evaluate(snap, policy)
                if result["outcome"] == "ADMIT":
                    result = _result("NEEDS_OPERATOR", result["reasons"] + ["EVALUATOR_NOT_ON_BASE"], snap, policy)
            else:
                result = evaluate(snap, policy_from_base(snap["repo"], snap["base_sha"]))
        elif len(argv) == 1:
            result = evaluate(json.load(sys.stdin))
        else:
            raise ValueError("usage: merge_gate.py [--pr OWNER/REPO#N] < snapshot.json")
    except (ValueError, RuntimeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return {"ADMIT": 0, "NEEDS_OPERATOR": 10, "DENY": 11}[result["outcome"]]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
