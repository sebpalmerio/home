# Product Doc

A Product doc argues that a product or capability should exist, and for whom. It covers the opportunity, what the product is and is not, use cases, sourced evidence of customer need, and differentiation, then hands architecture to companion HLD or Decision docs. Choose it when the approver signs off on whether to build something and for whom, not on how; the audience is product leadership, cross-org stakeholders, and business owners.

If the request is really about how to build the capability, re-route to HLD or Decision before drafting.

## Variants and Modifiers

| Variant | When | Effect |
|---|---|---|
| proposal (default) | Every Product doc. | Renders the full skeleton below. |
| Roadmap section (optional) | Only when the author or approver asks for sequencing. | Adds `## Roadmap` after Differentiation. Detailed rollout stays in the companion HLD. |

There is no plan or project-tracker variant. Milestone status, workstream owners, and the dependency register belong in the Roadmap table or the companion HLD Rollout section.

## Skeleton

The italic subtitle replaces the metadata block. `**Status:**` is optional. Resolve every `[C]` and `[O]` slot to present or absent at outline lock; never render a skeleton before the author approves the outline.

```text
# <Product Name>: <One-Line Value>                        [R]
*Product Proposal · <Month YYYY>*                         [R]
**Status:** <Draft | Review | Approved>                   [O]

## The Opportunity                                        [R]
## The Product                                            [R]
## Use Cases                                              [R]
## Evidence of Customer Need                              [R]
### Direct                                                [R]
### Adjacent                                              [C: at least one sourced adjacent signal]
### Market Context                                        [C: at least one sourced market figure]
## Differentiation                                        [R]
## Roadmap                                                [O: sequencing asked]
## Open Questions                                         [C: at least one unconfirmed claim]
## References                                             [R]
# Appendix                                                [O: back matter only]
```

Order is S4d. No other H2 may appear, and no H2 may follow References. A missing Adjacent or Market Context H3 produces an Open Questions row, not an empty table.

## Slots

Body band is about 1,500 words plus the appendix (S18). Per-section budgets below are advisory (S20) because only one exemplar backs this type.

### H1 and Subtitle

- **Purpose.** Name the product and its value in two lines.
- **Content.** `# <Product Name>: <One-Line Value>`, then `*Product Proposal · <Month YYYY>*`. The em dash stays out of the H1 here because the colon form is the template.
- **Rules.** S1, S2 (Product exemption from the metadata block), P14.

### The Opportunity

- **Purpose.** Show why the product should exist now.
- **Required content.** A paradox opener, the enabling primitive defined in **bold** at its defining use, a toil list, and a bold two-sentence thesis.
- **Length.** 3 to 5 paragraphs, about 250 to 350 words.
- **Formats.** Prose, one bullet list for toil. No tables.
- **Opener.** Abstract claim, then concrete scenario, then a short restatement (O4). Template: "<Abstract claim>. <Concrete scenario with a sourced figure>. The <resource> exists, but <the work> cannot reach it." Example (illustrative): "Most data teams already record table lineage. A schema change lands in a shared table, and downstream dashboards break before anyone reviews the diff. The lineage exists, but the review cannot reach it."
- **Body move.** Introduce toil with "Today, <workflow> still requires <role> to:" followed by 3 to 5 imperative bullets.
- **Closer.** "**<Enabler> made <X> <possible>. <Product> can make it <outcome>.**" Example (illustrative): "**Version control made schema history auditable. <Product> can make it reviewable.**" Limit the thesis to sourced claims; if the value mechanism is unsourced, narrow the thesis and add an Open Questions row.
- **Rules.** O1 (first sentence is a concrete, sourced fact; no meta opener), O4, F3 (bold only for the defined primitive and the thesis), P10 (persuasive framing only on a cited figure), E1, N2.

### The Product

- **Purpose.** State what the product is and what it is not.
- **Required content.** A **bold** one-sentence definition, a `Component | Responsibility` table, and a scope sentence.
- **Length.** 150 to 300 words plus the table.
- **Formats.** Prose lead-in, one 2-column table, one scope sentence.
- **Opener.** "**<Product>** is <category> that <primary job> for <customer>." Then a colon lead-in to the table (S16): "<Product> has <N> components:".
- **Closer.** The scope sentence: "<Product> does not <excluded responsibility>; <companion or existing system> owns it." Add one negative boundary sentence per principal component when the table alone leaves ownership ambiguous.
- **Rules.** N7, S16, S17 (Product scope sentence), F7, X3 (coined component names spelled identically afterward).

