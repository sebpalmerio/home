---
name: finish
description: Completion check. Load before declaring any task complete.
---

# Finish

Work is done when the evidence says so, not when it looks right.

- [ ] **Gate** — `agent-gate -C <worktree> full` passes, and then `agent-gate -C <worktree> final` prints `FINAL  ok`.
  Show the GATE block from `agent-gate -C <worktree> report`. For a non-Go change, run the strongest checks the
  repo has and show each command with its exit code.
- [ ] **Review** — one review round ran, and its verified blockers are fixed or handed to the user.
- [ ] **Spec** — if the task had a spec, every acceptance check passes; fold the delta into `docs/design.md`
  if the repo keeps one.
- [ ] **Branch** — for merge-bound work, the branch is current with its target or the divergence is reported.
- [ ] **Committed** — when the user or workflow asked for a commit, it exists with a one-line message.
- [ ] **Report** — print pass, fail or N/A per item with a reason for each N/A, and the verdict: "Ready for
  next step" or what still fails.
