# /write Rulebook (tiered, agent-facing)

You are drafting or reviewing an architecture doc in one of four types: **LLD** (low-level design), **HLD** (high-level design; variants `sys`, `proto`), **Decision**, **Product**. Output is one local GitHub-flavored Markdown file. Apply every rule below by tier. Rule IDs are stable; cite them in findings (`[T1 E1] <quote> — <fix>`).

## How to apply tiers

| Tier | Meaning | Agent behavior |
|---|---|---|
| **T1 Non-negotiable** | Violation makes the doc dishonest, unsafe, broken, or unmistakably not the author's. | Never ship a violation. Repair and re-check until zero T1 findings. No author override. |
| **T2 Should have** | Defines the type's structure and the author's voice. | Comply by default. Deviate only if the author approved it at outline lock; record the deviation in the final report. |
| **T3 Consider** | Conditional or thinly evidenced. | Apply only when the stated trigger holds. When applied, follow it; report misses as suggestions, not failures. |
| **T4 Nit** | Mechanical polish. | Auto-fix silently in normalization. Report only if it cannot be auto-fixed. Never block. |

Definitions used below:
- **Load-bearing claim:** a statement about existing/current system behavior, a constraint or hard requirement, an inherited decision, a reader inventory, a customer or market signal, an incident/ticket count, an effort/cost/performance figure used to choose, an ownership or commitment attributed to another team, or any number not labeled illustrative. The doc's own proposed behavior, coined terms, reasoning, and illustrative examples are not load-bearing.
- **Source:** a URL, VCS permalink with `#L`/SHA, `path/to/file.ext:L42` at a stated SHA, a linked ticket ID, a doc (title + link/path), or a verbatim quote with its source.
- **Nearest sibling:** an optional related doc the author names; it sets heading case, verdict family, Terminology placement, semicolon density, cell punctuation, and number/date style. Without one, these choices are made once at outline lock and held consistent within the doc. There are no global defaults for them.

---

## T1 — Non-negotiable (34)

### Sourcing and honesty
- **E1** Every load-bearing claim carries an inline source on the claim itself, linked on the words it supports (F14).
- **E2** If a claim cannot be confirmed, do not assert it, do not hedge it, and do not block. Remove it from the assertion, record it in Open Questions, and if the design depends on it write only: "Whether <X> holds is unconfirmed; see [Open Questions](#open-questions)." Never choose an option on an unconfirmed claim; render the verdict as `No recommendation yet; pending <evidence>`.
- **E3** `## Open Questions` exists if and only if at least one unconfirmed item exists; never empty. Table: `Question | Why it matters | What would confirm it | Owner`. "Why it matters" names the dependent claim/section; "What would confirm it" names a concrete source to obtain; Owner defaults to the author; never `TBD`. Place it after the last body section, immediately before References.
- **E4** Author-stated design intent needs no source. Author-stated facts about existing systems, other teams, customers, or markets need a citable artifact, else they go to Open Questions with the author as Owner. Derived figures show their inputs inline, each sourced.
- **E5** Never fabricate URLs, ticket IDs, SHAs, line numbers, quotes, counts, results, or figures. Every identifier in the doc must come from gathered context. Prototype runs that have not happened are `Not run` or `Pending`.
- **N2** Every number is sourced or labeled `example`/`illustrative`; otherwise move it to Open Questions.
- **A14** Never over-claim (isolation, guarantee, readiness, "proven"). Label partial validation with its exact scope ("Passed for local-controller validation").

### Safety
- **A7** Fail closed. Every named failure, invalid config, or ambiguous mutation states what stops, what continues, and who is unaffected. Ambiguity becomes a named state, never inferred success or failure. State restart behavior. Name any knowingly accepted permissive outcome as a tradeoff.
- **A8** Every guarantee names its enforcement mechanism (validation, fence, conditional write, recompute from authoritative state) and what happens on violation.
- **A13** Success is falsifiable: pass/exit/`Confirm:` conditions and Proceed/Change scope/Stop gates are observable. A blocker is a valid outcome only at investment or launch gates.
- **F11** Command blocks: `bash` fence, long-form flags, one flag per line when several, explicit target context on every remote command (`--context`, `--profile`, `AWS_PROFILE=`), pager disabled, explicit `--timeout` on waits, `Confirm:` after each step, no credentials or secrets anywhere.
- **F6** Every fenced block has a language tag (`text` for grammars/trees/status output, `mermaid` for diagrams, `bash` for commands). Placeholders are `REPLACE_WITH_*` or `...`; never real account IDs, hostnames, or keys.

