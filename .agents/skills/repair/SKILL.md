---
name: repair
description: Bug and failing-test repair loop. Use when tests fail, behavior is wrong, CI is red, a regression is suspected, or the user asks to debug and fix an issue.
---

# Repair

Root-cause broken behavior and fix the structural cause. Use evidence from
execution, not speculation.

## Loop

1. Load `focus`.
2. Load `debug`.
3. Reproduce or characterize the failure with the narrowest command that shows
   the problem.
4. Form specific hypotheses and test them with targeted instrumentation,
   assertions, or state dumps.
5. Fix the structural cause, not just the observed symptom.
6. Remove temporary diagnostics unless they close a real instrumentation gap.
7. Rerun the failing command enough times to match the characterization bar.
8. If Go code changed, load `productionify`.
9. If TypeScript AWS CDK code changed, load `cdk`.
10. Load `security` only when the prompt explicitly requests a security review,
   security scan, secrets scan, auth/config audit, or equivalent.
11. Load `review` for the fix and test story.
12. Load `finish` when the fix is complete.

## Repeat Rules

- If the failure cannot be reproduced, stop and report the exact evidence gap.
- If an experiment is inconclusive, redesign the experiment before moving on.
- If `cdk` changes infrastructure code, rerun targeted CDK validation.
- If the fix changes design-backed behavior, load `inquisition`.
- If explicitly requested `security` finds the fix created or preserved a leak
  or unsafe auth/config path, repair that issue before review.
- If validation uncovers a different failure, start a new repair loop for that
  failure instead of bundling unrelated fixes.

## Handoff

End with root cause, fix, regression coverage, validation run, skipped checks,
blockers, and residual risk.
