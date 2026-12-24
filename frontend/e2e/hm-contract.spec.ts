/* DeepSeek offline/online evaluation parity contract tests (pure, no browser). */
import { test, expect } from '@playwright/test'
import { evaluateActivityOffline, evaluateSubmissionOffline } from '../src/holdmyhand/evaluate'
import parcelLesson from '../src/holdmyhand/fixtures/parcelPracticeLesson.json' with { type: 'json' }
import practiceExpectations from '../src/holdmyhand/fixtures/practiceExpectations.json' with { type: 'json' }

const lesson: any = parcelLesson

function workedState() {
  const state: any = { answers: {}, run_evidence: [{ id: 'run-1', source: 'server', stdout: 'ok' }] }
  for (const a of lesson.activities) {
    const w = a.worked
    if (a.tool === 'flowchart') state.answers[a.id] = { flowchart: w.flowchart }
    else if (a.tool === 'pseudocode') state.answers[a.id] = { pseudocode: w.pseudocode.map((l: any) => '  '.repeat(l.indent) + l.text).join('\n') }
    else if (a.tool === 'testplan') state.answers[a.id] = { rows: w.rows }
    else if (a.tool === 'python') state.answers[a.id] = { code: w.python.code, offlineTestResults: w.python.tests.map((t: any) => ({ name: t.name, passed: true, problems: [] })) }
    else if (a.tool === 'evaluation') state.answers[a.id] = { sections: { requirements: w.text, quality: w.text, conventions: w.text, changes: w.text, limitations: w.text } }
  }
  return state
}

test('offline rubric evaluation agrees with backend check statuses for the parcel family', () => {
  const out = evaluateSubmissionOffline(lesson, workedState(), 'exam', 'full', '')
  expect(out.summary.complete).toBe(true)
  expect(out.summary.checks_total).toBe(practiceExpectations.summary.checks_total)
  expect(out.summary.passed).toBe(practiceExpectations.summary.passed)
  for (const exp of practiceExpectations.activities) {
    const got = out.activities.find(a => a.activity_id === exp.activity_id)!
    expect(got.status, exp.activity_id).toBe(exp.status)
    for (const c of exp.checks) {
      const check = (got.checks || []).find((x: any) => x.id === c.id)
      expect(check, `${exp.activity_id} ${c.id}`).toBeTruthy()
      expect(check!.status, `${exp.activity_id} ${c.id}`).toBe(c.status)
    }
  }
  // Empty answers produce missing checks, never invented marks or estimates.
  const empty = evaluateSubmissionOffline(lesson, { answers: {} }, 'guided', 'full', '')
  expect(empty.summary.complete).toBe(false)
  expect(empty.overall_estimate.available).toBe(false)
  for (const a of empty.activities) {
    expect(a.official_marks.awarded).toBeNull()
    expect(a.estimate?.available).toBe(false)
  }
})

test('offline rubric still flags real mistakes (higher-price rule, boundaries, invented evidence)', () => {
  const state = workedState()
  // Flowchart that adds both band prices instead of choosing the higher one.
  const flow = JSON.parse(JSON.stringify(lesson.activities[0].worked.flowchart))
  const priceNode = flow.nodes.find((n: any) => n.id === 'p_price')
  priceNode.label = 'base = sizePrice + weightPrice'
  state.answers['u4-a1-flowchart'] = { flowchart: flow }
  let res = evaluateActivityOffline(lesson, lesson.activities[0], state, 'guided')
  expect(res.checks.find((c: any) => c.id === 'price_bands')?.status).not.toBe('pass')

  // Test plan missing boundary values and with actual results but no genuine evidence.
  const rows = JSON.parse(JSON.stringify(lesson.activities[2].worked.rows)).slice(0, 4)
  rows[0].actual = 'It worked'
  const state2 = { ...state, answers: { ...state.answers, 'u4-a3-testplan': { rows } }, run_evidence: [{ id: 'fake', source: 'illustrative', stdout: 'Total: £42.00' }] }
  res = evaluateActivityOffline(lesson, lesson.activities[2], state2, 'guided')
  expect(res.checks.find((c: any) => c.id === 'evidence_integrity')?.status).toBe('partial')
  expect(res.checks.find((c: any) => c.id === 'boundaries')?.status).not.toBe('pass')

  // Prefilled batch cannot count as typing-speed evidence on the original typing lesson.
  const typing = {
    id: 'u4-jan2026-typing', family_id: 'u4-typing', source_kind: 'original', unit_id: 'unit4', lesson_version: 'x',
    facts: { min_chars: 5, max_chars: 15 },
    activities: [{ id: 'u4-a4-program', tool: 'python', title: 'Program', marks: 30, worked: { python: { tests: [], static_checks: [] } }, checks: [] }],
  } as any
  const py = evaluateActivityOffline(typing, typing.activities[0], { answers: { 'u4-a4-program': { code: 'print(1)' } }, run_evidence: [{ source: 'batch', prefilled: true, typing_speed: true, stdout: 'Time taken: 0.00 seconds' }] }, 'guided')
  expect(py.checks.find((c: any) => c.id === 'evidence')?.status).toBe('partial')
  expect(py.checks.find((c: any) => c.id === 'evidence')?.detail).toContain('prefilled batch')
  const pyOk = evaluateActivityOffline(typing, typing.activities[0], { answers: { 'u4-a4-program': { code: 'print(1)' } }, run_evidence: [{ source: 'interactive', observed: true, input_requests: 1, inputs_supplied: ['ABXDY'], stdout: 'Time taken: 2.50 seconds' }] }, 'guided')
  expect(pyOk.checks.find((c: any) => c.id === 'evidence')?.status).toBe('pass')
})
