# Attack

Try to break the spec before any code exists. Report only real problems:

- a requirement that can't be tested as written
- a missing case that would let a wrong implementation pass
- requirements that contradict each other or existing behavior
- an acceptance check that wouldn't fail when its requirement is violated
- scope past the task

For each, give a severity (blocker, should_fix or nit), the claim, the wrong implementation that would pass, and the fix.
Tighten the spec for the problems you agree with, and note why you reject the others.