### Output integrity
- **F13** Plain markdown only: no raw HTML outside code, no HTML comments, no editor markup, no front matter unless the target repo requires it.
- **S19** No edit residue: no duplicated lists or adjacent paragraphs, no spliced sentences (`word.Word`, or missing punctuation between clauses), no doubled determiners ("an the"), no double spaces, no empty tables or blank rows, no values in the wrong column, no stale or temporary anchors, no struck-through headings, no `TBD`/`TODO`/`???`.
- **S1** Exactly one H1, on line 1. A second H1 only as an appendix separator (`# Appendix`).
- **S14** Heading levels descend one step at a time, max H4, H4 only under H3. Numbered/lettered sequences (steps, options, case IDs) are contiguous; Step 0 allowed.

### Voice bans (strongest author tells)
- **P1** No capitalized RFC 2119 keywords (MUST/SHOULD) in the doc. Use lowercase must/never/only/cannot or plain indicatives.
- **P3** Banned hedges: probably, perhaps, maybe, likely, possibly, potentially, arguably, hopefully, it seems, we think/believe/feel. Express uncertainty with a named state (Unknown, Inconclusive, Pending, Deferred), a qualifier (provisional, illustrative, proposed, not yet proven), an open range (`9–13+`), or Open Questions. `may/could/might` only for concrete system possibilities; `approximately/roughly` only on sourced figures.
- **P5** Never "you". LLD/HLD/Product: "we" at most twice, never "I". Decision: "we" about three times, "I" at most twice, only as the explicit ask ("I want agreement on the following decisions:") or one admitted gap ("There is no (or at least I am unaware of a) public ...").
- **P8** No sentence-initial filler: Furthermore, Moreover, Additionally, In addition, Also, Note that, It is worth noting, It should be noted, Importantly, Basically, Essentially, In this section, As mentioned, In summary, In conclusion.
- **P9** No questions in prose, headings, or bullets. Allowed only in Q|A table row labels, the Open Questions "Question" column, mermaid decision nodes, and quoted reviewer text.
- **P10** No marketing/intensifier words: seamless, robust, powerful, easy/easily, simply, revolutionary, game-changing, cutting-edge, best-in-class, world-class, leverage, very, extremely. No contractions. Product docs may use measured persuasion only when tied to a cited figure.
- **P14** No em dashes, and no spaced en dash as clause punctuation in prose. Use a period, semicolon, colon, or parentheses. Em dash allowed only in H1 titles and appendix labels.
- **F1** No emoji. Check/cross marks only as cells in a comparison or capability matrix.
- **F5** Reasoning is prose. Bullets only for enumerable sets; numbered lists only for ordered steps or an announced decision set; multi-attribute sets go in tables. Never nest lists.
- **O1** The first body section is Motivation (LLD), Background (HLD-sys, Decision), Why This Prototype (HLD-proto), or The Opportunity (Product). Its first sentence is a concrete, sourced fact. Never open with a meta sentence ("This document...", "The purpose of...") or a "Document goal"/"Purpose" section.
- **S12** Banned headings: Conclusion, Summary, Executive Summary, TL;DR, FAQ, Risks, Next Steps. (`Decision Summary` is allowed; an inline bold `**tldr**` run-in is allowed.)

### Argument core
- **A2** The chosen option, and each load-bearing decision, names at least one cost, limit, or non-guarantee ("This design accepts that cost to...", "It still cannot guarantee...", or a Cons row).
- **A3** (Decision) Each losing option gets a real conceded advantage, then the cost that outweighs it. Quantify and source time/effort advantages. Compare all options on the same axes.
- **P13** (Decision) Sibling options use the same sub-blocks, the same comparison axes, and the same verdict device.
- **S9** (Decision) The verdict is identifiable before the comparison, via one of: a bold `**tldr**` ending on a bolded stakes sentence (leadership audience); `## Decision Summary` with "We recommend **X** because A, B, and C."; or `[Preferred]` on the first option heading. Never reveal the verdict for the first time at the end.
- **S10** (Decision) Option headings are `Option <N|Letter>: <Mechanism Noun Phrase>` with contiguous labels matching the option count; exactly one `[Preferred]` (plain text at end of heading). Each option opens with a mechanism paragraph and ends with a `| Pros | Cons |` table (one `**Label.** sentence` per cell, one row per pair). Effort tables, if present, are in their own H2 with one H3 per option, identical columns, and a bold `**Total**` row. Never mix per-option and options-as-columns forms.

