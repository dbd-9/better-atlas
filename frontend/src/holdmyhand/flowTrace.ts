/* Genuine, deterministic trace simulators for HoldMyHand teaching examples.
 *
 * Inputs are consumed exactly once. When supplied input is exhausted the trace
 * pauses at the prompt with a resumable `waiting` state instead of reusing the
 * last value or inventing a valid one. A separate step guard catches genuine
 * runaway loops. Internal bookkeeping events never create false divergence
 * between the flowchart and pseudocode views.
 */
export interface TraceEvent {
  nodeId?: string
  line?: string
  label: string
  vars: Record<string, any>
  note: string
  semantic?: string
}

export interface TraceWait {
  nodeId?: string
  line?: string
  stepId?: string
  prompt: string
  variable: string
  kind: string
  /** Zero-based index of the input value the trace is waiting for. */
  index: number
}

export interface TraceResult {
  events: TraceEvent[]
  outputs: string[]
  variables: Record<string, any>
  semantic: string[]
  halted: boolean
  waiting?: TraceWait
  error?: string
}

/** Internal bookkeeping semantics that must not count as behavioural checkpoints. */
const INTERNAL_SEMANTICS = new Set(['skip_match', 'compare_end', 'endif', 'loop_end', 'noop'])

export function meaningfulSemantics(semantics: (string | undefined)[]): string[] {
  return (semantics || []).filter((s): s is string => !!s && !INTERNAL_SEMANTICS.has(s))
}

function isWholeNumber(raw: any): boolean {
  if (typeof raw === 'number') return Number.isInteger(raw)
  const s = String(raw ?? '').trim()
  return /^[+-]?\d+$/.test(s)
}

function toWholeNumber(raw: any): number {
  return isWholeNumber(raw) ? Number(String(raw).trim()) : NaN
}

function evaluateDecision(label: string, vars: Record<string, any>): boolean | null {
  const text = label.toLowerCase().replace(/≥/g, '>=').replace(/≤/g, '<=').replace(/[–—]/g, '-')
  if (/whole|integer/.test(text)) return isWholeNumber(vars.numCharsRaw)
  // chained range: 5 <= numchars <= 15
  let m = text.match(/(-?\d+)\s*<=\s*(numchars|count|characters)\s*<=\s*(-?\d+)/)
  if (m) return Number(vars.numChars) >= Number(m[1]) && Number(vars.numChars) <= Number(m[3])
  m = text.match(/(numchars|count|characters)\s*>=\s*(-?\d+)\s*(?:and|&&)\s*(?:numchars|count|characters)\s*<=\s*(-?\d+)/)
  if (m) return Number(vars.numChars) >= Number(m[2]) && Number(vars.numChars) <= Number(m[3])
  m = text.match(/(numchars|count)\s*<\s*(-?\d+)\s*(?:or|\|\|)\s*(?:numchars|count)\s*>\s*(-?\d+)/)
  if (m) return Number(vars.numChars) < Number(m[2]) || Number(vars.numChars) > Number(m[3])
  m = text.match(/between\s+(-?\d+)\s+and\s+(-?\d+)/)
  if (m && /numchars|count|characters/.test(text)) return Number(vars.numChars) >= Number(m[1]) && Number(vars.numChars) <= Number(m[2])
  // loop condition position <= numchars
  m = text.match(/position\s*(<=|<)\s*(numchars|count)/)
  if (m) return m[1] === '<=' ? Number(vars.position) <= Number(vars.numChars) : Number(vars.position) < Number(vars.numChars)
  // match condition attempt[position] = target[position]
  if (/attempt\s*\[\s*\w+\s*\]\s*=?\s*target\s*\[\s*\w+\s*\]|attempt\s*\[\s*\w+\s*\]\s*==?\s*target/.test(text)) {
    const pos = Number(vars.position || 1)
    const a = String(vars.attempt ?? '')
    const t = String(vars.target ?? '')
    return a[pos - 1] !== undefined && a[pos - 1] === t[pos - 1]
  }
  // simple comparisons with variables
  m = text.match(/(\w+)\s*(<=|>=|<|>)\s*(-?\d+)/)
  if (m && vars[m[1]] !== undefined) {
    const v = Number(vars[m[1]]); const n = Number(m[3])
    if (m[2] === '<=') return v <= n
    if (m[2] === '>=') return v >= n
    if (m[2] === '<') return v < n
    return v > n
  }
  return null
}

