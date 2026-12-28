# Verify

Decide which findings are real. Reject by default: a finding survives only if you reproduce it.

- Work in a scratch worktree: `git -C <repo> worktree add --detach <repo>/.worktrees/<slug>-verify <sha>`, then copy in
  the target's uncommitted changes, if it has any. Never edit the target worktree. Remove the scratch one when done:
  `git -C <repo> worktree remove --force <path>`.
- Similar findings come grouped. Judge each location on its own, and give each its own verdict. One location that
  reproduces proves nothing about the others.
- For each, write the smallest failing test or command that shows the defect, run it, and record the command and its
  output as the repro. A code path you can trace with certainty, such as a nil dereference on a documented input, may
  pass without a test. Say so.
- Reject findings that don't reproduce, are style, repeat a finding from another group, or would undo a fix the ledger
  records, and say why.
- Grade severity from what you saw, not from what the reviewer claimed.
- In round 2, say whether the fix diff introduced the defect or it was there before.
