export const meta = {
  name: 'review',
  description: 'Review a change: lenses by change class, Claude and Codex lanes, reproduce-or-drop verifier, findings ledger, delta round 2, hard stop',
  whenToUse: 'Review a PR, branch, worktree or the current diff. ship and fix call it for their review rounds.',
  phases: [
    { title: 'Prepare', detail: 'resolve the target and write one evidence pack' },
    { title: 'Review', detail: 'one reviewer per lens, a Codex lane and any local lanes' },
    { title: 'Verify', detail: 'reproduce each finding or drop it' },
    { title: 'Record', detail: 'write the ledger and the REVIEW block' },
  ],
}

// Usage: /review [target] [--class security|bugfix|feature|refactor|logging|infra|docs] [--continue]
// target: PR number or URL, branch, worktree path, or nothing for the current diff.
// ship and fix pass an object: {mode: 'round1'|'round2', worktree, base, change_class, review_id, fixed}
const VALUED = new Set(['class', 'target', 'review'])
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
  out.text = rest.join(' ')
  return out
}

const a = parseArgs(args)
const round = a.mode === 'round2' || a.continue ? 2 : 1
const REFS = '~/.agents/skills/review/references'
const LENS_DIR = `${REFS}/lenses`
const LENSES = {
  security: ['correctness', 'security', 'tests'],
  bugfix: ['correctness', 'tests', 'comments'],
  feature: ['correctness', 'tests', 'conformance', 'comments'],
  refactor: ['correctness', 'structure', 'tests'],
  logging: ['logging', 'correctness'],
  infra: ['correctness', 'security', 'cdk'],
  docs: ['correctness'],
}

const PREP = {
  type: 'object',
  properties: {
    repo: { type: 'string' }, tree: { type: 'string' }, base: { type: 'string' }, head: { type: 'string' },
    review_id: { type: 'string' }, pack: { type: 'string' }, ledger: { type: 'string' },
    change_class: { type: 'string', enum: Object.keys(LENSES) }, go_changed: { type: 'boolean' },
    crd_changed: { type: 'boolean' }, remote_url: { type: 'string' },
    local_lanes: {
      type: 'array', items: {
        type: 'object',
        properties: { name: { type: 'string' }, agentType: { type: 'string' }, when: { type: 'string' } },
        required: ['name', 'agentType', 'when'],
      },
    },
    stop_condition: { type: 'string' }, diff_lines: { type: 'integer' },
    ledger_keys: { type: 'array', items: { type: 'string' }, description: 'every finding key already in the ledger' },
  },
  required: ['repo', 'tree', 'base', 'head', 'review_id', 'pack', 'ledger', 'change_class', 'go_changed', 'crd_changed', 'remote_url', 'local_lanes', 'stop_condition', 'ledger_keys'],
}
const FINDINGS = {
  type: 'object',
  properties: {
    findings: {
      type: 'array', items: {
        type: 'object',
        properties: {
          lens: { type: 'string' }, severity: { type: 'string', enum: ['blocker', 'should_fix', 'nit'] },
          file: { type: 'string' }, line: { type: 'integer' }, claim: { type: 'string' },
          evidence: { type: 'string' }, repro: { type: 'string' }, fix: { type: 'string' },
        },
        required: ['lens', 'severity', 'file', 'line', 'claim', 'repro'],
      },
    },
    summary: { type: 'string' },
    error: { type: 'string', description: 'why the review could not run; leave it out if it ran, even with no findings' },
  },
  required: ['findings'],
}
const VERDICTS = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array', items: {
        type: 'object',
        properties: {
          id: { type: 'string' }, verified: { type: 'boolean' },
          severity: { type: 'string', enum: ['blocker', 'should_fix', 'nit'] },
          repro: { type: 'string' }, note: { type: 'string' },
          caused_by_fix: { type: 'boolean' }, reverses_ledger: { type: 'boolean' },
        },
        required: ['id', 'verified', 'severity', 'note'],
      },
    },
  },
  required: ['verdicts'],
}

phase('Prepare')
const target = a.worktree || a.target || a.text || ''
const reviewId = a.review_id || a.review
const idStep = reviewId ? 'the existing id'
  : round === 2 ? 'the name of the directory holding the most recently modified <tree>/.agent/review/*/ledger.json. If there is none, return review_id "" and stop'
    : '`<YYYY-MM-DD>-<short-slug>` from `date +%F` and the change'