### Links and terms
- **F10** Links are inline on the claim they support with descriptive anchor text. Never bare URLs.
- **X3** Introduce each coined term once (glossary bullet or Term|Meaning row, plus one bolded first use in Design) and spell it identically afterward. No synonyms. Reuse and link terms defined in related docs; never redefine them.

---

## T2 — Should have (37)

### Structure
- **S2** Metadata block between H1 and first H2, `**Status:**` first. If the doc has lineage, the lineage label follows: **Parent** (LLD, HLD), **Technical inputs** (Decision), **Relationship to prior work** (HLD continuation). **Depends on** / **Enables** only if those docs exist. Optional: Decision, Project milestone, Codename, Implementation, Author. Product uses an italic subtitle `*Product Proposal · <Month YYYY>*` instead.
- **S3** Lineage values are markdown links (URL or repo-relative path), never unlinked titles. Link text matches the target's title when resolvable; an unresolvable link becomes an Open Questions row. One concept maps to one doc.
- **S4a** (LLD) H2 order: Motivation, Scope (with `### Out of Scope`), Tenets, Design, [Observability], Alternatives Considered, [Open Questions], [References]. Terminology is an H3 at the end of Motivation (≤3 terms) or an H2 right after it.
- **S4c** (Decision) Per-option: Background, [Requirements Any Option Must Satisfy], one H2 per option, [Effort Estimates], [Open Questions], References. Two-option matrix: Background, Decision Summary, Connected Components, User Experience, Effort Estimate, Decision Matrix, [Open Questions], References.
- **S5** (LLD; HLD uses the same callout) Design opens with `> Everything under this section is **proposed**, unless explicitly stated otherwise.`, an optional diagram, a 1–3 sentence framing paragraph, then `<Two|Three|Four> design decisions are made and justified below:` and a numbered list of 2–4 one-sentence decisions, all before the first H3. The number word equals the list length. The H3s together cover every decision in roughly list order.
- **S7** (LLD; HLD form optional) Each alternative is an H3 (Title Case phrase). It opens with a neutral 1–4 sentence imperative description ("Have <producer> publish...", "Adopt...", "Require..."), then `**Why It Falls Short.**` (or `**Why Not Initially.**` for a deferred preferred option). The verdict opens with the concession if one exists ("This is the stronger long-term representation, but..."), then the mechanism, then an optional "This becomes preferable only if..." trigger. One verdict family per doc.
- **S8** (LLD) The doc ends on its last alternative; only Open Questions and References may follow. That final sentence restates a tenet, names an ownership handoff, gives a reversal trigger, or names an accepted tradeoff. Never a summary.
- **S11** (HLD-proto) Title `Prototype Approach: <capability> for <product>`. First H2 `## Why This Prototype` states what the prototype does not prove and ends with a `Question | Prototype answer` table. Case IDs `<L><N> - <Name>` are reused across diagram and tables. Plan: `Case | Action | Pass condition`; results: `Case | Result | Evidence` with Result ∈ {Passed, Failed, Blocked, Inconclusive, Not run}, scoped. Requires a completion gate (Success Criteria or Proceed/Change scope/Stop) and a scope table (`Area | Included | Not attempted`).
- **S13** Terminal sections. The last body H2 is followed only by Open Questions, then References, then appendices. Last body H2: LLD → Alternatives Considered; HLD-sys → Alternatives Considered or Follow-on Ownership; HLD-proto → Decision/Explicitly Out of Scope or What Comes Next; Decision → the last comparison artifact; Product → Differentiation or Roadmap.
- **S16** Every table, code block, or diagram in an explanatory section has a prose lead-in. A colon lead-in is followed directly by its block. List-only and table-only sections are exempt.
- **S17** Every doc fences scope. LLD: `### Out of Scope` with 3–5 terse noun-phrase bullets (≤25 words each), optionally ending "Covered in [<doc>](<link>)." HLD-sys: Non-goals list. HLD-proto: scope table. Decision: one exclusion sentence. Product: a "<Product> does not ..." sentence.

