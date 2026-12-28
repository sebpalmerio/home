# Evidence pack

One file that every reviewer reads first. Change no code while preparing it.

1. Resolve the target to a local working tree:
   - a worktree or repo path: use it
   - a PR number or URL: fetch it into a new worktree under `<repo>/.worktrees/review-<n>` (`git fetch origin
     pull/<n>/head`, then `git worktree add`)
   - a branch: add a detached worktree for it under `<repo>/.worktrees/review-<branch>`
   - nothing: the git toplevel of the current directory
2. The base is the one given, else the merge base with the default branch (origin/HEAD, else main or master). The head is
   HEAD of the worktree.
3. Write `<worktree>/.agent/review/<review id>/pack<round>.md` with:
   - the changed files with line counts
   - the full diff against the base. In round 2, the diff since the head of the ledger's last round. Cut any single
     file's diff after 400 lines and say so
   - the GATE block from `agent-gate -C <worktree> report`, if `.agent/evidence.json` exists
   - the spec's proposal.md and delta.md, if `.agent/task.json` names a spec
   - in round 2, each finding fixed since the last round, with its claim, file, line and repro
4. The stop condition is the "## Stop condition" section of the spec's proposal.md, else "no verified blocker".
