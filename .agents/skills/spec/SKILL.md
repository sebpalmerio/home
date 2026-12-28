---
name: spec
description: Turn a task, design doc or research report into a spec change folder (proposal, delta with stable requirement IDs, tasks, acceptance checks). Use before ship for any change with behavior worth pinning.
---

# Spec

Read each file below when you reach its step, and follow it.

1. Read the input (task, design doc or research report), `docs/design.md` if present, and the code the change
   touches. Find `spec_dir` in `.agent-gate.toml` (default `.agent/specs`).
2. Draft: `references/draft.md`, in the format of `references/format.md`.
3. Attack it yourself: `references/attack.md`. Repeat until no wrong implementation would pass.
4. Write and report: `references/block.md`.