### Use Cases

- **Purpose.** Show who uses the product and how.
- **Required content.** 3 to 5 use cases, each traceable to a confirmed customer signal in Evidence of Customer Need.
- **Length.** One bullet per use case, one or two sentences each.
- **Formats.** Bullets only: `- **<Lead-in>.** <Actor> <does what> so that <outcome>.`
- **Opener.** One lead-in sentence ending in a colon: "<Product> serves <N> use cases:".
- **Closer.** None. The list ends the section.
- **Rules.** F4 (run-in lead-in ends with a period inside the bold), F5 (never nested), P9.

### Evidence of Customer Need

- **Purpose.** Prove demand with sourced signals.
- **Required content.** H3s `Direct`, `Adjacent`, and `Market Context`, each with a `Customer signal | Evidence | Relevance` table. At least 2 sourced customer signals across Direct and Adjacent (E6), plus sourced market figures.
- **Length.** 1 lead-in sentence per H3, 2 to 5 rows per table.
- **Formats.** Lead-in sentence, then table. Every Evidence cell carries a concrete figure or quote and ends with `Source: [<descriptive title>](<link>)`. Relevance names the use case or claim the row supports.
- **H3 meanings.** Direct is a customer asking for this capability. Adjacent is a customer solving the same problem with a workaround or a neighboring product. Market Context is a sourced industry or usage figure.
- **Opener.** "<N> customers have asked for <capability> directly:" (Direct). "<N> customers work around the gap today:" (Adjacent). "The broader market shows the same pattern:" (Market Context).
- **Closer.** None. Do not summarize the tables.
- **Unsourced signals.** Drop the row and record it in Open Questions. Fewer than 2 sourced customer signals adds the row "Which customers have asked for <capability>?" and drafting continues.
- **Rules.** E1, E2, E5, E6, N1, N2, F7, F10, F12.

### Differentiation

- **Purpose.** Show why this product beats the alternatives and the status quo.
- **Required content.** A capability matrix comparing the product with each named alternative (including "status quo" or "build in-house"), at most one blockquoted thesis, and 2 to 4 benefit bullets.
- **Length.** 150 to 300 words plus the matrix.
- **Formats.** Matrix with capabilities as rows and products as columns. Check and cross marks are allowed only in matrix cells (F1); nowhere else in the doc. Each cell about another product needs a source, either in the cell or in a `Source` column; an unsourced cell is removed and its row goes to Open Questions. Benefit bullets use `- **<Benefit>.** sentence.`
- **Opener.** "<Product> differs from <alternatives> on <N> capabilities:".
- **Closer.** The optional blockquote: "> <Product> is the only option that <capability>, because <sourced reason>." Only if the matrix supports it.
- **Rules.** F1, F3, F8, E1, A14 (never claim "only" or "first" without a source), P10.

### Roadmap (optional)

- **Purpose.** Sequence the work only when the approver needs it.
- **Required content.** A `Milestone | Outcome | Exit criterion | Owner` table, one row per milestone. The active milestone may carry a caveat and a "complete only when <observable state>" sentence.
- **Length.** 2 to 5 rows plus one lead-in sentence.
- **Opener.** "<Product> ships in <N> milestones:".
- **Rules.** A13 (every exit criterion is observable), S16, F7, N2 (dates and figures sourced or labeled `proposed`). Unknown owners go to Open Questions.

### Open Questions