function deterministicTarget(count: number, letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'): string {
  const n = Math.max(0, Math.min(200, Math.floor(count)))
  if (!n) return ''
  return Array.from({ length: n }, (_, i) => letters[i % letters.length]).join('')
}

export interface FlowTraceInput {
  firstName?: string
  lastName?: string
  /** Legacy single count value. Prefer `counts` for multiple attempts. */
  countRaw?: string | number
  /** Legacy second count value. Prefer `counts` for multiple attempts. */
  count2Raw?: string | number
  /** Values supplied to the count prompt in order; each is consumed exactly once. */
  counts?: (string | number)[]
  attempt?: string
  attempts?: string[]
  target?: string
  /** Step guard for genuine runaway loops (default 250). */
  maxSteps?: number
}

function normaliseCounts(input: FlowTraceInput): (string | number)[] {
  if (Array.isArray(input.counts)) return input.counts.slice()
  const list: (string | number)[] = []
  if (input.countRaw !== undefined) list.push(input.countRaw)
  if (input.count2Raw !== undefined) list.push(input.count2Raw)
  return list
}

export function traceFlowchart(flow: { nodes: any[]; edges: any[] }, input: FlowTraceInput = {}): TraceResult {
  const nodes = new Map<string, any>((flow.nodes || []).map((n: any) => [String(n.id), n]))
  const out = new Map<string, any[]>()
  for (const e of flow.edges || []) { const f = String(e.from); if (!out.has(f)) out.set(f, []); out.get(f)!.push(e) }
  const start = (flow.nodes || []).find((n: any) => ['start', 'terminator'].includes(String(n.type).toLowerCase()) && String(n.label || '').toLowerCase().includes('start')) || (flow.nodes || []).find((n: any) => String(n.type).toLowerCase() === 'start') || (flow.nodes || [])[0]
  const events: TraceEvent[] = []; const outputs: string[] = []; const semantic: string[] = []
  const counts = normaliseCounts(input)
  const attempts = Array.isArray(input.attempts) ? input.attempts.slice() : (input.attempt !== undefined ? [input.attempt] : [])
  let countIndex = 0
  let attemptIndex = 0
  const vars: Record<string, any> = {
    firstName: input.firstName ?? 'Ada', lastName: input.lastName ?? 'Lovelace',
    numCharsRaw: undefined as any, attempt: undefined as any, target: input.target || '',
  }
  let cur = start ? String(start.id) : ''
  let halted = false; let error = ''; let waiting: TraceWait | undefined
  const maxSteps = Math.max(10, Number(input.maxSteps) || 250)
  const pushSemantic = (sem?: string | string[]) => { if (Array.isArray(sem)) semantic.push(...sem); else if (sem) semantic.push(sem) }

  for (let guard = 0; guard < maxSteps && cur; guard++) {
    const n = nodes.get(cur)
    if (!n) { error = `Edge points to missing shape ${cur}`; break }
    const type = String(n.type || '').toLowerCase()
    const label = String(n.label || '')
    const low = label.toLowerCase()
    if (type === 'start' || (type === 'terminator' && low.includes('start'))) {
      events.push({ nodeId: cur, label, vars: { ...vars }, note: 'Program begins.', semantic: 'start' }); semantic.push('start')
      cur = out.get(cur)?.[0]?.to ? String(out.get(cur)![0].to) : ''
    } else if (type === 'end' || (type === 'terminator' && low.includes('end'))) {
      events.push({ nodeId: cur, label, vars: { ...vars }, note: 'Program ends.', semantic: 'end' }); semantic.push('end')
      halted = true; break
    } else if (type === 'input') {
      if (/first\s*name|firstname/.test(low)) {
        vars.firstName = input.firstName ?? vars.firstName
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Read firstName = ${vars.firstName}`, semantic: 'input_first' }); semantic.push('input_first')
      } else if (/last\s*name|lastname/.test(low)) {
        vars.lastName = input.lastName ?? vars.lastName
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Read lastName = ${vars.lastName}`, semantic: 'input_last' }); semantic.push('input_last')
      } else if (/attempt|typed|entry/.test(low)) {
        if (attemptIndex >= attempts.length) {
          waiting = { nodeId: cur, prompt: label, variable: 'attempt', kind: 'input', index: attemptIndex }
          break
        }
        vars.attempt = String(attempts[attemptIndex++])
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Read attempt = ${vars.attempt}`, semantic: 'input_attempt' }); semantic.push('input_attempt')
      } else if (/numchars|number|count|characters/.test(low)) {
        if (countIndex >= counts.length) {
          waiting = { nodeId: cur, prompt: label, variable: 'numChars', kind: 'count', index: countIndex }
          break
        }
        const raw = counts[countIndex++]
        vars.numCharsRaw = raw
        vars.numChars = toWholeNumber(raw)
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Read count entry: ${raw}`, semantic: 'input_count' }); semantic.push('input_count')
      } else {
        events.push({ nodeId: cur, label, vars: { ...vars }, note: 'Input step.' })
      }
      cur = out.get(cur)?.[0]?.to ? String(out.get(cur)![0].to) : ''
    } else if (type === 'decision') {
      const result = evaluateDecision(label, vars)
      const isWhole = /whole|integer/.test(low)
      const isRange = /numchars|count/.test(low) && !/position|attempt/.test(low) && (/(<=|>=|<|>)/.test(low) || /between|from/.test(low))
      const isLoop = /position/.test(low) && /numchars|count/.test(low) && !/attempt/.test(low)
      const isMatch = /attempt/.test(low) && /target/.test(low)
      const sem = isWhole ? 'check_number' : isRange ? 'check_range' : isMatch ? 'compare' : isLoop ? 'loop_check' : 'decision'
      semantic.push(sem)
      events.push({ nodeId: cur, label, vars: { ...vars }, note: result === null ? 'Decision could not be evaluated from the label.' : `${label} → ${result ? 'Yes' : 'No'}`, semantic: sem })
      if (result === null) { error = `Could not evaluate decision “${label}”. Use a clear Yes/No condition.`; break }
      const outs = out.get(cur) || []
      const want = result ? /\b(yes|true|y)\b/i : /\b(no|false|n)\b/i
      const next = outs.find((e: any) => want.test(String(e.label || ''))) || (outs.length === 1 && !/\b(yes|true|y|no|false|n)\b/i.test(String(outs[0].label || '')) ? outs[0] : undefined)
      if (!next) { error = `Decision “${label}” has no ${result ? 'Yes' : 'No'} exit.`; break }
      cur = String(next.to)
    } else if (type === 'output') {
      let raw = label.replace(/^output\s*/i, '').replace(/^["']|["']$/g, '').trim()
      const sems: string[] = []
      if (/numchars|range|whole|invalid|enter/.test(low) && /error|invalid|enter/.test(low)) {
        sems.push('error_output')
      } else if (/\btarget\b|characters|group/.test(low) && !/name|time|correct/.test(low)) {
        sems.push('output_target')
      } else {
        if (/name|fullname/.test(low)) sems.push('output_name')
        if (/time|elapsed/.test(low)) sems.push('output_time')
        if (/correct|accuracy/.test(low)) sems.push('output_correct')
        if (!sems.length) sems.push('output')
      }
      let rendered = raw
        .replace(/fullName|fullname/gi, `${vars.firstName} ${vars.lastName}`)
        .replace(/\belapsed\b/gi, String(vars.elapsed ?? '?'))
        .replace(/\bcorrect\b/gi, String(vars.correct ?? '?'))
        .replace(/\btarget\b/gi, String(vars.target ?? '?'))
      if (sems[0] === 'error_output') rendered = `Error: ${rendered}`
      const components: string[] = []
      if (sems.includes('output_name')) components.push(`${vars.firstName} ${vars.lastName}`)
      if (sems.includes('output_time')) components.push(`${vars.elapsed ?? '?'} seconds`)
      if (sems.includes('output_correct')) components.push(`${vars.correct ?? '?'} of ${vars.numChars ?? '?'}`)
      if (components.length) outputs.push(...components)
      else outputs.push(rendered)
      semantic.push(...sems)
      events.push({ nodeId: cur, label, vars: { ...vars }, note: `OUTPUT ${rendered}`, semantic: sems[0] })
      cur = out.get(cur)?.[0]?.to ? String(out.get(cur)![0].to) : ''
    } else if (type === 'process') {
      if (/generate|random/.test(low)) {
        if (!vars.target) {
          const count = Number.isFinite(Number(vars.numChars)) ? Number(vars.numChars) : 0
          vars.target = deterministicTarget(count)
        }
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Generated target = ${vars.target}`, semantic: 'generate' }); semantic.push('generate')
      } else if (/stoptime|stop time|stop timer|endtime/.test(low)) {
        vars.stopTime = 19.5
        vars.elapsed = Math.round((vars.stopTime - (vars.startTime ?? 12.0)) * 100) / 100
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Stop clock = 19.5 s → elapsed ${vars.elapsed} s`, semantic: 'stop_timer' }); semantic.push('stop_timer')
      } else if (/starttime|start time|start timer|current_time/.test(low)) {
        vars.startTime = 12.0
        events.push({ nodeId: cur, label, vars: { ...vars }, note: 'Illustrative start clock = 12.0 s', semantic: 'start_timer' }); semantic.push('start_timer')
      } else if (/elapsed/.test(low) && vars.elapsed === undefined) {
        vars.elapsed = Math.round(((vars.stopTime ?? 19.5) - (vars.startTime ?? 12.0)) * 100) / 100
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `elapsed = ${vars.elapsed} s` })
      } else if (/correct\s*=\s*0|correct\s*←\s*0|position\s*=\s*1|position\s*←\s*1/.test(low)) {
        const sems: string[] = []
        const notes: string[] = []
        if (/correct\s*=\s*0|correct\s*←\s*0/.test(low)) { vars.correct = 0; sems.push('init_correct'); notes.push('correct = 0') }
        if (/position\s*=\s*1|position\s*←\s*1/.test(low)) { vars.position = 1; sems.push('init_position'); notes.push('position = 1') }
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Set ${notes.join('; ')}`, semantic: sems[0] }); semantic.push(...sems)
      } else if (/correct\s*=\s*correct\s*\+\s*1|correct\s*\+\+/.test(low)) {
        vars.correct = Number(vars.correct || 0) + 1
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `Match → correct = ${vars.correct}`, semantic: 'inc_correct' }); semantic.push('inc_correct')
      } else if (/position\s*=\s*position\s*\+\s*1|position\s*\+\+/.test(low)) {
        vars.position = Number(vars.position || 1) + 1
        events.push({ nodeId: cur, label, vars: { ...vars }, note: `position = ${vars.position}`, semantic: 'inc_position' }); semantic.push('inc_position')
      } else {
        events.push({ nodeId: cur, label, vars: { ...vars }, note: label })
      }
      cur = out.get(cur)?.[0]?.to ? String(out.get(cur)![0].to) : ''
    } else {
      events.push({ nodeId: cur, label, vars: { ...vars }, note: `Shape type ${type || 'unknown'} is not executable.` })
      cur = out.get(cur)?.[0]?.to ? String(out.get(cur)![0].to) : ''
    }
  }
  if (!halted && !error && !waiting) error = `Trace did not reach END within ${maxSteps} steps (possible infinite loop or dead end).`
  return { events, outputs, variables: vars, semantic, halted, ...(waiting ? { waiting } : {}), ...(error ? { error } : {}) }
}

/** Trace the pseudocode line-by-line. Equivalent inputs and retry rules to traceFlowchart. */
export function simulatePseudocodeTrace(params: {
  min: number; max: number; countRaw?: string | number; count2Raw?: string | number
  counts?: (string | number)[]
  attempt?: string; attempts?: string[]
  target?: string
  strictLower?: boolean; strictUpper?: boolean; reversedTime?: boolean; resetOnMismatch?: boolean
  firstName?: string; lastName?: string; startClock?: number; stopClock?: number
  maxSteps?: number
}): TraceResult {
  const { min, max, firstName = 'Ada', lastName = 'Lovelace', startClock = 12.0, stopClock = 19.5 } = params
  const events: TraceEvent[] = []; const outputs: string[] = []; const semantic: string[] = []
  const vars: Record<string, any> = { firstName, lastName }
  const push = (line: string, note: string, sem?: string) => { events.push({ line, label: line, vars: { ...vars }, note, ...(sem ? { semantic: sem } : {}) }); if (sem) semantic.push(sem) }
  const counts: (string | number)[] = Array.isArray(params.counts)
    ? params.counts.slice()
    : [params.countRaw, params.count2Raw].filter((v): v is string | number => v !== undefined)
  const attempts: string[] = Array.isArray(params.attempts) ? params.attempts.slice() : (params.attempt !== undefined ? [params.attempt] : [])
  let countIndex = 0
  let attemptIndex = 0
  let waiting: TraceWait | undefined
  const maxSteps = Math.max(20, Number(params.maxSteps) || 400)
  push('p_start', 'START', 'start')
  push('p_first', `INPUT firstName → ${vars.firstName}`, 'input_first')
  push('p_last', `INPUT lastName → ${vars.lastName}`, 'input_last')
  let accepted = false
  let steps = 0
  while (!accepted) {
    if (++steps > maxSteps) return { events, outputs, variables: vars, semantic, halted: false, error: `Trace did not reach END within ${maxSteps} steps (possible infinite loop or dead end).` }
    if (countIndex >= counts.length) {
      waiting = { line: 'p_input_count_2', prompt: `Enter number of characters (${min}-${max}): `, variable: 'numChars', kind: 'count', index: countIndex }
      break
    }
    const raw = counts[countIndex++]
    vars.raw = raw
    push('p_input_count_2', `INPUT numChars → ${raw}`, 'input_count')
    const whole = isWholeNumber(raw)
    vars.numChars = toWholeNumber(raw)
    push('p_check_number', `${whole ? 'Yes' : 'No'}: isWholeNumber(${raw})`, 'check_number')
    if (!whole) {
      push('p_error_number', 'OUTPUT "Enter a whole number"', 'error_output'); outputs.push('Error: Enter a whole number')
      continue
    }
    const lowerOk = params.strictLower ? vars.numChars > min : vars.numChars >= min
    const upperOk = params.strictUpper ? vars.numChars < max : vars.numChars <= max
    const valid = lowerOk && upperOk
    push('p_check_range', `${valid ? 'Yes' : 'No'}: ${vars.numChars} within ${min}–${max}`, 'check_range')
    if (!valid) {
      push('p_error_range', `OUTPUT "Enter a number from ${min} to ${max}"`, 'error_output'); outputs.push(`Error: Enter a number from ${min} to ${max}`)
      continue
    }
    accepted = true
  }
  if (!accepted) {
    return { events, outputs, variables: vars, semantic, halted: false, waiting }
  }
  if (attemptIndex >= attempts.length) {
    vars.target = params.target || deterministicTarget(Number(vars.numChars))
    push('p_generate', `target = GENERATE_RANDOM_CHARACTERS(${vars.numChars}) → ${vars.target}`, 'generate')
    push('p_show_target', `OUTPUT ${vars.target}`, 'output_target'); outputs.push(vars.target)
    push('p_start_timer', `startTime = ${startClock}`, 'start_timer')
    waiting = { line: 'p_input_attempt', prompt: 'Start typing: ', variable: 'attempt', kind: 'input', index: attemptIndex }
    return { events, outputs, variables: vars, semantic, halted: false, waiting }
  }
  vars.target = params.target || deterministicTarget(Number(vars.numChars))
  push('p_generate', `target = GENERATE_RANDOM_CHARACTERS(${vars.numChars}) → ${vars.target}`, 'generate')
  push('p_show_target', `OUTPUT ${vars.target}`, 'output_target'); outputs.push(vars.target)
  vars.startTime = startClock
  push('p_start_timer', `startTime = ${startClock}`, 'start_timer')
  const attempt = String(attempts[attemptIndex++])
  vars.attempt = attempt
  push('p_input_attempt', `INPUT attempt → ${attempt}`, 'input_attempt')
  vars.stopTime = stopClock
  push('p_stop_timer', `stopTime = ${stopClock}`, 'stop_timer')
  vars.elapsed = params.reversedTime ? Math.round((vars.startTime - vars.stopTime) * 100) / 100 : Math.round((vars.stopTime - vars.startTime) * 100) / 100
  push('p_elapsed', `elapsed = ${vars.elapsed}`)
  vars.correct = 0; vars.position = 1
  push('p_init', 'correct = 0', 'init_correct'); push('p_init_pos', 'position = 1', 'init_position')
  for (let position = 1; position <= Number(vars.numChars); position++) {
    vars.position = position
    push('p_loop', `WHILE ${position} <= ${vars.numChars} → Yes`, 'loop_check')
    const a = String(vars.attempt)[position - 1]; const t = String(vars.target)[position - 1]
    const match = a !== undefined && a === t
    push('p_compare', `attempt[${position}] (${a ?? 'missing'}) = target[${position}] (${t ?? 'missing'}) → ${match ? 'Yes' : 'No'}`, 'compare')
    if (match) { vars.correct = Number(vars.correct) + 1; push('p_inc_correct', `correct = ${vars.correct}`, 'inc_correct') }
    else if (params.resetOnMismatch) { vars.correct = 0; push('p_compare_end', 'mismatch resets correct = 0 (bug)', 'reset_bug') }
    else push('p_compare_end', 'mismatch: keep previous total', 'skip_match')
    vars.position = position + 1
    push('p_inc_pos', `position = ${vars.position}`, 'inc_position')
  }
  push('p_loop', `WHILE ${Number(vars.numChars) + 1} <= ${vars.numChars} → No`, 'loop_check')
  push('p_output_name', `OUTPUT ${vars.firstName} ${vars.lastName}`, 'output_name'); outputs.push(`${vars.firstName} ${vars.lastName}`)
  push('p_output_time', `OUTPUT ${vars.elapsed} seconds`, 'output_time'); outputs.push(`${vars.elapsed} seconds`)
  push('p_output_correct', `OUTPUT ${vars.correct} of ${vars.numChars}`, 'output_correct'); outputs.push(`${vars.correct} of ${vars.numChars}`)
  push('p_end', 'END', 'end')
  return { events, outputs, variables: vars, semantic, halted: true }
}

export interface TraceDivergence {
  index: number
  a?: string
  b?: string
  kind?: 'semantic' | 'output' | 'length'
}

/**
 * Compare meaningful behavioural checkpoints only. Internal bookkeeping events
 * such as skip_match are ignored; a real logic bug (reset on mismatch, strict
 * boundary, reversed timer, missing output) still surfaces.
 */
export function firstDivergence(a: string[], b: string[]): TraceDivergence | null {
  const x = meaningfulSemantics(a)
  const y = meaningfulSemantics(b)
  const n = Math.max(x.length, y.length)
  for (let i = 0; i < n; i++) {
    const p = x[i]; const q = y[i]
    if (p !== q) return { index: i, a: p, b: q, kind: p === undefined || q === undefined ? 'length' : 'semantic' }
  }
  return null
}

/** Compare two full trace results: semantic checkpoints first, then observed outputs. */
export function compareTraces(a: TraceResult, b: TraceResult): TraceDivergence | null {
  const sem = firstDivergence(a.semantic, b.semantic)
  if (sem) return sem
  // Error wording may differ between the chart and pseudocode; presence is the checkpoint.
  const norm = (s: string) => (/^error\b/i.test(s) ? 'Error' : s)
  const n = Math.max(a.outputs.length, b.outputs.length)
  for (let i = 0; i < n; i++) {
    const x = norm(a.outputs[i] ?? ''); const y = norm(b.outputs[i] ?? '')
    if (x !== y) return { index: i, a: a.outputs[i] ?? '—', b: b.outputs[i] ?? '—', kind: 'output' }
  }
  if (!!a.error !== !!b.error || (a.error || '') !== (b.error || '')) return { index: 0, a: a.error || 'ok', b: b.error || 'ok', kind: 'length' }
  return null
}

/* ---------------------------------------------------------------------------
 * Generic authored trace scripts (used by non-typing practice families).
 * A script is an ordered list of reviewed demonstration steps. Input steps
 * consume supplied values once; when exhausted the trace pauses with `waiting`.
 * ------------------------------------------------------------------------- */
export interface TraceScriptStep {
  id: string
  nodeId?: string
  line?: string
  label: string
  note?: string
  semantic?: string
  active_ids?: string[]
  /** Variable assignments. Values may reference earlier variables with {{name}}. */
  set?: Record<string, any>
  /** Output template; rendered values are appended to outputs. */
  output?: string
  input?: { variable: string; prompt: string; kind?: string; parse?: 'int' | 'string' | 'upper' | 'lower' }
  end?: boolean
}

export interface TraceScript {
  variables?: Record<string, any>
  steps: TraceScriptStep[]
}

function renderTemplate(template: string, vars: Record<string, any>): string {
  return String(template ?? '').replace(/\{\{\s*([\w.]+)\s*\}\}/g, (_m, key) => {
    const v = vars[key]
    return v === undefined || v === null ? '' : String(v)
  })
}

export function runTraceScript(script: TraceScript, inputs: { values?: (string | number)[] } = {}): TraceResult {
  const values = Array.isArray(inputs.values) ? inputs.values.slice() : []
  const vars: Record<string, any> = { ...(script.variables || {}) }
  const events: TraceEvent[] = []; const outputs: string[] = []; const semantic: string[] = []
  let valueIndex = 0
  let halted = false
  for (const step of script.steps || []) {
    if (step.input) {
      if (valueIndex >= values.length) {
        const waiting: TraceWait = {
          stepId: step.id, nodeId: step.nodeId, line: step.line, prompt: step.input.prompt || step.label,
          variable: step.input.variable, kind: step.input.kind || 'input', index: valueIndex,
        }
        return { events, outputs, variables: vars, semantic, halted: false, waiting }
      }
      const raw = values[valueIndex++]
      let parsed: any = String(raw)
      if (step.input.parse === 'int') parsed = toWholeNumber(raw)
      else if (step.input.parse === 'upper') parsed = String(raw).toUpperCase()
      else if (step.input.parse === 'lower') parsed = String(raw).toLowerCase()
      vars[step.input.variable] = parsed
      events.push({ nodeId: step.nodeId, line: step.line, label: step.label, vars: { ...vars }, note: renderTemplate(step.note || `${step.label} → ${parsed}`, vars), semantic: step.semantic || 'input' })
      if (step.semantic !== '') semantic.push(step.semantic || 'input')
      continue
    }
    if (step.set) {
      for (const [key, value] of Object.entries(step.set)) {
        vars[key] = typeof value === 'string' ? renderTemplate(value, vars) : value
      }
    }
    if (step.output !== undefined) {
      const rendered = renderTemplate(step.output, vars)
      outputs.push(rendered)
      events.push({ nodeId: step.nodeId, line: step.line, label: step.label, vars: { ...vars }, note: renderTemplate(step.note || `OUTPUT ${rendered}`, vars), semantic: step.semantic || 'output' })
    } else {
      events.push({ nodeId: step.nodeId, line: step.line, label: step.label, vars: { ...vars }, note: renderTemplate(step.note || step.label, vars), ...(step.semantic ? { semantic: step.semantic } : {}) })
    }
    if (step.semantic) semantic.push(step.semantic)
    if (step.end) { halted = true; break }
  }
  return { events, outputs, variables: vars, semantic, halted }
}
