# Add write and draw examples

Give the `write` and `draw` skills examples of the user's own docs and diagrams to imitate.

Needs: the `write` and `draw` skills, and finished docs the user names. For diagrams it also needs the tools listed
under Setup in the `draw` skill. Ask the user which docs to use. Don't pick any yourself.

Steps:

1. For each doc, run `/write ingest <doc-url|path.md>`. It saves a cleaned copy under
   `${WRITE_EXEMPLARS:-$HOME/workplace/write-exemplars}` and leaves the source unchanged.
2. For each diagram the user likes in those docs, write a YAML spec in
   `${DRAW_EXEMPLARS:-$HOME/workplace/draw-exemplars}`. Follow `~/.agents/skills/draw/references/spec.md`.
3. Render each spec:
   `~/.local/share/draw-skill/venv/bin/python ~/.agents/skills/draw/scripts/draw.py <spec.yaml>`.
   The files are written next to the spec.
4. Show the user each preview PNG next to the original, and fix the spec until they accept it.
5. List the examples you added and the lint findings that `/write ingest` reported.

Output: the two directories above. They hold private content, so everything in them stays on this machine. If either is
inside a git repository, stop and ask for another path.
