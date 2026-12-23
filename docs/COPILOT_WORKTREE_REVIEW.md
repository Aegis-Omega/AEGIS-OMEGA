# Copilot Worktree Review

This runbook reviews the isolated Copilot branch `copilot/worktree-2026-05-29T02-23-08` in `AEGIS--.worktrees/copilot-worktree-2026-05-29T02-23-08` without mutating it.

## Trigger Conditions

Start a review when any of these becomes true:

- `git status` in the Copilot worktree is no longer clean
- `git log` in the Copilot worktree advances beyond baseline commit `bd9450be`
- `.memory/session_snapshot.md` appears in the Copilot worktree

## Review Sequence

The PowerShell helper `scripts/review-copilot-worktree.ps1` was removed on 2026-12-22
(#850); it was never wired anywhere. Run the same read-only steps with git directly:

```bash
W=AEGIS--.worktrees/copilot-worktree-2026-05-29T02-23-08
git -C "$W" status --short                          # worktree status
git -C "$W" log --oneline bd9450be..HEAD            # commits past the baseline
git -C "$W" diff --stat bd9450be                    # changed files and diff summary
git -C "$W" diff --name-only bd9450be | cut -d/ -f1 | sort -u   # touched subsystems
```

Then write findings first, list the validation commands below for the touched
subsystems, and name explicit commit IDs in any integration guidance.

## Validation Defaults

- `sovereign-omega-v2`: targeted test first, then `npm run typecheck`, then `npm run build`
- `aegis-cl-psi`: `cargo test <module>` when a specific Rust module is obvious, otherwise crate-local `cargo test`
- `aegis-runtime`: `cargo test <module>` when a specific Rust module is obvious, otherwise crate-local `cargo test`
- `.github` or repo config changes: validate branch names, path references, and workflow triggers before broader checks

## Integration Rules

- Prefer `git cherry-pick` into the current branch when the Copilot commit list is clean and reviewable
- Use a branch merge only when the Copilot branch contains multiple dependent commits that must remain grouped
- Do not copy files manually between worktrees
- Re-run the minimal acceptance checks on the exact commit set before integrating
