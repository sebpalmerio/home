---
name: fix
description: Bug and failing-test fix loop. Reproduce as a failing test, fix the root cause, gate, review once, stop. Use when tests fail, behavior is wrong, CI is red, a regression is suspected, or a review comment needs addressing.
---

# Fix

Work in a worktree under `./.worktrees`. Read each file below when you reach its step, and follow it.

1. Red: `../ship/references/red.md` and `references/reproduce.md`. If the bug can't be reproduced, stop there.
2. Green: `../ship/references/green.md` and `references/root-cause.md`.
3. Gate: `../ship/references/gate.md`.
4. Run the `review` skill. Fix what the user picks. `../review/references/stop.md` says what happens after each round.
5. Done: `../ship/references/done.md`.
