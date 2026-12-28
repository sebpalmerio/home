export const meta = {
  name: 'fix',
  description: 'Fix a bug in a worktree: reproduce as a failing test, root-cause fix, full gate and review round 1 together, then (on --apply or --auto) one fix pass, delta review, full gate, DONE block',
  whenToUse: 'A bug, failing test, CI failure or review comment to address.',
  phases: [
    { title: 'Setup', detail: 'worktree, task record, spec approval' },
    { title: 'Red', detail: 'reproduce the bug as a failing test' },
    { title: 'Green', detail: 'fix the root cause' },
    { title: 'Gate', detail: 'agent-gate full' },
    { title: 'Review', detail: 'review workflow, round 1 or 2' },
    { title: 'Fix', detail: 'one fix pass on the findings you picked' },
    { title: 'Done', detail: 'final check on the evidence, then the DONE block' },
  ],
}

// Usage:
//   /fix <symptom, failing test, CI output or review comment> [--slug <existing task>] [--auto]
//   /fix --apply B1,S1 [--slug <slug>]     continue after review round 1 with the findings you picked
const MODE = 'fix'
const RED = ['ship/references/red.md', 'fix/references/reproduce.md']
const GREEN = ['ship/references/green.md', 'fix/references/root-cause.md']
const RED_GOAL = 'If you cannot reproduce the bug, return no tests and say in summary what evidence is missing.'
// ---- the rest is the same in ship.js and fix.js

const VALUED = new Set(['apply', 'slug', 'class'])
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

// Agents read these instruction files; the Codex skill of the same name points to the same ones.
const read = (...files) => `Read ${files.map(f => `~/.agents/skills/${f}`).join(' and ')} and follow ${files.length > 1 ? 'them' : 'it'}.`

const LANES = { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, error: { type: 'string' } }, required: ['name', 'error'] } }
const TASK = {
  type: 'object',
  properties: {
    repo: { type: 'string' }, tree: { type: 'string' }, slug: { type: 'string' }, base: { type: 'string' },
    spec: { type: 'string' }, change_class: { type: 'string' }, task: { type: 'string' },
    review_id: { type: 'string' }, ledger: { type: 'string' }, failed_lanes: LANES, summary: { type: 'string' },
    blocked: { type: 'string', description: 'why the task cannot start; empty when it can' },
    apply: { type: 'array', items: { type: 'object', properties: { key: { type: 'string' }, claim: { type: 'string' }, file: { type: 'string' }, line: { type: 'integer' }, repro: { type: 'string' }, also: { type: 'array', items: { type: 'object' } }, fix: { type: 'string' } }, required: ['key', 'claim'] } },
  },
  required: ['repo', 'tree', 'slug', 'base', 'spec', 'change_class', 'task'],
}
const IMPL = {
  type: 'object',
  properties: {
    worktree: { type: 'string', description: 'absolute path of the worktree you changed; your result is gated on it' },
    summary: { type: 'string' }, tests: { type: 'array', items: { type: 'string' } },
    blocked: { type: 'string', description: 'non-empty if you wrote .agent/BLOCKED.md' },
  },
  required: ['worktree', 'summary'],
}
const GATE = {
  type: 'object',
  properties: { pass: { type: 'boolean' }, block: { type: 'string' }, errors: { type: 'array', items: { type: 'string' } } },
  required: ['pass', 'block'],
}
const FINAL = {
  type: 'object',
  properties: {
    done: { type: 'boolean', description: 'done from the final check, unchanged' },
    pass: { type: 'boolean', description: 'pass from the final check, unchanged' },
    tier: { type: 'string', description: 'tier from the final check, unchanged' },
    reason: { type: 'string', description: 'reason from the final check, unchanged' },
    text: { type: 'string', description: 'the block to show the user' },
  },
  required: ['done', 'pass', 'tier', 'reason', 'text'],
}

const about = t => `Task: ${t.task}\nWorktree: ${t.tree}.${t.spec ? ` Spec: ${t.spec}.` : ''}`

