#!/usr/bin/env python3
"""Real repo state for an agent, before it writes anything.

Why: main stopped moving while hundreds of PRs stayed open. Every new agent
starts from main, cannot see the open work, and rebuilds it on yet another
branch. This prints what main is, how old it is, how big the open-PR queue is,
and which open PRs already overlap the task text given as argv.

  python3 scripts/agent_context.py "fix vercel build for hub"
  python3 scripts/agent_context.py --json "..."

Read-only. PR list comes from the GitHub REST API via `gh api` (cached 10 min
in .git/); without gh it falls back to remote branch names.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

import shared_state_audit

REPO = "Aegis-Omega/AEGIS-OMEGA"
CACHE_TTL = 600
STOP = set("""the and for with from into onto that this then than when what have has
add fix feat make made new use using update all any can not but are was were will
should would could please just also more some like need want here there them they
v1 v2 v3 main branch code repo file files""".split())


def sh(*argv, timeout=30):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def git_dir(quick=False):
    # Bound per-prompt hooks without penalizing slow full preflight machines.
    return sh("git", "rev-parse", "--absolute-git-dir",
              timeout=2 if quick else 30).strip() or ".git"


def verify_main_freshness(quick=False):
    """Prove that FETCH_HEAD and origin/main refer to the same fetched SHA.

    A successful command's empty stdout is not a fetch receipt. Failure,
    timeout, local-only and divergence are never equivalent to FRESH.
    """
    if quick:
        return {"state": "UNVERIFIED_QUICK", "sha": None}
    # Never blend a GitHub API inventory from REPO with local commits fetched
    # from an unrelated or attacker-controlled 'origin' remote.
    origin_url = sh("git", "remote", "get-url", "origin").strip()
    valid_origins = {
        f"https://github.com/{REPO}",
        f"https://github.com/{REPO}.git",
        f"git@github.com:{REPO}",
        f"git@github.com:{REPO}.git",
        f"ssh://git@github.com/{REPO}",
        f"ssh://git@github.com/{REPO}.git",
    }
    if origin_url not in valid_origins:
        return {"state": "REMOTE_IDENTITY_UNVERIFIED", "sha": None}
    try:
        result = subprocess.run(
            ["git", "fetch", "-q", "origin", "main"],
            capture_output=True, text=True, timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "FETCH_FAILED", "sha": None}
    if result.returncode != 0:
        return {"state": "FETCH_FAILED", "sha": None}
    remote = sh("git", "rev-parse", "FETCH_HEAD").strip()
    local = sh("git", "rev-parse", "refs/remotes/origin/main").strip()
    if not (re.fullmatch(r"[0-9a-f]{40}", remote)
            and re.fullmatch(r"[0-9a-f]{40}", local)):
        return {"state": "REF_UNVERIFIED", "sha": None}
    if remote != local:
        return {"state": "REF_DIVERGED", "sha": None}
    # The two refs above are local Git state, not independent proof of the
    # GitHub repository's actual main commit (e.g. git url.insteadOf rewrite).
    # A concurrent main update must hold admission rather than infer freshness.
    github_head = sh("gh", "api", f"repos/{REPO}/git/ref/heads/main",
                     "--jq", ".object.sha", timeout=10).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", github_head):
        return {"state": "GITHUB_HEAD_UNVERIFIED", "sha": None}
    if github_head != remote:
        return {"state": "GITHUB_HEAD_DIVERGED", "sha": None}
    return {"state": "FRESH", "sha": remote}



def _valid_pr_record(p):
    return (isinstance(p, dict) and type(p.get("n")) is int and p["n"] > 0
            and isinstance(p.get("t"), str) and isinstance(p.get("h"), str) and bool(p["h"])
            and isinstance(p.get("b"), str) and bool(p["b"])
            and isinstance(p.get("s"), str)
            and bool(re.fullmatch(r"[0-9a-f]{40}", p["s"])))


def _valid_cached_pr_record(p):
    return (_valid_pr_record(p) and "body" not in p
            and isinstance(p.get("closing_issue_ids"), list)
            and all(type(n) is int and n > 0 for n in p["closing_issue_ids"]))


def _discard_pr_cache(cache):
    try:
        os.remove(cache)
        return True
    except FileNotFoundError:
        return True
    except OSError:
        return False


def closing_issue_ids(body):
    if not isinstance(body, str):
        return []
    refs = re.findall(
        r"(?im)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d+)\b", body)
    return sorted({int(ref) for ref in refs if len(ref) <= 10})


def open_prs(quick=False):
    """Fresh GitHub snapshot for writes; body-free cache for advisory quick views."""
    cache = os.path.join(git_dir(quick=quick), "aegis-open-prs.json")
    try:
        with open(cache) as f:
            saved = json.load(f)
        records = saved.get("prs") if isinstance(saved, dict) else None
        valid_snapshot = (isinstance(saved, dict)
                          and saved.get("format") == "AEGIS_PR_SNAPSHOT_V3"
                          and saved.get("complete") is True
                          and isinstance(records, list)
                          and all(_valid_cached_pr_record(p) for p in records))
        if (quick and valid_snapshot
                and time.time() - os.path.getmtime(cache) < CACHE_TTL):
            return records, "cache"
        if not valid_snapshot and not _discard_pr_cache(cache):
            return [], "unavailable"
    except (OSError, ValueError, TypeError):
        if os.path.exists(cache) and not _discard_pr_cache(cache):
            return [], "unavailable"
    if quick:
        return [], "unavailable"  # Hook only trusts a fresh full cache.
    prs = []
    seen_numbers = set()
    first_page = None
    complete = False
    for page in range(1, 20):
        out = sh("gh", "api",
                 f"repos/{REPO}/pulls?state=open&per_page=100&page={page}",
                 "--jq", "[.[] | {n: .number, t: .title, h: .head.ref, b: .base.ref, d: .created_at[:10], s: .head.sha, body: ((.body // \"\")[:8192])}]")
        if not out.strip():
            break  # Ambiguous final page or failed request: status stays UNKNOWN.
        try:
            batch = json.loads(out)
        except (TypeError, ValueError):
            break
        if (not isinstance(batch, list) or len(batch) > 100
                or not all(_valid_pr_record(p) for p in batch)):
            break
        page_ids = [p["n"] for p in batch]
        if len(page_ids) != len(set(page_ids)) or seen_numbers.intersection(page_ids):
            break  # Mid-pagination changes can shift the same PR across pages.
        seen_numbers.update(page_ids)
        if page == 1:
            first_page = batch
        prs.extend(batch)
        if len(batch) < 100:
            complete = True  # [] is a valid, authenticated end of pagination.
            break
    if complete:
        # Bounded consistency check for every full observation, including
        # zero PRs and short single-page lists. A concurrent create/close
        # can otherwise turn a plausible result into a false complete board.
        # REST pagination is not an atomic transaction.
        refreshed = sh("gh", "api",
                       f"repos/{REPO}/pulls?state=open&per_page=100&page=1",
                       "--jq", "[.[] | {n: .number, t: .title, h: .head.ref, b: .base.ref, d: .created_at[:10], s: .head.sha, body: ((.body // \"\")[:8192])}]")
        try:
            consistent = json.loads(refreshed) == first_page
        except (TypeError, ValueError):
            consistent = False
        if not consistent:
            complete = False
    if complete:
        try:
            cached_prs = [
                {**{key: p[key] for key in ("n", "t", "h", "b", "s") if key in p},
                 "closing_issue_ids": closing_issue_ids(p.get("body"))}
                for p in prs
            ]
            with open(cache, "w") as f:
                json.dump({"format": "AEGIS_PR_SNAPSHOT_V3",
                           "complete": True, "prs": cached_prs}, f)
        except OSError:
            pass
        return prs, "github"
    if prs:
        return prs, "partial"
    heads = sh("git", "ls-remote", "--heads", "origin", timeout=30)
    branches = [{"n": None, "t": "", "h": line.split("refs/heads/", 1)[1],
                 "b": "?", "d": ""}
                for line in heads.splitlines()
                if "refs/heads/" in line and not line.endswith("/main")]
    return branches, "branches" if branches else "unavailable"


def open_issue_board(timeout=15):
    """Read the shared work board. API failure is UNKNOWN, never an empty board.

    Search excludes pull requests, unlike GitHub's /issues endpoint. The
    returned source distinguishes a complete set from a truncated search.
    No issue claim is auto-expired here: doing so requires reviewing the actual
    comment history and current ownership.
    """
    from urllib.parse import quote

    query = quote(f"repo:{REPO} is:issue is:open", safe="")
    endpoint = f"search/issues?q={query}&per_page=100"
    jq = "{total: .total_count, incomplete: .incomplete_results, items: [.items[] | {n: .number, t: .title, labels: [.labels[].name]}]}"
    raw = sh("gh", "api", endpoint, "--jq", jq, timeout=timeout)
    if not raw.strip():
        return [], "unavailable"
    try:
        payload = json.loads(raw)
        total = payload["total"]
        issues = payload["items"]
        incomplete = payload.get("incomplete")
        if type(total) is not int or total < 0 or not isinstance(issues, list):
            raise ValueError("Invalid issue search result")
        for issue in issues:
            if (not isinstance(issue, dict) or type(issue.get("n")) is not int
                    or not isinstance(issue.get("t"), str)
                    or not isinstance(issue.get("labels"), list)
                    or any(not isinstance(x, str) for x in issue["labels"])):
                raise ValueError("Malformed issue record")
        return issues, "github" if incomplete is False and len(issues) == total else "partial"
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return [], "unavailable"


def relevant_issues(issues, query, limit=8):
    """Prefer explicit #issue IDs; other matches are advisory title keywords."""
    keys = words(query)
    explicit = {int(n) for n in re.findall(r"(?<!\w)#(\d+)", query)}
    found = []
    for issue in issues:
        matched = sorted(keys & words(issue["t"]))
        if issue["n"] in explicit or len(matched) >= 2:
            found.append((issue["n"] in explicit, len(matched), issue, matched))
    found.sort(key=lambda x: (-int(x[0]), -x[1], x[2]["n"]))
    return [(issue, matched) for _, _, issue, matched in found[:limit]]


