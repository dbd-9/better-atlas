/* Deterministic offline checks for downloaded HoldMyHand lessons.
 * Mirrors backend/app/holdmyhand.py rules so feedback agrees online and offline.
 */
import type { HmActivity, HmCheckResult, HmEvaluation, HmLesson, HmMode, HmSubmissionResult } from './types'
import { computeProject, type GanttProject } from '../gantt/ganttEngine'

function ck(id: string, label: string, status: HmCheckResult['status'], detail = '', evidence?: any): HmCheckResult {
  return { id, label, status, detail, evidence }
}
function hasAny(text: string, words: string[]): boolean {
  const low = (text || '').toLowerCase()
  return words.some(w => low.includes(w.toLowerCase()))
}
function fmt(v: any): string {
  if (v == null) return ''
  if (typeof v === 'string') return v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  if (Array.isArray(v)) return v.map(fmt).join(' ')
  if (typeof v === 'object') return Object.entries(v).map(([k, x]) => `${k} ${fmt(x)}`).join(' ')
  return String(v)
}
// Extract only learner-written values (never field names/keys) — mirrors backend _leaf_text.
function leafText(v: any): string {
  if (v == null) return ''
  if (typeof v === 'string') return v
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  if (Array.isArray(v)) return v.map(leafText).join(' ')
  if (typeof v === 'object') return Object.values(v).map(leafText).join(' ')
  return String(v)
}

function estimateFromBands(lesson: HmLesson, activity: HmActivity, checks: HmCheckResult[]): Record<string, any> {
  if (lesson.source_kind === 'generated' || !activity.mark_bands?.length) {
    return { available: false, kind: 'unassessed_against_official_bands', label: 'No official band estimate', reason: 'Generated practice booklet or no matched scheme — Atlas gives verified feedback only, not a mark estimate.' }
  }
  const scored = checks.filter(c => ['pass', 'partial', 'missing'].includes(c.status))
  const passed = scored.filter(c => c.status === 'pass').length
  const partial = scored.filter(c => c.status === 'partial').length
  const ratio = (passed + 0.5 * partial) / Math.max(1, scored.length)
  if (activity.id === 'u4-a4-program') {
    let est = { min: 0, max: 0, band: 'Band 0', label: '0 / 24' }
    if (ratio >= 0.95) est = { min: 19, max: 24, band: 'Program Band 4 (Atlas estimate)', label: '19–24 / 24 (Atlas practice estimate)' }
    else if (ratio >= 0.72) est = { min: 13, max: 18, band: 'Program Band 3 (Atlas estimate)', label: '13–18 / 24 (Atlas practice estimate)' }
    else if (ratio >= 0.45) est = { min: 7, max: 12, band: 'Program Band 2 (Atlas estimate)', label: '7–12 / 24 (Atlas practice estimate)' }
    else if (passed > 0) est = { min: 1, max: 6, band: 'Program Band 1 (Atlas estimate)', label: '1–6 / 24 (Atlas practice estimate)' }
    return { available: true, kind: 'atlas_practice_estimate', ...est, evidence_ratio: Math.round(ratio * 100) / 100, note: 'Atlas practice estimate from deterministic checks against the published program descriptors; not an official mark or recorded grade.' }
  }
  const bands = activity.mark_bands.filter(b => b.band.startsWith('Band ') && b.marks !== '0')
  let chosen = bands[0]
  if (ratio >= 0.86) chosen = bands[bands.length - 1]
  else if (ratio >= 0.55) chosen = bands[Math.max(0, bands.length - 2)]
  else if (ratio < 0.25) return { available: true, kind: 'atlas_practice_estimate', label: '0 (Atlas practice estimate)', min: 0, max: 0, band: 'Band 0', evidence_ratio: Math.round(ratio * 100) / 100, note: 'Atlas practice estimate; no marks recorded.' }
  const nums = (chosen?.marks || '').match(/\d+/g) || ['0']
  const min = Number(nums[0]); const max = Number(nums[nums.length - 1])
  return { available: true, kind: 'atlas_practice_estimate', label: `${chosen.marks} / ${activity.marks} (Atlas practice estimate)`, min, max, band: `${chosen.band} (Atlas estimate)`, evidence_ratio: Math.round(ratio * 100) / 100, note: 'Atlas practice estimate from deterministic checks and the published band descriptors; it is not an official mark and never changes recorded grades.' }
}

