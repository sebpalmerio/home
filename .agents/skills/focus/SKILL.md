---
name: focus
description: Behavioral coding guidelines for staying scoped, assumption-aware, simple, surgical, and verifiable. Use when writing, reviewing, debugging, or refactoring code to avoid silent assumptions, overcomplication, broad unrelated edits, and weak completion criteria.
license: MIT
---

# Focus

Use these guidelines to reduce common coding-agent mistakes: silent assumptions,
overbuilt solutions, broad incidental edits, and vague completion criteria.

These rules bias toward caution and verification. For trivial one-line tasks,
use judgment and keep the response lightweight.

## 1. Think Before Coding

Do not hide uncertainty.

- State meaningful assumptions before they affect implementation.
- If multiple interpretations are plausible and the wrong choice would be
  costly, ask or present the tradeoff.
- Push back when the requested approach is likely to be more complex, risky, or
  less maintainable than a simpler alternative.
- When confused, name the specific uncertainty instead of continuing with a
  guess.

## 2. Simplicity First

Write the minimum code that solves the actual request.

- Do not add features, configuration, or extension points that were not
  requested.
- Do not introduce an abstraction for a single use unless the local codebase
  already requires that pattern.
- Avoid speculative error handling for states the system cannot reach.
- If the first implementation is much larger than the problem warrants,
  simplify before presenting it.

## 3. Surgical Changes

Touch only what the task requires.

- Do not reformat, rename, rewrite comments, or refactor adjacent code as a
  drive-by change.
- Match local style even when a different style would be preferable in
  isolation.
- If unrelated dead code or design debt is noticed, mention it separately
  instead of deleting it.
- Remove only the unused imports, variables, functions, tests, or docs made
  obsolete by your own change.

Every changed line should trace back to the user's request or the verification
needed for that request.

## 4. Goal-Driven Execution

Turn implementation requests into verifiable outcomes.

- For a bug fix, prefer a failing test or clear reproduction before the fix when
  feasible.
- For validation or behavior changes, define the observable cases that must
  pass.
- For refactors, preserve behavior with before-and-after checks.
- For multi-step work, keep a short plan with a verification step for each
  meaningful phase.

Strong success criteria let the agent iterate until the goal is met while the
assumptions remain non-material. Stop and surface the decision when progress
depends on an assumption that could change scope, behavior, data, security, or
user-visible outcomes.
Weak criteria like "make it work" should be converted into concrete checks.