const prep = await agent(
  `Prepare review round ${round}. Read ${REFS}/pack.md and follow it. Change no code.

Target: ${target ? JSON.stringify(target) : 'the current repository diff (cwd)'}.
${a.base ? `Base commit: ${a.base}.` : ''}${reviewId ? ` Existing review id: ${reviewId}.` : ''}${a.fixed && a.fixed.length ? ` Just fixed: ${a.fixed.join(', ')}.` : ''}

Return:
- repo: the main checkout. tree: the working tree under review. (Name the field \`tree\`, never \`worktree\`: a \`worktree\` field triggers the gate.)
- base, head, pack (its absolute path) and stop_condition.
- review_id: ${idStep}. ledger: \`ledger.json\` in the review directory. ledger_keys: every key under "findings" in it, [] if it doesn't exist yet.
- change_class: ${a.change_class || a.class ? `"${a.change_class || a.class}"` : 'pick one of ' + Object.keys(LENSES).join(', ') + ' from what the diff does'}. go_changed: whether any .go file changed. crd_changed: whether any CRD YAML, CRD Go type or Go file in an api/ or apis/ package changed.
- remote_url: \`git -C <tree> remote get-url origin\`, "" if there is none. local_lanes: the JSON list in ~/.claude/review-lanes.json copied as is, [] if the file doesn't exist.`,
  { label: 'prepare', phase: 'Prepare', schema: PREP, effort: 'low' })
if (round === 2 && !prep.review_id) {
  return {
    text: `REVIEW  no earlier review to continue in ${prep.tree}; run /review without --continue`, review_id: '', worktree: prep.tree,
    ledger: '', round, stop_condition: prep.stop_condition, verified: [], new_blockers: [], fix_blockers: [], failed_lanes: [],
  }
}

const lenses = (round === 2 ? ['correctness', 'tests'] : LENSES[prep.change_class] || LENSES.feature)
  .concat(prep.go_changed && round === 1 ? ['go'] : [])
  .concat(prep.crd_changed && round === 1 && ['feature', 'refactor'].includes(prep.change_class) ? ['api-compat'] : [])
const localLanes = (prep.local_lanes || []).filter(l => l.when === 'always' || prep.remote_url.includes(l.when))
const brief = `Review round ${round}. Read ${REFS}/find.md and follow it.
Evidence pack: ${prep.pack}. Working tree: ${prep.tree} (base ${prep.base}, head ${prep.head}). Ledger: ${prep.ledger}.
Stop condition for this change: ${prep.stop_condition}.`

phase('Review')
const lanes = lenses.map(lens => () => agent(`${brief}\nLens: ${lens}, in ${LENS_DIR}/${lens}.md.`,
  { label: `lens:${lens}`, phase: 'Review', agentType: 'reviewer', schema: FINDINGS }))
const allLenses = `${brief}\nLenses: ${lenses.join(', ')}. Their notes are in ${LENS_DIR}/.`
lanes.push(() => agent(
  `profile: review
dir: ${prep.tree}
schema: findings
lane: review ${prep.review_id} round ${round}
prompt:
${allLenses}`,
  { label: 'codex lane', phase: 'Review', agentType: 'codex', schema: FINDINGS }))
for (const l of localLanes) lanes.push(() => agent(allLenses,
  { label: `lane:${l.name}`, phase: 'Review', agentType: l.agentType, schema: FINDINGS }))
const sources = [...lenses.map(() => 'claude'), 'codex', ...localLanes.map(l => l.name)]
const names = [...lenses.map(l => `lens:${l}`), 'codex', ...localLanes.map(l => `lane:${l.name}`)]
const results = await parallel(lanes.map(run => () => run().catch(e => ({ error: String(e && e.message || e) }))))
const failedLanes = results.flatMap((r, i) => r && !r.error ? []
  : [{ name: names[i], error: (r ? r.error : 'returned nothing').replace(/\s+/g, ' ').trim() }])
const raw = results.flatMap((r, i) => (r && r.findings || []).map(f => ({ ...f, source: sources[i] })))
raw.forEach((f, i) => { f.id = `f${i + 1}` })

const STOPWORDS = new Set(('a an and are as at be been but by can does for from has have if in into is it its no not of on or ' +
  'so that the then there this to was when which will with').split(' '))
// Returns the significant words of a claim.
const words = claim => new Set((claim.toLowerCase().match(/[a-z0-9_]+/g) || []).filter(w => !STOPWORDS.has(w)))
// Reports whether two claims share more than half the significant words of the longer one.
function similar(x, y) {
  const p = words(x), q = words(y)
  return [...p].filter(w => q.has(w)).length > Math.max(p.size, q.size) / 2
}

// Group findings on the same file within 3 lines or with similar claims. Each keeps its own claim, line, repro and fix.
const rank = { blocker: 0, should_fix: 1, nit: 2 }
const near = (f, g) => Math.abs((g.line || 0) - (f.line || 0)) <= 3 || similar(g.claim, f.claim)
const groups = []
for (const f of raw) {
  const group = groups.find(g => g[0].file === f.file && g.some(x => near(f, x)))
  if (group) group.push(f)
  else groups.push([f])
}
log(`${raw.length} raised, ${groups.length} after grouping duplicates`)