async function implement(prompt, label, ph) {
  const r = await agent(prompt, { label, phase: ph, agentType: 'implementer', schema: IMPL })
    .catch(e => ({ blocked: `the ${label} agent failed: ${e.message}`, summary: '' }))
  return r || { blocked: `the ${label} agent returned nothing`, summary: '' }
}

async function gate(t, label) {
  const g = await agent(`${read('ship/references/gate.md')} Do steps 1 and 2 only.
Worktree: ${t.tree}. Return pass (the report's exit code was 0), block (the GATE block) and errors (each ERROR line). Change nothing.`,
    { label, phase: 'Gate', schema: GATE, effort: 'low' })
  return g || { pass: false, block: 'GATE  NOT RUN', errors: ['the gate agent returned nothing'] }
}

// Fixes a failed gate once and runs it again. fixed is set when an implementer ran, so round 2 looks at what it did.
async function retry(t, g, label) {
  if (g.pass) return g
  const r = await implement(`The full gate failed for ${t.tree}. ${read('ship/references/gate.md')} Do step 3 up to the commit; the gate runs again after you.
Errors:\n${(g.errors || []).join('\n')}`, 'gate fix', 'Gate')
  if (r.blocked) return { ...g, block: `${g.block}\nBLOCKED  ${r.blocked}`, fixed: true }
  return { ...await gate(t, label + ' (retry)'), fixed: true }
}
const gateWithRetry = async (t, label) => retry(t, await gate(t, label), label)

// Adds a line for each failed review lane that text doesn't name yet.
const withLanes = (text, lanes) => lanes.map(l => `FAILED  ${l.name}: ${l.error}`)
  .reduce((out, line) => out.includes(line) ? out : `${out}\n${line}`, text)

