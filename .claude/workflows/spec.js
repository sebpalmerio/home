export const meta = {
  name: 'spec',
  description: 'Turn a task or design doc into a spec: Claude and Codex draft blind, a judge merges, Codex attacks, then write the change folder',
  whenToUse: 'Before /ship, to pin a feature or change as testable requirements with acceptance checks.',
  phases: [
    { title: 'Context', detail: 'repo, input doc, prior research, where specs live' },
    { title: 'Draft', detail: 'Claude and Codex draft without seeing each other' },
    { title: 'Judge', detail: 'merge using the design rubric' },
    { title: 'Attack', detail: 'Codex tries to break the merged spec' },
    { title: 'Write', detail: 'write and check the change folder' },
  ],
}

// Usage: /spec <one-line task | path to a design doc or research report> [--slug <slug>]
const VALUED = new Set(['slug'])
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
const REFS = '~/.agents/skills/spec/references'
const RUBRIC = '~/.agents/skills/design/SKILL.md'

const CTX = {
  type: 'object',
  properties: {
    repo: { type: 'string' }, spec_dir: { type: 'string' }, slug: { type: 'string' }, date: { type: 'string' },
    pack: { type: 'string' }, task: { type: 'string' },
  },
  required: ['repo', 'spec_dir', 'slug', 'date', 'pack', 'task'],
}
const SPEC = {
  type: 'object',
  properties: {
    proposal: { type: 'object', properties: { why: { type: 'string' }, what_changes: { type: 'string' }, non_goals: { type: 'string' }, stop_condition: { type: 'string' } }, required: ['why', 'what_changes', 'non_goals', 'stop_condition'] },
    requirements: {
      type: 'array', items: {
        type: 'object',
        properties: {
          id: { type: 'string' }, op: { type: 'string', enum: ['ADDED', 'MODIFIED', 'REMOVED'] }, title: { type: 'string' }, text: { type: 'string' },
          scenarios: { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, when: { type: 'string' }, then: { type: 'string' } }, required: ['name', 'when', 'then'] } },
          check: { type: 'string' },
        },
        required: ['id', 'op', 'title', 'text', 'scenarios', 'check'],
      },
    },
    tasks: { type: 'array', items: { type: 'string' } },
    notes: { type: 'array', items: { type: 'string' } },
  },
  required: ['proposal', 'requirements', 'tasks', 'notes'],
}
const FINDINGS = {
  type: 'object',
  properties: { findings: { type: 'array', items: { type: 'object', properties: { severity: { type: 'string' }, claim: { type: 'string' }, fix: { type: 'string' } }, required: ['severity', 'claim', 'fix'] } }, summary: { type: 'string' } },
  required: ['findings'],
}
const ERROR = { type: 'string', description: 'why Codex could not run; leave it out if it ran' }
const withError = schema => ({ ...schema, properties: { ...schema.properties, error: ERROR } })

const failedLanes = []
// Runs a Codex lane. Records a failure and returns null if it throws, returns nothing or reports an error.
async function codexLane(prompt, opts) {
  const r = await agent(prompt, { ...opts, agentType: 'codex', schema: withError(opts.schema) })
    .catch(e => ({ error: String(e && e.message || e) }))
  if (r && !r.error) return r
  failedLanes.push({ name: opts.label, error: (r ? r.error : 'returned nothing').replace(/\s+/g, ' ').trim() })
  return null
}
// Returns one FAILED line per failed lane.
const failures = () => failedLanes.map(f => `\nFAILED  ${f.name}: ${f.error}`).join('')

const DRAFT_RULES = `Write the spec as structured data. Read ${REFS}/draft.md and ${REFS}/format.md and follow them.
Fields: op is ADDED, MODIFIED or REMOVED. check is the acceptance check. notes holds the assumptions, one line each.`

