# Gate

The full tier decides. A hand-off pass never stands in for it.

1. Check that the work is committed, then run `agent-gate -C <worktree> full`. It may wait for other full runs on this
   machine to end. Nobody edits the worktree while it runs.
2. Run `agent-gate -C <worktree> report` and use its output as the GATE block, word for word.
3. If it fails, fix exactly the errors it lists and nothing else, commit, and run it once more. If it still fails, stop
   and show the block.
