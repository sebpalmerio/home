# How the agent harness works

## Commands

Claude Code runs these as saved workflows. Codex runs them as skills of the same name.

- `/research <question>`: a cited, quote-checked report with the decision first
- `/spec <task or doc>`: Claude and Codex draft blind, a judge merges, Codex attacks, and it writes a change folder
- `/ship [spec]`, `/fix <symptom>`: red, green, `agent-gate`, one review round, one fix pass, stop
- `/review [target]`: lenses by change class, reproduce-or-drop findings, a ledger and a hard stop

`/research` can also search internal sources if you add your own read-only `researcher-internal` agent to
`~/.claude/agents`. It isn't in this repo.

`/review` can also run your own reviewer agents. List them in `~/.claude/review-lanes.json`. `when` is `always` or
text the git remote URL must contain.

```json
[{"name": "my-reviewer", "agentType": "my-reviewer", "when": "example-org/"}]
```

## The gate

`agent-gate` has two tiers.

- `agent-gate handoff` runs the quick checks. The result hook runs it when an agent returns its work. Tests that take
  longer than `handoff_timeout` (90s) are reported as incomplete and left to the full tier.
- `agent-gate full` checks everything. The Gate step, the Stop hook and CI run it. At most two full runs execute at
  once on a machine, and the others wait.

`agent-gate final` succeeds only if the last full run passed on exactly what is committed. `/ship` and `/fix` need it
for DONE. Set `result_tier = "full"` in `.agent-gate.toml` to put the result hook back on the full tier. Each run is
logged in `.agent/gate/runs.jsonl`.

### Repo checks

`.agent-gate.toml` in a repo adds its own steps. Keep each value on one line.

```toml
test_cmd = "make test"                       # run by the full tier
test_cmd_fast = "make test-fast"             # a quick subset, run at hand-off
checks = ["make verify", "make docs-check"]  # run in order, and any failure fails the gate
generate_cmd = "make generate"               # run in a scratch copy, fails if it changes a tracked file
```

`checks`, `generate_cmd` and the CRD check run in the full tier. Changed CRD YAML files are compared with their base
version when [`crdify`](https://github.com/kubernetes-sigs/crdify) is on `PATH`. Without it the gate only warns.

### CI

1. Copy `templates/github/agent-gate.yml` to `.github/workflows/agent-gate.yml`.
2. Check that `AGENT_GATE_COMMIT` is a commit pushed to this repo. Change it to upgrade the gate.
3. To check CRDs, add `go install sigs.k8s.io/crdify@v0.6.0` after `setup-go`.
4. Open a pull request and let the workflow run once, so GitHub knows the check's name.
5. Make `agent-gate` a required status check in the default branch's protection rule.

CI doesn't see local `.agent` state, so a test deletion allowed with `agent-gate allow` still fails there.

## Hooks

`agent-gate` and `agent-guard` run as Claude Code and Codex hooks. `verify-claims` runs as a Claude Code hook that
saves the claims `/research` finds.

Codex skips the hooks in `~/.codex/hooks.json` until you trust them once. Start `codex`, run `/hooks`, and trust
`agent-guard`, `agent-gate` and the Rex hook. Repeat this when a hook changes or the installer replaces
`config.toml`. Leave this repo's own `.codex/hooks.json` untrusted, or each hook runs twice.

In Codex the hooks are a guardrail. If `agent-guard` is untrusted, missing, crashes or times out, the tool call goes
ahead. The Stop gate covers Go files edited with `apply_patch`, and sends Codex back once per turn.

## Read-only sessions

`bin/agent-session readonly <label> [dir] [-- prompt]` starts Claude in Rex in plan mode, with the edit tools and
common Bash writes denied. Bash rules match command text, so this stops mistakes and not a determined process. Set
`AGENT_READONLY_AWS_PROFILE` to limit AWS access. Put machine-specific denies in `~/.claude/readonly.local.json`.
`agent-session check readonly` tries writes against the rules and reports the AWS identity.

## Writing style

The rules are in `.claude/CLAUDE.md` and `.codex/AGENTS.md`. `bin/style-lint` checks the mechanical ones.

```bash
style-lint --kind prose|commit|pr|review [file]   # reads stdin without a file
```

`agent-guard` runs it on `git commit` and `gh pr create` messages and blocks the command on a violation. List more
commands in `~/.claude/style-lint.local.json` with `command`, `kind`, `message_flags` and `file_flags`.

## Tests

`python3 bin/tests/run.py` runs the suite.