### Openings
- **O2** Context before change: current state or constraint, then the concrete gap/risk/failure, then the proposal.
- **O3** (LLD, HLD-sys, Decision) The opening section ends with one standalone sentence stating the residual problem without previewing the solution: "The remaining problem is to...", "<Actor> needs...", "The remaining decision is...", "This decision determines...".

### Prose
- **P2** Present tense, active voice, a named component or role as subject. State "proposed" once (callout or Status), not per sentence. `will` only for deferred work, runtime predictions, planned ownership, or restating a parent's committed behavior. Past tense only for results, history, and prior decisions. `would` only for options or hypotheticals.
- **P4** must/never for invariants; `may` for bounded permission; `would` for hypotheticals; `should` only for norms, never for a system invariant.
- **P6** Sentence length: mean 12–22 words, 80th percentile ≤28, hard max 40 (enumerations exempt). At least one sentence of ≤8 words per 500 words.
- **P7** Paragraphs are 2–4 sentences (5–7 for a rationale or tradeoff), never more than 7. One topic each. Single-sentence paragraphs are fine for invariants, gates, and ownership splits.

### Argumentation
- **A1** (LLD, HLD) Every design choice (ordering, fallback, refusal, mechanism chosen, contestable constraint) gives its reason in the same or next sentence: because / so / therefore / to <purpose> / "Without X, Y". Target ≥70% coverage.
- **A4** (LLD Tenets; HLD Goals) 2–4 bullets `- **Name.** one- or two-sentence testable property`, after Scope and before Design. Each alternative's verdict traces to a tenet. Reuse a sibling's tenet name for the same property.
- **A5** (LLD, HLD) Each precedence, merge, or bound rule gets a worked numeric example starting "For example," / "Suppose" / "Consider" and walking concrete values to an outcome. Unsourced values are labeled illustrative.
- **A9** (LLD) Every behavior-driving field states each value it can take (nil/0/positive, unset/false/true, empty/one/many, missing) or puts that state out of scope. Missing evidence is never treated as healthy. Fallbacks are named and constrained, or prohibited.
- **A10** A change to an existing interface lists its readers (named readers with code links, an approximate sourced count, or an audit work item) and states customer-dependency exposure. An incomplete inventory becomes an Open Questions row.
- **A11** Decisions settled in parent/sibling/predecessor docs are fixed inputs: link, consume, put out of scope, never reopen. Name any cost of inheriting them.
- **A12** Each mechanism justifies its existence (a `Purpose` / `Why <consumer> needs it` column, or a sentence naming the failure it prevents). Default to stateless recompute; durable state needs a named restart/race failure plus owner, lifetime, and storage rationale.

### Formatting and precision
- **F2** Inline code for copyable literals: field paths, field names, enum values, condition literals, metric names, API versions, sentinels (`nil`, `0`, `.*`), config durations (`10m`), CLI names, file paths. API kinds as nouns, product names, and prose durations stay plain.
- **F3** Bold only for: metadata labels, run-in labels ending in a period, a defined term at first use, the one recommendation/thesis, key numbers in a tldr or table, table row labels and Total rows, matrix verdicts. No mid-sentence emphasis bold. Italic `***illustrative***` for hypothetical API.
- **F4** Run-in label forms: Terminology `- **Term:** definition.`; Tenets `- **Name.** sentence.`; Pros/Cons `**Label.** sentence`; lifecycle `1. **Stage.** ...`; use cases `- **<Lead-in>.** sentence`; requirements `1. **<Requirement>.** sentence`.
- **F14** Link each source on the words it supports ("running instances [get a 2-minute warning](<link>)"). Never write a `Sources:` line or a bracketed title after a sentence ("... ([Title](<link>))"). When no phrase fits, use a short `See: [<title>](<link>).` References lists every linked source near the end.
- **F7** Tables have 2–4 columns with short noun headers; cells hold clauses, never bullets. Pros|Cons tables have one row per item pair. Estimate tables end with a bold `**Total**` row; cells use ranges, `—`, `N/A`, `Unknown`, or `+`; state the unit once in the lead-in or in each cell.
- **N1** Use a concrete figure instead of "several/many/significant" whenever one exists.
- **N3** Distinguish new from existing API (proposed callout, `// New`, or "`<X>` is the only new API. <Y> and <Z> already exist."). Source each existing item. Label hypothetical API as illustrative.
- **N4** Each bound states its initial value and its exceed behavior (reject as a unit, never truncate), with a data-derived rationale or a `Bound | Initial Value | Rationale` table. Provisional bounds say so.
- **N6** Ordered algorithms are numbered lists with bold imperative step labels. Formal rules go in `text` blocks (pseudo-formula, ABNF, mapping) followed by an example value.
- **N7** Each principal component gets at least one negative boundary sentence ("<Component> does not inspect <artifact>."; "X, not Y").
- **E6** Evidence floors (shortfalls become Open Questions rows, never blockers): Decision constraints carry a ticket, policy quote, or code link; every HLD Ground Truth constraint is sourced; Product has ≥2 sourced customer signals and sourced market figures; a contract LLD changing an existing signal carries incident/ticket evidence.

