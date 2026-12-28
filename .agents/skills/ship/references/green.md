# Green

Change code until the red tests pass.

1. Run `agent-gate -C <worktree> phase green`. Tests are locked from here on.
2. Write the smallest change that makes the red tests pass.
3. If a test contradicts the spec, the spec wins. Don't edit or special-case the test. Write `.agent/BLOCKED.md` in the
   worktree with the conflict, and stop. A gate that is itself broken is also a valid reason to do this.
4. While iterating, run only targeted tests: the new ones and those that cover the code you changed.
5. Get one passing `agent-gate -C <worktree> handoff`. It checks what the change affects. Fix what it reports with
   targeted tests, then run it again. Leave the full tier and the repo's whole suite to the gate step.
6. Commit with a one-line conventional message.

- Comments: one-line "what" docs on functions, "why" only where the code needs it. No narration, change history, task
  references or guarantees.
