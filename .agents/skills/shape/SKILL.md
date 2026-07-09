---
name: shape
description: Design iteration loop. Use before implementation when the user wants to explore, refine, or stabilize a design through multiple passes before running ship or repair.
---

# Shape

Iterate on the design until implementation choices are mostly obvious. This
loop stops before coding unless the user explicitly asks to continue.

## Loop

1. Load `focus`.
2. Frame the problem: user-visible behavior, constraints, non-goals, success
   criteria, and unresolved questions.
3. Choose the design file before drafting:
   - Prefer an existing relevant design document.
   - Otherwise create `docs/design.md` for a repo-level design.
   - Use `docs/<topic>.md` for a narrower design when that better matches the
     repo's existing docs.
   - Use root `DESIGN.md` only when the repo already follows that convention.
4. Draft or revise the design file as desired state, not a diff from current
   code. Do not leave the design only in chat.
5. Load `design` and run its checklist against the persisted file.
6. Stress the design:
   - boundaries and ownership
   - failure modes and state transitions
   - API compatibility
   - concurrency or ordering assumptions
   - secrets, auth, permissions, and config boundaries
   - operational visibility
   - test and validation strategy
7. Revise the design file. Fix contradictions in the model, not with prose
   patches.
8. Repeat until the exit criteria pass or the design is blocked on user input.

## Exit Criteria

- Requirements are explicit.
- Boundaries are clear and falsifiable.
- Names are stable.
- Non-goals are stated.
- Tests and validation are implied by the design.
- The design is persisted where `inquisition` can find it: `docs/design.md`,
  `docs/*.md`, or root `DESIGN.md`.
- Remaining open questions are explicitly accepted risks.

## Handoff

End with the design file path, stable design summary, open risks, and the
recommended next loop: `ship` for implementation or `repair` if starting from
broken behavior.