export function evaluateFlowchart(lesson: HmLesson, activity: HmActivity, answer: any): HmEvaluation {
  const flow = answer?.flowchart || (answer?.nodes ? answer : {})
  const nodes: any[] = (flow.nodes || []).filter((n: any) => n && n.id)
  const edges: any[] = (flow.edges || []).filter((e: any) => e && e.from && e.to)
  const facts = lesson.facts
  const minC = Number(facts.min_chars); const maxC = Number(facts.max_chars)
  const checks: HmCheckResult[] = []
  if (!nodes.length) {
    checks.push(ck('has_start_end', 'One START and one END oval', 'missing', 'No flowchart shapes yet.'))
    for (const c of activity.checks || []) if (c.id !== 'has_start_end') checks.push(ck(c.id, c.label, 'missing', 'No flowchart to check yet.'))
    return { checks, first_error: { id: 'empty', label: 'Start drawing', detail: 'Add START, the inputs and a validation loop.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Start with START, two name INPUTs, the count INPUT and a validation loop.' }
  }
  const byId = new Map<string, any>(nodes.map(n => [String(n.id), n]))
  const label: Record<string, string> = {}; const types: Record<string, string> = {}
  for (const n of nodes) { label[String(n.id)] = String(n.label || ''); types[String(n.id)] = String(n.type || '').toLowerCase() }
  const starts = nodes.filter(n => ['start', 'terminator'].includes(types[String(n.id)]) && label[String(n.id)].toLowerCase().includes('start')).map(n => String(n.id))
  const ends = nodes.filter(n => ['end', 'terminator'].includes(types[String(n.id)]) && label[String(n.id)].toLowerCase().includes('end')).map(n => String(n.id))
  const startIds = starts.length ? starts : nodes.filter(n => ['start', 'terminator'].includes(types[String(n.id)])).slice(0, 1).map(n => String(n.id))
  const endIds = ends.length ? ends : nodes.filter(n => ['end', 'terminator'].includes(types[String(n.id)])).slice(-1).map(n => String(n.id))
  const hasStartEnd = startIds.length > 0 && endIds.length > 0
  checks.push(ck('has_start_end', 'One START and one END oval', hasStartEnd ? 'pass' : 'missing', hasStartEnd ? 'START and END found.' : 'Add a START oval and an END oval.', { nodes: [...startIds, ...endIds] }))
  const validTypes = new Set(['start', 'end', 'input', 'output', 'process', 'decision', 'terminator'])
  const badTypes = nodes.filter(n => !validTypes.has(types[String(n.id)])).map(n => String(n.id))
  const present = new Set(Object.values(types))
  if (badTypes.length) checks.push(ck('bcs_symbols', 'Uses input/output, process, decision and terminator shapes correctly', 'partial', `Unknown shape type on: ${badTypes.slice(0, 4).join(', ')}.`, { nodes: badTypes }))
  else if (['input', 'output', 'process', 'decision'].every(t => present.has(t)) && hasStartEnd) checks.push(ck('bcs_symbols', 'Uses input/output, process, decision and terminator shapes correctly', 'pass', 'All required BCS shape categories are present.'))
  else checks.push(ck('bcs_symbols', 'Uses input/output, process, decision and terminator shapes correctly', 'partial', `Missing shape category: ${['input', 'output', 'process', 'decision'].filter(t => !present.has(t)).join(', ')}.`))
  const outE = new Map<string, any[]>(); const inE = new Map<string, any[]>()
  for (const e of edges) { const f = String(e.from), t = String(e.to); if (!outE.has(f)) outE.set(f, []); outE.get(f)!.push(e); if (!inE.has(t)) inE.set(t, []); inE.get(t)!.push(e) }
  const dead = nodes.filter(n => !endIds.includes(String(n.id)) && !(outE.get(String(n.id)) || []).length).map(n => String(n.id))
  const reach = (startsArr: string[], edgeList: any[]) => {
    const adj = new Map<string, string[]>()
    for (const e of edgeList) { const f = String(e.from), t = String(e.to); if (!adj.has(f)) adj.set(f, []); adj.get(f)!.push(t) }
    const seen = new Set(startsArr); const stack = [...startsArr]
    while (stack.length) { const cur = stack.pop()!; for (const nx of adj.get(cur) || []) if (!seen.has(nx)) { seen.add(nx); stack.push(nx) } }
    return seen
  }
  const endReach = reach(endIds, edges.map(e => ({ from: e.to, to: e.from })))
  const noEnd = nodes.filter(n => !endIds.includes(String(n.id)) && !endReach.has(String(n.id))).map(n => String(n.id))
  if (!dead.length && !noEnd.length && hasStartEnd) checks.push(ck('dead_ends', 'Every path reaches END with no dead ends', 'pass', 'All shapes have outgoing links and can reach END.'))
  else {
    const msg = []
    if (dead.length) msg.push(`Dead end at: ${dead.slice(0, 3).join(', ')}`)
    if (noEnd.length) msg.push(`Cannot reach END from: ${noEnd.slice(0, 3).join(', ')}`)
    checks.push(ck('dead_ends', 'Every path reaches END with no dead ends', dead.length ? 'missing' : 'partial', msg.join('; '), { nodes: Array.from(new Set([...dead, ...noEnd])).slice(0, 6) }))
  }
  const decisions = nodes.filter(n => types[String(n.id)] === 'decision').map(n => String(n.id))
  const unlabeled = decisions.filter(d => {
    const outs = outE.get(d) || []
    return !(outs.length === 2 && outs.every(e => /\b(yes|no|true|false|y|n)\b/i.test(String(e.label || ''))))
  })
  if (decisions.length && !unlabeled.length) checks.push(ck('labels', 'Every decision has exactly two labelled exits (Yes/No)', 'pass', `${decisions.length} decision(s) have two labelled exits.`))
  else if (!decisions.length) checks.push(ck('labels', 'Every decision has exactly two labelled exits (Yes/No)', 'missing', 'No decision diamonds found.'))
  else checks.push(ck('labels', 'Every decision has exactly two labelled exits (Yes/No)', 'partial', `Check exits/labels on: ${unlabeled.slice(0, 3).join(', ')}.`, { nodes: unlabeled }))
  const countNodes = nodes.filter(n => types[String(n.id)] === 'input' && hasAny(label[String(n.id)], ['numchars', 'number of char', 'character count', 'count', 'characters', 'length'])).map(n => String(n.id))
  const wholeNodes = nodes.filter(n => hasAny(label[String(n.id)], ['whole', 'integer', 'isnumber', 'numeric', 'number?', 'valid number', 'try', 'valueerror', 'is numeric', 'digits'])).map(n => String(n.id))
  checks.push(ck('whole_number', 'Rejects non-whole-number counts before range comparison', wholeNodes.length ? 'pass' : 'missing', wholeNodes.length ? 'Whole-number validation found.' : 'Add a decision/step that rejects non-numeric or decimal counts without crashing.', { nodes: wholeNodes }))
  const rangeNodes = nodes.filter(n => label[String(n.id)].includes(String(minC)) && label[String(n.id)].includes(String(maxC))).map(n => String(n.id))
  let inclusive = false; let strictProblem = false
  if (rangeNodes.length) {
    const txt = rangeNodes.map(id => label[id]).join(' ')
    inclusive = /(>=|<=|≥|≤|between|from|inclusive|at least|at most|to)/i.test(txt)
    strictProblem = new RegExp(`(?<![<>!=])>\\s*${minC}\\b|<\\s*${maxC}\\b`).test(txt) && !new RegExp(`(>=|<=|≥|≤)\\s*${minC}|${minC}\\s*(<=|≤)|(>=|<=|≥|≤)\\s*${maxC}`).test(txt)
  }
  if (rangeNodes.length && inclusive && !strictProblem) checks.push(ck('inclusive_range', `Range check includes ${minC} and ${maxC} and rejects ${minC - 1}/${maxC + 1}`, 'pass', `Range condition includes both ${minC} and ${maxC} inclusively.`, { nodes: rangeNodes }))
  else if (rangeNodes.length) checks.push(ck('inclusive_range', `Range check includes ${minC} and ${maxC} and rejects ${minC - 1}/${maxC + 1}`, 'partial', `The range check mentions the limits but may use strict comparisons. ${minC} and ${maxC} must both be accepted; ${minC - 1} and ${maxC + 1} rejected.`, { nodes: rangeNodes }))
  else checks.push(ck('inclusive_range', `Range check includes ${minC} and ${maxC} and rejects ${minC - 1}/${maxC + 1}`, 'missing', `No decision mentions both limits ${minC} and ${maxC}.`, { nodes: countNodes }))
  let retryOk = false; const retryNodes: string[] = []
  for (const rn of rangeNodes) {
    for (const e of outE.get(rn) || []) {
      const to = String(e.to)
      if (/\b(no|false|n)\b/i.test(String(e.label || '')) || hasAny(label[to] || '', ['error', 'invalid', 'retry', 'enter'])) {
        if (countNodes.includes(to)) retryOk = true
        const seen = new Set([to]); const stack = [to]
        while (stack.length) {
          const cur = stack.pop()!; retryNodes.push(cur)
          for (const ne of outE.get(cur) || []) {
            const nx = String(ne.to)
            if (countNodes.includes(nx) && !startIds.includes(nx)) retryOk = true
            if (!seen.has(nx) && !startIds.includes(nx)) { seen.add(nx); stack.push(nx) }
          }
        }
      }
    }
  }
  checks.push(ck('retry_loop', 'Invalid count returns to INPUT numChars with a useful error message', retryOk ? 'pass' : 'missing', retryOk ? 'The invalid route loops back to the count input.' : 'The invalid count route does not return to the count input (or it loops to START).', { nodes: Array.from(new Set(retryNodes)).slice(0, 5) }))
  const genNodes = nodes.filter(n => hasAny(label[String(n.id)], ['random', 'generate', 'target =']) && hasAny(label[String(n.id)], ['character', 'char', 'target', 'random', 'string'])).map(n => String(n.id))
  checks.push(ck('generation', 'Generates random characters', genNodes.length ? 'pass' : 'missing', genNodes.length ? 'Random generation found.' : 'Add a process to generate the random characters.', { nodes: genNodes }))
  const displayNodes = nodes.filter(n => types[String(n.id)] === 'output' && hasAny(label[String(n.id)], ['target', 'characters', 'group', 'display', 'show']) && !hasAny(label[String(n.id)], ['error', 'invalid', 'enter '])).map(n => String(n.id))
  checks.push(ck('display', 'Displays the generated target', displayNodes.length ? 'pass' : 'missing', displayNodes.length ? 'Target display found.' : 'Add an OUTPUT that displays the generated target.', { nodes: displayNodes }))
  const timerStart = nodes.filter(n => hasAny(label[String(n.id)], ['starttime', 'start time', 'start timer', 'timer start', 'current_time', 'perf_counter', 'time.time'])).map(n => String(n.id))
  const timerStop = nodes.filter(n => hasAny(label[String(n.id)], ['stoptime', 'stop time', 'stop timer', 'timer stop', 'elapsed', 'endtime', 'end time'])).map(n => String(n.id))
  checks.push(ck('timer', 'Timing starts after displaying the target and stops after the attempt', timerStart.length && timerStop.length ? 'pass' : timerStart.length || timerStop.length ? 'partial' : 'missing', timerStart.length && timerStop.length ? 'Start and stop/elapsed steps found.' : 'Add start and stop/elapsed timing steps around the typing attempt.', { nodes: [...timerStart, ...timerStop] }))
  const cmpNodes = nodes.filter(n => hasAny(label[String(n.id)], ['compare', 'match', 'correct', 'attempt[', 'position', 'target['])).map(n => String(n.id))
  // detect cycle via DFS
  const colour = new Map<string, number>()
  const adj = new Map<string, string[]>()
  for (const e of edges) { const f = String(e.from), t = String(e.to); if (!adj.has(f)) adj.set(f, []); adj.get(f)!.push(t) }
  const dfs = (n: string): boolean => { colour.set(n, 1); for (const nx of adj.get(n) || []) { if (colour.get(nx) === 1) return true; if (!colour.get(nx) && dfs(nx)) return true } colour.set(n, 2); return false }
  let hasCycle = false
  for (const n of Array.from(adj.keys())) if (!colour.get(n) && dfs(n)) { hasCycle = true; break }
  checks.push(ck('comparison', 'Compares corresponding positions and accumulates matches', cmpNodes.length && hasCycle ? 'pass' : cmpNodes.length ? 'partial' : 'missing', cmpNodes.length && hasCycle ? 'Comparison/counter and loop found.' : cmpNodes.length ? 'Comparison found but no loop back to repeat across positions.' : 'Add a loop comparing attempt[position] with target[position] and incrementing correct.', { nodes: cmpNodes }))
  const outText = nodes.filter(n => ['output', 'process'].includes(types[String(n.id)]) && hasAny(label[String(n.id)], ['output', 'display', 'print'])).map(n => label[String(n.id)]).join(' ')
  const outHits = [['name', 'full name', 'fullname', 'firstname'], ['time', 'elapsed', 'seconds'], ['correct', 'accuracy', 'match']].filter(g => hasAny(outText, g)).length
  checks.push(ck('outputs', 'Outputs full name, elapsed time and correct count before END', outHits >= 3 ? 'pass' : outHits ? 'partial' : 'missing', outHits >= 3 ? 'All three required outputs found.' : outHits ? `Only ${outHits} of 3 required outputs found.` : 'Add outputs for full name, elapsed time and correct count.'))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail, evidence: first.evidence } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Compare with the reviewed chart: START → names → count → whole-number + inclusive range checks with retry loop → generate/display → timer start → attempt → timer stop → loop comparing positions → outputs → END.' }
}

