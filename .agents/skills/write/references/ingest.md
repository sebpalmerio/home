# Ingest

`/write ingest <doc-url|path.md> [--type <type>] [--variant <variant>]` adds
one of the author's finished docs as an exemplar. Nothing is ingested
automatically.

## Steps

1. **Read.** Doc URL: read-only via the doc read tool named in `SOURCES.md` in the exemplars directory; without one, ask for a local export. Local file:
   read it. Never modify the source.
2. **Classify.** Use the router in `SKILL.md` to pick type and variant, unless
   given. Ask once if ambiguous.
3. **Clean.** Fix edit residue only. Never change wording, structure, or
   meaning.
   - Convert editor markup to plain markdown: drop HTML comments and table
     anchors, turn editor bold tags into `**`, drop highlight tags but keep
     their text.
   - Remove duplicated lists and duplicated adjacent paragraphs.
   - Fix spliced sentences, doubled determiners, double spaces, and obvious
     typos.
   - Fix skipped heading levels and numbering, empty tables, blank rows, stray
     rows, and values in the wrong column.
   - Make struck option labels match the remaining options.
   - Replace temporary anchors with heading slugs. Straighten curly quotes.
4. **Write.** Save to
   `${WRITE_EXEMPLARS:-$HOME/workplace/write-exemplars}/<type>/<variant>-<slug>.md`
   with one last line (after a blank line), so the H1 stays on line 1:
   `> Exemplar: <type>/<variant>. Source: <url-or-path>. Cleaned of edit residue only.`
   Append the fixes made to `CLEANING-LOG.md` in the same directory.
5. **Lint.** Run `scripts/lint.py` on the cleaned copy and report T1 findings
   that remain. These are the author's own choices or rule gaps. Do not
   "fix" them in the exemplar; list them so the author can decide whether a
   rule should change.
6. **Mine comments (only when asked).** If the author passes `--comments`, read
   the doc's review comments and summarize what reviewers asked for. Propose
   additions to the reviewer questions in `references/review.md`; apply them
   only after the author approves.

Exemplars contain private content. Never write them inside a git repository.