### Related docs
- **X1** When a nearest sibling is named, reuse its boilerplate verbatim (header labels, H2 order, callout, verdict family, decision-sentence template, heading case, semicolon density, cell punctuation). Never mix two siblings' styles. Without a sibling, record the style choices in the outline and keep them consistent throughout the doc.
- **X2** (pipeline docs) A downstream doc reuses the upstream doc's backticked output identifiers exactly. A defined term never changes meaning within a lineage. One Terminology list per doc.
- **X8** Lineage labels are Parent, Depends on, Enables, Technical inputs, Relationship to prior work, each a markdown link. Reciprocity is not required; suggest reciprocal links in the report only. Never edit other files.

---

## T3 — Consider (14)

| ID | Trigger | Rule |
|---|---|---|
| **S4b** | HLD-sys | H2 order: Overview, Background, Requirements, [Terminology], What Changes, Architecture, [User Experience], one or more `<Flow> Flow` sections, Components, [cross-cutting sections], Risks and Mitigations, [Work Breakdown], [Open Questions], References, optional `# Appendix`. |
| **S4d** | Product | H2 order: The Opportunity, The Product, Use Cases, Evidence of Customer Need (H3s Direct, Adjacent, Market Context), Differentiation, [Roadmap], [Open Questions], References, optional `# Appendix`. |
| **S6** | Design adds runtime state, decisions, or blocking states | Include Observability, opening with a rationale paragraph before any metric/log/event names. Otherwise omit it or state in one sentence why no signal is added. |
| **N5** | Observability present | Full metric/log/event names with labels `{a,b}`, signal type, update timing, enumerated label values; one sentence on what is excluded from labels and why (cardinality). |
| **S18** | Always (warn at ±15%) | Body-word bands: LLD 1,200–3,000; HLD-sys 1,800–3,000; HLD-proto 3,000–7,500 incl. appendices; Decision 900–1,700; Product ~1,500 + appendix. On overrun, propose a split instead of growing. |
| **S20** | Always | Per-section budgets from the type's exemplar (LLD reference: Motivation 4 paragraphs/~200 words, 4 tenets, one-sentence Design framing). Advisory for HLD and Product. |
| **X4** | A sub-topic grows, or the design needs ≥2 new owning components | Split, don't expand: a sibling LLD linked via Enables/Depends on and an Out of Scope "Covered in" line, or route to HLD with child LLDs. Propose the split to the author at outline lock; never write stub docs or edit other files. |
| **X5** | HLD continuation of a prior prototype | Link the predecessor in the header, open with what it proved, include a Q|A with "What changes?", "What remains unchanged?", "What does it not prove?", give ≥1 success criterion against the predecessor's baseline, end with a gated What Comes Next. |
| **X6** | Acronyms present | Expand system/product acronyms at first use unless a linked parent defines them. Staffing jargon (HC, eng-days) is allowlisted. |
| **O4** | Product | Open The Opportunity with a paradox (abstract claim, concrete scenario, short restatement); close the section on a bolded two-sentence thesis. |
| **O5** | Validation Procedure appendix present (treat as T1 when present) | Bracket with mirrored gates `Do not begin unless <state>` / `End only when <same state restored>`, each with a proof step. Step 0 proves the baseline; each later step ends with `Confirm:`. |
| **A6** | A claim needs a source | Prefer primary evidence (SHA-pinned permalink with `#L`, ticket ID, verbatim policy quote). Official docs are fine for background. Label secondary sources (blogs, chat summaries) as secondary. |
| **F9** | New data path, or HLD end-to-end flow | 0–2 diagrams per doc (up to ~5 in HLD-proto), one per concept, after a framing paragraph: mermaid, image with alt text and repo-relative path, or ASCII `->` flow. |
| **P12** | Argument-heavy prose | End ~40% of argument units on a short principle closer (≤12 words). Use a parallel ownership pair ("<A> owns X. <B> owns Y.") at most twice per doc. |

