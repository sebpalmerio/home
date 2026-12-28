export const meta = {
  name: 'research',
  description: 'Research a question: parallel source lanes, every claim quote-checked against its page, synthesis, Codex critique, one gap-fill round',
  whenToUse: 'Questions that need current, cited sources: tools, practices, prior art, how others solved something.',
  phases: [
    { title: 'Scope', detail: 'sub-questions, lanes, prior reports, output dir' },
    { title: 'Sweep', detail: 'one researcher per lane' },
    { title: 'Verify', detail: 'verify-claims checks each quote on its page' },
    { title: 'Synthesize', detail: 'report.md and claims.json' },
    { title: 'Critique', detail: 'Codex looks for what is missing, wrong or stale' },
    { title: 'Gap-fill', detail: 'one round for what the critic named, then stop' },
  ],
}

// Usage: /research <question> [--oss] | /research --refresh <report dir>
const VALUED = new Set(['refresh'])
function parseArgs(raw) {
  if (raw && typeof raw === 'object') return raw
  const toks = String(raw || '').match(/"[^"]*"|'[^']*'|\S+/g) || []
  const out = {}, rest = []
  for (let i = 0; i < toks.length; i++) {
    const t = toks[i]
    if (t.startsWith('--')) {
      const k = t.slice(2)
      if (VALUED.has(k) && toks[i + 1] && !toks[i + 1].startsWith('--')) { out[k] = toks[++i].replace(/^["']|["']$/g, '') }
      else out[k] = true
    } else rest.push(t)
  }
  out.text = rest.join(' ').replace(/^["']|["']$/g, '')
  return out
}
const a = parseArgs(args)
const REFS = '~/.agents/skills/research/references'

const CLAIMS = {
  type: 'object',
  properties: {
    claims: {
      type: 'array', items: {
        type: 'object',
        properties: {
          claim: { type: 'string' }, url: { type: 'string' }, date: { type: 'string' }, quote: { type: 'string' },
          lane: { type: 'string' }, confidence: { type: 'string', enum: ['high', 'medium', 'low'] },
        },
        required: ['claim', 'url', 'date', 'quote', 'lane', 'confidence'],
      },
    },
    gaps: { type: 'array', items: { type: 'string' } },
  },
  required: ['claims', 'gaps'],
}
// save_to has one allowed value, so the verify-claims hook knows where to save a lane's claims.
const laneClaims = path => ({
  ...CLAIMS,
  properties: { ...CLAIMS.properties, save_to: { type: 'string', enum: [path] } },
  required: [...CLAIMS.required, 'save_to'],
})
const VERIFIED = {
  type: 'object',
  properties: {
    path: { type: 'string' },
    counts: { type: 'object', properties: { verified: { type: 'integer' }, dropped: { type: 'integer' }, stale: { type: 'integer' } }, required: ['verified', 'dropped', 'stale'] },
  },
  required: ['path', 'counts'],
}

if (a.refresh) {
  phase('Verify')
  const r = await agent(`Refresh the research report in ${a.refresh}. Run \`verify-claims ${a.refresh}/claims.json -o ${a.refresh}/claims.refresh.json\`. For claims now quote_not_found or fetch_failed, re-read the page (WebFetch, or the internal read tool if it's an internal page) and record whether the claim still holds. Append a dated "## Refresh <date>" section to ${a.refresh}/report.md listing claims that changed, went stale or no longer verify, and whether the DECISION still holds. Change nothing else.
Return text: "REFRESH  <dir>\\n  <n> still verified · <n> changed · <n> stale\\n  DECISION  <holds | changed: one line>"`,
    { label: 'refresh', phase: 'Verify', effort: 'medium' })
  return { text: r }
}

phase('Scope')
const scope = await agent(`Scope a research question. Change nothing outside the output directory.
Question: ${JSON.stringify(a.text)}
Read ${REFS}/scope.md and follow it. date = \`date +%F\`. slug = short kebab-case. out_dir = ${a.oss ? '~/oss/research' : '~/workplace/research'}/<date>-<slug> (expand ~ to an absolute path); create it. List earlier reports that apply in prior; their claims.json can be reused.
Pick lanes from: docs (official documentation), repos (repos, changelogs, release notes, issues), papers, practitioners (well-regarded engineering blogs and write-ups), history (the user's own past sessions under ~/.claude/projects and ~/.codex/sessions; only when the question is about how the user works), internal (internal wikis and code search; only when the question is about internal systems${a.oss ? ', and never with --oss' : ''}).`,
  {
    label: 'scope', phase: 'Scope', effort: 'low',
    schema: {
      type: 'object',
      properties: {
        question: { type: 'string' }, out_dir: { type: 'string' }, date: { type: 'string' },
        subquestions: { type: 'array', items: { type: 'string' } },
        lanes: { type: 'array', items: { type: 'string', enum: ['docs', 'repos', 'papers', 'practitioners', 'history', 'internal'] } },
        prior: { type: 'array', items: { type: 'string' } },
      },
      required: ['question', 'out_dir', 'date', 'subquestions', 'lanes', 'prior'],
    },
  })

const LANE = {
  docs: 'official documentation, API references and product docs',
  repos: 'source repositories, changelogs, release notes and issue trackers',
  papers: 'papers and preprints (prefer HTML versions such as arxiv.org/html so quotes can be checked)',
  practitioners: 'well-regarded practitioner write-ups and engineering blogs',
  history: 'the user\'s own past sessions: grep ~/.claude/projects/*/*.jsonl and ~/.codex/sessions/**/*.jsonl; cite the file path as url and quote the line',
  internal: 'internal wikis, docs and code search',
}
const brief = (lane, focus) => `Research lane: ${lane} (${LANE[lane]}). Today is ${scope.date}.
Question: ${scope.question}
Sub-questions: ${JSON.stringify(focus || scope.subquestions)}
${scope.prior.length ? `Earlier reports to build on, not redo: ${scope.prior.join(', ')}` : ''}
Read ${REFS}/claims.md and follow it. Return claims (lane "${lane}", with a confidence) and gaps you couldn't fill.`

// Public topics only (--oss): Codex researches independently by fetching pages with network on. It has no
// search tool on Bedrock, so it starts from sources it knows and follows their links.
const codexBrief = (focus) => `profile: research
dir: ${scope.out_dir}
schema: claims
lane: research fetch
network: on
prompt:
Research this question by fetching pages with curl; you have network but no search tool. Start from official docs, release notes, changelogs, repos and well-known sources whose URLs you know, and follow their links. Today is ${scope.date}.
Question: ${scope.question}
Sub-questions: ${JSON.stringify(focus || scope.subquestions)}
Read ${REFS}/claims.md and follow it. Set lane "codex" and a confidence on every claim. Write nothing outside the current directory. List what you couldn't find in gaps.`

// The internal lane needs a personal researcher-internal agent in ~/.claude/agents (see docs/harness.md). A lane that
// can't run is named in the RESEARCH block.
const unavailable = new Set()
async function sweepAndVerify(lanes, focus, round) {
  const file = lane => `${scope.out_dir}/claims.${lane}${round ? '.gap' : ''}`
  return pipeline(lanes,
    lane => (lane === 'codex'
      ? agent(codexBrief(focus), { label: `codex${round ? ' (gap)' : ''}`, phase: round ? 'Gap-fill' : 'Sweep', schema: laneClaims(`${file(lane)}.raw.json`), agentType: 'codex' })
      : agent(brief(lane, focus), {
        label: `${lane}${round ? ' (gap)' : ''}`, phase: round ? 'Gap-fill' : 'Sweep', schema: laneClaims(`${file(lane)}.raw.json`),
        agentType: lane === 'internal' ? 'researcher-internal' : 'researcher',
      })).catch(e => { log(`lane ${lane} unavailable: ${e.message}`); unavailable.add(lane); return null }),
    (res, lane) => res && res.claims.length ? agent(`Check these claims. Read ${REFS}/verify.md and follow it. Change nothing else.
Run \`verify-claims ${file(lane)}.raw.json --expect ${res.claims.length} --today ${scope.date} -o ${file(lane)}.json\`. A hook already saved the claims below to that raw file.
Return the path of the checked file and the counts (verified, dropped = quote_not_found + no_quote + unresolved fetch_failed, stale).
Claims:
${JSON.stringify(res.claims, null, 1)}`, { label: `verify:${lane}`, phase: 'Verify', schema: VERIFIED, effort: 'low' }) : null)
}

phase('Sweep')
const checked = (await sweepAndVerify(a.oss ? scope.lanes.concat(['codex']) : scope.lanes, null, 0)).filter(Boolean)
const totals = checked.reduce((t, c) => ({ verified: t.verified + c.counts.verified, dropped: t.dropped + c.counts.dropped, stale: t.stale + c.counts.stale }), { verified: 0, dropped: 0, stale: 0 })
log(`${totals.verified} claims verified, ${totals.dropped} dropped, ${totals.stale} possibly stale`)

phase('Synthesize')
const SYN = (files, extra) => `Write the research report in ${scope.out_dir} and change nothing outside it. Read ${REFS}/report.md and follow it. The checked claims are in ${files.join(', ')}.
Question: ${scope.question}
Sub-questions: ${JSON.stringify(scope.subquestions)}
${extra || ''}
Return the report text.`
let report = await agent(SYN(checked.map(c => c.path)), { label: 'synthesize', phase: 'Synthesize', effort: 'high' })

phase('Critique')
const critique = await agent(`profile: review
dir: ${scope.out_dir}
schema: critique
lane: research critique
prompt:
Critique the research report in this directory: report.md and claims.json. Today is ${scope.date}. Read ${REFS}/critique.md and follow it, without revising the report. Return missing, wrong, stale and verdict.`,
  { label: 'critique: codex', phase: 'Critique', agentType: 'codex', schema: { type: 'object', properties: { missing: { type: 'array', items: { type: 'string' } }, wrong: { type: 'array', items: { type: 'string' } }, stale: { type: 'array', items: { type: 'string' } }, verdict: { type: 'string' } }, required: ['missing', 'wrong', 'stale', 'verdict'] } })

const gaps = critique && critique.missing || []
const missing = gaps.slice(0, 5)
let gapFiles = []
if (missing.length) {
  phase('Gap-fill')
  const gapLanes = scope.lanes.filter(l => l !== 'history').slice(0, 2).concat(a.oss ? ['codex'] : [])
  gapFiles = (await sweepAndVerify(gapLanes, missing, 1)).filter(Boolean).map(c => c.path)
}
if (gapFiles.length || (critique && (critique.wrong.length || critique.stale.length))) {
  phase('Synthesize')
  report = await agent(SYN(checked.map(c => c.path).concat(gapFiles),
    `Rewrite the existing report with the gap-fill claims, and address the critique: ${JSON.stringify({ wrong: critique.wrong, stale: critique.stale })}. Where you disagree with the critique, say so in "## Open questions".`),
    { label: 'synthesize (final)', phase: 'Synthesize', effort: 'high' })
}
if (gaps.length > missing.length) log(`critic named ${gaps.length} gaps; gap-fill covered the first 5`)

const text = await agent(`Report on the research in ${scope.out_dir}. Read ${REFS}/block.md and follow it. Return the block.
CRITIC: ${critique ? critique.verdict.replace(/\n/g, ' ') : 'unavailable'}.
LANES unavailable: ${unavailable.size ? [...unavailable].join(', ') : 'none'}.
Counts so far: ${JSON.stringify(totals)} plus the gap-fill files ${JSON.stringify(gapFiles)}.`,
  { label: 'summary', phase: 'Synthesize', effort: 'low' })
return { text, dir: scope.out_dir }