def holon_disposition(pr_source, issue_source, pr_hits, issue_hits):
    """Informational work allocation ONLY; never an execution authorization."""
    if pr_source != "github" or issue_source != "github":
        return "HOLD_INCOMPLETE_SHARED_STATE"
    if any("needs-operator" in issue["labels"] for issue, _ in issue_hits):
        return "OPERATOR_ACTION_REQUIRED"
    if any("claimed" in issue["labels"] for issue, _ in issue_hits):
        return "HOLD_CLAIMED_WORK_COORDINATE"
    if pr_hits:
        return "REVIEW_EXISTING_PR_FIRST"
    return "ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED"



def holon_blockers(pr_source, issue_source, main_state, pr_hits, issue_hits):
    """Report ALL independent blockers; never treat this as a permission grant.

    A single holon_disposition cannot express both stale repo state and a task
    requiring Operator approval. Multiple simultaneous constraints must remain
    visible, even in the advisory quick hook.
    """
    blockers = []
    if main_state != "FRESH":
        blockers.append("HOLD_UNVERIFIED_MAIN")
    if pr_source != "github":
        blockers.append("HOLD_INCOMPLETE_PR_INVENTORY")
    if issue_source != "github":
        blockers.append("HOLD_INCOMPLETE_ISSUE_BOARD")
    if any("needs-operator" in issue["labels"] for issue, _ in issue_hits):
        blockers.append("OPERATOR_ACTION_REQUIRED")
    if any("claimed" in issue["labels"] for issue, _ in issue_hits):
        blockers.append("HOLD_CLAIMED_WORK_COORDINATE")
    if pr_hits:
        blockers.append("REVIEW_EXISTING_PR_FIRST")
    return blockers



def coordination_blockers(main_receipt, pr_source, issue_source, pr_hits, issue_hits):
    """Independent advisory blockers; no one failure may conceal another.

    These are NOT authority decisions. Title matches are only possible overlaps,
    and an unknown lookup must not be mistaken for an empty result.
    """
    blocks = []
    if main_receipt.get("state") != "FRESH":
        blocks.append("MAIN_FRESHNESS_UNVERIFIED")
    if pr_source != "github":
        blocks.append("PR_INVENTORY_INCOMPLETE")
    if issue_source != "github":
        blocks.append("ISSUE_BOARD_INCOMPLETE")
    if any("needs-operator" in i.get("labels", []) for i, _ in issue_hits):
        blocks.append("OPERATOR_ACTION_REQUIRED")
    if any("claimed" in i.get("labels", []) for i, _ in issue_hits):
        blocks.append("CLAIMED_ISSUE_COORDINATION")
    if pr_hits:
        blocks.append("POSSIBLE_PR_TITLE_OVERLAP")
    if not issue_hits:
        blocks.append("ISSUE_NOT_RESOLVED")
    return blocks


