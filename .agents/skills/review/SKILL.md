---
name: review
description: Review a change once, with reproduced findings only and a hard stop. Use to review a PR, branch, worktree or diff; ship and fix use it for their review rounds.
---

# Review

Read each file below when you reach its step, and follow it.

1. Prepare the evidence pack: `references/pack.md`.
2. Pick lenses by change class. Their notes are in `references/lenses/`:

   | Change class | Lenses |
   |---|---|
   | security | correctness, security, tests |
   | bugfix | correctness, tests, comments |
   | feature | correctness, tests, conformance, comments |
   | refactor | correctness, structure, tests |
   | logging | logging, correctness |
   | infra | correctness, security, cdk |
   | docs | correctness |

   Add the `go` lens when Go changed, and the `api-compat` lens to a feature or refactor that changed CRDs or
   `api/` packages.
3. Look for findings: `references/find.md`.
4. Reproduce or drop each one yourself: `references/verify.md`.
5. Record the round and print the block: `references/record.md`.
6. Then follow `references/stop.md`.

## Local lanes

`~/.claude/review-lanes.json` is optional. It adds your own reviewer agents to the `/review` workflow, next to the
Claude and Codex lanes:

```json
[
  {"name": "my-reviewer", "agentType": "my-reviewer", "when": "always"},
  {"name": "team-rules", "agentType": "team-rules-reviewer", "when": "example-org/"}
]
```

- `name`: labels the lane and is the source on its findings.
- `agentType`: an agent Claude Code can already run, such as one in `~/.claude/agents`.
- `when`: `always`, or text the `origin` remote URL must contain.

The review goes on without a lane that fails, and its text names the lane and the error.