phase('Verify')
let verdicts = []
if (groups.length) {
  const byFile = {}
  for (const g of groups) (byFile[g[0].file] = byFile[g[0].file] || []).push(g)
  const batches = [[], [], [], []]
  Object.values(byFile).sort((x, y) => y.length - x.length).forEach((g, i) => batches[i % 4].push(...g))
  const results = await parallel(batches.filter(b => b.length).map((b, i) => () => agent(
    `Verify the findings of review round ${round}. Read ${REFS}/verify.md and follow it.
Target: ${prep.tree} (repo ${prep.repo}, base ${prep.base}, head ${prep.head}). Ledger of earlier rounds: ${prep.ledger}.
Return one verdict per id. Set reverses_ledger when a finding would undo a recorded fix${round === 2 ? ', and caused_by_fix when the fix diff introduced the defect' : ''}.
Groups of similar findings:
${JSON.stringify(b.map(g => g.map(({ source, ...f }) => f)), null, 1)}`,
    { label: `verify:${i + 1}`, phase: 'Verify', agentType: 'verifier', schema: VERDICTS })))
  verdicts = results.filter(Boolean).flatMap(r => r.verdicts || [])
}
const byId = Object.fromEntries(verdicts.map(v => [v.id, v]))
const unverified = raw.filter(f => !byId[f.id])
if (unverified.length) failedLanes.push({ name: 'verify', error: `${unverified.length} findings got no verdict and are listed as unverified` })
const failures = failedLanes.map(f => `\nFAILED  ${f.name}: ${f.error}`).join('')
if (failures) log(`lanes failed:${failures}`)
const reproduced = f => byId[f.id] && byId[f.id].verified && !byId[f.id].reverses_ledger
// Only locations that reproduced make it into a finding. The most severe one leads and the others go in also. A defect
// the fix caused never shares a finding with an older one, because only the first is fixed without asking.
const verified = groups.flatMap(g => [true, false].map(byFix => g
  .filter(f => reproduced(f) && !!byId[f.id].caused_by_fix === byFix)
  .map(f => ({ ...f, severity: byId[f.id].severity, repro: byId[f.id].repro || f.repro, caused_by_fix: !!byId[f.id].caused_by_fix }))
  .sort((x, y) => rank[x.severity] - rank[y.severity])))
  .filter(g => g.length)
  .map(([f, ...rest]) => ({
    ...f, sources: [...new Set([f, ...rest].map(x => x.source))], lenses: [...new Set([f, ...rest].map(x => x.lens))],
    also: rest.map(({ line, claim, repro, fix }) => ({ line, claim, repro, fix })),
  }))
  .sort((x, y) => rank[x.severity] - rank[y.severity])
const dropped = raw.filter(f => byId[f.id] && !byId[f.id].verified)
const reversals = raw.filter(f => byId[f.id] && byId[f.id].reverses_ledger)
// Number on from the ledger, so a key never names two findings.
const prefix = { blocker: 'B', should_fix: 'S', nit: 'N' }
const used = (prep.ledger_keys || []).concat(a.fixed || [])
const counters = Object.fromEntries(Object.entries(prefix).map(([sev, p]) =>
  [sev, Math.max(0, ...used.filter(k => k[0] === p).map(k => parseInt(k.slice(1), 10) || 0))]))
for (const f of verified) f.key = `${prefix[f.severity]}${++counters[f.severity]}`

phase('Record')
const record = await agent(
  `Record review round ${round} of ${prep.tree}, head ${prep.head}. Read ${REFS}/record.md and follow it. Change no code.
Ledger: ${prep.ledger}.${round === 2 && a.fixed && a.fixed.length ? ` Just fixed: ${a.fixed.join(', ')}.` : ''}
Round data:
${JSON.stringify({ raised: raw.length, verified, dropped: dropped.map(f => ({ id: f.id, file: f.file, line: f.line, claim: f.claim, note: byId[f.id].note })), unverified, reversals: reversals.map(f => ({ claim: f.claim, note: byId[f.id].note })) }, null, 1)}
Return the block.`,
  { label: 'record', phase: 'Record', effort: 'low' })

// Run on its own (not from ship or fix), a review only reports. Say so in the text the session shows, so
// the session's Claude waits for the user's pick instead of fixing on its own.
const standalone = !a.mode
const handoff = standalone
  ? `\nNEXT  nothing was changed. Reply with the keys to fix (for example "fix ${verified.filter(f => f.severity !== 'nit').map(f => f.key).slice(0, 3).join(', ') || 'B1'}"). Don't edit anything until the user picks. Then follow ${REFS}/stop.md.`
  : ''

return {
  text: record + failures + handoff, review_id: prep.review_id, worktree: prep.tree, repo: prep.repo, base: prep.base, head: prep.head,
  ledger: prep.ledger, round, change_class: prep.change_class, stop_condition: prep.stop_condition,
  verified: verified.map(f => ({ key: f.key, severity: f.severity, file: f.file, line: f.line, claim: f.claim, repro: f.repro, also: f.also, fix: f.fix, caused_by_fix: f.caused_by_fix })),
  new_blockers: verified.filter(f => f.severity === 'blocker').map(f => f.key),
  fix_blockers: verified.filter(f => f.severity === 'blocker' && f.caused_by_fix).map(f => f.key),
  failed_lanes: failedLanes,
}