def existing_code(query, limit=8):
    """Code on origin/main that matches the task's words.

    Open PRs are only half of "what exists": most of the system is already on
    main. Rare words weigh more than common ones (inverse document frequency),
    a word in the file path weighs extra, and docs are left out.
    """
    import math
    q = sorted(words(query), key=len, reverse=True)[:10]
    if not q:
        return []
    hits = {}
    for w in q:
        out = sh("git", "grep", "-l", "-i", "-I", "-e", w, "origin/main", "--",
                 "*.py", "*.ts", "*.tsx", "*.mjs", "*.js", "*.rs", "*.go",
                 ":!*node_modules*", ":!*.min.js", ":!*/dist/*", timeout=20)
        hits[w] = [l.split(":", 1)[1] for l in out.splitlines() if ":" in l]
    score = {}
    for w, files in hits.items():
        if not files:
            continue
        weight = 1 / math.log(len(files) + 2)
        for f in files:
            m = score.setdefault(f, [0.0, set()])
            m[0] += weight * (3 if w in f.lower() else 1)
            m[1].add(w)
    ranked = sorted(score.items(), key=lambda kv: -kv[1][0])
    return [(f, sorted(ws)) for f, (sc, ws) in ranked if len(ws) >= min(2, len(q))][:limit]


def ci_start_blocked(prs):
    """True only on verified billing annotation; otherwise status is unknown."""
    newest = max((p for p in prs if _valid_pr_record(p)),
                 key=lambda p: p["n"], default=None)
    if newest is None:
        return None
    out = sh("gh", "api", f"repos/{REPO}/commits/{newest['s']}/check-runs?per_page=100",
             "--jq", '.check_runs[] | select(.conclusion=="failure") | .id')
    run_ids = out.split()
    if not run_ids or any(not i.isdigit() for i in run_ids):
        return None
    for run_id in run_ids[:3]:
        annotation = sh("gh", "api", f"repos/{REPO}/check-runs/{run_id}/annotations")
        if not annotation.strip():
            return None
        if "locked due to a billing issue" in annotation.lower():
            return True
    return None  # Sampled failure checks cannot prove billing is unlocked.


def words(s):
    return {w for w in re.findall(r"[a-z0-9]{3,}", s.lower().replace("-", " ").replace("_", " "))
            if w not in STOP and not w.isdigit()}


def overlaps(prs, query, limit=8):
    """Advisory dedup: explicit local closing issue refs outrank title words.

    The body field is untrusted author prose, not GitHub's verified
    closingIssuesReferences graph. It indicates a possible overlap only.
    """
    q = words(query)
    issue_ids = {int(x) for x in re.findall(r"(?<![\w/])#(\d+)\b", query)}
    if not q and not issue_ids:
        return []
    scored = []
    for p in prs:
        hit = q & words(p["t"] + " " + p["h"])
        cached_closes = p.get("closing_issue_ids")
        closes = (set(cached_closes) if isinstance(cached_closes, list)
                  else set(closing_issue_ids(p.get("body", ""))))
        matching_issues = issue_ids & closes
        if matching_issues or len(hit) >= 2 or (len(q) <= 2 and hit):
            tags = sorted(hit) + [f"#{n}" for n in sorted(matching_issues)]
            scored.append((len(hit) + 10 * len(matching_issues), p, tags))
    scored.sort(key=lambda x: (-x[0], -(x[1]["n"] or 0)))
    return scored[:limit]


OPTIMUS_POLICY_VERSION = "AEGIS_OPTIMUS_BY_DEFAULT_V1_2026_10_16"
OPTIMUS_POLICY_MARKER = "<!-- AEGIS_OPTIMUS_BY_DEFAULT_V1_2026_10_16 -->"
OPTIMUS_POLICY_SHA256 = "e7943f3ede9804438a3f34da0f6bd6f462022cde3bab10fdbc8b3b0442392c46"
OPTIMUS_POLICY_ISSUE = 734
OPTIMUS_POLICY_END_MARKER = "\n---\n<!-- AEGIS_UNIFIED_LAB_CONTRACT_V1 -->"


def verify_optimus_issue(raw, expected_sha256=OPTIMUS_POLICY_SHA256):
    """Bind only the #734 policy section content; never grant action authority.

    A GitHub API read is source provenance, not authenticated model identity,
    consent, tenant ACL, independent replay, or policy admission.
    """
    receipt = {
        "source": f"https://github.com/{REPO}/issues/{OPTIMUS_POLICY_ISSUE}",
        "version": OPTIMUS_POLICY_VERSION,
        "expected_sha256": expected_sha256,
        "observed_sha256": None,
        "state": "SOURCE_UNAVAILABLE",
        "execution_authority": "NOT_GRANTED",
        "consent_acl": "UNVERIFIED",
        "lesson_retraction": "UNVERIFIED",
        "cross_provider_replay": "NOT_RUN",
    }
    if not isinstance(raw, str) or not raw.strip():
        return receipt
    try:
        issue = json.loads(raw)
    except (ValueError, TypeError):
        receipt["state"] = "INVALID_SOURCE"
        return receipt
    if not isinstance(issue, dict) or type(issue.get("number")) is not int or issue["number"] != OPTIMUS_POLICY_ISSUE:
        receipt["state"] = "SOURCE_ID_MISMATCH"
        return receipt
    if issue.get("state") != "open":
        receipt["state"] = "SOURCE_NOT_OPEN"
        return receipt
    body = issue.get("body")
    if not isinstance(body, str) or body.count(OPTIMUS_POLICY_MARKER) != 1:
        receipt["state"] = "VERSION_MISSING_OR_AMBIGUOUS"
        return receipt
    start = body.index(OPTIMUS_POLICY_MARKER)
    # #734 contains separate subsequent contracts. Pin only the unchanged
    # OPTIMUS V1 section; never silently re-pin or permit a missing delimiter.
    if body.count(OPTIMUS_POLICY_END_MARKER) != 1:
        receipt["state"] = "VERSION_BOUNDARY_MISSING_OR_AMBIGUOUS"
        return receipt
    end = body.find(OPTIMUS_POLICY_END_MARKER, start)
    if end < 0:
        receipt["state"] = "VERSION_BOUNDARY_MISSING_OR_AMBIGUOUS"
        return receipt
    section = body[start:end].strip()
    if not section.startswith(OPTIMUS_POLICY_MARKER + "\n## OPTIMUS BY DEFAULT"):
        receipt["state"] = "VERSION_HEADER_MISMATCH"
        return receipt
    receipt["observed_sha256"] = hashlib.sha256(section.encode("utf-8")).hexdigest()
    receipt["state"] = ("VERIFIED_SOURCE" if receipt["observed_sha256"] == expected_sha256
                        else "CONTENT_MISMATCH")
    return receipt


