/* DeepSeek contract tests — run with: node --test tests/hm-contract.test.ts (Node 24 native TS). */
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  traceFlowchart, simulatePseudocodeTrace, firstDivergence, compareTraces, runTraceScript,
} from '../src/holdmyhand/flowTrace.ts'
import {
  RETRY_FLOW, RETRY_PSEUDOCODE, RETRY_EXAMPLE, RETRY_WAIT_4_4, RETRY_UPPER_16_16_15,
} from '../src/holdmyhand/fixtures/retryExample.ts'

const BASE = { firstName: 'Ada', lastName: 'Lovelace', attempt: 'ABXDY', target: 'ABCDE' }
/** Running correct count after each comparison position (1, 2, 2, 3, 3 for ABXDY vs ABCDE). */
function runningCorrect(events: { semantic?: string; vars: Record<string, any> }[]): number[] {
  const out: number[] = []
  for (let i = 0; i < events.length; i++) {
    if (events[i].semantic !== 'compare') continue
    const next = events[i + 1]
    out.push(next && next.semantic === 'inc_correct' ? Number(next.vars.correct) : Number(events[i].vars.correct))
  }
  return out
}
const flowTrace = (counts: (string | number)[], extra: Record<string, any> = {}) =>
  traceFlowchart(RETRY_FLOW, { ...BASE, counts, ...extra })
const pseudoTrace = (counts: (string | number)[], extra: Record<string, any> = {}) =>
  simulatePseudocodeTrace({ min: 5, max: 15, counts, attempt: 'ABXDY', target: 'ABCDE', ...extra })

test('retry example: count 4 then 5, target ABCDE, attempt ABXDY', () => {
  const flow = flowTrace(['4', '5'])
  assert.equal(flow.halted, true)
  assert.equal(flow.error, undefined)
  assert.equal(flow.waiting, undefined)
  assert.deepEqual(flow.outputs, [...RETRY_EXAMPLE.expected.flowchartOutputs])
  assert.equal(flow.outputs[1], 'ABCDE', 'target value is displayed, not the word target')
  assert.ok(!flow.outputs.join(' ').toLowerCase().includes('output target'))
  const running = runningCorrect(flow.events)
  assert.deepEqual(running, [...RETRY_EXAMPLE.expected.correctRunning])
  // Both error types are shown: first count is rejected by range, names are kept.
  const errors = flow.events.filter(e => e.semantic === 'error_output')
  assert.equal(errors.length, 1)
  assert.match(errors[0].note, /Enter 5 to 15/)
  assert.equal(flow.events.filter(e => e.semantic === 'input_count').length, 2)
  assert.equal(flow.events.filter(e => e.semantic === 'input_first').length, 1)
  assert.equal(flow.variables.firstName, 'Ada')
  assert.equal(flow.variables.lastName, 'Lovelace')
  assert.equal(flow.variables.correct, 3)
  assert.equal(flow.variables.position, 6)

  const pseudo = pseudoTrace(['4', '5'])
  assert.equal(pseudo.halted, true)
  assert.equal(pseudo.error, undefined)
  assert.deepEqual(pseudo.outputs, [...RETRY_EXAMPLE.expected.pseudocodeOutputs])
  assert.deepEqual(runningCorrect(pseudo.events), [1, 2, 2, 3, 3])
  assert.equal(pseudo.variables.correct, 3)

  // Default trace agrees at every meaningful checkpoint and observed output.
  assert.equal(firstDivergence(flow.semantic, pseudo.semantic), null)
  assert.equal(compareTraces(flow, pseudo), null)
})

test('4 then 4 waits at the count prompt for a third input and resumes', () => {
  const flow = flowTrace(['4', '4'])
  assert.equal(flow.halted, false)
  assert.equal(flow.error, undefined)
  assert.ok(flow.waiting)
  assert.equal(flow.waiting!.nodeId, 'count')
  assert.equal(flow.waiting!.index, 2)
  assert.equal(flow.variables.numChars, 4)
  assert.equal(flow.events.filter(e => e.semantic === 'input_count').length, 2)
  assert.equal(flow.outputs.length, 2)
  assert.ok(flow.outputs.every(o => /^Error:/.test(o)))

  const pseudo = pseudoTrace(['4', '4'])
  assert.equal(pseudo.halted, false)
  assert.equal(pseudo.error, undefined)
  assert.ok(pseudo.waiting)
  assert.equal(pseudo.waiting!.line, 'p_input_count_2')
  assert.equal(pseudo.waiting!.index, 2)
  assert.equal(pseudo.events.filter(e => e.semantic === 'input_count').length, 2)
  assert.equal(firstDivergence(flow.semantic, pseudo.semantic), null)

  // Resuming with the third value consumes it once and succeeds.
  const resumedFlow = flowTrace(['4', '4', '5'])
  assert.equal(resumedFlow.halted, true)
  assert.equal(resumedFlow.events.filter(e => e.semantic === 'input_count').length, 3)
  assert.equal(resumedFlow.variables.correct, 3)
  const resumedPseudo = pseudoTrace(['4', '4', '5'])
  assert.equal(resumedPseudo.halted, true)
  assert.equal(compareTraces(resumedFlow, resumedPseudo), null)
})

