#!/usr/bin/env python3
"""Fail-closed CI/CD and DevOps policy checks for AEGIS-OMEGA workflows.

Zero external dependencies (Python stdlib only). Checks invariants that
complementary linters like actionlint do not enforce:
  - ERROR: `deploy*.yml` must not re-enable `push:` auto-deploy (billing guard).
  - ERROR: workflows must not enable `AEGIS_USE_VERTEX: true` unconditionally.
  - ERROR: workflows must not use `permissions: write-all`.
  - ERROR: workflows must not interpolate untrusted `github.event.*` expressions
    directly inside `run:` blocks (bind via `env:` instead).
  - WARN:  report unpinned `uses:` references (non-40-hex SHA) as annotations.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable

PINNED_USES_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
USES_LINE_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^'\"\s#]+)['\"]?")
UNTRUSTED_EXPR_RE = re.compile(
    r"\$\{\{\s*github\.event\.(?:"
    r"issue\.(?:title|body)|"
    r"pull_request\.(?:title|body|head\.ref|head\.label)|"
    r"comment\.body|"
    r"review\.body|"
    r"head_commit\.message|"
    r"pages\[\d+\]\.page_name"
    r")\b"
)
VERTEX_TRUE_RE = re.compile(r"^\s*AEGIS_USE_VERTEX\s*:\s*['\"]?true['\"]?\s*(?:#.*)?$", re.IGNORECASE)
WRITE_ALL_RE = re.compile(r"^\s*permissions\s*:\s*write-all\s*(?:#.*)?$", re.IGNORECASE)
PUSH_TRIGGER_RE = re.compile(r"^  push\s*:(?:\s*#.*)?$")


def _check_on_section_has_push(lines: list[str]) -> int | None:
    """Return 1-based line number if top-level `on:` contains an active `push:` trigger."""
    in_on = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(stripped)
        if indent == 0:
            if stripped.startswith("on:"):
                in_on = True
                inline = stripped[3:].strip()
                if inline and re.search(r"\bpush\b", inline):
                    return idx
                continue
            in_on = False
            continue
        if in_on and PUSH_TRIGGER_RE.match(line):
            return idx
    return None


def _check_run_expression_injection(lines: list[str]) -> list[tuple[int, str]]:
    """Flag direct untrusted `${{ github.event.* }}` interpolation inside `run:` blocks."""
    findings: list[tuple[int, str]] = []
    in_run = False
    run_indent = -1
    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(stripped)
        if in_run and indent <= run_indent:
            in_run = False
            run_indent = -1
        if re.match(r"^(?:-\s*)?run\s*:", stripped):
            in_run = True
            run_indent = indent
            if UNTRUSTED_EXPR_RE.search(stripped):
                findings.append((idx, "direct untrusted github.event interpolation in run: (bind via env:)"))
            continue
        if in_run and UNTRUSTED_EXPR_RE.search(line):
            findings.append((idx, "direct untrusted github.event interpolation in run: (bind via env:)"))
    return findings


def check_workflow_text(rel_path: str, text: str) -> tuple[list[str], list[str]]:
    """Validate one workflow file. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    lines = text.splitlines()
    name = Path(rel_path).name

    # Billing guard: deploy*.yml must remain manual-only (workflow_dispatch).
    if name.startswith("deploy") and name.endswith((".yml", ".yaml")):
        push_line = _check_on_section_has_push(lines)
        if push_line is not None:
            errors.append(
                f"{rel_path}:{push_line}: deploy workflow enables push: trigger (auto-deploy disabled for billing safety)"
            )

    for idx, line in enumerate(lines, start=1):
        if WRITE_ALL_RE.match(line):
            errors.append(f"{rel_path}:{idx}: forbidden `permissions: write-all`")
        if VERTEX_TRUE_RE.match(line):
            errors.append(f"{rel_path}:{idx}: AEGIS_USE_VERTEX must stay opt-in, not hardcoded true")
        m = USES_LINE_RE.match(line)
        if m:
            ref = m.group(1)
            if not ref.startswith("./") and not ref.startswith("docker://") and not PINNED_USES_RE.match(ref):
                warnings.append(f"{rel_path}:{idx}: unpinned action reference `{ref}` (prefer 40-char commit SHA)")

    for idx, msg in _check_run_expression_injection(lines):
        errors.append(f"{rel_path}:{idx}: {msg}")

    return errors, warnings


def iter_workflows(root: Path) -> Iterable[Path]:
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return []
    return sorted(
        p for p in wf_dir.iterdir() if p.is_file() and p.suffix in {".yml", ".yaml"}
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check AEGIS-OMEGA CI/CD DevOps policies.")
    parser.add_argument("--root", default=".", help="Repository root path")
    parser.add_argument("--github-annotations", action="store_true", help="Emit GitHub Actions annotations")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    all_errors: list[str] = []
    all_warnings: list[str] = []

    workflows = list(iter_workflows(root))
    for wf in workflows:
        rel = wf.relative_to(root).as_posix()
        errs, warns = check_workflow_text(rel, wf.read_text(encoding="utf-8", errors="replace"))
        all_errors.extend(errs)
        all_warnings.extend(warns)

    for msg in all_warnings:
        if args.github_annotations:
            print(f"::warning::{msg}")
        else:
            print(f"WARN: {msg}")
    for msg in all_errors:
        if args.github_annotations:
            print(f"::error::{msg}")
        else:
            print(f"ERROR: {msg}")

    print(f"DevOps policy check: {len(workflows)} workflow(s), {len(all_errors)} error(s), {len(all_warnings)} warning(s)")
    return 1 if all_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
