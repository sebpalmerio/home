# Spec format

A spec is a change folder. Its file layout and requirement grammar follow OpenSpec, so the folder can move to
OpenSpec unchanged; stable requirement IDs and `acceptance.json` are additions.

```
<spec_dir>/<YYYY-MM-DD>-<slug>/
  proposal.md      why, scope, non-goals, stop condition
  delta.md         requirement changes
  tasks.md         checklist
  acceptance.json  one check per ADDED or MODIFIED requirement
```

`spec_dir` comes from the repo's `.agent-gate.toml` and defaults to `.agent/specs`, which git ignores. Repos
that keep specs in version control set `spec_dir = "docs/changes"`.

## proposal.md

```markdown
## Why
Replicas restart together and retry in lockstep, spiking the API server.
## What Changes
Add bounded random jitter to the retry start delay.
## Non-goals
Changing the backoff curve. Per-controller tuning.
## Stop condition
No verified blocker. Jitter never exceeds maxBackoff.
```

## delta.md

```markdown
## ADDED Requirements

### Requirement: REQ-retry-1 Jitter is bounded
The controller SHALL add a random delay in [0, jitterMax] to the retry start,
and the total delay SHALL NOT exceed maxBackoff.

#### Scenario: delay at the cap
- **WHEN** the base delay equals maxBackoff
- **THEN** the effective delay is maxBackoff
```

- Sections: `## ADDED Requirements`, `## MODIFIED Requirements`, `## REMOVED Requirements`.
- Heading: `### Requirement: REQ-<area>-<n> <title>`. IDs never change once approved.
- Each ADDED or MODIFIED requirement has a SHALL or MUST statement and at least one `#### Scenario:` with
  `- **WHEN**` and `- **THEN**` bullets.
- A requirement must be falsifiable: a test can fail when it is violated.

## tasks.md

```markdown
## 1. Implementation
- [ ] 1.1 Failing tests for REQ-retry-1
- [ ] 1.2 Jitter in retry start
```

## acceptance.json

```json
[
  {"id": "REQ-retry-1", "kind": "test", "check": "go test ./pkg/retry -run TestRetryJitter_Cap -count=1", "passes": false, "evidence": null}
]
```

Only `agent-gate full` writes `passes` and `evidence`.

## What the tools enforce
- `agent-gate spec check <dir>` checks all of the above.
- `agent-gate spec approve <dir>` locks proposal.md, delta.md and acceptance.json: agent-guard blocks edits to
  them, and the gate fails if they change. Starting `ship` approves the spec.
- `agent-gate full` runs every acceptance check against the change and fails if one fails.
- When the repo has a living `docs/design.md`, the last task folds the delta into it.