def read_optimus_policy(quick=False):
    """Quick hook is offline/UNKNOWN; full preflight requires live issue readback."""
    if quick:
        receipt = verify_optimus_issue("")
        receipt["state"] = "UNKNOWN_QUICK"
        return receipt
    return verify_optimus_issue(
        sh("gh", "api", f"repos/{REPO}/issues/{OPTIMUS_POLICY_ISSUE}",
           "--jq", "{number:.number,state:.state,body:.body}", timeout=15))



# TAR-12: fixed, separately read-back historical source contracts for bounded
# synthetic cases. Not an authorization or claim of complete estate discovery.
# #765 retained #766; #749 retained #762; #753 exact #773; #758 reuses the
# existing anti-cycle test's retained formal-conjectures #42/#88 source pins.
# New cases require separately reviewed source pins AND the exact canonical
# synthetic Holon task digest, not just an issue number or reusable task ID.
# These digests bind synthetic fixtures; they never attest real operator consent.
REUSE_PILOT_HEAD = "85ba426baf18f5f0a5803cbb0a1a60bb587281fc"
REUSE_PILOT_REVIEWED_AT = 1796688000  # 2026-12-08T00:00:00Z
REUSE_CONTRACTS = {
    "749": {
        "task_id": "UWP01-749-retained-compiler",
        "task_sha256": "62e3589a3499a94cff665e43efc8ca5102f4850df7fa7328fdbdf5a9d040dce0",
        "assetset_sha256": "cd3755d194face009ae5d2c9cae042075d68514e294099ed4a5545ab4ebd7d9b",
        "surfaces": ('github-pr762-tree',),
        "asset_surfaces": {
            "gh:762:sovereign-omega-v2/src/event/work-contract.ts":
                "github-pr762-tree",
            "gh:762:sovereign-omega-v2/test/unit/work-contract.test.ts":
                "github-pr762-tree",
        },
    },
    "753": {
        "task_id": "UWP05-753-existing-memory",
        "task_sha256": "a0901a910b71147cf54fd8cf3fcae19cfc2eacd1fc4b8de85679adc29ce69527",
        "assetset_sha256": "367c5cd6a3ef3ad97d6ab414f607daeeea3b026f0bd9750deeb523eca516ada4",
        "surfaces": ('github-pr773-tree',),
        "asset_surfaces": {
            "gh:773:agents/dendrite_workplane.py":
                "github-pr773-tree",
            "gh:773:agents/evolution_checkpoint_store.py":
                "github-pr773-tree",
            "gh:773:agents/source_reuse_preflight.py":
                "github-pr773-tree",
        },
    },
    "758": {
        "task_id": "UWP10-758-rh-prior-art",
        "task_sha256": "4976492fa231ee4187524cd1715cd013dc59ed81647536ab53ae3f19e0d3db85",
        "assetset_sha256": "e686ae6f8fd0fe50debe1a9cb19e01292515a40b89d311c84b8557ae35b9bafa",
        "surfaces": ('github-fc42-tree', 'github-fc88-tree'),
        "asset_surfaces": {
            "github:formal-conjectures:AEGISOverlay/RHDetectingPacketV1.lean":
                "github-fc42-tree",
            "github:formal-conjectures:AEGISOverlay/RHFixedPacketDenseShiftV1.lean":
                "github-fc42-tree",
            "github:formal-conjectures:AEGISOverlay/RHNarrowDetectingTrigramDenseV1.lean":
                "github-fc88-tree",
        },
    },
    "765": {
        "task_id": "UWP13-765-prior-art",
        "task_sha256": "431777f6432171ff9a9d2d19a3f39eb2aff7bc14b8fa9d8917c0d9403135276c",
        "assetset_sha256": "702295f7d8d0515c86ad417b5f6523dc157787df7c4663e2cb48a776e290af19",
        "surfaces": ('github-pr766-tree', 'github-main-tree', 'github-pr773-tree', 'github-pr795-tree'),
        "asset_surfaces": {
            "gh:766:scripts/research_attestation.py":
                "github-pr766-tree",
            "gh:766:scripts/research_collector.py":
                "github-pr766-tree",
            "gh:766:scripts/research_intelligence.py":
                "github-pr766-tree",
        },
    },
}
REUSE_PILOT_ASSETSET_SHA256 = REUSE_CONTRACTS["765"]["assetset_sha256"]
REUSE_BLOCKER = "HOLD_SOURCE_REUSE_PREFLIGHT"
_REUSE_CODES = frozenset({"REQUIRED_PRIOR_ART_MISSING",
    "REQUIRED_PRIOR_ART_REVISION_MISMATCH", "REQUIRED_PRIOR_ART_CONTENT_UNREAD",
    "PRIOR_ART_REJECTION_NEEDS_INDEPENDENT_REVIEW", "CROSS_TENANT_REUSE_DENIED",
    "DUPLICATE_BUILD_WHEN_REUSE_EXISTS", "SURFACE_NOT_SEARCHED",
    "SURFACE_NOT_COMPLETE", "STALE_SURFACE", "UNRESOLVED_REUSE_CANDIDATE",
    "ASSET_SURFACE_UNCHECKED", "REUSE_WITHOUT_CONTENT_READ",
    "UNEXPLAINED_REJECTION", "NO_REUSE_SELECTED",
    "NO_CONTENT_REVIEWED_BEFORE_NEW_BUILD"})


def _read_reuse_json(path, limit):
    # Regular files only; no symlinks, FIFOs, duplicate keys or unbounded reads.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("NOT_REGULAR_FILE")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("INPUT_TOO_LARGE")
    return json.loads(raw, object_pairs_hook=shared_state_audit._reject_duplicate_keys,
                      parse_constant=shared_state_audit._reject_constant)


