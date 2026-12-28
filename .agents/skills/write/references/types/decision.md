# Decision Doc

A Decision doc asks a named decider to choose one of two or more concrete options, and makes the recommended verdict identifiable before the comparison starts. Choose it when approving one option is the deliverable. Mechanism choices made in service of one design belong in that LLD's or HLD's Alternatives Considered, so re-route them there. The default audience is peer maintainers; cross-org or leadership deciders get the leadership modifier.

Band: 900-1,700 body words (S18). Rules are cited by ID from `references/rules.md`.

## Variants and Modifiers

| Form | Applies when | What changes |
|---|---|---|
| **per-option** (default) | 3 or more options, or 2 options that each need their own mechanism narrative. | One H2 per option, verdict carried by `[Preferred]` on the first option heading, Pros \| Cons table closes each option. |
| **matrix** | Exactly 2 options compared on 5 or more criteria. | Options become table columns. Verdict moves to `## Decision Summary`. Adds Connected Components, User Experience, and a closing Decision Matrix. No option H2s and no `[Preferred]`. |
| **leadership** (modifier) | Exec or cross-org decider, or the request asks about staffing, fees, or effort. | Adds `**Author:**`, a bold `**tldr**` run-in ending on a bolded stakes sentence, per-option `## Effort Estimates`, optional `**One-way door.**` / `**Two-way door.**` labels, and the explicit ask "I want agreement on the following decisions:" in Background. |
| **no-verdict-yet** (modifier) | No verdict can be sourced, or the verdict would rest on an unconfirmed claim (E2). | The verdict slot renders `No recommendation yet; pending <evidence>` in the same position. No option carries `[Preferred]`. Each missing piece of evidence is an Open Questions row. Placement before the comparison is still required. |

Never mix the per-option and matrix forms in one doc (S10). Modifiers combine with either form. The admitted gap ("There is no (or at least I am unaware of a) public <thing>.") is not a modifier; any Decision doc may use it once (P5).

## Skeleton

Per-option (default):

```text
# <Decision Subject>                                        [R]
**Status:** <Draft | Review | Approved | Deferred>         [R] first
**Technical inputs:** [<doc>](<link>), ...                  [C: lineage exists]
**Author:** <name>                                          [C: leadership]
**tldr** <per option: keeps/waives, scope, **effort**>. **<stakes sentence>**   [C: leadership]

## Background                                              [R]
## Requirements Any Option Must Satisfy                    [O] confirmed requirements only
## Option 1: <Mechanism Noun Phrase> [Preferred]           [R] [Preferred] absent under no-verdict-yet
**Implementation reference.** <permalink>                  [O]
**One-way door.** | **Two-way door.** <reason>             [O] if one option has it, all do
### Customer Experience                                    [O] if one option has it, all do
| Pros | Cons |                                            [R] last block
## Option 2: <Mechanism Noun Phrase>                       [R]
## Option <N>: <Mechanism Noun Phrase>                     [C: 3+ options]
## Effort Estimates                                        [C: leadership, or effort asked]
### Option 1                                               [R when parent present]
### Option <N>                                             [R when parent present] one H3 per option
## Open Questions                                          [C: 1+ unconfirmed item]
## References                                              [R]
```

Matrix (exactly 2 options):

```text
# <Decision Subject>                                        [R]
**Status:** ...                                             [R] first
**Technical inputs:** ...                                   [C: lineage exists]
**Author:** <name>                                          [C: leadership]

## Background                                              [R]
## Decision Summary                                        [R] verdict sentence first
## Connected Components                                    [R] one mermaid subgraph per option
## User Experience                                         [R]
### With <A>                                               [R]
### With <B>                                               [R]
### Migrations                                             [C: either option changes existing users]
## Effort Estimate                                         [C: leadership, or effort asked]
## Decision Matrix                                         [R] last comparison artifact
## Open Questions                                          [C: 1+ unconfirmed item]
## References                                              [R]
```

Every `[C]` and `[O]` slot is resolved to present or absent at outline lock. No skeleton renders before the author approves the outline (S5).

## Slots

**Header.** Purpose: review state and lineage. Content: `**Status:**` first, then `**Technical inputs:**` as markdown links (S3), then `**Author:**` under leadership. Status alone is valid for a standalone decision. Budget: 1-4 lines. Rules: S2, S3.

**tldr** (leadership). Purpose: verdict and stakes for a reader who stops after one paragraph. Content: for each option, what it keeps or waives, its scope, and its **effort** (bold figure, sourced or `Unknown`). Budget: one paragraph. Format: bold `**tldr**` run-in, never a heading. Closer: a bolded single stakes sentence naming what breaks if no option is chosen, "**<Doing X> without any option breaks <Y>.**" Rules: S9, S12, F3, E1.

