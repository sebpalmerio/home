# Draft

Follow `format.md`.

- Requirements have stable ids, `REQ-<area>-<n>`, where the area is a short noun for the subsystem. Each one is ADDED,
  MODIFIED or REMOVED, says SHALL or MUST, and has at least one scenario with WHEN and THEN.
- Each has one acceptance check: a shell command that proves it, normally `go test ./pkg/x -run TestName -count=1` with a
  test that doesn't exist yet.
- Every requirement must be falsifiable: someone could write a test that fails when it is violated. "Fast", "robust" and
  "random enough" need numbers or bounds.
- The proposal says why (the problem), what changes (one paragraph), the non-goals, and the stop condition: what is good
  enough to stop reviewing this change.
- Write the fewest requirements that pin the behavior. Leave out implementation detail unless it is the contract.
- Note each assumption in one line.

Score the draft against the checklist in the `design` skill, and fix what fails.