def read_source_reuse(query, issue_hits, prs, source, issue_source, *, quick, manifest_path, pins_path):
    """Use the existing #773 evaluator with fixed task-specific pin contracts.

    All results are advisory; a complete synthetic fixture is not live consent,
    authenticated retrieval, lesson promotion, or execution permission.
    """
    contract = None
    issue = None
    def receipt(outcome, reason, codes=(), *, verified_pins=False, valid_until=None):
        return {"outcome": outcome, "reason": reason,
                "blocker_codes": sorted(set(codes)), "authority_effect": "NONE",
                "issue": issue, "task_id": contract["task_id"] if contract else None,
                "task_sha256": contract["task_sha256"] if contract else None,
                "source_head": REUSE_PILOT_HEAD if contract else None,
                "required_asset_pins_sha256": contract["assetset_sha256"] if verified_pins else None,
                "valid_until": valid_until,
                "provenance": "CALLER_REPORTED_NOT_INDEPENDENTLY_ATTESTED"}

    if quick:
        return receipt("HOLD", "UNKNOWN_QUICK")
    explicit_ids = set(re.findall(r"(?<!\w)#([0-9]+)\b", query))
    # Do not accept a title-only match, an ambiguous issue set or a missing board.
    if len(explicit_ids) != 1 or issue_source != "github":
        return receipt("HOLD", "TASK_SCOPE_UNVERIFIED")
    issue_ref = next(iter(explicit_ids))
    contract = REUSE_CONTRACTS.get(issue_ref)
    if contract is None:
        return receipt("HOLD", "NO_REVIEWED_TASK_CONTRACT" if not manifest_path and not pins_path
                       else "TASK_SCOPE_UNVERIFIED")
    issue = int(issue_ref)  # bounded by the fixed contract table above
    if len(issue_hits) != 1 or issue_hits[0][0].get("n") != issue:
        return receipt("HOLD", "TASK_SCOPE_UNVERIFIED")
    if not manifest_path or not pins_path:
        return receipt("HOLD", "REQUIRED_CONTRACT_OR_MANIFEST_MISSING")
    # Existing full PR inventory, never cached/partial source assertions.
    if source != "github" or [p.get("s") for p in prs if p.get("n") == 773] != [REUSE_PILOT_HEAD]:
        return receipt("HOLD", "SOURCE_HEAD_UNVERIFIED_OR_CHANGED")
    now = time.time()
    if not 0 <= now - REUSE_PILOT_REVIEWED_AT <= 86400:
        return receipt("HOLD", "REVIEWED_CONTRACT_STALE")
    try:
        root = str(Path(__file__).resolve().parent.parent)
        sys.path.insert(0, root)
        try:
            from agents import source_reuse_preflight as preflight
        finally:
            sys.path.pop(0)
        pins = _read_reuse_json(pins_path, preflight.MAX_INPUT)
        if (not isinstance(pins, dict) or not pins or
                hashlib.sha256(preflight.canonical(pins)).hexdigest() != contract["assetset_sha256"]):
            return receipt("HOLD", "REQUIRED_PIN_CONTRACT_MISMATCH")
        manifest = _read_reuse_json(manifest_path, preflight.MAX_INPUT)
        if (not isinstance(manifest, dict) or manifest.get("task_id") != contract["task_id"]
                or manifest.get("source_head") != REUSE_PILOT_HEAD
                or manifest.get("tenant") != "aegis-synthetic"
                or set(manifest.get("required_surfaces", [])) != set(contract["surfaces"])
                or type(manifest.get("max_age_hours")) is not int
                or not 1 <= manifest["max_age_hours"] <= 24):
            return receipt("HOLD", "MANIFEST_SCOPE_MISMATCH")
        result = preflight.evaluate(manifest, required_asset_pins=pins)
        limit = manifest["max_age_hours"] * 3600
        times = [preflight._utc(t).timestamp() for t in
                 [manifest["as_of"]] + [s["observed_at"] for s in manifest["surfaces"]]]
        if any(not 0 <= now - t <= limit for t in times):
            return receipt("HOLD", "MANIFEST_STALE_OR_FUTURE")
        if result.get("outcome") != "READY_FOR_AUTHORITY_REVIEW" or result.get("authority_effect") != "NONE":
            codes = [b.split(":", 1)[0] for b in result.get("blockers", [])]
            safe = [c if c in _REUSE_CODES else "SOURCE_REUSE_BLOCKED" for c in codes]
            return receipt("HOLD", "SOURCE_REUSE_BLOCKED", safe, verified_pins=True)
        # Prevent relabeling a pinned asset onto an unrelated or partial surface.
        # A proposer cannot self-clear known prior art by changing intent to RESEARCH.
        assets = {a["asset_id"]: a for a in manifest["assets"]}
        if any(assets[k]["surface"] != v for k, v in contract["asset_surfaces"].items()):
            return receipt("HOLD", "REQUIRED_PRIOR_ART_SURFACE_MISMATCH", verified_pins=True)
        if any(assets[k]["disposition"] != "REUSE" for k in pins):
            return receipt("HOLD", "PRIOR_ART_REJECTION_NEEDS_INDEPENDENT_REVIEW", verified_pins=True)
        expiry = int(min(REUSE_PILOT_REVIEWED_AT + 86400, *(t + limit for t in times)))
        return receipt("READY_FOR_AUTHORITY_REVIEW", "PINNED_SYNTHETIC_PILOT_ONLY",
                       verified_pins=True, valid_until=expiry)
    except Exception:
        # No paths, private manifest fields or untrusted strings in receipts.
        return receipt("HOLD", "SOURCE_REUSE_INPUT_OR_EVALUATOR_UNAVAILABLE")


# Only enumerated states and canonical identifiers may cross into stdout.
# Never serialize provider responses or local/private object attributes whole.
_PUBLIC_HEX = "0123456789abcdef"
_PUBLIC_MAIN_STATES = ("FRESH", "UNVERIFIED_QUICK", "REMOTE_IDENTITY_UNVERIFIED",
    "FETCH_FAILED", "REF_UNVERIFIED", "REF_DIVERGED",
    "GITHUB_HEAD_UNVERIFIED", "GITHUB_HEAD_DIVERGED")
_PUBLIC_POLICY_STATES = ("SOURCE_UNAVAILABLE", "INVALID_SOURCE",
    "SOURCE_ID_MISMATCH", "SOURCE_NOT_OPEN", "VERSION_MISSING_OR_AMBIGUOUS",
    "VERSION_BOUNDARY_MISSING_OR_AMBIGUOUS", "VERSION_HEADER_MISMATCH",
    "CONTENT_MISMATCH", "VERIFIED_SOURCE", "UNKNOWN_QUICK")
_PUBLIC_DISPOSITIONS = ("HOLD_INCOMPLETE_SHARED_STATE",
    "OPERATOR_ACTION_REQUIRED", "HOLD_CLAIMED_WORK_COORDINATE",
    "REVIEW_EXISTING_PR_FIRST", "ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED",
    "HOLD_UNVERIFIED_MAIN", "HOLD_OPTIMUS_POLICY_READBACK", REUSE_BLOCKER)