test('16 then 16 waits, 16 then 16 then 15 accepts the upper boundary', () => {
  const wait = flowTrace(['16', '16'])
  assert.equal(wait.waiting?.nodeId, 'count')
  assert.equal(wait.error, undefined)
  assert.equal(pseudoTrace(['16', '16']).waiting?.line, 'p_input_count_2')
  const okFlow = traceFlowchart(RETRY_FLOW, { ...BASE, ...RETRY_UPPER_16_16_15.inputs, counts: ['16', '16', '15'] })
  const okPseudo = simulatePseudocodeTrace({ min: 5, max: 15, counts: ['16', '16', '15'], attempt: 'ABCDEFGHIJKLMNO', target: 'ABCDEFGHIJKLMNO' })
  assert.equal(okFlow.halted, true)
  assert.equal(okPseudo.halted, true)
  assert.equal(okFlow.variables.correct, 15)
  assert.equal(okPseudo.variables.correct, 15)
  assert.equal(okFlow.events.filter(e => e.semantic === 'error_output').length, 2)
  assert.equal(compareTraces(okFlow, okPseudo), null)
})

test('boundary and invalid counts are consumed once and never invented', () => {
  for (const [raw, valid, label] of [
    ['', false, 'blank'], ['abc', false, 'letters'], ['5.5', false, 'fraction'],
    ['4', false, 'below'], ['5', true, 'minimum'], ['6', true, 'interior'],
    ['14', true, 'interior'], ['15', true, 'maximum'], ['16', false, 'above'],
  ] as [string, boolean, string][]) {
    const counts = valid ? [raw] : [raw, '5']
    const flow = flowTrace(counts)
    const pseudo = pseudoTrace(counts)
    assert.equal(flow.halted, true, `flow ${label}`)
    assert.equal(pseudo.halted, true, `pseudo ${label}`)
    const firstDecision = flow.events.find(e => e.semantic === 'check_number' || e.semantic === 'check_range')
    assert.ok(firstDecision, `decision recorded for ${label}`)
    if (label === 'blank' || label === 'letters' || label === 'fraction') {
      const numEvent = flow.events.find(e => e.semantic === 'check_number')
      assert.equal(numEvent?.vars.numCharsRaw, raw)
      assert.ok(Number.isNaN(numEvent?.vars.numChars), `flow ${label} is not a number`)
      assert.equal(flow.events.filter(e => e.semantic === 'check_number')[0].note.includes('No'), true, `flow rejects ${label}`)
      assert.equal(pseudo.events.filter(e => e.semantic === 'check_number')[0].note.startsWith('No'), true, `pseudo rejects ${label}`)
    }
    if (label === 'below' || label === 'above') {
      assert.equal(flow.events.filter(e => e.semantic === 'error_output').length, 1)
      assert.equal(pseudo.events.filter(e => e.semantic === 'error_output').length, 1)
    }
    assert.equal(compareTraces(flow, pseudo), null, `agreement for ${label}`)
  }
  // A single invalid value never magically recovers: it waits for another value.
  const stuck = flowTrace(['abc'])
  assert.equal(stuck.halted, false)
  assert.equal(stuck.waiting?.nodeId, 'count')
  assert.equal(stuck.error, undefined)
  assert.equal(pseudoTrace(['abc']).waiting?.line, 'p_input_count_2')
})

test('blank attempt is consumed as a real value; missing attempt waits', () => {
  const blank = traceFlowchart(RETRY_FLOW, { ...BASE, counts: ['5'], attempt: '' })
  assert.equal(blank.halted, true)
  assert.equal(blank.variables.attempt, '')
  assert.equal(blank.variables.correct, 0)
  const missing = traceFlowchart(RETRY_FLOW, { firstName: 'Ada', lastName: 'Lovelace', counts: ['5'], target: 'ABCDE' })
  assert.equal(missing.halted, false)
  assert.equal(missing.waiting?.nodeId, 'attempt')
  assert.equal(missing.error, undefined)
  assert.equal(simulatePseudocodeTrace({ min: 5, max: 15, counts: ['5'], target: 'ABCDE' }).waiting?.line, 'p_input_attempt')
})