---

## T4 — Nit (6, auto-fix in normalization)

- **S15** One heading case per doc (Title Case or sentence case; follow the nearest sibling if named). No trailing punctuation or `?` in headings.
- **P11** Oxford comma in prose series.
- **P15** Semicolon-joined clauses follow the nearest sibling if named; otherwise use them sparingly and consistently.
- **F8** Blockquotes: the proposed callout plus at most one more (thesis or core invariant). No admonition boxes.
- **F12** Within one table, either every cell ends with a period or none does.
- **X7** API kind capitalization: "the <Kind>" for the API object, lowercase for the generic concept, consistent per term.

Normalization also auto-fixes these sub-parts of higher-tier rules (formatting only, not meaning):
- Metadata serialization to one canonical form (S2).
- Number style: spell out one to twelve in prose, digits above twelve and in tables, thousands separators, one range style and one date format per doc, chosen at outline lock or taken from the nearest sibling (N1).
- Right-aligned numeric table columns (`---:`) and Total-row placement (F7).
- Curly quotes to ASCII, double spaces collapsed (S19).

---

## Not rules (do not flatten these variations)

- Decision verdict placement varies by audience: tldr (exec/cross-org), `[Preferred]` heading (peer maintainers), Decision Summary (narrowing one remaining choice).
- Decision comparison form: per-option H2s for ≥3 options or when each needs its own mechanism narrative; options-as-columns for exactly two options compared on many criteria.
- Terminology may be an H3 in Motivation or its own H2; follow the nearest sibling.
- Observability appears only with a runtime surface. Open Questions appears only when a claim could not be confirmed.
- References: required for HLD, Decision, Product; optional for LLD (which cites inline).
- Review-comment replies are casual and lowercase; that register never enters the doc body.

---

## HLD System-Design Overrides

These overrides apply only to the HLD system-design variant. They come from the reference HLDs, which explain a system at the level of components and connections and push depth to child LLDs. Every voice and formatting rule (P1 to P15, F1 to F13) and every honesty rule (E2 to E5, N2, A14) is unchanged.

| Rule | Override for HLD system-design |
|---|---|
| **E1** | Cite at the section level. Each section that relies on external facts links each source once, on the words it supports (F14), instead of on every claim. Every cited source also appears in References near the end. Claims about another team's system still need a link in that section. |
| **S12** | `## Risks and Mitigations` is allowed. Other banned headings stay banned. |
| **S5, O3** | No proposed callout, no counted Decision Summary, no residual-problem closer. The Overview carries the summary. |
| **S7, S8** | No required Alternatives section. Decisions sit inline as Option blocks where the choice arises (see the HLD type file). Rejected options may go to the Appendix. |
| **A5, A9, A12, N4** | Do not apply. Worked numeric examples, per-field values, durable-state rationale, and bounds tables belong to child LLDs. |
| **A7** | One fail-closed sentence per risk in Risks and Mitigations; the per-situation matrix belongs to a child LLD. |
| **N5** | Metrics name signals only; labels and cardinality belong to the LLD. |
| **F9** | Diagrams are expected (architecture first, one per flow, one per option that differs in topology) once `/draw` exists. Until then, the Architecture and Flow prose must name every box and connection so a diagram can be drawn from it. |
| **X1, X4** | Each component H3 ends with a pointer to its child LLD when one exists. |
