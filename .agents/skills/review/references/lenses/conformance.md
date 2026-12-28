# Lens: conformance

Does the code match its design and spec? Use the method in `~/.agents/skills/inquisition/SKILL.md`.

- Read the spec's delta.md (and docs/design.md if present). Every REQ must map to code and to a passing
  acceptance check; one with no code or no check is Absence.
- Code that implements behavior no requirement or design section asks for is Excess.
- Different names for the same concept across design, code and tests is Schism.
- If the gate ran `inquisitor`, read `.agent/gate/inquisitor.txt` in the tree for the metrics.