- **Purpose.** Record every unconfirmed claim, signal, figure, competitor cell, or companion link.
- **Required content.** One framing sentence, then `Question | Why it matters | What would confirm it | Owner`. Owner defaults to the author. "What would confirm it" names a concrete check (a customer interview, a usage query, a pricing page, a decider's answer).
- **Rules.** E2, E3. Present only with at least one row; never empty; never `TBD`.

### References

- **Purpose.** List every cited source in one place.
- **Content.** Companion HLD and Decision docs first, then internal docs and data, then external sources. `- [<Descriptive title>](<link>)` per bullet. Inline citations on claims stay primary.
- **Rules.** E1, F10. A missing companion doc is stated without a link plus an Open Questions row.

### Appendix (optional)

- **Purpose.** Back matter (raw signal lists, pricing detail, glossary) outside the body band.
- **Format.** A second H1 `# Appendix`, then H2 sections. Appendix labels may use an em dash.
- **Rules.** S1 (appendix separator exception), P14.

## Type-Specific Severity

Support is thin (one corpus exemplar), so Product-specific structure and voice rules ship at T2 or T3 until a second clean exemplar exists.

| Rule | Tier here | Note |
|---|---|---|
| S4d section order, O4 paradox opener and bold thesis | T3 | Apply by default; deviations need outline-lock approval. |
| S17 scope sentence, N7, F4 use-case lead-ins, S16, F3 | T2 | Comply unless the author approved a deviation. |
| E6 count of 2 sourced customer signals | T2 | A shortfall is an Open Questions row, never a block. |
| P10 persuasive framing | T2 | Allowed only when the sentence carries a cited figure; marketing words stay banned at T1. |
| E1 to E5, N2, A14 | T1 | Every customer signal, market figure, and competitor cell is sourced or removed. |
| F1 | T1 | Check and cross marks only in the capability matrix; no emoji anywhere. |
| A13 | T1 when Roadmap is present | Exit criteria are observable. |
| Universal T1 rules (O1, P1, P3, P5, P8, P9, P14, F10, F13, S1, S12, S19) | T1 | Unchanged by type. P5: "we" at most twice, never "I" or "you". |

Style defaults for dates, ranges, and heading case are not imposed. Follow the nearest sibling if named; otherwise keep each choice consistent within the doc.

## Context Needed Before Drafting

**Hard gate (BLOCK_DRAFT).** The named product or capability, and the customer or user it is for. If either is missing, re-route or refuse. Everything else is ASK or LABEL and never blocks.

Ask for these fields in the interview, quoting the reviewer pressure each one prevents:

| Field | If missing |
|---|---|
| Semantics of the enabling primitive defined in The Opportunity | Unsourced claims about it go to Open Questions. |
| Customer signals with figures and sources (Direct, Adjacent) | Unsourced signals are dropped. Fewer than 2 sourced signals adds an Open Questions row. |
| Market figures with sources | Not stated (N2). Open Questions row. |
| Value mechanism (cost avoided, revenue, adoption, toil removed) | Thesis limited to sourced claims. Open Questions row. |
| Competitors and alternatives, including status quo and build in-house | Unsourced matrix cells removed; rows go to Open Questions. |
| Non-goals, for the scope sentence | Outline proposes one from the Component table; the author approves it. |
| Use cases | Outline proposes them from confirmed signals; the author approves them. |
| Sequencing (only if asked) | Roadmap omitted. |
| Companion HLD or Decision docs (LABEL) | Handoff stated without a link, plus an Open Questions row. |

Outline approval is always required before rendering. Output is one local markdown file.

## Self-Check

- [ ] Line 1 is `# <Product Name>: <One-Line Value>`, followed by the italic `*Product Proposal · <Month YYYY>*` subtitle.
- [ ] H2 order matches S4d, and nothing follows References except `# Appendix`.
- [ ] The Opportunity opens on a concrete, sourced fact inside the paradox pattern and closes on a bold two-sentence thesis limited to sourced claims.
- [ ] The enabling primitive is bolded once at its defining use and spelled identically afterward.
- [ ] The Product has a bold definition, a `Component | Responsibility` table with a lead-in, and a "<Product> does not ..." sentence.
- [ ] Every use case is `- **<Lead-in>.** sentence.` and traces to a confirmed signal.
- [ ] Every Evidence cell has a concrete figure or quote and a `Source:` link; at least 2 sourced customer signals exist or an Open Questions row records the gap.
- [ ] Check and cross marks appear only in the capability matrix, and every cell about another product is sourced.
- [ ] Every number is sourced or labeled `illustrative`, `proposed`, or `example`; no fabricated identifiers (E5, N2).
- [ ] Persuasive sentences each carry a cited figure; no marketing words, hedges, contractions, questions in prose, or em dashes in prose.
- [ ] Roadmap, if present, has an observable exit criterion and an owner per milestone.
- [ ] Open Questions exists only with rows, each with a concrete check and an owner; References lists companion docs first.