_PUBLIC_BLOCKERS = ("HOLD_UNVERIFIED_MAIN", "HOLD_INCOMPLETE_PR_INVENTORY",
    "HOLD_INCOMPLETE_ISSUE_BOARD", "OPERATOR_ACTION_REQUIRED",
    "HOLD_CLAIMED_WORK_COORDINATE", "REVIEW_EXISTING_PR_FIRST",
    "HOLD_OPTIMUS_POLICY_READBACK", "MAIN_FRESHNESS_UNVERIFIED",
    "PR_INVENTORY_INCOMPLETE", "ISSUE_BOARD_INCOMPLETE",
    "CLAIMED_ISSUE_COORDINATION", "POSSIBLE_PR_TITLE_OVERLAP",
    "ISSUE_NOT_RESOLVED", "OPTIMUS_POLICY_READBACK_UNVERIFIED", REUSE_BLOCKER)


def _public_enum(value, allowed, fallback):
    for literal in allowed:
        if value == literal:
            return literal
    return fallback


def _public_hex(value, widths):
    if not isinstance(value, str) or len(value) not in widths:
        return None
    alphabet = _PUBLIC_HEX
    digits = []
    for char in value:
        if char not in alphabet:
            return None
        digits.append(alphabet[int(char, 16)])
    return "".join(digits)


def _public_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        from datetime import date as calendar_date
        y, m, d = (int(p) for p in value.split("-"))
        return calendar_date(y, m, d).isoformat()
    except ValueError:
        return None


def _public_count(value):
    return value if type(value) is int and 0 <= value <= 100000000 else None


def _public_behind(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,8}", value):
        return "?"
    return str(int(value))


def _public_main_receipt(receipt):
    state = _public_enum(receipt.get("state"), _PUBLIC_MAIN_STATES,
                         "GITHUB_HEAD_UNVERIFIED")
    sha = _public_hex(receipt.get("sha"), (40,)) if state == "FRESH" else None
    if state == "FRESH" and sha is None:
        state = "GITHUB_HEAD_UNVERIFIED"
    return {"state": state, "sha": sha}


def _public_policy_receipt(receipt):
    state = _public_enum(receipt.get("state"), _PUBLIC_POLICY_STATES,
                         "SOURCE_UNAVAILABLE")
    observed = _public_hex(receipt.get("observed_sha256"), (64,))
    if state == "VERIFIED_SOURCE" and observed != OPTIMUS_POLICY_SHA256:
        state = "CONTENT_MISMATCH"
    return {
        "source": f"https://github.com/{REPO}/issues/{OPTIMUS_POLICY_ISSUE}",
        "version": OPTIMUS_POLICY_VERSION,
        "expected_sha256": OPTIMUS_POLICY_SHA256,
        "observed_sha256": observed,
        "state": state,
        "execution_authority": "NOT_GRANTED",
        "consent_acl": "UNVERIFIED",
        "lesson_retraction": "UNVERIFIED",
        "cross_provider_replay": "NOT_RUN",
    }


def _public_blockers(blockers):
    return [_public_enum(value, _PUBLIC_BLOCKERS, "HOLD_UNVERIFIED_MAIN")
            for value in blockers]

_PUBLIC_REUSE_OUTCOMES = ("HOLD", "READY_FOR_AUTHORITY_REVIEW")
_PUBLIC_REUSE_REASONS = ("NO_REVIEWED_TASK_CONTRACT", "UNKNOWN_QUICK",
    "TASK_SCOPE_UNVERIFIED", "REQUIRED_CONTRACT_OR_MANIFEST_MISSING",
    "SOURCE_HEAD_UNVERIFIED_OR_CHANGED", "REVIEWED_CONTRACT_STALE",
    "REQUIRED_PIN_CONTRACT_MISMATCH", "MANIFEST_SCOPE_MISMATCH",
    "MANIFEST_STALE_OR_FUTURE", "SOURCE_REUSE_BLOCKED",
    "REQUIRED_PRIOR_ART_SURFACE_MISMATCH", "PRIOR_ART_REJECTION_NEEDS_INDEPENDENT_REVIEW",
    "PINNED_SYNTHETIC_PILOT_ONLY", "SOURCE_REUSE_INPUT_OR_EVALUATOR_UNAVAILABLE",
    "SOURCE_REUSE_RECEIPT_INVALID")


def _public_source_reuse(receipt, basis_head):
    """Rebuild from public literals, fixed task pins and bounded numeric metadata.

    Preserve Claude's redaction boundary for all four synthetic contracts.
    Never pass a provider/model object through to stdout. A malformed READY
    is downgraded before computing the two coordination blocker vectors.
    """
    if not isinstance(receipt, dict):
        receipt = {}
    issue = None
    contract = None
    if type(receipt.get("issue")) is int:
        for number in (749, 753, 758, 765):
            if receipt["issue"] == number:
                issue, contract = number, REUSE_CONTRACTS[str(number)]
                break
    raw_codes = receipt.get("blocker_codes")
    codes = (sorted(set(_public_enum(c, tuple(_REUSE_CODES) + ("SOURCE_REUSE_BLOCKED",),
                                     "SOURCE_REUSE_BLOCKED") for c in raw_codes))
             if isinstance(raw_codes, list) and len(raw_codes) <= 128
             else ["SOURCE_REUSE_BLOCKED"])
    outcome = _public_enum(receipt.get("outcome"), _PUBLIC_REUSE_OUTCOMES, "HOLD")
    reason = _public_enum(receipt.get("reason"), _PUBLIC_REUSE_REASONS,
                          "SOURCE_REUSE_RECEIPT_INVALID")
    expiry = receipt.get("valid_until")
    expiry = (expiry if type(expiry) is int and
              REUSE_PILOT_REVIEWED_AT <= expiry <= REUSE_PILOT_REVIEWED_AT + 86400 else None)
    public = {"outcome": outcome, "reason": reason, "blocker_codes": codes,
              "authority_effect": "NONE", "issue": issue,
              "task_id": contract["task_id"] if contract and receipt.get("task_id") == contract["task_id"] else None,
              "task_sha256": contract["task_sha256"] if contract and receipt.get("task_sha256") == contract["task_sha256"] else None,
              "source_head": REUSE_PILOT_HEAD if receipt.get("source_head") == REUSE_PILOT_HEAD else None,
              "required_asset_pins_sha256": contract["assetset_sha256"] if contract and receipt.get("required_asset_pins_sha256") == contract["assetset_sha256"] else None,
              "valid_until": expiry,
              "basis_head": _public_hex(basis_head, (40,)),
              "provenance": "CALLER_REPORTED_NOT_INDEPENDENTLY_ATTESTED"}
    if outcome == "READY_FOR_AUTHORITY_REVIEW" and (
            reason != "PINNED_SYNTHETIC_PILOT_ONLY" or codes
            or any(public[k] is None for k in ("issue", "task_id", "task_sha256", "source_head",
                                               "required_asset_pins_sha256", "basis_head", "valid_until"))
            or not REUSE_PILOT_REVIEWED_AT <= time.time() <= expiry
            or receipt.get("authority_effect") != "NONE"
            or receipt.get("provenance") != "CALLER_REPORTED_NOT_INDEPENDENTLY_ATTESTED"):
        public.update(outcome="HOLD", reason="SOURCE_REUSE_RECEIPT_INVALID",
                      blocker_codes=["SOURCE_REUSE_BLOCKED"])
    return public


