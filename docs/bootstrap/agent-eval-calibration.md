# Calibrate agent-eval

Label this machine's own review decisions, and check the harness's stop rule and comment limits against them.

Needs: `agent-eval` on `PATH`, `agent-history`, and past `/review`, `/ship` or `/fix` runs. If `agent-eval` isn't
installed, say so and stop.

Steps:

1. Run `agent-history runs` to list past workflow runs with their session and directory. Read the ones for review, ship
   and fix.
2. For each run, read `.agent/review/*/ledger.json` in its directory and in the worktrees under `.worktrees`. Run
   `agent-history show <session>` to see what the user decided after each round.
3. Write one `stop` record per round. The label is `continue` if the user had findings fixed, and `stop` if they shipped.
4. Run `agent-history search "comments"` to find sessions where the user judged code comments in Go files. Write one
   `comments` record for each. The label is `flag` if they asked for fewer comments, and `pass` if they kept them.
5. Skip every decision you can't find in the user's own words. Show the user the labels and correct what they reject.
6. Run `agent-eval calibrate --labels ~/.local/state/agent-eval/calibration/labels.jsonl` and report where the rules
   disagree with the labels, and any proposal. Don't apply a proposal.

Records, one JSON object per line. `added` lists the added line numbers:

```json
{"id": "a", "rule": "stop", "label": "continue", "findings": [{"severity": "blocker", "verified": true}]}
{"id": "b", "rule": "comments", "label": "flag", "files": [{"path": "x.go", "text": "...", "added": [1, 2]}]}
```

Output: `~/.local/state/agent-eval/calibration/labels.jsonl`. It holds private code and decisions, so it stays on this
machine. Never copy it into a repo.
