---
name: finish
description: Completion checklist. Load before declaring any task complete.
---

# Finish

Before work is declared complete, evaluate every applicable item. Mark an item
`N/A` only with a concrete reason. Items that can be verified programmatically,
verify — run the command and show output. Items that require loading another
skill should be loaded only when their trigger conditions apply. Do not check
any box without evidence.

## Checklist

- [ ] **Branch current** — If this is a PR or merge-bound branch and the target remote branch is known, verify it is current with the target branch or report the exact divergence.
- [ ] **Designs updated** — If design-backed behavior or architecture changed, or if implementation exposed a design gap, surface the gap and update the relevant design document before finishing.
- [ ] **Design Quality** — If creating or updating a design, load `design`, execute its checklist, and show the results inline in this checklist.
- [ ] **Inquisition** — Load `inquisition` only when design-backed behavior changed, architecture changed, the prompt requested design conformance, or touched files map to an active design document. Scope it to the relevant design and touched code, broadening only when evidence shows wider drift.
- [ ] **Security** — Only when the prompt explicitly requested a security review, security scan, secrets scan, auth/config audit, or equivalent, load security and execute the requested scan.
- [ ] **Validated** — Run the strongest validation justified by the change and available repo commands. If the repo defines required presubmit for this workflow, run it; otherwise run focused tests/checks and report any broader validation intentionally skipped.
- [ ] **Committed** — If the user requested a commit or the workflow requires one, create or verify an intentional commit. Squash or consolidate history only when branch policy or the user asks for it.
- [ ] **Report** — Print pass/fail/N/A for each item, the branch/commit summary when applicable, skipped validation with reasons, and the verdict: "Ready for next step" or "Load the `finish` skill again after addressing failures."