class _ContextArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse otherwise echoes untrusted flag values to stderr.
        if "--json" in sys.argv[1:]:
            print(json.dumps({"holon_disposition": REUSE_BLOCKER,
                              "holon_blockers": [REUSE_BLOCKER],
                              "coordination_blockers": [REUSE_BLOCKER],
                              "source_reuse": {"outcome": "HOLD",
                                               "reason": "INVALID_ARGUMENTS",
                                               "authority_effect": "NONE"}}))
        else:
            print("HOLD_SOURCE_REUSE_PREFLIGHT: INVALID_ARGUMENTS", file=sys.stderr)
        raise SystemExit(2)


def main():
    parser = _ContextArgumentParser(description="Read-only agent coordination context", allow_abbrev=False)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--source-reuse-manifest")
    parser.add_argument("--required-asset-pins")
    parser.add_argument("task", nargs="*")
    args = parser.parse_args()
    quick = args.quick
    query = " ".join(args.task)
    # Validate source-bound identity before it can influence admission or logs.
    main_receipt = _public_main_receipt(verify_main_freshness(quick=quick))
    # A per-prompt hook must not inherit the 30s command timeout four times.
    # These local measurements are advisory whenever remote main is unverified.
    local_timeout = 2 if quick else 30
    sha, _, date = sh("git", "log", "-1", "--format=%h %cs", "origin/main",
                      timeout=local_timeout).strip().partition(" ")
    age = sh("git", "log", "-1", "--format=%ct", "origin/main",
             timeout=local_timeout).strip()
    try:
        age_days = int((time.time() - int(age)) / 86400) if age else None
    except ValueError:
        age_days = None  # Corrupt local git metadata is unknown, not a crash.
    branch = sh("git", "branch", "--show-current",
                timeout=local_timeout).strip() or "(detached)"
    behind = sh("git", "rev-list", "--count", "HEAD..origin/main",
                timeout=local_timeout).strip() or "?"
    prs, source = open_prs(quick=quick)
    shared_state = shared_state_audit.inspect(prs, source, main_receipt)
    issues, issue_source = open_issue_board(timeout=4 if quick else 15)
    # An asserted VERIFIED_SOURCE is insufficient without matching the exact pin.
    optimus_policy = _public_policy_receipt(read_optimus_policy(quick=quick))
    stacked = [p for p in prs if p["b"] not in ("main", "?")]
    locked = (ci_start_blocked(prs) if not quick and source in ("github", "cache") else None)
    hits = overlaps(prs, query)
    issue_hits = relevant_issues(issues, query)
    disposition = holon_disposition(source, issue_source, hits, issue_hits)
    holon_blocks = holon_blockers(source, issue_source, main_receipt["state"], hits, issue_hits)
    policy_blockers = ([] if optimus_policy["state"] == "VERIFIED_SOURCE"
                       else ["HOLD_OPTIMUS_POLICY_READBACK"])
    holon_blocks.extend(policy_blockers)
    if main_receipt["state"] != "FRESH":
        disposition = "HOLD_UNVERIFIED_MAIN"
    coordination_blocks = coordination_blockers(main_receipt, source, issue_source, hits, issue_hits)
    if policy_blockers:
        coordination_blocks.append("OPTIMUS_POLICY_READBACK_UNVERIFIED")
        if disposition == "ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED":
            disposition = "HOLD_OPTIMUS_POLICY_READBACK"
    source_reuse = read_source_reuse(query, issue_hits, prs, source, issue_source, quick=quick,
                                     manifest_path=args.source_reuse_manifest,
                                     pins_path=args.required_asset_pins)
    source_reuse = _public_source_reuse(source_reuse, main_receipt["sha"])
    if source_reuse["outcome"] != "READY_FOR_AUTHORITY_REVIEW":
        holon_blocks.append(REUSE_BLOCKER)
        coordination_blocks.append(REUSE_BLOCKER)
        if disposition == "ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED":
            disposition = REUSE_BLOCKER
    p0 = [issue for issue in issues if "p0" in issue["labels"]]
    main_verified = main_receipt["state"] == "FRESH"
    # Git grep reads the local origin/main ref. Never present that material as
    # existing verified main code unless the remote SHA was independently bound.
    code_status = ("SKIPPED_QUICK" if quick
                   else "SKIPPED_UNVERIFIED_MAIN" if not main_verified
                   else "VERIFIED_REMOTE_MAIN" if query else "NOT_REQUESTED")
    code = existing_code(query) if query and not quick and main_verified else []

    if args.json:
        public_main = _public_main_receipt(main_receipt)
        public_policy = _public_policy_receipt(optimus_policy)
        public_sha = _public_hex(sha, range(7, 41))
        public_date = _public_date(date)
        public_behind = _public_behind(behind)
        report = {
            "main": public_sha if main_verified else None,
            "main_exact_sha": public_main["sha"] if main_verified else None,
            "main_date": public_date if main_verified else None,
            "main_age_days": _public_count(age_days) if main_verified else None,
            "local_main": public_sha,
            "local_main_date": public_date,
            "local_main_age_days": _public_count(age_days),
            "branch": "[REDACTED_UNTRUSTED_BRANCH]",
            "behind_main": public_behind if main_verified and public_behind != "?" else None,
            "local_behind_main": public_behind,
            "main_freshness": public_main,
            "shared_state": {
                "authority_effect": "NONE", "admission": "NOT_VERIFIED",
                "verified_primary_lanes": _public_count(shared_state["verified_primary_lanes"]),
                "stale_primary_lanes": _public_count(shared_state["stale_primary_lanes"]),
                "out_of_scope_lanes": _public_count(shared_state["out_of_scope_lanes"]),
            },
            "optimus_policy": public_policy,
            "optimus_policy_blockers": _public_blockers(policy_blockers),
            "source_reuse": source_reuse,
            "open": len(prs) if source in ("github", "cache") else None,
            "stacked": len(stacked) if source in ("github", "cache") else None,
            "source": _public_enum(source,
                ("github", "cache", "partial", "branches", "unavailable"), "unavailable"),
            "ci_billing_locked": locked if type(locked) is bool else None,
            "issue_source": _public_enum(issue_source,
                ("github", "partial", "unavailable"), "unavailable"),
            "issue_count": len(issues) if issue_source == "github" else None,
            "holon_disposition": _public_enum(disposition, _PUBLIC_DISPOSITIONS,
                "HOLD_INCOMPLETE_SHARED_STATE"),
            "holon_blockers": _public_blockers(holon_blocks),
            "coordination_blockers": _public_blockers(coordination_blocks),
            "p0_issues": [{"number": _public_count(i["n"]), "title": "[REDACTED]",
                           "labels": [_public_enum(label, ("p0","needs-operator","claimed"), "")
                                      for label in i["labels"]
                                      if label in ("p0","needs-operator","claimed")]}
                          for i in p0],
            "issue_matches": [{"number": _public_count(i["n"]), "title": "[REDACTED]",
                               "labels": [_public_enum(label,
                                   ("p0","p1","p2","claimed","needs-operator","task"), "")
                                   for label in i["labels"] if label in
                                   ("p0","p1","p2","claimed","needs-operator","task")],
                               "matched_term_count": len(m)}
                              for i, m in issue_hits],
            "overlaps": [{"pr": _public_count(p["n"]), "title": "[REDACTED]",
                          "head": "[REDACTED_UNTRUSTED_BRANCH]",
                          "base": "main" if p["b"] == "main" else "non-main-or-unknown",
                          "matched_term_count": len(m)}
                         for _, p, m in hits],
            "existing_code_status": _public_enum(code_status,
                ("SKIPPED_QUICK", "SKIPPED_UNVERIFIED_MAIN",
                 "VERIFIED_REMOTE_MAIN", "NOT_REQUESTED"), "SKIPPED_UNVERIFIED_MAIN"),
            "existing_code": [{"matched_term_count": len(m)} for _, m in code],
        }
        print(json.dumps(report))
        return

    kind = "open PRs" if source in ("github", "cache") else "remote branches (not a complete PR list)"
    location = "verified remote main" if main_verified else "LOCAL unverified origin/main"
    lines = [f"AEGIS REPO STATE (checked now; remote state explicitly qualified)",
             f"- {location}: local ref and date labels redacted. "
             f"({age_days if age_days is not None else '?'} days old). "
             f"Local branch label redacted, behind-main count not displayed."]
    lines.append(f"- Fetched main: {main_receipt['state']} "
                 f"({main_receipt['sha'] or 'SHA UNVERIFIED'}). Local origin/main is not a trusted remote fact otherwise.")
    if quick:
        lines.append("- QUICK: bounded 4s issue lookup; PRs only from fresh cache; run full preflight before editing.")
    if source in ("github", "cache"):
        lines.append(f"- {len(prs)} {kind}; {len(stacked)} stacked on non-main bases.")
    else:
        lines.append("- OPEN PR COUNT UNKNOWN: GitHub list unavailable. Remote branches cannot establish issue/PR state.")
    if issue_source == "github":
        lines.append(f"- Issue board: {len(issues)} open issues ({len(p0)} P0); claims are advisory, not auto-expired.")
        for i in p0[:8]:
            labels = ", ".join(label for label in i["labels"]
                               if label in ("p0", "needs-operator", "claimed"))
            lines.append(f"  P0 #{i['n']} [title redacted] [{labels}]")
    else:
        lines.append("- ISSUE BOARD UNKNOWN/PARTIAL: do not assume an unclaimed task.")
    if issue_hits:
        lines.append("- Related issues (check owners/claims; coordinate before editing):")
        for issue, matched in issue_hits:
            lines.append(f"  #{issue['n']} [title/labels redacted] "
                         f"(matched terms: {len(matched)})")
    lines.append(f"- OPTIMUS #734 source readback: {optimus_policy['state']} "
                 f"(expected {optimus_policy['expected_sha256']}; "
                 f"observed {optimus_policy['observed_sha256'] or 'UNKNOWN'}). "
                 "Source verification only; scope/consent, retraction and cross-provider replay "
                 "remain unverified. No action authority.")
    lines.append(f"- LEARN-FIRST: {source_reuse['outcome']} ({source_reuse['reason']}); "
                 f"blocker codes: {', '.join(source_reuse['blocker_codes']) or 'none'}. No action authority.")
    lines.append(f"- Holon coordination: {disposition}. Informational only; never authorizes a merge/release.")
    lines.append(f"- Holon blockers: {', '.join(holon_blocks) if holon_blocks else 'none observed; still advisory'}")
    lines.append(f"- Coordination blockers: {', '.join(coordination_blocks) if coordination_blocks else 'none observed; still advisory'}")
    lines.append("- Shared-state snapshot: "
                 f"{shared_state['verified_primary_lanes']} exact-head matches, "
                 f"{shared_state['stale_primary_lanes']} stale/missing PRs, "
                 f"{shared_state['out_of_scope_lanes']} other-repo lanes unchecked; "
                 f"{shared_state['reason']}. Advisory only.")
    if locked:
        lines.append("- CI IS NOT RUNNING: GitHub Actions jobs fail with 'account is locked due to a "
                     "billing issue'. This is evidence for that check only, not all red checks. "
                     "Inspect other failures separately; do not infer a code error or a global PASS.")
    if (main_verified and age_days is not None and age_days > 7
            and source in ("github", "cache") and len(prs) > 20):
        lines.append("- main is stale and the queue is huge: the work you are about to do may "
                     "already exist in an open PR. Check the list below before writing code.")
    if hits:
        lines.append("- Open work that overlaps this task (read it, extend it or say why not; do not rebuild it):")
        for _, p, m in hits:
            ref = f"#{p['n']}" if p["n"] else "branch"
            base = "" if p["b"] in ("main", "?") else " [stacked on non-main ref]"
            lines.append(f"  {ref} [branch/title redacted]{base} "
                         f"(matched terms: {len(m)})")
    elif query:
        lines.append("- No *title-keyword* PR overlap found in available data; code and file-path overlap NOT ruled out.")
    if query and not quick and not main_verified:
        lines.append("- Existing-code lookup SKIPPED: remote main unverified; local origin/main may be stale or untrusted.")
    if code:
        lines.append(f"- Code on verified remote main: {len(code)} matching files.")
    lines.append("- Rules: branch only from origin/main; PR base must be main; one PR per task. "
                 "Docs (HANDOFF/INDEX/CLAUDE.md) may be stale — the commands above are not.")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
