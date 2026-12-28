# Lens: security

Use the rules and scan list in `~/.agents/skills/security/SKILL.md`, limited to what the change touches.

- Untrusted input reaching parsing, paths, commands, queries or templates.
- Auth and authorization boundaries: a new path that skips a check, or a check that fails open.
- Secrets in code, logs, errors or test fixtures.
- For a security fix, the stop condition is "no bypass reproduces": hardening ideas beyond that are nits.