**Background.** Purpose: context, then constraint, then gap (O2). Content: one sourced constraint per load-bearing limit, each with a ticket, verbatim policy quote, or code link (E6). Budget: 2-4 paragraphs. Format: prose only. Opener: a concrete sourced fact, a goal with a deadline, or "Today, <current behavior> ([source](<link>))." (O1). Closer (per-option): "This decision determines <what>." or "The remaining decision is <what>." (O3). Matrix: restate the parent first, place "The remaining decision is <what>." inside paragraph 3, and optionally end on "The <X> difference is material. <consequence>." with a code or doc link. Leadership: add "I want agreement on the following decisions:" followed by a numbered decision set. State one exclusion sentence to fence scope (S17). Rules: O1, O2, O3, E1, E6, P5, S17.

**Requirements Any Option Must Satisfy.** Purpose: the shared bar and the shared comparison axes. Content: confirmed requirements only; a suspected one goes to Open Questions. Budget: 2-5 items. Format: numbered list, `1. **<Requirement>.** <sentence>.`, hard requirements labeled hard. Rules: A3, F4, E6.

**Option heading.** Template: `## Option <N>: <Mechanism Noun Phrase> [Preferred]`. Labels are contiguous (1, 2, 3 or A, B, C) and match the option count. `[Preferred]` is plain text at the end of exactly one heading, the first. Never a struck, stale, or "Only Option" label. Rules: S10, S14, S19.

**Option body.** Purpose: one mechanism, compared on the same axes as its siblings. Content: a mechanism paragraph first (who acts, what changes, the owner split), a negative boundary sentence ("<Component> does not <action>."), and the new-versus-existing API sentence when API is involved: "`<field>` is the only new <system> API. <X> and <Y> already exist." with each existing item sourced. Budget: 1-3 paragraphs plus the Pros | Cons table. Ranking moves:
- Preferred: "This option is preferred because <reason A> and <reason B>."
- Middle: "This option ranks ahead of Option <N> because <mechanism>."
- Last: "This option ranks last because <mechanism>."

Every sibling uses the same sub-blocks and axes (P13). Rules: S9, S10, P13, N3, N7, A2, A3.

**Losing-option concession.** Purpose: a real advantage before the outweighing cost. Budget: 1-2 sentences inside each losing option. Template: "<Option> can <advantage> <quantity> earlier, but <cost>." Quantify time or effort advantages and source the figure; an unknown concession becomes an Open Questions row, never an invention. Rules: A3, E1, E5.

**Implementation reference** / **One-way door** / **Two-way door.** Run-in labels, one line each. Templates: "**Implementation reference.** [<descriptive title>](<permalink>)", "**One-way door.** <why reversal is costly>.", "**Two-way door.** <why reversal is cheap>." Omit when unknown. Rules: F4, F10, P13.

**Customer Experience.** Purpose: what a user of the option sees. Format: bold actor-plus-verb caption, minimal `yaml` block labeled illustrative, then semantics prose. Parity: all options or none. Rules: F3, F6, N3, P13.

**Pros | Cons.** Purpose: the last block of every option. Format: one row per item pair, one `**Label.** <sentence>.` per cell, empty cell allowed when one column runs longer:

```text
| Pros | Cons |
|---|---|
| **<Label>.** <Sentence>. | **<Label>.** <Sentence>. |
```

The chosen option's Cons column names at least one real cost, limit, or non-guarantee. Rules: S10, A2, F4, F7, F12.

**Effort Estimates** (per-option). Purpose: the cost of each option on identical columns. Lead-in states the unit once: "The table lists engineering work in engineer-days." One H3 per option, each with:

```text
| Work item | Owner | Eng effort | Calendar |
|---|---|---:|---:|
| <item> | <team> | <range> | <range> |
| **Total** | | **<sum>** | **<span>** |
```

Cells hold a range, `N/A`, `Unknown`, or `+`. Each figure is derived (basis shown inline, inputs sourced), sourced to a named estimate artifact, or `Unknown` with an Open Questions row. A Total over `Unknown` cells uses a qualifier: `**Total known engineering effort**`. Matrix form uses `Workstream | <A> | <B>` and ends on `**Total <qualifier>**`, followed by headcount assumptions and out-of-scope dates. Rules: S10, F7, N1, N2, E1.

**Decision Summary** (matrix). Purpose: the verdict before any comparison. Opener: "We recommend **<X>** because <A>, <B>, and <C>." Then the quantified concession, then a comparison table with options as columns. Under no-verdict-yet, the first sentence is "No recommendation yet; pending <evidence>." Rules: S9, A2, A3.

**Connected Components** (matrix). A framing sentence, then one `mermaid` diagram with one subgraph per option. Rules: F6, F9, S16.

