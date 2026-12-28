---
name: draw
description: Draw architecture diagrams for design docs as editable draw.io files plus PNG exports in the house style (AWS4 icons, yellow ownership boundaries, numbered flows). Uses KubeDiagrams for Kubernetes manifest views and mermaid only for sequence or state diagrams. Use when asked to draw, diagram, or visualize a system, flow, or option, or when /write needs diagrams for a design doc.
---

# Draw

Produce diagrams that a new reader understands at a glance: one overview, one zoom-in per flow, one diagram per option that differs in topology. Every diagram starts as a YAML spec, renders deterministically, and passes lint and visual review before it reaches a doc.

## References

- `references/style.md`: house style, diagram set rules, and anti-patterns. Load first.
- `references/spec.md`: the YAML spec format with an example.
- `references/review.md`: visual review rubric and voting.
- `scripts/draw.py`: spec to `.drawio` and PNG.
- `scripts/lint_drawio.py`: structural lint.

Private exemplars of the author's favorite diagrams live outside this repo at `${DRAW_EXEMPLARS:-$HOME/workplace/draw-exemplars}`. If present, look at the closest one before writing a spec. Imitate layout and visual language only; never copy names or content.

## Setup

- draw.io Desktop. `draw.py` uses `$DRAWIO_BIN`, then `/Applications/draw.io.app` on macOS, then `drawio` on PATH. On Linux it runs without a display. Call the CLI with `--no-sandbox` and `DRAWIO_DISABLE_UPDATE=true`.
- Graphviz `dot` on PATH.
- Python venv at `~/.local/share/draw-skill/venv` with PyYAML and KubeDiagrams. Run scripts with `~/.local/share/draw-skill/venv/bin/python`.

If any is missing, stop and tell the author what to install.

## Inputs

- What to draw: a system description, a doc section, or a `/write` outline diagram table.
- Output directory. Default: `diagrams/` next to the doc being written, else `./diagrams/`.
- Optional base spec for zoom-ins and options.

## Steps

1. **Plan the set.** Decide which diagrams the doc needs using the Diagram Set rules in `style.md`. For each, write one line: id, kind, the question it answers, and its base. Show the plan to the author when drawing more than one diagram.
2. **Write specs.** One YAML spec per diagram in the output directory, following `spec.md`. Use the doc's exact component names. Number flow steps to match the doc's numbered text.
3. **Render.** `~/.local/share/draw-skill/venv/bin/python <skill>/scripts/draw.py <spec.yaml> --out <dir>`. This writes `<id>.drawio`, `<id>.png` (2x, editable XML embedded), `<id>.preview.png` (800px), `<id>.layout.json`, and updates `diagrams.json`.
4. **Lint.** `python3 -I <skill>/scripts/lint_drawio.py <dir>/<id>.drawio --kind <kind> [--doc <doc.md>]`. Fix every T1 by editing the spec and re-rendering. Fix or justify every T2.
5. **Review.** Follow `references/review.md`: three reviewers look at the preview PNG independently; a finding stands when at least two agree. Fix standing findings in the spec, re-render, re-lint. Stop after three rounds or when no finding stands.
6. **Deliver.** Report each diagram's path, kind, node count, and lint and review status, plus the markdown to embed it:

   ```markdown
   <one lead-in sentence naming what the diagram shows>

   ![<alt text from the spec>](diagrams/<id>.png)
   ```

   The `.drawio` stays next to the PNG so the diagram stays editable. Never upload or publish a diagram anywhere unless the author asks.

## Invariants

- The spec is the source of truth; regenerate rather than hand-edit.
- Names in the diagram match the doc text exactly.
- No diagram exceeds the density limits in `style.md`; split instead.
- Exports only, never editor screenshots.
- Read-only on every external system.
