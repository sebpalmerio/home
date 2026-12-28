---
name: write
description: Draft an architecture doc (Low-Level Design, High-Level Design, Decision, or Product) as local markdown in the author's style. Gathers sourced context first, requires outline approval, moves anything unconfirmed to Open Questions, and enforces a tiered rulebook with lint plus a three-reviewer check. Use when asked to write, draft, or restructure a design doc, decision doc, or product proposal. `/write ingest <doc-url|path.md>` adds an example doc.
---

# Write

Produce one architecture doc as a local markdown file that reads like the
author wrote it. Every load-bearing claim carries a source. Anything that cannot
be confirmed goes to Open Questions instead of being asserted or blocking the
draft.

## References

Load only what the current stage needs:

- `references/rules.md`: the tiered rulebook (T1 non-negotiable, T2 should, T3
  consider, T4 nit). Load before outlining and keep it loaded.
- `references/types/{lld,hld,decision,product}.md`: skeleton, slots, severity,
  hard gate, and self-check for the routed type. Load the routed type only.
- `references/context.md`: facts file format, sources, per-type checklist,
  interview rules.
- `references/voice.md`: preferred and banned language, signature moves.
- `references/review.md`: reviewer protocol and finding format.
- `references/ingest.md`: how `/write ingest` adds an exemplar.
- `scripts/lint.py`: mechanical checks. `python3 scripts/lint.py <doc> --type <type>`.

Exemplars are cleaned copies of the author's real docs. They are private and
live outside this repo at `${WRITE_EXEMPLARS:-$HOME/workplace/write-exemplars}`,
indexed by `<type>/<variant>-<slug>.md`. If the directory is missing, proceed
with `voice.md` alone and say so in the final report. Never copy facts,
identifiers, names, or links from an exemplar. Imitate structure and voice only.

## Inputs

- The request: subject, intended reader, and any decision being asked for.
- Output path. Default: `docs/design/<slug>.md` under the current repo root
  (current directory if not in a repo). Working files go in
  `docs/design/<slug>.write/`.
- Optional related docs (paths or URLs): parent, depends on, enables,
  predecessor, companions, and one nearest sibling whose style to follow.

## Stages

Run in order. Do not skip a stage. Keep all intermediate files in the work dir.

1. **Route.** Pick one type and variant:
   - Decision: a named decider must pick one of two or more concrete options,
     and approving an option is the deliverable. Mechanism choices inside a
     design are not Decisions; they go in that design's Alternatives.
   - Product: the claim is that something should be built and for whom;
     architecture is deferred.
   - LLD: one bounded component, interface, or contract, specified to
     implementable precision.
   - HLD: structure spanning two or more owning components, or an experiment
     that ends in an investment gate (prototype variants).
   - Refuse runbooks, status reports, trackers, and meeting notes as standalone
     docs. Offer an HLD Validation Procedure appendix or Rollout section
     instead.
   Ask at most two multiple-choice questions if the route is ambiguous. Echo the
   route in one line and write it to `route.md`.

2. **Gather.** Follow `references/context.md`. Read related docs and sources
   in parallel with subagents where useful. Every source is read-only: never
   write, comment, post, or create anything outside the work dir. Record every
   fact in `facts.md` with its status and source. Never fabricate identifiers.

3. **Fill gaps.** Check the routed type's hard gate and ASK fields. If the hard
   gate fails, stop and ask; nothing else blocks. Ask one batched round of
   questions for empty ASK fields, each naming the section it affects. Record
   answers with their status. Unconfirmed items become `U` facts headed for
   Open Questions.

4. **Outline. Author approval is required.** Write `outline.md` with:
   - type, variant, modifiers, and output path
   - metadata block and lineage links
   - the full heading tree from the type's skeleton, with per-section word
     budget and the fact IDs each section may use
   - the residual-problem sentence, the decision list (LLD/HLD) or verdict
     (Decision) or thesis (Product), tenets or goals, and Out of Scope
   - style choices held for the whole doc: heading case, range and date
     format, verdict family, Terminology placement (from the nearest sibling if
     given, otherwise chosen here)
   - any proposed split if the scope exceeds the type's length band (propose
     only; never write stub docs)
   - planned Open Questions rows
   Show the outline and wait for explicit approval. Apply requested changes and
   re-show until approved. After approval, any structural change (sections,
   decisions, verdict, scope) returns to this stage.

5. **Draft.** Draft section by section in skeleton order, using only facts from
   `facts.md` plus the author's approved intent. Apply the type file's slot
   specs, `voice.md`, and the closest exemplar passages for that slot. Cite
   sources inline on the claim. A needed fact that is not in `facts.md` goes
   back to Gather or becomes an Open Questions row; never invent it. Assemble
   the doc at the output path.

6. **Lint.** Run `python3 scripts/lint.py <doc> --type <type> --fix`. Fix every
   T1 and T2 finding, then rerun until no T1 remains.

7. **Review.** Follow `references/review.md`: three independent reviewers, a
   finding stands when at least two agree. Repair confirmed findings with the
   smallest edit to the cited span, rerun lint, and repeat. Stop after three
   rounds or when no T1 or T2 finding stands. Write `review.md` in the work dir.

8. **Deliver.** Report:
   - output path, type, variant, and word count
   - Open Questions count and the top items
   - any approved T2 deviations
   - unresolved findings by tier; if any T1 remains, say the doc is not final
   - suggested splits or reciprocal links for related docs (never edit them)

## Invariants

- Local markdown only. Never publish, upload, or edit any other doc.
- Outline approval is mandatory for every doc.
- No load-bearing claim without a source. Unconfirmed means Open Questions, not
  a hedge and not a block.
- T1 rules are never waived. T2 deviations need the author's approval at
  outline time and are listed in the final report.
- Only the routed type's hard gate can stop drafting.

## Ingest

`/write ingest <doc-url|path.md> [--type <type>]`: follow
`references/ingest.md`. Exemplars and review-comment mining change only through
this command, never automatically.