// open: new round 2 blockers left unfixed; done.md checks the ledger for older ones. fixed: blockers fixed after the
// last review recorded the ledger.
async function done(t, g, reviewText, { notes = [], open = [], fixed = [], lanes = [], stop = '' } = {}) {
  const ships = t.spec && !open.length && !lanes.length
  const r = await agent(`${read('ship/references/done.md')} The review stopped by the rules in ~/.agents/skills/review/references/stop.md. Change no code.
${about(t)}
Ledger: ${t.ledger || '(none)'}.${fixed.length ? ` It still lists ${fixed.join(', ')} as open; they were just fixed.` : ''}
${ships ? `If step 2 allows it, create ${t.spec}/.shipped.${stop ? ` Stop condition: ${stop}.` : ''}` : t.spec ? `Don't mark the spec as shipped: ${open.length ? `${open.join(', ')} open` : 'a review lane failed'}.` : 'There is no spec.'}
What the change did: ${t.summary || '(see the commits)'}
${notes.length ? `Put these lines after the block:\n${notes.join('\n')}\n` : ''}Last review round:\n${reviewText || '(none)'}
Return done, pass, tier and reason exactly as the final check printed them, and text.`, { label: 'done', phase: 'Done', schema: FINAL, effort: 'low' })
  if (!r || r.done !== true || r.pass !== true || r.tier !== 'full') {
    return withLanes(`NOT DONE  ${r && r.reason || 'the final check did not confirm a full pass on the final tree'}\n${g.block}\nNEXT  worktree ${t.tree}`, lanes)
  }
  return withLanes(r.text, lanes)
}

// Saves what a later --apply needs to the task file.
const record = (t, fields) => agent(`Set these fields in ${t.repo}/.agent/tasks/${t.slug}.json and change nothing else:
${JSON.stringify(fields)}`, { label: 'record review', phase: 'Review', effort: 'low' })

const review = (t, extra) => workflow('review', { worktree: t.tree, base: t.base, change_class: t.change_class, ...extra })

// Reviews what changed since round 1, fixes a blocker that a fix caused, and finishes.
async function finish(t, g, lanes, fixedKeys) {
  phase('Review')
  const r2 = await review(t, { mode: 'round2', review_id: t.review_id, fixed: fixedKeys }).catch(e => ({
    text: 'REVIEW  round 2 failed to run', verified: [], new_blockers: [], fix_blockers: [],
    failed_lanes: [{ name: 'review round 2', error: e.message }],
  }))
  if ((r2.failed_lanes || []).length) {
    lanes = lanes.concat(r2.failed_lanes)
    await record(t, { failed_lanes: lanes })
  }
  const notes = []
  if (r2.fix_blockers.length) {
    phase('Fix')
    const fb = r2.verified.filter(f => r2.fix_blockers.includes(f.key))
    const r = await implement(`The last fixes introduced these verified blockers in ${t.tree}. Fix exactly these, with a regression test each. ${read('ship/references/green.md')}\n${JSON.stringify(fb, null, 1)}`, 'targeted fix', 'Fix')
    if (r.blocked) return withLanes(`BLOCKED  ${r.blocked}\n${r2.text}\nNEXT  still open: ${r2.new_blockers.join(', ')}; worktree ${t.tree}`, lanes)
    g = await gateWithRetry(t, 'gate after targeted fix')
    if (!g.pass) return withLanes(`${g.block}\n${r2.text}\nNEXT  the gate fails after the targeted fix; worktree ${t.tree}`, lanes)
    notes.push(`Targeted fix applied for ${r2.fix_blockers.join(', ')}; stopped without another review round.`)
  }
  const open = r2.new_blockers.filter(k => !r2.fix_blockers.includes(k))
  if (open.length) {
    notes.push(`HANDOFF  round 2 found new blockers not caused by the fix: ${open.join(', ')}. Not fixed; decide whether to /${MODE} --apply them or /review --continue.`)
  }
  phase('Done')
  return done(t, g, r2.text, { notes, open, fixed: r2.fix_blockers, lanes, stop: r2.stop_condition })
}

// ------------------------------------------------------------------ setup
phase('Setup')
const continuing = !!a.apply
const noSpec = !!a['skip-spec']
const t = await agent(continuing
  ? `Resume a ${MODE} task to apply review findings ${a.apply}. Change no code.
Find the task: ${a.slug ? `<repo>/.agent/tasks/${a.slug}.json` : 'the most recently modified <repo>/.agent/tasks/*.json'} in the git toplevel of the cwd (repo is the main checkout). It records tree, slug, base, spec, change_class, task, summary, review_id, ledger and failed_lanes.
Read the ledger and return apply: the findings with those keys (key, claim, file, line, repro, also, fix). If a key is missing, leave it out.`
  : `Set up a ${MODE} task. Change no code.
Request: ${JSON.stringify(a.text || '')}
1. repo = the main checkout of the git toplevel of the cwd. slug = a short kebab-case name for the change${a.slug ? ` (use "${a.slug}")` : ''}.
2. Spec: ${noSpec ? 'none; spec = "".' : `if the request is a path to a spec directory use it; otherwise look for the newest dir under the repo's spec_dir (from .agent-gate.toml, default .agent/specs) that has delta.md and no .shipped file. If none, spec = "".`}
3. If ${a.slug ? 'a task file for this slug exists in <repo>/.agent/tasks/, reuse its tree' : 'an existing <repo>/.agent/tasks/<slug>.json matches this request, reuse its tree'}; otherwise create the worktree: \`git -C <repo> worktree add -b ${MODE}/<slug> <repo>/.worktrees/<slug>\` from the default branch.
4. In the worktree, run \`agent-gate -C <tree> task init --slug <slug>${noSpec ? '' : ' --spec <spec>'}\`${noSpec ? '' : ' (omit --spec when there is none)'}; base is in its output. If there is a spec, run \`agent-gate spec approve <spec>\`: starting ${MODE} is the user's approval. If it exits non-zero, return its output in blocked and stop.
5. change_class: ${a.class ? `"${a.class}"` : `one of security, bugfix, feature, refactor, logging, infra, docs${MODE === 'fix' ? ' (usually bugfix)' : ''}`}. task = the request in one sentence.
6. Write <repo>/.agent/tasks/<slug>.json with tree, slug, base, spec, change_class and task.`,
  { label: continuing ? 'resume' : 'setup', phase: 'Setup', schema: TASK, effort: 'low' })

if (t.blocked) return { text: `BLOCKED  ${t.blocked}\nWORKTREE  ${t.tree}` }

let g, lanes = t.failed_lanes || []
if (!continuing) {
  phase('Red')
  const red = await implement(`${about(t)}\nRed phase. ${read(...RED)} ${RED_GOAL}\nReturn the names of the new tests in tests.`, 'red', 'Red')
  if (red.blocked) return { text: `BLOCKED  ${red.blocked}\nWORKTREE  ${t.tree}` }
  if (MODE === 'fix' && !(red.tests || []).length) {
    return { text: `NOT REPRODUCED  ${red.summary}\nWORKTREE  ${t.tree}\nNEXT  add the missing evidence and run /fix again` }
  }

  phase('Green')
  const green = await implement(`${about(t)}\nGreen phase. ${read(...GREEN)}\nTests from red: ${JSON.stringify(red.tests || [])}. Red notes: ${red.summary}`, 'green', 'Green')
  if (green.blocked) return { text: `BLOCKED  ${green.blocked}\nSee ${t.tree}/.agent/BLOCKED.md` }

  t.summary = green.summary
  // Nothing edits the worktree during a review, so the first full gate runs alongside it.
  phase('Review')
  const [first, r1] = await parallel([() => gate(t, 'gate'), () => review(t, { mode: 'round1' })])
  if (r1) {
    lanes = r1.failed_lanes || []
    t.review_id = r1.review_id
    t.ledger = r1.ledger
    await record(t, { review_id: t.review_id, ledger: t.ledger, failed_lanes: lanes, summary: t.summary })
  }
  g = await retry(t, first || { pass: false, block: 'GATE  NOT RUN', errors: [] }, 'gate')
  if (!r1) return { text: `${g.block}\nREVIEW  failed to run\nNEXT  run /review ${t.tree}` }
  if (!g.pass) return { text: `${g.block}\n${r1.text}\nNEXT  the gate still fails after one fix attempt; worktree ${t.tree}` }
  const actionable = r1.verified.filter(f => f.severity !== 'nit')
  if (!actionable.length) {
    const text = g.fixed ? await finish(t, g, lanes, []) : await done(t, g, r1.text, { lanes, stop: r1.stop_condition })
    return { text }
  }
  if (!a.auto) {
    return {
      text: `${g.block}\n${r1.text}\nNEXT  pick what to fix: reply with the keys, or run /${MODE} --apply ${actionable.map(f => f.key).join(',')} --slug ${t.slug}`,
      review: r1,
    }
  }
  t.apply = actionable
}

// ------------------------------------------------------- fix pass + round 2
phase('Fix')
const picked = t.apply || []
if (!picked.length) return { text: `Nothing to apply: none of ${a.apply} are in the ledger ${t.ledger}.` }
const fix = await implement(`Fix these verified review findings in ${t.tree}, and nothing else. \`also\` lists other places with the same defect; fix those too.
${JSON.stringify(picked, null, 1)}
For a behavior bug, add a regression test first. ${read('ship/references/red.md', 'ship/references/green.md')}`, 'fix pass', 'Fix')
if (fix.blocked) return { text: withLanes(`BLOCKED  ${fix.blocked}\nNEXT  still open: ${picked.map(f => f.key).join(', ')}; worktree ${t.tree}`, lanes) }
g = await gateWithRetry(t, 'gate after fix')
if (!g.pass) return { text: withLanes(`${g.block}\nNEXT  the gate fails after the fix pass; worktree ${t.tree}`, lanes) }
return { text: await finish(t, g, lanes, picked.map(f => f.key)) }
