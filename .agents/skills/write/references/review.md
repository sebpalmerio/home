# Review

Run after lint passes with no T1 findings. The goal is a doc a skeptical
reviewer would approve without asking for missing inputs.

## Panel

Spawn three reviewers in parallel with identical inputs and no shared context:
the draft, `facts.md`, `outline.md`, `references/rules.md`, the routed type
file, and `references/voice.md`. Each reviewer covers every lens below and
returns findings in the format at the end of this file.

1. **Rules.** Every T1 and T2 rule marked R or H in the rulebook: argument,
   fail-closed behavior, enforcement, field states, concessions, verdict
   placement, residual problem, scope fences.
2. **Sources.** List every sentence that asserts a fact about an existing
   system, another team, customers, the market, or a number. Each must have an
   inline source that matches a `sourced` or `derived` entry in `facts.md`, or
   be absent. Any asserted answer to an Open Questions row is a T1 finding.
3. **Reviewer questions.** Ask what a skeptical staff engineer would ask
   first: What guarantees does this give, and what enforces them? What are the
   hard requirements? Which alternatives were rejected, and why? Who reads this
   interface today? What evidence supports the problem? What does it cost?
   What happens on failure and restart? An unanswered question becomes a
   finding against the rule that covers it, or an Open Questions row.
4. **Voice.** Compare against `voice.md` and the closest exemplar slot. Flag
   sentences that read like generic AI prose: hedges, filler, symmetrical
   triads with no content, summaries at section ends, marketing tone.
5. **Residue and consistency.** Duplicates, splices, wrong-column cells, term
   drift (X3), inconsistent heading case, range, date, or cell punctuation.

Do not flag:

- variations listed under "Not rules" in `rules.md`
- style choices recorded in the approved outline
- proposed behavior under the proposed callout (it needs no source)
- illustrative values labeled as such

## Voting

Group findings across reviewers by rule ID and quoted span. A finding stands
when at least two of three reviewers report it. A finding reported by one
reviewer stands only if it is T1 and the quote verifies against the draft.
Discard any finding whose quote does not appear verbatim in the draft.

## Repair

Fix standing findings in tier order (T1, then T2, then T3). Edit only the cited
span and its sentence. A repair that needs a new fact goes back to Gather; if
the fact cannot be sourced, move the claim to Open Questions. A repair that
changes structure, decisions, verdict, or scope returns to outline approval.
Rerun lint after each round.

## Finding Format

```text
[T<n> <RULE>] "<verbatim quote from the draft>"
Problem: <one sentence>
Fix: <the concrete replacement or action>
```

Write the final standing, fixed, and unresolved findings to `review.md` in the
work dir.
