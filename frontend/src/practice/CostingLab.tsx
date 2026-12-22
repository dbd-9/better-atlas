import React, { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, CheckCircle2, FileText, Loader2, RotateCcw, XCircle } from 'lucide-react'
import { post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, ScoreRing, Spinner } from '../components/ui'
import { cls } from '../utils'
import './costing.css'

const KEY = 'atlas:costing:drill'

const STEPS = [
  { id: 'hours', title: 'Hours', help: 'Function points × that person’s hours per point. Find who does each task.' },
  { id: 'days', title: 'Days', help: 'Hours ÷ 8. Round each task up to whole days.' },
  { id: 'wages', title: 'Wages', help: 'Hours × that person’s hourly rate, then add up the staff total.' },
  { id: 'total', title: 'Project total', help: 'Pick the cheaper way to get the equipment. Add staff, then compare with the budget.' },
  { id: 'dates', title: 'Order and dates', help: 'Put the tasks in order, then give the finish date. Tasks run one after another, skipping weekends.' },
  { id: 'partb', title: 'Part B: delays', help: 'Things have gone wrong. Work out the new date and cost.' },
] as const

type StepId = (typeof STEPS)[number]['id']
type Answers = Record<string, any>
type Line = { id: string; label: string; correct: boolean; value: any; answer: string; working: string }
type Result = { lines: Line[]; right: number; total: number; delays?: string[]; justification?: string }
type Drill = {
  brief: any
  step: number
  answers: Partial<Record<StepId, Answers>>
  results: Partial<Record<StepId, Result>>
  reason: string
  final: any | null
}

const money = (n: number) => `£${n.toLocaleString('en-GB', { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 })}`
const day = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

function load(): Drill | null {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null')
    return d?.brief?.drill_id && d.answers && d.results ? d : null
  } catch {
    return null
  }
}

