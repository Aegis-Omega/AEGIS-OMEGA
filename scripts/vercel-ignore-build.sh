#!/bin/sh
# Vercel Ignored Build Step: exit 0 = skip, exit 1 = build.
# Scoped root-project preview filter. Do not copy it into unrelated projects.
# Dashboard settings are not modified; vercel.json supplies this command.
[ "${VERCEL_ENV:-}" = preview ] && [ "${VERCEL_GIT_COMMIT_REF:-}" = claude/agent-ground-truth ] || exit 1
base=${VERCEL_GIT_PREVIOUS_SHA:-}
case "$base" in ''|*[!0123456789abcdef]*) exit 1;; esac
[ "${#base}" -eq 40 ] || exit 1
root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 1
git -C "$root" cat-file -e "$base^{commit}" 2>/dev/null || exit 1
git -C "$root" merge-base --is-ancestor "$base" HEAD 2>/dev/null || exit 1
# Only the exact TAR-12 paths are exempt. A rename out of application code,
# lockfile/config change, unrelated script or unverified comparison builds.
git -C "$root" diff --quiet --no-ext-diff --no-renames "$base" HEAD -- . \
  ':(exclude,literal)scripts/HOLON_CONTRACT.md' \
  ':(exclude,literal)scripts/agent_context.py' \
  ':(exclude,literal)scripts/holon_contract.py' \
  ':(exclude,literal)scripts/test_agent_context_holon.py' \
  ':(exclude,literal)scripts/test_holon_contract.py' \
  ':(exclude,literal)scripts/test_source_reuse_context_holon.py' \
  ':(exclude,literal)scripts/test_source_reuse_multitask_holon.py' || exit 1
exit 0