export function evaluatePseudocode(lesson: HmLesson, activity: HmActivity, answer: any): HmEvaluation {
  const raw = answer?.pseudocode ?? answer
  const lines: string[] = Array.isArray(raw) ? raw.map((x: any) => String(typeof x === 'object' ? x.text : x)) : String(raw || '').split('\n')
  const text = lines.join('\n'); const low = text.toLowerCase()
  const facts = lesson.facts; const minC = Number(facts.min_chars); const maxC = Number(facts.max_chars)
  const checks: HmCheckResult[] = []
  if (!text.trim()) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No pseudocode yet.'))
    return { checks, first_error: { id: 'empty', label: 'Write pseudocode', detail: 'The editor is empty.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Use the worked pseudocode as a model, then write your own using standard keywords.' }
  }
  const hasLoop = /\b(repeat|while|do)\b/.test(low)
  const countInLoop = /\b(input|read|enter|get)\b[^\n]*(numchars|count|character|number)/.test(low)
  const validates = hasAny(text, ['whole', 'integer', 'isnumber', 'isnumeric', 'try', 'valueerror', 'not number', 'is a number', 'validnumber'])
  checks.push(ck('validation_loop', `Count validation repeats until a whole number from ${minC} to ${maxC} is entered`, hasLoop && countInLoop && validates ? 'pass' : hasLoop && validates ? 'partial' : 'missing', hasLoop && countInLoop && validates ? 'Validation loop asks for the count again and handles non-whole numbers.' : hasLoop && validates ? 'A validation loop exists, but INPUT numChars must be inside the loop so the user can enter a new count.' : 'Add a loop that reads the count again and validates a whole number.'))
  const mentionsLimits = text.includes(String(minC)) && text.includes(String(maxC))
  const inclusive = new RegExp(`(>=|<=|≥|≤)\\s*${minC}|${minC}\\s*(<=|≤)|(>=|<=|≥|≤)\\s*${maxC}|between\\s+${minC}\\s+and\\s+${maxC}`, 'i').test(low) || (text.includes(String(minC)) && text.includes(String(maxC)) && low.includes('between'))
  const strict = new RegExp(`(?<![<>!=])>\\s*${minC}\\b|<\\s*${maxC}\\b`).test(low)
  checks.push(ck('inclusive_bounds', `Uses inclusive bounds ${minC}–${maxC}`, mentionsLimits && inclusive && !strict ? 'pass' : mentionsLimits ? 'partial' : 'missing', mentionsLimits && inclusive && !strict ? 'Both endpoints are included.' : mentionsLimits ? `Check the comparison: ${minC} and ${maxC} must be accepted, ${minC - 1} and ${maxC + 1} rejected.` : `Both limits ${minC} and ${maxC} must appear in the condition.`))
  const indented = lines.filter(l => /^[ \t]+\S/.test(l)).length
  checks.push(ck('indentation', 'Blocks are consistently indented', indented >= 3 ? 'pass' : indented > 0 ? 'partial' : 'missing', indented >= 3 ? `${indented} indented lines show hierarchy.` : 'Indent lines inside loops and IF blocks.'))
  const genOk = /(generate|random|create).*(character|char|string|target)|random.*choice/.test(low)
  checks.push(ck('generation', 'Generates and displays exactly numChars random characters', genOk && low.includes('output') && low.includes('target') ? 'pass' : genOk ? 'partial' : 'missing', genOk && low.includes('output') && low.includes('target') ? 'Generation and display found.' : 'Generate the target and OUTPUT it before timing.'))
  let timerStartPos = low.indexOf('starttime'); if (timerStartPos < 0) timerStartPos = low.indexOf('start_time')
  const attemptPos = Math.max(low.indexOf('input attempt'), low.indexOf('input typed'), low.indexOf('input entry'))
  const stopPos = Math.max(low.indexOf('stoptime'), low.indexOf('stop_time'), low.indexOf('endtime'), low.indexOf('end_time'))
  const elapsedOk = /(elapsed|time_taken|timetaken)\s*(=|←|<-)\s*(stoptime|stop_time|endtime|end_time)\s*[-−]\s*(starttime|start_time)/.test(low) || /(stoptime|stop_time|endtime|end_time)\s*[-−]\s*(starttime|start_time)/.test(low)
  const reversedSub = /(starttime|start_time)\s*[-−]\s*(stoptime|stop_time|endtime|end_time)/.test(low)
  checks.push(ck('timing', 'Starts timing after display and stops after input; elapsed = stop − start', timerStartPos >= 0 && stopPos >= 0 && elapsedOk && !reversedSub && (attemptPos < 0 || (timerStartPos < attemptPos && attemptPos < stopPos)) ? 'pass' : reversedSub ? 'partial' : timerStartPos >= 0 || stopPos >= 0 ? 'partial' : 'missing', reversedSub ? 'Subtraction is reversed. Use stopTime − startTime.' : timerStartPos >= 0 && stopPos >= 0 ? 'Timer brackets the typing input and subtracts start from stop.' : 'Add start and stop clock steps around INPUT attempt.'))
  const compareOk = /(attempt|user|typed)\s*\[[^\]]+\]\s*=\s*(target|random|generated)\s*\[/.test(low) || /(target|random|generated)\s*\[[^\]]+\]\s*=\s*(attempt|user|typed)\s*\[/.test(low) || low.includes('zip(target') || low.includes('zip(generated')
  const incCorrect = /correct\s*(=|←)\s*correct\s*\+\s*1|correct\s*\+\+/.test(low)
  const incPos = /(position|index|i)\s*(=|←)\s*(position|index|i)\s*\+\s*1|position\s*\+\+/.test(low) || low.includes('for position') || /\bfor i\b/.test(low)
  checks.push(ck('comparison', 'Compares corresponding positions, counts matches and terminates', compareOk && incCorrect && incPos ? 'pass' : compareOk && incCorrect ? 'partial' : compareOk ? 'partial' : 'missing', compareOk && incCorrect && incPos ? 'Position comparison, match counter and loop advance are present.' : compareOk && incCorrect ? 'Comparison and counter found; ensure the position advances every pass so the loop terminates.' : compareOk ? 'Position comparison found; add a match counter that increments only on equality.' : 'Compare attempt[position] with target[position] inside a loop and count matches.'))
  const outName = /(output|print|display).*(firstname|first_name|full name|fullname|first name)/.test(low)
  const outTime = /(output|print|display).*(elapsed|time)/.test(low)
  const outCorrect = /(output|print|display).*(correct|accuracy)/.test(low)
  checks.push(ck('outputs', 'Outputs full name, elapsed time with units and correct count', outName && outTime && outCorrect ? 'pass' : outName || outTime || outCorrect ? 'partial' : 'missing', outName && outTime && outCorrect ? 'All three required outputs present.' : 'Add the missing output(s): full name, elapsed time with units, correct count.'))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'The worked solution uses REPEAT … UNTIL for validation and a WHILE loop for position-by-position comparison; equivalent loops are accepted.' }
}

export function evaluateTestplan(lesson: HmLesson, activity: HmActivity, answer: any, state: any): HmEvaluation {
  const rows: any[] = Array.isArray(answer?.rows) ? answer.rows.filter((r: any) => r && typeof r === 'object') : Array.isArray(answer) ? answer : []
  const facts = lesson.facts; const minC = Number(facts.min_chars); const maxC = Number(facts.max_chars)
  const checks: HmCheckResult[] = []
  if (!rows.length) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No test rows yet.'))
    return { checks, first_error: { id: 'empty', label: 'Add test rows', detail: 'The test plan is empty.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Start with a normal test, a partly incorrect accuracy test and boundary tests around the limits.' }
  }
  const rowText = (r: any) => ['purpose', 'data', 'expected', 'actual', 'comments', 'type', 'test_type'].map(k => String(r[k] || '')).join(' ').toLowerCase()
  const normal = rows.filter(r => rowText(r).includes('normal')).length
  const abnormal = rows.filter(r => rowText(r).includes('abnormal') || hasAny(rowText(r), ['abc', 'non-numeric', 'decimal', 'blank', 'invalid', 'digit'])).length
  const extreme = rows.filter(r => rowText(r).includes('extreme') || rowText(r).includes('boundary') || hasAny(rowText(r), ['minimum', 'maximum', 'boundary', String(minC - 1), String(maxC + 1)])).length
  checks.push(ck('coverage', 'Includes normal, abnormal and extreme data', rows.length >= 6 && normal >= 1 && abnormal >= 2 && extreme >= 2 ? 'pass' : rows.length >= 4 && normal + abnormal + extreme >= 3 ? 'partial' : 'missing', `${rows.length} rows: ${normal} normal, ${abnormal} abnormal, ${extreme} extreme.`))
  const allData = rows.map(r => String(r.data || '')).join(' ')
  const hits = [minC - 1, minC, maxC, maxC + 1].filter(v => new RegExp(`(?<!\\d)${v}(?!\\d)`).test(allData))
  checks.push(ck('boundaries', `Covers ${minC - 1}, ${minC}, ${maxC} and ${maxC + 1}`, hits.length >= 4 ? 'pass' : hits.length >= 2 ? 'partial' : 'missing', hits.length ? `Boundary values found: ${hits.join(', ')}.` : `Test ${minC - 1} (reject), ${minC} (accept), ${maxC} (accept) and ${maxC + 1} (reject).`))
  const generic = rows.filter(r => { const exp = String(r.expected || '').trim(); return exp.length < 12 || /^(works?|pass(es)?|ok|correct|as expected)[.! ]*$/i.test(exp) })
  const specific = rows.length - generic.length
  checks.push(ck('specific_expected', "Expected results are specific (names, count, time with units), not generic 'works'", specific >= Math.max(1, rows.length - 1) ? 'pass' : specific ? 'partial' : 'missing', `${specific} of ${rows.length} expected results are specific.`))
  const invalidHits = hasAny(allData, ['abc', 'text', 'non-numeric', 'non numeric', 'letters']) && hasAny(allData, ['5.5', 'decimal', 'float', 'blank', 'digit', '123', 'invalid name'])
  checks.push(ck('invalid_types', 'Tests non-numeric and decimal counts and invalid names', invalidHits ? 'pass' : hasAny(allData, ['abc', 'text', 'non-numeric', 'decimal', 'blank', '123']) ? 'partial' : 'missing', invalidHits ? 'Invalid types/names covered.' : 'Add abnormal tests such as abc, 5.5, blank name and digits in a name.'))
  const allText = rows.map(rowText).join(' ')
  const accuracyOk = hasAny(allText, ['incorrect', 'wrong', 'mismatch', 'typo', 'shorter']) && hasAny(allText, ['all correct', 'correctly', 'fully correct', 'all characters'])
  checks.push(ck('accuracy', 'Tests both all-correct and partly-incorrect position-by-position accuracy', accuracyOk ? 'pass' : hasAny(allText, ['correct', 'match', 'accuracy']) ? 'partial' : 'missing', accuracyOk ? 'Both all-correct and partly-incorrect accuracy cases found.' : 'Add both an all-correct case and a partly incorrect case (e.g. ABCDE vs ABXDY = 3).'))
  const actualFilled = rows.some(r => String(r.actual || '').trim())
  const evidence = state.run_evidence || []
  checks.push(ck('evidence_integrity', 'Actual results only come from real runs; no invented evidence', actualFilled && !evidence.length ? 'partial' : 'pass', actualFilled && !evidence.length ? 'Actual results are filled in but no saved sandbox run is attached. Run the program and attach genuine output; never invent evidence.' : 'Expected and actual results are separate; no fabricated evidence detected.'))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'The worked plan includes 12 rows with normal, abnormal and extreme data and specific expected results. Actual Result must come from real runs.' }
}