test('exact, partial, none, short and long attempts count corresponding positions only', () => {
  const cases: [string, string, number][] = [
    ['ABCDE', 'ABCDE', 5], ['ABCDE', 'ABXDY', 3], ['ABCDE', 'XXXXX', 0],
    ['ABCDE', 'AB', 2], ['ABCDE', 'ABCDEFGH', 5], ['ABCDE', 'EDCBA', 1],
  ]
  for (const [target, attempt, expected] of cases) {
    const flow = traceFlowchart(RETRY_FLOW, { ...BASE, counts: ['5'], target, attempt })
    const pseudo = simulatePseudocodeTrace({ min: 5, max: 15, counts: ['5'], target, attempt })
    assert.equal(flow.halted, true, `${attempt} vs ${target}`)
    assert.equal(pseudo.halted, true)
    assert.equal(flow.variables.correct, expected, `flow ${attempt} vs ${target}`)
    assert.equal(pseudo.variables.correct, expected, `pseudo ${attempt} vs ${target}`)
    assert.equal(compareTraces(flow, pseudo), null)
    assert.equal(flow.outputs[0], target)
  }
})

test('internal bookkeeping events never cause false divergence; wrong traces still diverge', () => {
  // skip_match is internal and ignored.
  assert.equal(firstDivergence(['start', 'compare', 'skip_match', 'inc_position'], ['start', 'compare', 'inc_position']), null)
  const correctFlow = flowTrace(['5'])
  const bugReset = pseudoTrace(['5'], { resetOnMismatch: true })
  const divReset = compareTraces(correctFlow, bugReset)
  assert.ok(divReset, 'reset-on-mismatch bug must surface')
  assert.equal(divReset!.a, 'inc_position')
  assert.equal(divReset!.b, 'reset_bug')
  const strictLower = pseudoTrace(['5'], { strictLower: true })
  assert.ok(firstDivergence(correctFlow.semantic, strictLower.semantic), 'strict lower bound must diverge at boundary 5')
  const strictUpper = pseudoTrace(['15'], { strictUpper: true, attempt: 'ABCDEFGHIJKLMNO', target: 'ABCDEFGHIJKLMNO' })
  const flow15 = flowTrace(['15'], { attempt: 'ABCDEFGHIJKLMNO', target: 'ABCDEFGHIJKLMNO' })
  assert.ok(firstDivergence(flow15.semantic, strictUpper.semantic), 'strict upper bound must diverge at boundary 15')
  const reverse = pseudoTrace(['5'], { reversedTime: true })
  const divTime = compareTraces(correctFlow, reverse)
  assert.ok(divTime && divTime.kind === 'output', 'reversed timer changes observed output')
  assert.equal(reverse.outputs[2], '-7.5 seconds')
})

test('generic trace script consumes each value once and exposes waiting', () => {
  const script = {
    variables: { fee: 2 },
    steps: [
      { id: 's1', label: 'Start', semantic: 'start' },
      { id: 's2', label: 'Input parcels', input: { variable: 'parcels', prompt: 'How many parcels?', kind: 'count', parse: 'int' as const }, semantic: 'input_count' },
      { id: 's3', label: 'Too many', output: 'Reject: maximum 6 parcels', semantic: 'error_output' },
      { id: 's4', label: 'Input parcels again', input: { variable: 'parcels', prompt: 'How many parcels?', kind: 'count', parse: 'int' as const }, semantic: 'input_count' },
      { id: 's5', label: 'Total', set: { total: '{{parcels}}' }, note: 'total = {{total}}' },
      { id: 's6', label: 'Output total', output: 'Total {{total}} parcels', semantic: 'output_total' },
      { id: 's7', label: 'End', semantic: 'end', end: true },
    ],
  }
  const waiting = runTraceScript(script, { values: ['7'] })
  assert.equal(waiting.halted, false)
  assert.equal(waiting.waiting?.stepId, 's4')
  assert.equal(waiting.waiting?.index, 1)
  assert.deepEqual(waiting.outputs, ['Reject: maximum 6 parcels'])
  const done = runTraceScript(script, { values: ['7', '3'] })
  assert.equal(done.halted, true)
  assert.deepEqual(done.outputs, ['Reject: maximum 6 parcels', 'Total 3 parcels'])
  assert.equal(done.variables.parcels, 3)
})

test('fixture graph is well formed and every edge points to a real shape', () => {
  const ids = new Set(RETRY_FLOW.nodes.map(n => n.id))
  for (const e of RETRY_FLOW.edges) { assert.ok(ids.has(e.from), `edge ${e.id} from`); assert.ok(ids.has(e.to), `edge ${e.id} to`) }
  assert.ok(RETRY_FLOW.nodes.some(n => n.type === 'start'))
  assert.ok(RETRY_FLOW.nodes.some(n => n.type === 'end'))
  const pseudoIds = new Set(RETRY_PSEUDOCODE.map(l => l.id))
  for (const l of RETRY_PSEUDOCODE) assert.ok(ids.has(l.node), `pseudocode ${l.id} node ${l.node}`)
  assert.ok(pseudoIds.has('p_input_count_2'))
  assert.equal(RETRY_WAIT_4_4.waitingFlowNode, 'count')
  assert.equal(RETRY_WAIT_4_4.waitingPseudoLine, 'p_input_count_2')
})