phase('Context')
const ctx = await agent(`Prepare context for a spec. Change no code.
Input: ${JSON.stringify(a.text || '')}
1. repo = git toplevel of the cwd. spec_dir = the absolute path of spec_dir from <repo>/.agent-gate.toml, default <repo>/.agent/specs.
2. date = \`date +%F\`. slug = ${a.slug ? `"${a.slug}"` : 'a short kebab-case name for the change'}. task = the change in one sentence.
3. If the input is a path (a design doc, a /write doc, or a research report.md), read it. Read docs/design.md if it exists, and skim the code the change touches (package layout, existing types and tests) without exhaustive exploration.
4. Write <repo>/.agent/spec-drafts/<slug>/context.md (pack = its absolute path): the task, the input doc's relevant parts (quote decisions and constraints), existing behavior and contracts the change touches with file paths, existing test names nearby, and open questions.`,
  { label: 'context', phase: 'Context', schema: CTX, effort: 'medium' })

phase('Draft')
const [draftA, draftB] = await parallel([
  () => agent(`${DRAFT_RULES}\n\nRead the context pack ${ctx.pack} and the code it points at in ${ctx.repo}. Draft the spec for: ${ctx.task}. Write no files.`,
    { label: 'draft: claude', phase: 'Draft', schema: SPEC }),
  () => codexLane(`profile: plan
dir: ${ctx.repo}
schema: spec
lane: spec draft ${ctx.slug}
prompt:
${DRAFT_RULES}

Read ${ctx.pack} and the code it points at. Draft the spec for: ${ctx.task}. Write no files.`,
    { label: 'draft: codex', phase: 'Draft', schema: SPEC }),
])
if (!draftA && !draftB) return { text: `SPEC  failed: both drafts came back empty${failures()}`, failed_lanes: failedLanes }

phase('Judge')
const merged = await agent(`Merge two independent spec drafts into one. Read ${RUBRIC} and score each draft against its checklist first (boundaries explicit and falsifiable, every abstraction earns its place, names, no filler).
Take the stronger draft as the base and graft in requirements or scenarios the other caught. Where they disagree on substance, pick one and record it in notes as "DISAGREED <topic>: <A's position> (Claude) vs <B's position> (Codex) → <choice>: <one-line reason>".
${DRAFT_RULES}
Context pack: ${ctx.pack}.
Draft A (Claude):
${JSON.stringify(draftA, null, 1)}
Draft B (Codex):
${JSON.stringify(draftB, null, 1)}`,
  { label: 'judge', phase: 'Judge', schema: SPEC, effort: 'high' })

phase('Attack')
const attack = await codexLane(`profile: review
dir: ${ctx.repo}
schema: findings
lane: spec attack ${ctx.slug}
prompt:
Read ${REFS}/attack.md and follow it, but only report the problems. Read ${ctx.pack} for context.
For each, set file "delta.md", line 0, and repro to the wrong implementation that would pass.
Spec:
${JSON.stringify(merged, null, 1)}`,
  { label: 'attack: codex', phase: 'Attack', schema: FINDINGS })
const attacks = (attack && attack.findings || []).filter(f => f.severity !== 'nit')
let final = merged
if (attacks.length) {
  final = await agent(`Revise this spec for the attack findings you agree with; reject the rest. For each accepted finding add a note "ATTACKED <REQ id>: <problem> → <fix>"; for each rejected one, "REJECTED attack: <claim> (<why>)". Keep the DISAGREED notes.
${DRAFT_RULES}
Spec:
${JSON.stringify(merged, null, 1)}
Attack findings:
${JSON.stringify(attacks, null, 1)}`,
    { label: 'revise', phase: 'Attack', schema: SPEC, effort: 'high' })
}

phase('Write')
const dir = `${ctx.spec_dir}/${ctx.date}-${ctx.slug}`
const written = await agent(`Write this spec to ${dir}. Read ${REFS}/block.md and ${REFS}/format.md and follow them. Change nothing outside ${dir}. acceptance.json gets one entry per ADDED or MODIFIED requirement. DISAGREED and ATTACKED lines come from the notes. Return the block.
Spec:
${JSON.stringify(final, null, 1)}`,
  { label: 'write', phase: 'Write', effort: 'low' })
return { text: written + failures(), dir, failed_lanes: failedLanes }