export function evaluatePython(lesson: HmLesson, activity: HmActivity, answer: any, state: any): HmEvaluation {
  const code = String(answer?.code || answer?.python || answer || state.python_code || '')
  const py = activity.worked?.python || {}
  const checks: HmCheckResult[] = []
  const offlineTests: any[] = answer?.offlineTestResults || []
  if (offlineTests.length) {
    for (const tr of offlineTests) checks.push(ck(`test:${tr.name}`, `Run: ${tr.name}`, tr.passed ? 'pass' : 'missing', tr.passed ? 'Passed in the offline Python runtime.' : (tr.problems || []).join(' ').slice(0, 240)))
  } else {
    for (const t of py.tests || []) checks.push(ck(`test:${t.name}`, `Run: ${t.name}`, 'partial', code.trim() ? 'Run Check with offline Python enabled to execute this deterministic test.' : 'No code yet.'))
  }
  for (const sc of py.static_checks || []) {
    let passed = false
    try { passed = new RegExp(sc.pattern, 'm').test(code) } catch { passed = false }
    checks.push(ck(`static_${sc.id}`, `Code: ${sc.label}`, passed ? 'pass' : 'missing', passed ? 'Found in your code.' : sc.hint || 'Not found in your code.'))
  }
  const rawEvidence = state.run_evidence || []
  const evidence = rawEvidence.filter(genuineEvidence)
  const typingProblem = typingEvidenceProblem(lesson, rawEvidence)
  if (typingProblem) checks.push(ck('evidence', 'Genuine sandbox runs saved as evidence', 'partial', typingProblem))
  else checks.push(ck('evidence', 'Genuine sandbox runs saved as evidence', evidence.length ? 'pass' : 'partial', evidence.length ? `${evidence.length} real run(s) saved.` : 'Run the program in the sandbox and save real output as testing evidence.'))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, test_results: offlineTests, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Compare your code with the reviewed Python solution in the worked panel. Saved sandbox runs are the only evidence of actual execution.' }
}

export function evaluateGantt(lesson: HmLesson, activity: HmActivity, answer: any, state: any): HmEvaluation {
  const project: GanttProject | null = answer?.project || (answer?.tasks ? answer : null) || state.gantt_project || null
  const checks: HmCheckResult[] = []
  if (!project || !project.tasks?.length) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No Gantt project yet.'))
    return { checks, first_error: { id: 'empty', label: 'Open the Gantt workspace', detail: 'Load the baseline project and assign resources.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Use the worked baseline: effort hours × hourly rate gives labour; equipment is separate.' }
  }
  let computed
  try { computed = computeProject(project) } catch (e: any) {
    checks.push(ck('valid', 'Project schedule can be calculated', 'missing', `Could not calculate schedule: ${e?.message || e}`))
    return { checks, first_error: { id: 'valid', label: 'Fix schedule inputs', detail: String(e?.message || e) }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: '' }
  }
  const facts: any = lesson.facts
  const anchor = facts.anchor_task || {}
  const aTid = anchor.task_id || 't3'
  const aName = anchor.task_name || 'Install and configure server'
  const aRid = anchor.resource_id || 'r-snw'
  const aRole = anchor.role || 'Senior Network Engineer'
  const milestoneId = anchor.milestone_task_id || 't17'
  const equipmentName = anchor.equipment_name || 'Server'
  const serverFacts = facts.server_task || {}
  const wantHours = Number(serverFacts.hours || 80)
  const wantDays = Number(serverFacts.working_days || 10)
  const rateFact = Number(facts.senior_network_rate || 35)
  const isSmartTown = !facts.anchor_task
  const taskLabel = isSmartTown ? 'Server task' : aName
  const tasks = computed.tasks
  const serverTask = tasks.find((t: any) => t.id === aTid)
  if (serverTask) {
    const rate = computed.resources.find((r: any) => r.id === aRid)?.rate_per_hour || 0
    const ok = Math.abs(Number(serverTask.work_hours || 0) - wantHours) < 0.1 && serverTask.duration_days === wantDays && serverTask.assignments.some((a: any) => a.resource_id === aRid) && Math.abs(rate - rateFact) < 0.01
    checks.push(ck('server_task', `${taskLabel}: ${wantHours} hours, ${wantDays} working days, assigned to ${aRole} at £${rateFact}/hour`, ok ? 'pass' : 'partial', ok ? 'Task reconciled.' : `${aName} currently has ${serverTask.work_hours} h, ${serverTask.duration_days} days, resources ${serverTask.assignments.map((a: any) => a.resource_id).join(', ')}.`))
  } else checks.push(ck('server_task', `${taskLabel}: ${wantHours} hours, ${wantDays} working days, assigned to ${aRole} at £${rateFact}/hour`, 'missing', `Add the task ${aName}.`))
  const anchorItems = isSmartTown ? computed.cost_items.filter((c: any) => c.name.toLowerCase().includes(equipmentName.toLowerCase())) : computed.cost_items.filter((c: any) => String(c.task_id || '') === aTid)
  const anchorEquipment = Math.round(anchorItems.reduce((sum: number, c: any) => sum + Number(c.amount || 0), 0) * 100) / 100
  const wantEquipment = Number(serverFacts.equipment ?? anchorEquipment)
  const allEquipmentSum = Math.round(computed.cost_items.reduce((sum: number, c: any) => sum + Number(c.amount || 0), 0) * 100) / 100
  const costOk = Math.abs(computed.summary.total_cost - (computed.summary.labour_cost + computed.summary.equipment_cost)) < 0.05 && Math.abs(computed.summary.equipment_cost - allEquipmentSum) < 0.05 && Math.abs(anchorEquipment - wantEquipment) < 0.05 && anchorItems.length >= 1
  checks.push(ck('costs', `Labour uses hours × rate; ${equipmentName.toLowerCase()} equipment counted once separately`, costOk ? 'pass' : 'partial', `Labour £${computed.summary.labour_cost.toLocaleString('en-GB')} + equipment £${computed.summary.equipment_cost.toLocaleString('en-GB')} = £${computed.summary.total_cost.toLocaleString('en-GB')}; anchor equipment lines: ${anchorItems.length} (£${anchorEquipment.toLocaleString('en-GB')}, expected £${wantEquipment.toLocaleString('en-GB')}).`))
  const wd = [...(computed.calendar.workdays || [])].sort().join(',')
  const calOk = wd === '0,1,2,3,4' && Math.abs(Number(computed.calendar.hours_per_day) - 8) < 0.01
  checks.push(ck('calendar', 'Uses Mon–Fri 8-hour working calendar and excludes weekends from labour', calOk ? 'pass' : 'partial', calOk ? 'Mon–Fri 8h calendar.' : 'Set workdays to Monday–Friday and hours/day to 8.'))
  const goLive = tasks.find((t: any) => t.id === milestoneId) || tasks.find((t: any) => t.milestone || t.name.toLowerCase().includes('go-live') || t.name.toLowerCase().includes('closure'))
  let predsOk = false
  if (goLive) {
    const preds = goLive.predecessors.map((p: any) => computed.tasks.find((t: any) => t.id === p.id)).filter(Boolean)
    predsOk = preds.some((t: any) => /train|regress|test|handover/.test((t?.name || '').toLowerCase()))
  }
  checks.push(ck('dependencies', 'Has genuine dependencies including testing/regression before go-live', predsOk ? 'pass' : 'partial', predsOk ? 'Go-live depends on testing/regression/handover.' : 'Link go-live after testing, repair, regression and handover.'))
  const unassigned = tasks.filter((t: any) => !t.summary && !t.milestone && !t.assignments.length).map((t: any) => t.name)
  checks.push(ck('resources', 'Every work package has a named resource; resource list reconciles with assignments', unassigned.length ? 'partial' : 'pass', unassigned.length ? `Unassigned: ${unassigned.slice(0, 3).join(', ')}.` : 'Every task has a named resource.'))
  checks.push(ck('budget_deadline', 'Shows budget variance and deadline status honestly', computed.deadline ? 'pass' : 'partial', `Forecast £${computed.summary.total_cost.toLocaleString('en-GB', { minimumFractionDigits: 2 })} vs budget £${computed.summary.budget.toLocaleString('en-GB', { minimumFractionDigits: 2 })} (variance £${computed.summary.variance.toLocaleString('en-GB', { minimumFractionDigits: 2 })}); finish ${computed.summary.finish_date} vs deadline ${computed.deadline || '—'}.`))
  const exports = new Set(state.exports || [])
  const exported = ['gantt', 'resources', 'cost'].filter(k => exports.has(k))
  checks.push(ck('three_outputs', 'Exports separate Gantt, resource list and cost plan PDFs', exported.length === 3 ? 'pass' : exported.length ? 'partial' : 'missing', `Exported: ${exported.join(', ') || 'none yet'}. Use the three print/PDF outputs.`))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, computed_summary: computed.summary, warnings: computed.warnings, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Compare your Gantt, resource list and cost plan with the worked baseline. Reconcile each task, owner, rate and total; show any budget overrun or late finish explicitly.' }
}

