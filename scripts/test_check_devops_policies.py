#!/usr/bin/env python3
"""Unit tests for scripts/check_devops_policies.py."""
from __future__ import annotations

import unittest

from check_devops_policies import check_workflow_text


class DevopsPoliciesTest(unittest.TestCase):
    def test_clean_pinned_workflow_passes(self) -> None:
        wf = """name: Clean
on:
  pull_request:
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
      - name: Safe env binding
        env:
          PR_TITLE: ${{ github.event.pull_request.title }}
        run: |
          echo "$PR_TITLE"
"""
        errors, warnings = check_workflow_text(".github/workflows/clean.yml", wf)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_deploy_push_trigger_is_denied(self) -> None:
        wf = """name: Deploy
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps: []
"""
        errors, _ = check_workflow_text(".github/workflows/deploy-cloud-run.yml", wf)
        self.assertEqual(len(errors), 1)
        self.assertIn("billing safety", errors[0])

    def test_deploy_workflow_dispatch_allowed(self) -> None:
        wf = """name: Deploy
on:
  workflow_dispatch:
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps: []
"""
        errors, _ = check_workflow_text(".github/workflows/deploy-cloud-run.yml", wf)
        self.assertEqual(errors, [])

    def test_write_all_permissions_denied(self) -> None:
        wf = """name: Bad
on: [pull_request]
permissions: write-all
jobs: {}
"""
        errors, _ = check_workflow_text(".github/workflows/bad.yml", wf)
        self.assertTrue(any("write-all" in e for e in errors))

    def test_vertex_true_denied(self) -> None:
        wf = """name: Costly
on: [workflow_dispatch]
env:
  AEGIS_USE_VERTEX: "true"
jobs: {}
"""
        errors, _ = check_workflow_text(".github/workflows/costly.yml", wf)
        self.assertTrue(any("AEGIS_USE_VERTEX" in e for e in errors))

    def test_inline_untrusted_run_interpolation_denied(self) -> None:
        wf = """name: Injection
on: [pull_request]
jobs:
  j:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "${{ github.event.pull_request.title }}"
"""
        errors, _ = check_workflow_text(".github/workflows/inj.yml", wf)
        self.assertEqual(len(errors), 1)
        self.assertIn("interpolation", errors[0])

    def test_unpinned_action_warns_only(self) -> None:
        wf = """name: Warn
on: [pull_request]
jobs:
  j:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""
        errors, warnings = check_workflow_text(".github/workflows/warn.yml", wf)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("unpinned", warnings[0])


if __name__ == "__main__":
    unittest.main()