import { RETRY_FRAMES } from '../src/holdmyhand/fixtures/retryExample.ts'

test('flowchart teaching frames show every branch, retry and loop return before END', () => {
  assert.equal(RETRY_FRAMES.length, 22)
  assert.equal(RETRY_FRAMES[0].id, 'u4-flow-01')
  assert.deepEqual(RETRY_FRAMES[0].frame.node_ids, ['start'])
  const allEdges = RETRY_FLOW.edges.map(e => e.id).sort()
  const firstEnd = RETRY_FRAMES.findIndex(f => (f.frame.node_ids || []).includes('end'))
  assert.equal(firstEnd, RETRY_FRAMES.length - 1, 'END appears only in the final frame')
  assert.deepEqual([...(RETRY_FRAMES[firstEnd].frame.edge_ids || [])].sort(), allEdges)
  // Retry arrows are shown with their error output, not after END.
  const retry7 = RETRY_FRAMES.findIndex(f => (f.frame.edge_ids || []).includes('e7'))
  const retry10 = RETRY_FRAMES.findIndex(f => (f.frame.edge_ids || []).includes('e10'))
  assert.ok(retry7 >= 0 && retry7 < firstEnd)
  assert.ok(retry10 > retry7 && retry10 < firstEnd)
  assert.equal(RETRY_FRAMES[retry7].pause_for, 'retry')
  assert.equal(RETRY_FRAMES[retry10].pause_for, 'retry')
  // Comparison branch, increment and loop return all appear before END.
  for (const edge of ['e19', 'e20', 'e21', 'e22']) {
    const idx = RETRY_FRAMES.findIndex(f => (f.frame.edge_ids || []).includes(edge))
    assert.ok(idx >= 0 && idx < firstEnd, `${edge} must be visible before END`)
  }
  // Cumulative node/edge visibility and active ids always visible.
  let nodes: string[] = []; let edges: string[] = []
  for (const f of RETRY_FRAMES) {
    const n = f.frame.node_ids || []; const e = f.frame.edge_ids || []
    for (const id of nodes) assert.ok(n.includes(id), `${f.id} hides node ${id}`)
    for (const id of edges) assert.ok(e.includes(id), `${f.id} hides edge ${id}`)
    for (const id of f.frame.active_ids || []) assert.ok(n.includes(id) || e.includes(id), `${f.id} active ${id} hidden`)
    nodes = n; edges = e
  }
  // The mismatch frame keeps correct at 2 and the final output frame shows real values.
  const mismatch = RETRY_FRAMES.find(f => f.id === 'u4-flow-18')
  assert.equal(mismatch?.frame.variables?.correct, 2)
  assert.equal(mismatch?.pause_for, 'prediction')
  const output = RETRY_FRAMES.find(f => f.id === 'u4-flow-21')
  assert.deepEqual(output?.frame.outputs, ['Ada Lovelace', '7.5 seconds', '3 of 5'])
  assert.equal(output?.pause_for, 'output')
})

import familyScripts from '../src/holdmyhand/fixtures/familyTraceScripts.json' with { type: 'json' }
import { runTraceScript as runFamilyTrace } from '../src/holdmyhand/flowTrace.ts'

test('practice family trace scripts run their labelled demonstration and pause when input is missing', () => {
  for (const [family, bundle] of Object.entries(familyScripts as Record<string, any>)) {
    const demo = bundle.trace_demo
    const result = runFamilyTrace(bundle.trace_script, { values: demo.inputs || [] })
    assert.equal(result.halted, true, `${family} reaches its end`)
    for (const expected of demo.expected) assert.ok(result.outputs.includes(expected), `${family} output ${expected} in ${JSON.stringify(result.outputs)}`)
    // Without enough values the trace pauses at an input request and invents nothing.
    const hasInput = (bundle.trace_script.steps || []).some((st: any) => st.input)
    if (hasInput) {
      const waiting = runFamilyTrace(bundle.trace_script, { values: [] })
      assert.equal(waiting.halted, false, `${family} pauses without input`)
      assert.ok(waiting.waiting, `${family} exposes waiting state`)
      assert.deepEqual(waiting.outputs, [], `${family} produces no invented output`)
      if ((demo.inputs || []).length >= 2) {
        const partial = runFamilyTrace(bundle.trace_script, { values: (demo.inputs || []).slice(0, 1) })
        assert.equal(partial.halted, false, `${family} pauses after partial input`)
        assert.ok(partial.waiting, `${family} exposes waiting after partial input`)
      }
    }
  }
})