// ---------------------------------------------------------------------------
// Rubric-driven evaluation for Atlas practice families (mirrors hm_rubric.py)
// ---------------------------------------------------------------------------
function anyGroup(text: string, group: string[]): boolean {
  const low = (text || '').toLowerCase()
  for (const pattern of group || []) {
    try { if (new RegExp(pattern, 'i').test(low)) return true } catch { if (low.includes(String(pattern).toLowerCase())) return true }
  }
  return false
}

function logicChecks(text: string, logic: any[]): HmCheckResult[] {
  const out: HmCheckResult[] = []
  for (const item of logic || []) {
    const groups: string[][] = item.groups || []
    const hits = groups.filter(g => anyGroup(text, g)).length
    const partialMin = Number(item.partial_min ?? 1)
    if (groups.length && hits === groups.length) out.push(ck(item.id, item.label, 'pass', item.pass_detail || 'Reviewed evidence found in your answer.'))
    else if (hits && hits >= partialMin) out.push(ck(item.id, item.label, 'partial', item.hint || 'Part of this requirement is shown; add the missing detail.'))
    else out.push(ck(item.id, item.label, 'missing', item.hint || 'Add the missing logic for this requirement.'))
  }
  return out
}

function genuineEvidence(entry: any): boolean {
  if (!entry || typeof entry !== 'object') return false
  if (entry.simulated === true || entry.illustrative === true || entry.prefilled === true || entry.batch_prefilled === true) return false
  if (['illustrative', 'simulated', 'demo', 'fixture'].includes(String(entry.source || '').toLowerCase())) return false
  return Boolean(String(entry.stdout || entry.output || '').trim() || ['server', 'offline', 'interactive'].includes(String(entry.source || '')))
}

function typingEvidenceProblem(lesson: HmLesson, evidence: any[]): string {
  if (lesson.family_id !== 'u4-typing') return ''
  for (const ev of evidence || []) {
    if (!ev || typeof ev !== 'object') continue
    const claimsSpeed = Boolean(ev.typing_speed) || Boolean(ev.timed_attempt) || ev.source === 'interactive'
    if (ev.prefilled || ev.batch_prefilled || ev.source === 'batch') {
      if (claimsSpeed || String(ev.stdout || '').includes('0.00 seconds')) {
        const genuineInteractive = (evidence || []).some((x: any) => x && x.source === 'interactive' && x.observed === true && Number(x.input_requests || 0) > 0)
        if (!genuineInteractive) return 'A prefilled batch run cannot count as typing-speed evidence. Run the program interactively and type the answer after the target is shown.'
      }
    }
  }
  return ''
}

export function evaluateFlowchartRubric(lesson: HmLesson, activity: HmActivity, answer: any): HmEvaluation {
  const flow = answer?.flowchart || (answer?.nodes ? answer : {})
  const nodes: any[] = (flow.nodes || []).filter((n: any) => n && n.id)
  const edges: any[] = (flow.edges || []).filter((e: any) => e && e.from && e.to)
  const grading: any = (activity as any).grading || {}
  const checks: HmCheckResult[] = []
  if (!nodes.length) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No flowchart shapes yet.'))
    return { checks, first_error: null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'Compare your chart with the reviewed flowchart.' }
  }
  const label: Record<string, string> = {}; const types: Record<string, string> = {}
  for (const n of nodes) { label[String(n.id)] = String(n.label || ''); types[String(n.id)] = String(n.type || '').toLowerCase() }
  const starts = nodes.filter(n => ['start', 'terminator'].includes(types[String(n.id)]) && label[String(n.id)].toLowerCase().includes('start')).map(n => String(n.id))
  const ends = nodes.filter(n => ['end', 'terminator'].includes(types[String(n.id)]) && label[String(n.id)].toLowerCase().includes('end')).map(n => String(n.id))
  const startIds = starts.length ? starts : nodes.filter(n => ['start', 'terminator'].includes(types[String(n.id)])).slice(0, 1).map(n => String(n.id))
  const endIds = ends.length ? ends : nodes.filter(n => ['end', 'terminator'].includes(types[String(n.id)])).slice(-1).map(n => String(n.id))
  const hasStartEnd = startIds.length > 0 && endIds.length > 0
  checks.push(ck('has_start_end', 'One START and one END oval', hasStartEnd ? 'pass' : 'missing', hasStartEnd ? 'START and END found.' : 'Add a START oval and an END oval.', { nodes: [...startIds, ...endIds] }))
  const validTypes = new Set(['start', 'end', 'input', 'output', 'process', 'decision', 'terminator'])
  const badTypes = nodes.filter(n => !validTypes.has(types[String(n.id)])).map(n => String(n.id))
  const present = new Set(Object.values(types))
  const requiredTypes: string[] = grading.required_types || ['input', 'output', 'process', 'decision']
  if (badTypes.length) checks.push(ck('bcs_symbols', 'Uses BCS symbols correctly', 'partial', `Unknown shape type on: ${badTypes.slice(0, 4).join(', ')}.`, { nodes: badTypes }))
  else if (requiredTypes.every(t => present.has(t)) && hasStartEnd) checks.push(ck('bcs_symbols', 'Uses BCS symbols correctly', 'pass', 'All required BCS shape categories are present.'))
  else checks.push(ck('bcs_symbols', 'Uses BCS symbols correctly', 'partial', `Missing shape category: ${requiredTypes.filter(t => !present.has(t)).join(', ')}.`))
  const outE = new Map<string, any[]>()
  for (const e of edges) { const f = String(e.from); if (!outE.has(f)) outE.set(f, []); outE.get(f)!.push(e) }
  const reach = (startsArr: string[], edgeList: any[]) => {
    const adj = new Map<string, string[]>()
    for (const e of edgeList) { const f = String(e.from), t = String(e.to); if (!adj.has(f)) adj.set(f, []); adj.get(f)!.push(t) }
    const seen = new Set(startsArr); const stack = [...startsArr]
    while (stack.length) { const cur = stack.pop()!; for (const nx of adj.get(cur) || []) if (!seen.has(nx)) { seen.add(nx); stack.push(nx) } }
    return seen
  }
  const dead = nodes.filter(n => !endIds.includes(String(n.id)) && !(outE.get(String(n.id)) || []).length).map(n => String(n.id))
  const endReach = reach(endIds, edges.map(e => ({ from: e.to, to: e.from })))
  const noEnd = nodes.filter(n => !endIds.includes(String(n.id)) && !endReach.has(String(n.id))).map(n => String(n.id))
  const reachable = reach(startIds, edges)
  const unreachable = nodes.filter(n => !reachable.has(String(n.id))).map(n => String(n.id))
  if (!dead.length && !noEnd.length && hasStartEnd) checks.push(ck('dead_ends', 'Every path reaches END with no dead ends', 'pass', 'All shapes have outgoing links and can reach END.'))
  else {
    const msg: string[] = []
    if (dead.length) msg.push(`Dead end at: ${dead.slice(0, 3).join(', ')}`)
    if (noEnd.length) msg.push(`Cannot reach END from: ${noEnd.slice(0, 3).join(', ')}`)
    if (unreachable.length) msg.push(`Not reachable from START: ${unreachable.slice(0, 3).join(', ')}`)
    checks.push(ck('dead_ends', 'Every path reaches END with no dead ends', dead.length ? 'missing' : 'partial', msg.join('; '), { nodes: Array.from(new Set([...dead, ...noEnd, ...unreachable])).slice(0, 6) }))
  }
  const decisions = nodes.filter(n => types[String(n.id)] === 'decision').map(n => String(n.id))
  const unlabeled = decisions.filter(d => { const outs = outE.get(d) || []; return !(outs.length === 2 && outs.every(e => /\b(yes|no|true|false|y|n)\b/i.test(String(e.label || '')))) })
  if (decisions.length && !unlabeled.length) checks.push(ck('labels', 'Every decision has two labelled exits (Yes/No)', 'pass', `${decisions.length} decision(s) have two labelled exits.`))
  else if (!decisions.length) checks.push(ck('labels', 'Every decision has two labelled exits (Yes/No)', 'missing', 'No decision diamonds found.'))
  else checks.push(ck('labels', 'Every decision has two labelled exits (Yes/No)', 'partial', `Check exits/labels on: ${unlabeled.slice(0, 3).join(', ')}.`, { nodes: unlabeled }))
  if (grading.must_cycle) {
    const colour = new Map<string, number>(); const adj = new Map<string, string[]>()
    for (const e of edges) { const f = String(e.from), t = String(e.to); if (!adj.has(f)) adj.set(f, []); adj.get(f)!.push(t) }
    const dfs = (n: string): boolean => { colour.set(n, 1); for (const nx of adj.get(n) || []) { if (colour.get(nx) === 1) return true; if (!colour.get(nx) && dfs(nx)) return true } colour.set(n, 2); return false }
    let hasCycle = false
    for (const n of Array.from(adj.keys())) if (!colour.get(n) && dfs(n)) { hasCycle = true; break }
    if (!hasCycle) checks.push(ck('loop', 'Contains the loop that repeats as required', 'missing', 'No return arrow or loop was found in the chart.'))
  }
  const allText = nodes.map(n => label[String(n.id)]).join('\n') + '\n' + edges.map(e => String(e.label || '')).join('\n')
  checks.push(...logicChecks(allText, grading.logic || []))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail, evidence: first.evidence } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'Compare your chart with the reviewed flowchart.' }
}

