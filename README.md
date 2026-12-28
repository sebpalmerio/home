# home

Sets up a new Mac or Linux machine with my dotfiles, tools and agent workflow for Claude Code and Codex.

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/sebpalmerio/home/main/bin/install-home.sh)"
```

It needs `bash`, `curl` and network access. Linux also needs `sudo` and `apt`, `dnf` or `yum`.

Dev workflow:

1. `/research <question>` when a decision needs sources.
2. `/write` when people need to review a design doc first. Optional.
3. `/spec <task or doc>` to pin the change as testable requirements. Starting `/ship` approves it.
4. `/ship` builds it in its own worktree and stops after one review round. Pick the findings to fix, and it ends with
   a DONE block and a ready PR command.
5. `/fix <comment or CI output>` for review comments and failures after that.

Each task runs in its own Rex session. A change needs four calls from you: the research's open questions, the spec,
the review picks and opening the PR.

Under the hood:

- The commands are Claude Code workflows that run many agents. Codex has skills of the same name and reviews every
  change as a second model.
- Skills hold the instructions. Each kind of review has its own lens, and the stages share one set of instructions.
- Hooks enforce the checks. `agent-gate` builds, tests and lints every change. `agent-guard` stops agents from editing
  tests or their own guardrails. DONE needs a passing gate.

Machine-specific instructions go in `~/.claude/CLAUDE.local.md` and `~/.codex/AGENTS.local.md`, which are never
committed. [`docs/harness.md`](docs/harness.md) explains how it all works. [`docs/bootstrap`](docs/bootstrap) has
prompts for setting up a new machine.
