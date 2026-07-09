---
name: review
description: Review code changes for correctness, quality, architecture, security, performance, tests, and next-step readiness.
---

# Review

Review every change across correctness, performance, observability, testing,
simplicity, architecture, security, and readability. Recommend approval when
the change clearly improves the codebase overall; do not block on personal
preference.

## Review Workflow

1. Understand the intent before judging the diff.
   - Identify the task, spec, bug, or requirement the change is meant to satisfy.
   - Infer the expected behavior change from the description, tests, and changed files.
2. Read tests first when they exist.
   - Check whether they describe the intended behavior, cover risky paths, and would catch regressions.
   - For bug fixes, verify that a regression test exists or call out the gap.
3. Review the implementation file by file using the axes below.
4. Check the verification story.
   - What tests ran?
   - Did the build pass?
   - Was manual verification done for UI or behavior changes?
5. End with a next-step recommendation based on actual risk, not style preference.

## Quality Priority

**Correctness > Performance > Observability > Testing > Simplicity**

The default is no tradeoffs: first ask whether the change can satisfy all
relevant qualities inside the requested scope. When a conflict is genuine and
evidenced, use the priority order above to decide what blocks progress. Do not
use the order to justify ignoring lower-priority risks; report them as residual
risk or follow-up work.

Quality work can be risky in large systems. Review should identify the smallest
required fixes for the change at hand, not demand broad rewrites, new
instrumentation, profiling, or benchmarks unless the diff, design, workload, or
failure mode makes them material.

When design commitments conflict, surface the tension instead of silently
choosing one. When implementation and design diverge, classify the gap: the
implementation is wrong, or the design is stale.

## Review Axes

### Correctness

- Confirm the code matches the stated requirement.
- Check edge cases, empty states, null handling, boundary values, async behavior,
  and error paths.
- Treat spurious happy-path errors, swallowed errors, misleading tests, broken
  assumptions, and state inconsistencies as correctness issues.
- For stateful or durable systems, ask whether interruption or retry can corrupt
  state.
- For concurrent code, look for races, unclear ownership, missing cancellation,
  and unsynchronized shared state.

### Performance

- Check whether algorithmic complexity is appropriate for the design and
  justified by the workload.
- Look for N+1 patterns, unbounded work, hot-path allocations, missing
  pagination, synchronous bottlenecks, unnecessary UI rerenders, or memory
  growth.
- Require profiling or benchmarks only for performance claims, hot-path changes,
  regressions, or material resource risk.
- Prefer specific impact statements when possible instead of vague “could be
  slow” language.

### Observability

- Check that important outcomes are understandable from logs, errors, metrics,
  or user-visible state appropriate to the system.
- Logs should be accurate: errors after failures, side-effect logs after the
  effect, and no duplicate reporting along one ownership path.
- Errors should compose into useful narratives without leaking secrets.
- Metrics or traces are required only when the design, operation, or failure
  mode needs them.

### Testing

- Check that tests defend behavior and contracts, not incidental
  implementation.
- For bug fixes, require a regression test or clearly call out why one is not
  practical.
- Prefer the most end-to-end practical coverage for important interactions, and
  narrower tests for edge cases, algorithms, and failure paths.
- Flag flakes, sleeps, timing guesses, weak assertions, and tests that would not
  catch the regression they claim to cover.

### Simplicity

- Prefer clear naming, straightforward control flow, and local reasoning.
- Flag hacks, duplicated code, dead code, misleading comments, unnecessary
  dependencies, and abstractions that do not add capability.
- Check that types encode constraints where practical and validation happens at
  boundaries.
- Ask whether each concept has one name across code, tests, docs, and user
  surfaces.

### Readability

- Flag clever or indirect code that makes maintenance harder than necessary.
- Ask whether abstractions earn their complexity and whether dead code or compatibility shims should be removed.

### Architecture

- Check whether the change fits existing patterns and preserves module boundaries.
- Flag unnecessary coupling, circular dependencies, duplication, or over-generalized abstractions.
- Separate feature work from broad refactoring when the diff mixes both.

### Security

- Treat all external input and data flows as untrusted.
- Check validation, auth and authorization boundaries, secret handling, injection risks, and output encoding where relevant.
- Escalate security problems clearly; do not bury them as style feedback.

## Review Standards

- Findings first, ordered by severity.
- Prioritize correctness, regressions, contract breaks, security, and data integrity before style suggestions.
- Use exact file and line references when possible.
- Distinguish required changes from optional suggestions.
- Do not rubber-stamp. If the change has real problems, say so directly and explain why.
- Do not demand perfection. If the change improves the codebase and follows local conventions, recommend approval.

## Sizing and Scope

- Small, focused changes are easier to review and safer to merge.
- Around 100 changed lines is easy to review in one sitting.
- Around 300 changed lines is acceptable when it remains one logical change.
- Around 1000 changed lines is usually too large; recommend splitting unless the diff is mostly mechanical deletion or automated refactoring.
- Treat feature work and refactoring as separate changes unless the cleanup is truly incidental.

## Severity Guidance

- `Critical:` blocks merge because it risks security, data loss, or broken behavior.
- No prefix means required change before merge.
- `Optional:` or `Consider:` means worthwhile but not required.
- `Nit:` is minor and ignorable.
- `FYI:` is informational only.

## Dead Code Hygiene

After refactors or behavior changes, check for code that is now unreachable or unused. List likely dead code explicitly and ask before deleting it when certainty is low.

## Output Contract

Return the review in plain language. Findings come first.

Suggested structure:

### Findings

- List required issues first, highest severity first.

### Open Questions / Assumptions

- Capture ambiguity, missing context, or places where the author may have more information.

### Test Gaps

- Note missing regression tests, weak verification, or untested risky paths.

### Summary

- State whether the change is ready for the next step, needs fixes, or should be split.
- If no findings are identified, say that explicitly and still mention residual risk or test gaps.

## Examples

- `Use $review to assess whether this change is ready for the next step.`
- `Review this bug fix across correctness, security, and regression coverage.`
- `Check whether this refactor improves the codebase or should be split first.`