export function evaluatePseudocodeRubric(lesson: HmLesson, activity: HmActivity, answer: any): HmEvaluation {
  const raw = answer?.pseudocode ?? answer
  const lines: string[] = Array.isArray(raw) ? raw.map((x: any) => String(typeof x === 'object' ? x.text : x)) : String(raw || '').split('\n')
  const text = lines.join('\n')
  const grading: any = (activity as any).grading || {}
  const checks: HmCheckResult[] = []
  if (!text.trim()) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No pseudocode yet.'))
    return { checks, first_error: { id: 'empty', label: 'Write pseudocode', detail: 'The editor is empty.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'Use the worked pseudocode as a model and write your own.' }
  }
  const indented = lines.filter(l => /^[ \t]+\S/.test(l)).length
  const minIndent = Number(grading.min_indented_lines ?? 3)
  checks.push(ck('indentation', 'Blocks are consistently indented', indented >= minIndent ? 'pass' : indented > 0 ? 'partial' : 'missing', indented >= minIndent ? `${indented} indented lines show hierarchy.` : 'Indent lines inside loops and IF blocks.'))
  if (grading.requires_loop) {
    const hasLoop = /\b(repeat|while|for|do)\b/i.test(text)
    checks.push(ck('loop', 'Uses iteration to repeat work', hasLoop ? 'pass' : 'missing', hasLoop ? 'Loop keywords found.' : 'Add a loop (WHILE/REPEAT/FOR) for the repeated process.'))
  }
  checks.push(...logicChecks(text, grading.logic || []))
  const order = new Map((activity.checks || []).map((c, i) => [c.id, i]))
  checks.sort((a, b) => (order.get(a.id) ?? 999) - (order.get(b.id) ?? 999))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'The worked pseudocode shows the required sequence, selection, iteration and outputs.' }
}

export function evaluateTestplanRubric(lesson: HmLesson, activity: HmActivity, answer: any, state: any): HmEvaluation {
  const rows: any[] = Array.isArray(answer?.rows) ? answer.rows.filter((r: any) => r && typeof r === 'object') : Array.isArray(answer) ? answer : []
  const grading: any = (activity as any).grading || {}
  const checks: HmCheckResult[] = []
  if (!rows.length) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'No test rows yet.'))
    return { checks, first_error: { id: 'empty', label: 'Add test rows', detail: 'The test plan is empty.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'Start with normal, abnormal and boundary tests.' }
  }
  const rowText = (r: any) => ['purpose', 'data', 'expected', 'actual', 'comments', 'type', 'test_type'].map(k => String(r[k] || '')).join(' ').toLowerCase()
  const allText = rows.map(rowText).join(' ')
  const allData = rows.map(r => String(r.data || '')).join(' ')
  const normal = rows.filter(r => rowText(r).includes('normal')).length
  const abnormalWords = grading.abnormal_words || ['abc', 'non-numeric', 'decimal', 'blank', 'invalid', 'digit', 'reject', 'over', 'declined', 'not collected', 'text']
  const extremeWords = grading.extreme_words || ['minimum', 'maximum', 'boundary', 'exact', 'threshold', 'last', 'limit']
  const abnormal = rows.filter(r => rowText(r).includes('abnormal') || hasAny(rowText(r), abnormalWords)).length
  const extreme = rows.filter(r => rowText(r).includes('extreme') || rowText(r).includes('boundary') || hasAny(rowText(r), extremeWords)).length
  const need = Number(grading.min_rows || 6); const req = grading.required_types || { normal: 1, abnormal: 2, extreme: 2 }
  const coverageOk = rows.length >= need && normal >= (req.normal ?? 1) && abnormal >= (req.abnormal ?? 2) && extreme >= (req.extreme ?? 2)
  checks.push(ck('coverage', 'Includes normal, abnormal and extreme data', coverageOk ? 'pass' : rows.length >= Math.max(3, need - 2) && normal + abnormal + extreme >= 3 ? 'partial' : 'missing', `${rows.length} rows: ${normal} normal, ${abnormal} abnormal, ${extreme} extreme.`))
  const boundaries: string[] = (grading.boundary_values || []).map(String)
  if (boundaries.length) {
    const hits = boundaries.filter(v => new RegExp(`(?<![\\d.])${v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\d.])`).test(allData))
    checks.push(ck('boundaries', 'Covers the boundary values', hits.length >= boundaries.length ? 'pass' : hits.length >= Math.max(1, Math.floor(boundaries.length / 2)) ? 'partial' : 'missing', hits.length >= boundaries.length ? `Boundary values found: ${hits.join(', ')}.` : `Include all boundary values: ${boundaries.join(', ')}. Found: ${hits.join(', ') || 'none'}.`))
  }
  const generic = rows.filter(r => { const exp = String(r.expected || '').trim(); return exp.length < 12 || /^(works?|pass(es)?|ok|correct|as expected|fine)[.! ]*$/i.test(exp) })
  const specific = rows.length - generic.length
  checks.push(ck('specific_expected', "Expected results are specific, not generic 'works'", specific >= Math.max(1, rows.length - 1) ? 'pass' : specific ? 'partial' : 'missing', `${specific} of ${rows.length} expected results are specific.`))
  checks.push(...logicChecks(allText, grading.logic || []))
  const actualFilled = rows.some(r => String(r.actual || '').trim())
  const evidence = (state.run_evidence || []).filter(genuineEvidence)
  checks.push(ck('evidence_integrity', 'Actual results only come from real runs; no invented evidence', actualFilled && !evidence.length ? 'partial' : 'pass', actualFilled && !evidence.length ? 'Actual results are filled in but no saved run is attached. Run the program and attach genuine output; never invent evidence.' : 'Expected and actual results are separate; no fabricated evidence detected.'))
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'The worked plan includes normal, abnormal and extreme data with specific expected results. Actual Result must come from real runs.' }
}

function sectionText(data: any, keys?: string[]): string {
  if (!keys) {
    if (data && typeof data === 'object') return Object.values(data).map(leafText).join(' ')
    return leafText(data)
  }
  if (data && typeof data === 'object') return keys.map(k => (data[k] ? leafText(data[k]) : '')).filter(Boolean).join(' ')
  return leafText(data)
}

export function evaluateWritingRubric(lesson: HmLesson, activity: HmActivity, answer: any): HmEvaluation {
  const grading: any = (activity as any).grading || {}
  const text = answer && typeof answer === 'object' ? leafText(answer) : String(answer || '')
  const checks: HmCheckResult[] = []
  if (!text.trim()) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'Nothing written yet.'))
    return { checks, first_error: { id: 'empty', label: 'Start writing', detail: 'Use the worked structure and write your own answer.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'See the worked example and the step-by-step guidance.' }
  }
  for (const part of grading.parts || []) {
    const src = sectionText(answer, part.source_keys)
    const source = src.trim() ? src : text
    const groups: string[][] = part.groups || []
    const hits = groups.filter(g => anyGroup(source, g)).length
    const passMin = Number(part.pass_min ?? groups.length)
    const partialMin = Number(part.partial_min ?? 1)
    let status: HmCheckResult['status'] = groups.length && hits >= passMin && hits > 0 ? 'pass' : hits && hits >= partialMin ? 'partial' : 'missing'
    let detail = status === 'pass' ? (part.pass_detail || 'Evidence found.') : (part.hint || 'Add specific evidence for this part.')
    if (status === 'pass' && Array.isArray(part.forbid) && part.forbid.some((g: string[]) => anyGroup(source, g))) {
      status = 'partial'; detail = part.forbid_detail || part.hint || 'Remove the unsupported claim.'
    }
    checks.push(ck(part.id, part.label, status, detail))
  }
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: grading.comparison || 'Compare your writing against the worked answer section by section. Writing feedback is a checklist; where a check cannot judge validity, the result stays unassessed and no mark is invented.' }
}