**User Experience** (matrix). An `Experience | <A> | <B>` table, then mirrored H3s opening "With <A>, ..." and "With <B>, ...", then `### Migrations` when existing users are affected. Rules: P13, F2.

**Decision Matrix** (matrix). Columns `Criterion | <A> | <B> | Preferred option`. Verdicts appear only in the last column; `**No proven winner**` is allowed. No blank spacer rows. Closer: "The criteria do not have equal product value." Rules: S13, S19.

**Open Questions** and **References.** Shared terminal slots: Open Questions table `Question | Why it matters | What would confirm it | Owner`, owner defaults to the author, present only with at least one unconfirmed item, placed immediately before References. References is a flat list of titled links, companion docs first. Rules: E2, E3, F10, S13.

## Type-Specific Severity

Support is moderate (n=3), so the decision-defining rules ship T1 and the rest ship T2.

| Tier | Rules |
|---|---|
| T1 | S9 verdict placement before the comparison. S10 contiguous labels matching the option count, exactly one `[Preferred]` (zero only under no-verdict-yet), Pros \| Cons as the last block, never mixing forms. P13 option parity. A2 named cost on the chosen option. A3 real conceded advantage on each losing option. F7 bold `**Total**` row in every effort table. E6 constraint evidence (shortfall goes to Open Questions, never blocks). All universal T1 rules from the rulebook. |
| T2 | S9 because-reasons and ranking sentences, Requirements Any Option Must Satisfy, tldr, Customer Experience, reversibility labels, effort column set, O3 closer, S4c H2 order, S17 exclusion sentence. |
| T2/T3 | Matrix-specific layout (single exemplar): Connected Components, User Experience mirroring, Decision Matrix caveat and column order. Comply by default; deviate only with outline approval. |

## Context Needed Before Drafting

Hard gate (BLOCK_DRAFT): two or more named, concrete options, each with a mechanism (who acts, what changes), plus a named decider or audience. If the options are mechanism choices inside one design, re-route to that LLD's or HLD's Alternatives Considered instead of refusing. An explicit author override drafts anyway with `**Status:** Draft (context incomplete: <field ids>)` and an Open Questions row per missing field.

Ask for these fields; none of them block:

| Field | If missing |
|---|---|
| Option count and criteria count | Default to per-option. |
| Verdict plus because-reasons | Apply no-verdict-yet. |
| Requirements any option must satisfy, hard ones labeled | Render confirmed ones only; record suspected ones in Open Questions. |
| Constraints, each with a ticket, policy quote, or code link | Do not assert; compare options only on confirmed constraints; add an Open Questions row. |
| Real advantage of each losing option, quantified if time or effort | Propose candidates from harvest at outline lock; an unconfirmed one becomes an Open Questions row. |
| Named cost on the chosen option | Propose one at outline lock; an unconfirmed one goes to Open Questions, never silently omitted. |
| Effort per work item with range, unit, owner, calendar, and basis | Render `Unknown` and add an Open Questions row; qualify the Total. |
| The cheaper consumer-side or upstream alternative | List it as an option or record why it is out in Open Questions. |
| Decider, sign-off, deadline | Omit from the header; add "Who decides between <options>, and by when?" to Open Questions. |
| Reversibility per option | Omit the label. |

Unconfirmed facts never block drafting. They are removed from assertions and recorded in Open Questions (E2). A verdict that depends on one renders as `No recommendation yet; pending <evidence>`.

## Self-Check

- [ ] The verdict (`[Preferred]`, Decision Summary, or tldr) appears before the first option or comparison table.
- [ ] Option labels are contiguous, match the option count, and exactly one heading carries `[Preferred]` (zero only under no-verdict-yet).
- [ ] Only one form is used: option H2s or options-as-columns, never both.
- [ ] Every option has the same sub-blocks and axes, opens on a mechanism paragraph, and ends on a Pros | Cons table with one `**Label.** sentence` per cell.
- [ ] Each non-preferred option has a ranking sentence ("ranks ahead of Option <N> because" or "ranks last because").
- [ ] Each losing option concedes a real advantage, quantified and sourced when it is time or effort.
- [ ] The chosen option names at least one cost, limit, or non-guarantee.
- [ ] Every load-bearing constraint and effort figure carries an inline source, or is `Unknown` with an Open Questions row.
- [ ] Every effort table has identical columns, a right-aligned numeric column, and a bold `**Total**` row (qualified when partial).
- [ ] Background opens on a concrete sourced fact and closes on "This decision determines" or "The remaining decision is".
- [ ] `we` appears about three times, `I` at most twice and only as the explicit ask or the admitted gap, and `you` never appears.
- [ ] Open Questions exists only with at least one row, sits immediately before References, and has an owner on every row.
