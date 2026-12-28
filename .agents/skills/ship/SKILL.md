---
name: ship
description: Implementation-to-done loop. Red, green, gate, one review round, one fix pass, delta review, stop. Use when the user asks to build, change or complete work for a PR, from a task or a spec.
---

# Ship

Work in a worktree under `./.worktrees`. Follow the `focus` rules: every changed line traces to the task. Read each file
below when you reach its step, and follow it.

1. If a spec exists (`spec_dir` in `.agent-gate.toml`, default `.agent/specs`), run `agent-gate spec approve <dir>` and
   `agent-gate -C <worktree> task init --spec <dir>`, and build against it.
2. Red: `references/red.md`.
3. Green: `references/green.md`.
4. Gate: `references/gate.md`.
5. Run the `review` skill. Fix what the user picks. `../review/references/stop.md` says what happens after each round.
6. Done: `references/done.md`.