function evaluateWriting(lesson: HmLesson, activity: HmActivity, answer: any, tool: string): HmEvaluation {
  let data: any = answer; let text = ''
  if (answer && typeof answer === 'object') {
    data = answer
    text = leafText(answer)
  } else text = String(answer || '')
  const low = text.toLowerCase(); const checks: HmCheckResult[] = []
  if (!text.trim()) {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, 'missing', 'Nothing written yet.'))
    return { checks, first_error: { id: 'empty', label: 'Start writing', detail: 'Use the worked structure and write your own answer.' }, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'See the worked example and the step-by-step guidance.' }
  }
  if (tool === 'evaluation') {
    const count = (re: RegExp) => (low.match(re) || []).length
    const defs: [string, string, boolean, boolean, string][] = [
      ['requirements', 'Evaluates each requirement with evidence and judgement', count(/\b(requirement|brief|scenario|meets?|validat|output|timer|accuracy|generate)\b/g) >= 3, count(/\b(requirement|brief|scenario|meets?)\b/g) >= 1, 'Cover requirements with specific evidence, not just a feature list.'],
      ['quality', 'Judges quality/performance with technical vocabulary', count(/\b(efficien|performance|readab|maintain|robust|complexity|function|helper|test|memory|speed)\b/g) >= 2, count(/\b(quality|performance|good|works)\b/g) >= 1, 'Use technical vocabulary to judge efficiency, robustness and readability.'],
      ['conventions', 'Justifies coding convention choices', count(/\b(naming|convention|snake_case|camelcase|comment|docstring|constant|indent|pep 8|style)\b/g) >= 2, count(/\b(naming|comment|style|indent)\b/g) >= 1, 'Name a convention and justify why it helps maintainability.'],
      ['changes', 'Justifies real changes made during development with retest evidence', count(/\b(changed?|fix(ed)?|debug|test(ed)?|retest|during development|initial|originally|error|bug)\b/g) >= 3, count(/\b(change|fix|test|bug|error)\b/g) >= 1, 'Explain a real change, its cause and the retest.'],
      ['limitations', 'Identifies a genuine limitation and improvement', count(/\b(limitation|improv|next time|could be|would extend|drawback|weakness|not yet|missing)\b/g) >= 1, false, 'State a real limitation and what you would change next.'],
      ['evidence_integrity', 'Claims are supported by real evidence or clearly labelled illustration', count(/\b(for example|for instance|evidence|observed|test \d+|shows?|because|therefore|output|result)\b/g) >= 2, true, 'Support each judgement with a code line or real run result; label illustrations.'],
    ]
    for (const [id, label, ok, partial, detail] of defs) checks.push(ck(id, label, ok ? 'pass' : partial ? 'partial' : 'missing', ok ? 'Evidence found.' : detail))
  } else if (tool === 'pid') {
    const sections = data?.sections && typeof data.sections === 'object' ? data.sections : data || {}
    const secText = (...keys: string[]) => keys.map(k => leafText(sections[k])).join(' ')
    const objTxt = secText('objectives', 'smart_objectives')
    const objOk = (objTxt.match(/\b\d+\b/g) || []).length >= 2 && hasAny(objTxt, ['2023', 'jan', 'feb', 'mar', 'week', 'day', 'month', 'date', 'deadline']) && hasAny(objTxt, ['%', 'budget', 'within', 'complete', 'reduce', 'install', 'deploy'])
    const business = secText('business_case', 'business')
    const bizOk = business.length > 30 && hasAny(business, ['40%', 'utility', 'safer', 'sustainability', 'efficiency', 'greener'])
    const scopeTxt = secText('scope', 'aims', 'in_scope')
    const scopeOk = scopeTxt.length > 40 && hasAny(scopeTxt, ['server', 'network', 'app', 'sensor', 'camera', 'hub', 'lighting', 'waste', 'traffic', 'co2'])
    const consTxt = secText('assumptions', 'constraints', 'assumptions_constraints')
    const consOk = consTxt.length > 40 && hasAny(consTxt, ['90,000', '£90', '27 march', '9 january', '8 hour', 'five days', 'fault'])
    const riskTxt = secText('risks', 'risk_management')
    const riskOk = riskTxt.length > 40 && hasAny(riskTxt, ['cabling', 'absence', 'security', 'fault', 'delivery', 'engineer']) && hasAny(riskTxt, ['contingency', 'mitigat', 'reassign', 'cross-train', 'rollback', 'recover'])
    const stakeTxt = secText('stakeholders', 'communication', 'communication_plan')
    const stakeOk = stakeTxt.length > 30 && hasAny(stakeTxt, ['imran', 'sponsor', 'team', 'subcontractor', 'weekly', 'meeting', 'email'])
    const delivTxt = secText('deliverables')
    const delivOk = delivTxt.length > 25 && hasAny(delivTxt, ['server', 'network', 'app', 'hub', 'camera', 'lighting', 'sensor', 'bin'])
    const qualityTxt = secText('quality', 'quality_management', 'team_structure', 'management')
    const qualityOk = qualityTxt.length > 20 && hasAny(qualityTxt, ['test', 'review', 'acceptance', 'gate', 'sign-off', 'check'])
    const defs: [string, string, boolean, boolean, string][] = [
      ['business_case', 'Keeps the pre-populated business case intact', bizOk, business.length > 10, 'Preserve the seven benefit bullets from the template (40% utility saving, safer communities, etc.).'],
      ['objectives', 'Includes SMART objectives with measure, date and relevance', objOk, objTxt.length > 25, 'Add a measurable target, a number/percentage and a date; avoid generic reduce costs.'],
      ['scope', 'Scope matches the smart-town brief and states boundaries', scopeOk, scopeTxt.length > 20, 'Name the server, network, app, sensors/cameras, hub and monitoring functions.'],
      ['constraints', 'Constraints and assumptions are specific and sourced', consOk, consTxt.length > 20, 'Use the paper’s £90,000 budget, 9 Jan start, 27 Mar deadline, 5×8-hour week and fault assumptions.'],
      ['risks', 'Risks are scenario-specific, scored consistently and have actionable contingencies', riskOk, riskTxt.length > 20, 'Include specific risks (cabling, engineer absence, security, faults) with probability/impact and contingency.'],
      ['stakeholders', 'Stakeholders, communication plan, deliverables and team structure are complete', stakeOk && delivOk, stakeOk || delivOk, 'Include Imran Hussain, the team, subcontractors and users; add communication frequency/type/purpose and deliverables.'],
      ['quality', 'Quality management and control are addressed', qualityOk, qualityTxt.length > 8, 'Add quality gates, owners and acceptance evidence.'],
    ]
    for (const [id, label, ok, partial, detail] of defs) checks.push(ck(id, label, ok ? 'pass' : partial ? 'partial' : 'missing', ok ? 'Evidence found.' : detail))
  } else if (tool === 'checkpoint') {
    const pick = (v: any) => (v ? leafText(v) : text)
    const issuesTxt = pick(data?.issues_log || data?.issues || data?.issues_section).toLowerCase()
    const completedTxt = pick(data?.products || data?.completed_work || data?.summary)
    const qualityTxt = pick(data?.quality || data?.quality_section)
    const lessonsTxt = pick(data?.lessons || data?.lessons_learned)
    const facts = lesson.facts; const issues = facts.part_b_issues
    checks.push(ck('completed_work', 'Summarises work completed by the project team', hasAny(completedTxt, ['server', 'network', 'app', 'hub', 'test', 'installed', 'completed']) && completedTxt.length > 40 ? 'pass' : completedTxt.length > 15 ? 'partial' : 'missing', 'Summary of completed products found.'))
    const issueHits = [['cabling', 'four', String(issues.cabling_delay_days)], ['absence', 'ill', 'kia', 'senior software'], ['security', 'shutdown', 'shut down', 'scripts', String(issues.security_delay_days)]].filter(g => hasAny(issuesTxt, g)).length
    checks.push(ck('issues', 'Issues log includes cabling delay, Senior Software Engineer absence and post-go-live security incident', issueHits >= 3 ? 'pass' : issueHits ? 'partial' : 'missing', issueHits >= 3 ? 'All three Part B issues logged.' : `Only ${issueHits} of 3 Part B issues found in the issues log.`))
    const rolesOk = hasAny(issuesTxt, ['kia', 'senior software']) && !/senior software[^.]{0,60}(server|network engineer)/.test(issuesTxt) && !(issuesTxt.includes('sophia') && issuesTxt.includes('absent') && !issuesTxt.includes('kia'))
    checks.push(ck('roles', 'Distinguishes Senior Software Engineer (Kia Hails) from Senior Network Engineer (Sophia Hurrell)', rolesOk ? 'pass' : hasAny(issuesTxt, ['senior software', 'kia']) ? 'partial' : 'missing', rolesOk ? 'Roles distinguished.' : 'Name Kia Hails (Senior Software Engineer, absent) separately from Sophia Hurrell (Senior Network Engineer).'))
    const overlapOk = hasAny(issuesTxt + ' ' + text, ['overlap', 'not simply add', 'cannot add', 'dependencies', 'calendar', 'different tasks'])
    checks.push(ck('overlap', 'Recognises delays may overlap and should not simply be added', overlapOk ? 'pass' : hasAny(issuesTxt, ['delay', 'week', 'day']) ? 'partial' : 'missing', overlapOk ? 'Overlap/dependency considered.' : 'Explain that the delays affect different work and may overlap; do not simply add 4 + absence + 8 days.'))
    checks.push(ck('quality', 'Reports quality/tolerance status and completed testing', hasAny(qualityTxt, ['test', 'regression', 'tolerance', 'quality', 'sign-off', 'variance']) ? 'pass' : low.includes('quality') ? 'partial' : 'missing', 'Quality/tolerance status found.'))
    const lOk = hasAny(lessonsTxt, ['future', 'next project', 'cross-train', 'cross train', 'early', 'security', 'document', 'transfer', 'lesson']) && lessonsTxt.length > 60
    checks.push(ck('lessons', 'Lessons are transferable (cause → impact → future practice), not an evaluation', lOk ? 'pass' : low.includes('lesson') ? 'partial' : 'missing', lOk ? 'Transferable lessons found.' : 'Write cause → impact → what future projects should do differently; do not write an evaluation.'))
    const invented = /\b(completed on|finished on|new finish date is|final cost is)\b/i.test(text) && !hasAny(text, ['assumption', 'assumed', 'estimate', 'illustrative', 'forecast', 'plan'])
    checks.push(ck('no_invented', 'No invented completion date or completion evidence', invented ? 'partial' : 'pass', invented ? 'Label modelled dates as assumptions; Part B does not give enough progress data for a precise new finish date.' : 'No invented completion date detected.'))
  } else if (tool === 'email') {
    const bodyTxt = fmt(data?.body || data?.text || data?.email || '') + ' ' + text
    const lowBody = bodyTxt.toLowerCase()
    const recipientOk = hasAny(lowBody, ['imran hussain', 'imran']) && hasAny(lowBody, ['subject', 'dear', 'smart town', 'phase 1'])
    checks.push(ck('recipient', 'Addressed to Imran Hussain from the project manager with a clear subject', recipientOk ? 'pass' : lowBody.includes('imran') ? 'partial' : 'missing', recipientOk ? 'Audience and subject/purpose present.' : 'Address Imran Hussain and include a clear subject/opening.'))
    const costOk = hasAny(lowBody, ['final cost', 'forecast', 'budget']) && hasAny(lowBody, ['over', 'under', 'variance', '£', '90,000', '95,000', '92,000'])
    checks.push(ck('cost', 'States final cost, budget and justified variance', costOk ? 'pass' : lowBody.includes('cost') ? 'partial' : 'missing', costOk ? 'Cost position found.' : 'State final cost, allocated budget and the over/underspend with causes.'))
    const criteriaOk = hasAny(lowBody, ['success criteria', '40%', 'utility', 'efficiency', 'environment', 'safer', 'sustainability']) && hasAny(lowBody, ['evidence', 'measured', 'reported', 'baseline', 'performance', 'not yet'])
    checks.push(ck('criteria', 'Evaluates performance against success criteria with evidence', criteriaOk ? 'pass' : hasAny(lowBody, ['40%', 'criteria']) ? 'partial' : 'missing', criteriaOk ? 'Success criteria evaluated with evidence/limitations.' : 'Evaluate each criterion with paper-supported evidence; do not claim the 40% saving is proven.'))
    const lifecycleHits = ['initiation', 'planning', 'execution', 'monitoring', 'closure', 'lifecycle'].filter(w => lowBody.includes(w)).length
    checks.push(ck('lifecycle', 'Evaluates project management across the lifecycle stages', lifecycleHits >= 3 ? 'pass' : lowBody.includes('lifecycle') ? 'partial' : 'missing', lifecycleHits >= 3 ? 'Lifecycle stages evaluated.' : 'Evaluate initiation, planning, execution, monitoring/control and closure.'))
    const lessonsOk = hasAny(lowBody, ['lessons learned', 'lesson']) && hasAny(lowBody, ['future', 'next phase', 'recommend', 'cross-train', 'security', 'delivery']) && hasAny(lowBody, ['success', 'went well', 'worked well', 'achieved'])
    checks.push(ck('lessons', 'Summarises transferable lessons including successes and issues', lessonsOk ? 'pass' : lowBody.includes('lesson') ? 'partial' : 'missing', lessonsOk ? 'Lessons include successes and issues.' : 'Include both successes and issues, with transferable actions.'))
    const unmeasured = /(achieved|proven|met)\s+(a\s+)?(verified\s+)?40%/.test(lowBody) || /40%.{0,30}(saving).{0,30}(was achieved|is proven|has been met)/.test(lowBody)
    checks.push(ck('evidence', 'Does not claim unmeasured benefits are proven', unmeasured ? 'partial' : 'pass', unmeasured ? 'The paper does not provide a measured 40% saving; mark it as requiring baseline measurement.' : 'No unsupported benefit claim detected.'))
    const recOk = hasAny(lowBody, ['recommend', 'next step', 'approve', 'we will', 'propose']) && bodyTxt.length > 120
    checks.push(ck('recommendations', 'Gives clear, justified next steps', recOk ? 'pass' : 'partial', recOk ? 'Recommendations found.' : 'End with clear, justified next steps for the sponsor.'))
  } else {
    for (const c of activity.checks || []) checks.push(ck(c.id, c.label, text.trim().length > 20 ? 'partial' : 'missing', 'Writing recorded; compare against the worked structure.'))
  }
  const first = checks.find(c => c.status === 'missing' || c.status === 'partial')
  return { checks, first_error: first ? { id: first.id, label: first.label, detail: first.detail } : null, estimate: estimateFromBands(lesson, activity, checks), worked_comparison: 'Compare your writing against the worked answer section by section. Writing feedback is a checklist; where a check cannot judge validity, the result stays unassessed and no mark is invented.' }
}