export default function CostingLab() {
  const { toast } = useToast()
  const [drill, setDrill] = useState<Drill | null>(load)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [showBrief, setShowBrief] = useState(false)

  useEffect(() => {
    if (!drill) return
    try { localStorage.setItem(KEY, JSON.stringify(drill)) } catch {}
  }, [drill])

  const create = async () => {
    setBusy(true)
    setError('')
    try {
      const brief = await post('/practice/costing/new')
      setDrill({ brief, step: 0, answers: {}, results: {}, reason: '', final: null })
      setShowBrief(false)
    } catch (e: any) {
      setError(e.message)
      if (drill) toast(e.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { if (!drill) create() }, [])

  const newProject = () => {
    const unfinished = drill && !drill.final && Object.keys(drill.answers).length > 0
    if (unfinished && !window.confirm('Start a new project? Your answers to this one will be lost.')) return
    create()
  }

  if (!drill) {
    return (
      <div className="card card-pad">
        {error ? <><ErrorState message={error} /><button className="btn btn-primary" onClick={create}>Try again</button></>
          : <div className="empty-state"><Spinner size={22} /><p>Making a project…</p></div>}
      </div>
    )
  }

  const { brief, final } = drill
  const step = STEPS[drill.step] || STEPS[0]
  const result = drill.results[step.id]
  const answers: Answers = drill.answers[step.id] || (step.id === 'dates' ? { order: brief.tasks.map((t: any) => t.id) } : {})
  const last = drill.step === STEPS.length - 1
  const delays = drill.results.dates?.delays || []

  const set = (key: string, value: any) =>
    setDrill((d) => d && { ...d, answers: { ...d.answers, [step.id]: { ...answers, ...d.answers[step.id], [key]: value } } })

  const taskIds: string[] = brief.tasks.map((t: any) => t.id)
  const needed: string[] = {
    hours: taskIds,
    days: taskIds,
    wages: [...taskIds, 'staff_total'],
    total: ['equipment_choice', 'equipment_cost', 'project_total', 'budget_gap'],
    dates: ['finish'],
    partb: ['new_finish', 'extra_wages', 'final_cost', 'side', 'gap'],
  }[step.id]
  const ready = needed.every((k) => String(answers[k] ?? '').trim())

  const check = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!ready || result || busy) return
    setBusy(true)
    try {
      const res = await post('/practice/costing/check', { drill_id: brief.drill_id, step: step.id, answers })
      setDrill((d) => d && { ...d, answers: { ...d.answers, [step.id]: answers }, results: { ...d.results, [step.id]: res } })
    } catch (e: any) {
      toast(e.message || 'Could not check', 'error')
    } finally {
      setBusy(false)
    }
  }

  const finish = async () => {
    setBusy(true)
    try {
      const res = await post('/practice/costing/finish', { drill_id: brief.drill_id, answers: drill.answers, justification: drill.reason })
      setDrill((d) => d && { ...d, final: res })
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'costing' } }))
    } catch (e: any) {
      toast(e.message || 'Could not save your score', 'error')
    } finally {
      setBusy(false)
    }
  }

  const line = (id: string) => result?.lines.find((l) => l.id === id)

  const feedback = (id: string) => {
    const l = line(id)
    if (!l) return null
    return (
      <div className={cls('cost-mark', l.correct ? 'right' : 'wrong')}>
        {l.correct ? <CheckCircle2 aria-hidden /> : <XCircle aria-hidden />}
        <span><strong>{l.correct ? 'Right.' : `Not quite: ${l.answer}.`}</strong> {l.working}</span>
      </div>
    )
  }

  // Correct values from earlier checks, shown so one slip does not spoil the next step.
  const known = (from: StepId, id: string) => drill.results[from]?.lines.find((l) => l.id === id)?.answer

  const field = (id: string, label: string, note?: string, type: 'number' | 'date' = 'number') => (
    <div className="cost-row" key={id}>
      <label>
        <span className="cost-label">{label}{note && <small>{note}</small>}</span>
        <input
          className="input" type={type === 'date' ? 'date' : 'text'} inputMode={type === 'number' ? 'decimal' : undefined}
          autoComplete="off" maxLength={30} value={answers[id] ?? ''} readOnly={!!result} onChange={(e) => set(id, e.target.value)}
        />
      </label>
      {feedback(id)}
    </div>
  )

  const choice = (id: string, label: string, options: string[]) => (
    <div className="cost-row" key={id}>
      <div className="cost-choice">
        <span className="cost-label">{label}</span>
        <div className="seg" role="group" aria-label={label}>
          {options.map((o) => (
            <button type="button" key={o} className={cls(answers[id] === o && 'active')} aria-pressed={answers[id] === o} disabled={!!result} onClick={() => set(id, o)}>
              {o[0].toUpperCase() + o.slice(1)}
            </button>
          ))}
        </div>
      </div>
      {feedback(id)}
    </div>
  )

  const orderStep = () => {
    const order: string[] = answers.order || taskIds
    const move = (i: number, by: number) => {
      const next = [...order]
      ;[next[i], next[i + by]] = [next[i + by], next[i]]
      set('order', next)
    }
    return (
      <>
        <ol className="cost-order">
          {order.map((id, i) => {
            const task = brief.tasks.find((t: any) => t.id === id)
            return (
              <li key={id}>
                <span className="cost-label">{i + 1}. {task?.name}<small>{known('days', id)}</small></span>
                {!result && (
                  <span className="cost-moves">
                    <button type="button" className="icon-btn" aria-label={`Move ${task?.name} up`} aria-disabled={i === 0} onClick={() => i > 0 && move(i, -1)}><ArrowUp /></button>
                    <button type="button" className="icon-btn" aria-label={`Move ${task?.name} down`} aria-disabled={i === order.length - 1} onClick={() => i < order.length - 1 && move(i, 1)}><ArrowDown /></button>
                  </span>
                )}
              </li>
            )
          })}
        </ol>
        {feedback('order')}
        {field('finish', 'Finish date', `Start: ${day(brief.start_date)}`, 'date')}
      </>
    )
  }

  const body = () => {
    if (step.id === 'hours') return brief.tasks.map((t: any) => field(t.id, t.name, t.work))
    if (step.id === 'days') return brief.tasks.map((t: any) => field(t.id, t.name, known('hours', t.id)))
    if (step.id === 'wages') {
      return <>{brief.tasks.map((t: any) => field(t.id, `${t.name} (£)`, known('hours', t.id)))}{field('staff_total', 'Staff total (£)')}</>
    }
    if (step.id === 'total') {
      return (
        <>
          {choice('equipment_choice', 'Buy or lease?', ['buy', 'lease'])}
          {field('equipment_cost', 'Equipment cost (£)')}
          {field('project_total', 'Project total (£)', `Staff total: ${known('wages', 'staff_total') || ''}`)}
          {field('budget_gap', 'Amount under budget (£)', `Budget: ${money(brief.budget)}`)}
        </>
      )
    }
    if (step.id === 'dates') return orderStep()
    return (
      <>
        <ul className="cost-delays">{delays.map((d) => <li key={d}>{d}</li>)}</ul>
        {field('new_finish', 'New finish date', `Planned finish: ${known('dates', 'finish') || ''}`, 'date')}
        {field('extra_wages', 'Extra wages (£)')}
        {field('final_cost', 'Final cost (£)', `Planned total: ${known('total', 'project_total') || ''}`)}
        {choice('side', 'Over or under budget?', ['over', 'under'])}
        {field('gap', 'By how much? (£)', `Budget: ${money(brief.budget)}`)}
        <div className="cost-row">
          <label>
            <span className="cost-label">Justify the over or underspend<small>Not scored. Compare yours after checking.</small></span>
            <textarea className="textarea" rows={4} maxLength={3000} value={drill.reason} onChange={(e) => { const reason = e.target.value; setDrill((d) => d && { ...d, reason }) }} />
          </label>
          {result?.justification && <div className="cost-model"><strong>One good answer</strong><p>{result.justification}</p></div>}
        </div>
      </>
    )
  }

  const briefPanel = (
    <aside className={cls('card card-pad cost-brief', showBrief && 'open')} aria-label="Project brief">
      <h3 className="card-title">{brief.company}</h3>
      <p>{brief.summary}</p>
      <h4>Staff</h4>
      {brief.staff.map((p: any) => (
        <p key={p.name}>
          <strong>{p.name}</strong>, {p.role.toLowerCase()}, {money(p.rate)} an hour.<br />
          Hours per point: {p.general_hpp} general, {p.complex_hpp} complex.<br />
          <small>Does: {p.does.join('; ') || 'nothing on this project'}.</small>
        </p>
      ))}
      <h4>Tasks</h4>
      <ul>
        {brief.tasks.map((t: any) => (
          <li key={t.id}>{t.name} ({t.work.toLowerCase()}){t.after.length > 0 && <small> Needs first: {t.after.join('; ')}.</small>}</li>
        ))}
      </ul>
      <h4>Testing faults</h4>
      <ul>{brief.faults.map((f: string) => <li key={f}>{f}</li>)}</ul>
      <h4>Equipment</h4>
      <ul>{brief.equipment.items.map((i: any) => <li key={i.name}>{i.qty} × {i.name.toLowerCase()} at {money(i.price)}{i.qty > 1 ? ' each' : ''}</li>)}</ul>
      <p>Buy it all, or lease it all for {money(brief.equipment.lease_monthly)} a month over {brief.equipment.months} months.</p>
      <h4>Limits</h4>
      <p>Start {day(brief.start_date)}. Deadline {day(brief.deadline)}. Budget {money(brief.budget)}.</p>
      <ul>{brief.rules.map((r: string) => <li key={r}>{r}</li>)}</ul>
    </aside>
  )

  const summary = () => {
    const wrong = final.steps.filter((s: any) => s.right < s.total)
    return (
      <div className="card card-pad">
        <div className="feedback-head">
          <ScoreRing score={final.score} max={10} size={86} subtitle="/ 10" />
          <div>
            <h2>{final.right} of {final.total} right first time</h2>
            <p>{wrong.length ? `To practise: ${wrong.map((s: any) => `${s.label.toLowerCase()} (${s.total - s.right} wrong)`).join(', ')}.` : 'Every line was right.'}</p>
          </div>
        </div>
        <p>This is what a full-marks cost plan looks like: every figure shown, so the total can be followed.</p>
        <div className="cost-table-wrap" tabIndex={0} role="region" aria-label="Cost plan">
          <table className="cost-table">
            <thead><tr><th>Task</th><th>Person</th><th>Points</th><th>Hours per point</th><th>Hours</th><th>Rate</th><th>Cost</th></tr></thead>
            <tbody>
              {final.plan.map((r: any) => (
                <tr key={r.task}>
                  <td>{r.task}</td><td>{r.person}</td><td>{r.points ? `${r.points} ${r.size}` : 'faults'}</td><td>{r.hpp ?? '–'}</td>
                  <td>{r.hours}</td><td>{money(r.rate)}</td><td>{money(r.cost)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr><th colSpan={6}>Staff total</th><td>{money(final.staff_total)}</td></tr>
              <tr><th colSpan={6}>Equipment ({final.equipment_choice})</th><td>{money(final.equipment_cost)}</td></tr>
              <tr><th colSpan={6}>Project total</th><td>{money(final.project_total)}</td></tr>
              <tr><th colSpan={6}>Under the {money(final.budget)} budget by</th><td>{money(final.budget - final.project_total)}</td></tr>
            </tfoot>
          </table>
        </div>
      </div>
    )
  }

  return (
    <div className="cost-shell">
      <div className="cost-bar">
        <span className="badge unit3">{final ? 'Finished' : `Step ${drill.step + 1} of ${STEPS.length}`}</span>
        <span className="cost-bar-actions">
          <button type="button" className="btn btn-secondary btn-sm cost-brief-toggle" aria-expanded={showBrief} onClick={() => setShowBrief((v) => !v)}>
            <FileText /> {showBrief ? 'Hide brief' : 'Show brief'}
          </button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={newProject} disabled={busy}><RotateCcw /> New project</button>
        </span>
      </div>
      <div className="cost-grid">
        {briefPanel}
        <div className="cost-main">
          {final ? summary() : (
            <form className="card card-pad" onSubmit={check} noValidate>
              <h2 className="card-title">{step.title}</h2>
              <p className="card-sub">{step.help}</p>
              {body()}
              <div className="cost-actions" aria-live="polite">
                {!result && <button type="submit" className="btn btn-primary" disabled={!ready || busy}>{busy && <Loader2 className="spin" />} Check</button>}
                {result && <span>{result.right} of {result.total} right</span>}
                {result && !last && <button type="button" key="next" className="btn btn-primary" onClick={() => setDrill((d) => d && { ...d, step: d.step + 1 })}>Next</button>}
                {result && last && <button type="button" key="score" className="btn btn-primary" onClick={finish} disabled={busy}>{busy && <Loader2 className="spin" />} See my score</button>}
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
