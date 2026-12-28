# Lens: structure

Use `~/.agents/skills/organize/SKILL.md` on the changed code. Does the change keep boundaries real?

- New coupling across packages or layers that should not know each other; circular dependencies.
- An abstraction with one use that adds no capability; duplication a small shared helper would remove.
- A refactor mixed into a feature change, or a change that should be split.