export function evaluateActivityOffline(lesson: HmLesson, activity: HmActivity, state: any, mode: HmMode): HmEvaluation {
  const answers = state.answers && typeof state.answers === 'object' ? state.answers : {}
  const answer = answers[activity.id] ?? state[activity.id]
  let ev: HmEvaluation
  const gkind = (activity as any).grading?.kind
  if (gkind === 'flowchart') ev = evaluateFlowchartRubric(lesson, activity, answer || {})
  else if (gkind === 'pseudocode') ev = evaluatePseudocodeRubric(lesson, activity, answer || {})
  else if (gkind === 'testplan') ev = evaluateTestplanRubric(lesson, activity, answer || {}, state)
  else if (gkind === 'writing') ev = evaluateWritingRubric(lesson, activity, answer)
  else switch (activity.tool) {
    case 'flowchart': ev = evaluateFlowchart(lesson, activity, answer || {}); break
    case 'pseudocode': ev = evaluatePseudocode(lesson, activity, answer || {}); break
    case 'testplan': ev = evaluateTestplan(lesson, activity, answer || {}, state); break
    case 'python': ev = evaluatePython(lesson, activity, answer || {}, state); break
    case 'gantt': ev = evaluateGantt(lesson, activity, answer || {}, state); break
    default: ev = evaluateWriting(lesson, activity, answer, activity.tool)
  }
  const checks = ev.checks || []
  const passed = checks.filter(c => c.status === 'pass').length
  const partial = checks.filter(c => c.status === 'partial').length
  const missing = checks.filter(c => c.status === 'missing').length
  return {
    ...ev,
    activity_id: activity.id, title: activity.title, marks_available: activity.marks, mode,
    passed, partial, missing, total_checks: checks.length,
    status: checks.length && missing === 0 && partial === 0 ? 'complete' : checks.length ? 'needs_work' : 'empty',
    official_marks: { max: activity.marks, awarded: null, note: `Atlas does not award or record official marks. This activity is worth ${activity.marks} marks on the paper.` },
    assessment_note: activity.assessment_note || '',
    examiner_evidence: activity.examiner_evidence || [],
    mark_bands: activity.mark_bands || [],
    next_steps: checks.filter(c => c.status === 'missing' || c.status === 'partial').map(c => c.detail).slice(0, 5),
    feedback_kind: 'atlas_practice_feedback', fabricated_official_marks: false,
    estimate: mode === 'watch' ? { ...(ev.estimate || {}), available: false, label: 'Watch mode — no estimate', reason: 'Watching a demonstration never creates an attempt or estimate.' } : ev.estimate,
  }
}

export function evaluateSubmissionOffline(lesson: HmLesson, state: any, mode: HmMode, scope: 'full' | 'focused', activityId: string): HmSubmissionResult {
  const acts = scope === 'focused' ? lesson.activities.filter(a => a.id === activityId) : lesson.activities
  const results = acts.map(a => evaluateActivityOffline(lesson, a, state, mode))
  const totalChecks = results.reduce((s, r) => s + (r.total_checks || 0), 0)
  const passed = results.reduce((s, r) => s + (r.passed || 0), 0)
  const partial = results.reduce((s, r) => s + (r.partial || 0), 0)
  const missing = results.reduce((s, r) => s + (r.missing || 0), 0)
  const estimates = results.map(r => r.estimate).filter((e: any) => e?.available)
  let overall: any = { available: false, kind: 'not_an_official_mark', note: 'No overall official mark or grade is produced. Activity estimates are Atlas practice feedback only.' }
  if (estimates.length && lesson.source_kind === 'original' && lesson.unit_id === 'unit4') {
    const min = estimates.reduce((s: number, e: any) => s + Number(e.min || 0), 0)
    const max = estimates.reduce((s: number, e: any) => s + Number(e.max || 0), 0)
    overall = { available: true, kind: 'atlas_practice_estimate_range', min, max, label: `Atlas practice estimate range ${min}–${max} / ${acts.reduce((s, a) => s + a.marks, 0)}`, note: 'Sum of activity-level Atlas practice estimates from deterministic checks against published descriptors. Not an official mark, not recorded in Grades and not a prediction.', activities: estimates.map((e: any, i: number) => ({ activity_id: results[i].activity_id, title: results[i].title, min: e.min, max: e.max, label: e.label, band: e.band })) }
  } else if (lesson.unit_id === 'unit3') {
    overall = { available: false, kind: 'unassessed_no_matched_scheme', note: 'No matched January 2023 mark scheme is available. Verified checklist feedback is shown; no mark or band estimate is invented.' }
  }
  const complete = totalChecks > 0 && missing === 0 && partial === 0
  const hintsUsed = Number(state.hints_used || 0)
  const assisted = mode === 'guided' || hintsUsed > 0
  const independentPass = mode === 'exam' && hintsUsed === 0 && complete
  return {
    kind: 'atlas_practice_feedback', mode, scope, activity_id: scope === 'focused' ? activityId : '', lesson_id: lesson.id, lesson_version: lesson.lesson_version, generated_at: new Date().toISOString(),
    activities: results,
    summary: { activities: results.length, checks_total: totalChecks, passed, partial, missing, complete, headline: complete ? 'All reviewed checks passed.' : `${passed}/${totalChecks} checks passed${partial ? `, ${partial} partial` : ''}${missing ? `, ${missing} to fix` : ''}.` },
    overall_estimate: overall,
    official_marks: { awarded: null, recorded_grade_changed: false, note: 'Atlas never changes recorded grades or official marks from HoldMyHand practice.' },
    evidence_boundary: 'Feedback compares your saved work with reviewed lesson checks. Free-form writing checks are structural checklists, not a substitute for examiner judgement. No examiner feedback, official marks or test results are fabricated.',
    mastery: { independent: independentPass, assisted, label: independentPass ? 'Independently demonstrated' : assisted ? 'Solved with help' : 'Attempted — not yet independent', note: 'Independent mastery is awarded only for an Exam attempt that passes every reviewed check without hints. Guided work is recorded as assisted.', transfer_required: assisted || !independentPass },
    offline_generated: true,
  }
}
