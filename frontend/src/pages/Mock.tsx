import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { get, post } from '../api'
import ExamPaperView from '../practice/ExamPaperView'
import { MarkResult, type Marked } from '../exam/Marks'
import { ErrorState, Spinner } from '../components/ui'
import { cls, unitLabel } from '../utils'
import './mock.css'

type Unit = 'unit4' | 'unit3'
interface Answer { text: string; done: boolean; rev: number }
interface Activity {
  id: string; label: string; writable: boolean; answer: Answer; result?: Marked | null
  rubric?: { criteria: { id: string; label: string; max: number; bands: { band: number; low: number; high: number; text: string }[] }[] }
}
interface Totals {
  low: number; high: number; max: number; grade_low: string; grade_high: string
  activities: { activity: string; label: string; lost: number; max: number; practise: string }[]
}
interface MockView {
  id: string; unit: Unit; title: string; short: boolean; status: 'ready' | 'running' | 'marking' | 'done'
  sitting: number | null; seconds_left: number | null; ai: boolean; totals: Totals | null
  sittings: { label: string; seconds: number; state: string }[]
  paper?: any; activities?: Activity[]; pace?: { label: string; seconds: number }[]; elapsed?: number
}

const STARTERS: Record<string, string> = {
  'u4-testplan': 'Test number | Purpose of test | Test data | Expected result\n1 | ',
  'u4-testing': 'Test number | Actual result | What went wrong | What I changed\n1 | ',
  'u4-evaluation': 'How well it meets the requirements\n\n\nQuality and performance\n\n\nChoices I made and why\n\n',
  'u3-pid': 'Objectives\n\n\nScope\n\n\nConstraints and assumptions\n\n\nRisks\n\n\nCommunication plan\n\n',
  'u3-plans': 'Gantt chart (task | start | end | who)\n\n\nResource list\n\n\nCost plan\n\n',
  'u3-checkpoint': 'Work completed\n\n\nIssues log\n\n\nLessons learned\n\n',
  'u3-email': 'To:\nSubject:\n\nFinal cost\n\n\nSuccess criteria\n\n\nProject management\n\n\nLessons learned\n\n',
}
const HINTS: Record<string, string> = {
  'u4-flowchart': 'Draw it in your own software. Notes here are optional.',
  'u4-code': 'Paste or write your program.',
}

const clock = (s: number) => `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
const hours = (s: number) => (s >= 3600 ? `${s / 3600} hour${s === 3600 ? '' : 's'}` : `${s / 60} minutes`)
const keyFor = (mock: string, activity: string) => `atlas-mock:${mock}:${activity}`
function localCopy(mock: string, activity: string): Answer | null {
  try { return JSON.parse(localStorage.getItem(keyFor(mock, activity)) || 'null') } catch { return null }
}

/** One answer box. Saves 1.5 s after typing stops, on blur and on page hide; newest text wins. */
function AnswerBox({ mockId, activity, locked, register }: {
  mockId: string; activity: Activity; locked: boolean; register: (id: string, flush: (() => Promise<boolean>) | null) => void
}) {
  const id = activity.id
  const [initial] = useState(() => {
    const local = localCopy(mockId, id)
    return local && local.rev > activity.answer.rev ? local : activity.answer
  })
  const [value, setValue] = useState(initial)
  const [state, setState] = useState<'saved' | 'saving' | 'failed' | 'locked'>(initial.rev > activity.answer.rev ? 'saving' : 'saved')
  const latest = useRef(initial)
  const saved = useRef(activity.answer.rev)
  const timer = useRef<number>()
  const busy = useRef<Promise<boolean> | null>(null)

  const flush = useCallback((keepalive = false): Promise<boolean> => {
    window.clearTimeout(timer.current)
    if (!activity.writable || latest.current.rev <= saved.current) return Promise.resolve(true)
    if (busy.current && !keepalive) return busy.current.then(() => flush())
    const sent = latest.current
    setState('saving')
    const run = fetch(`/api/mocks/${mockId}/answers`, {
      method: 'PUT', keepalive, headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ activity: id, ...sent }),
    }).then(async (res) => {
      if (res.status === 409) { setState('locked'); return false }
      if (!res.ok) throw new Error('not saved')
      const { saved: stored, answer } = await res.json()
      saved.current = Math.max(saved.current, sent.rev)
      // The server holds something newer (another tab): show that instead.
      if (!stored && answer.rev > latest.current.rev) { latest.current = answer; saved.current = answer.rev; setValue(answer) }
      if (latest.current.rev <= saved.current) setState('saved')
      return true
    }).catch(() => {
      setState('failed')
      window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => flush(), 5000)
      return false
    }).finally(() => { if (busy.current === run) busy.current = null })
    busy.current = run
    return run
  }, [mockId, id, activity.writable])

  const change = (patch: Partial<Answer>) => {
    const next = { ...latest.current, ...patch, rev: Math.max(Date.now(), latest.current.rev + 1) }
    latest.current = next
    setValue(next)
    setState('saving')
    try { localStorage.setItem(keyFor(mockId, id), JSON.stringify(next)) } catch { /* the server copy still saves */ }
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => flush(), 1500)
  }

  useEffect(() => {
    register(id, () => flush())
    const hide = () => { if (document.visibilityState === 'hidden') flush(true) }
    const leave = () => { flush(true) }
    document.addEventListener('visibilitychange', hide)
    window.addEventListener('pagehide', leave)
    flush()
    return () => {
      document.removeEventListener('visibilitychange', hide)
      window.removeEventListener('pagehide', leave)
      register(id, null)
      flush(true)
      window.clearTimeout(timer.current)
    }
  }, [flush])

  const readOnly = !activity.writable || locked
  return (
    <section className="card card-pad mock-answer">
      <header>
        <h3>{activity.label}</h3>
        <span className={cls('mock-save', state === 'failed' && 'bad')} role="status">
          {!activity.writable ? 'Read only' : state === 'saved' ? (value.rev ? 'Saved' : '') : state === 'saving' ? 'Saving…' : state === 'failed' ? 'Not saved, retrying' : 'Locked. A copy is kept on this device'}
        </span>
      </header>
      {id === 'u4-flowchart' && (
        <label className="mock-check">
          <input type="checkbox" checked={value.done} disabled={readOnly} onChange={(e) => change({ done: e.target.checked })} />
          I've saved it as a PDF
        </label>
      )}
      <textarea
        className={cls('textarea', (id === 'u4-code' || id === 'u4-testplan' || id === 'u4-testing') && 'mock-mono')}
        aria-label={activity.label} rows={id === 'u4-flowchart' ? 3 : 14} maxLength={24000} readOnly={readOnly}
        spellCheck={id !== 'u4-code'} placeholder={HINTS[id]}
        value={value.rev ? value.text : activity.writable ? STARTERS[id] || '' : ''}
        onChange={(e) => change({ text: e.target.value })} onBlur={() => flush()}
      />
    </section>
  )
}

function Running({ mock, reload }: { mock: MockView; reload: () => Promise<void> }) {
  const flushers = useRef(new Map<string, () => Promise<boolean>>())
  const register = useCallback((id: string, flush: (() => Promise<boolean>) | null) => {
    if (flush) flushers.current.set(id, flush)
    else flushers.current.delete(id)
  }, [])
  const flushAll = () => Promise.all([...flushers.current.values()].map((f) => f())).then((r) => r.every(Boolean))
  const [deadline] = useState(() => Date.now() + (mock.seconds_left || 0) * 1000)
  const [left, setLeft] = useState(mock.seconds_left || 0)
  const [hidden, setHidden] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const tick = window.setInterval(() => setLeft(Math.max(0, Math.ceil((deadline - Date.now()) / 1000))), 500)
    return () => window.clearInterval(tick)
  }, [deadline])

  const over = left <= 0
  useEffect(() => {
    if (!over) return
    // Time's up: send the last words inside the grace period, then lock.
    let timer: number
    const close = () => flushAll().then(reload).catch(() => { timer = window.setTimeout(close, 3000) })
    timer = window.setTimeout(close, 1000)
    return () => window.clearTimeout(timer)
  }, [over])

  const finish = async () => {
    if (!window.confirm('Finish this sitting? You can’t change these answers until the next one.')) return
    setError('')
    if (!(await flushAll())) return setError('Some answers aren’t saved yet, so the sitting is still open. Try again in a moment.')
    try {
      await post(`/mocks/${mock.id}/finish`, { sitting: mock.sitting })
      await reload()
    } catch (e: any) { setError(e.message) }
  }

  const elapsed = (mock.elapsed || 0) + (mock.seconds_left || 0) - left
  let sum = 0
  const now = mock.pace?.find((p) => (sum += p.seconds) > elapsed)
  const files: { label: string; text: string }[] = mock.paper.parts
    ? mock.paper.parts.flatMap((p: any) => p.outcomes.items)
    : mock.paper.outcomes.items

  return (
    <>
      <div className="mock-bar card">
        <strong>{mock.sittings[mock.sitting!].label}{mock.short && ' · short version'}</strong>
        <span className="mock-time" role="timer">{hidden ? 'Timer hidden' : clock(left)}</span>
        <button className="btn btn-ghost" onClick={() => setHidden(!hidden)}>{hidden ? 'Show' : 'Hide'}</button>
        <button className="btn btn-secondary" onClick={finish}>Finish sitting</button>
        <p>{over ? 'Time is up. Saving…' : now ? `Suggested now: ${now.label}` : 'Suggested now: check your work'}</p>
      </div>
      {error && <p className="mock-error" role="alert">{error}</p>}
      <ExamPaperView unit={mock.unit} paper4={mock.paper} paper3={mock.paper} />
      {mock.activities!.map((a) => <AnswerBox key={a.id} mockId={mock.id} activity={a} locked={over} register={register} />)}
      <Checklist mockId={mock.id} files={files} />
    </>
  )
}

function Checklist({ mockId, files }: { mockId: string; files: { label: string; text: string }[] }) {
  const key = `atlas-mock-files:${mockId}`
  const [ticked, setTicked] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(key) || '[]') } catch { return [] }
  })
  const toggle = (name: string) => {
    const next = ticked.includes(name) ? ticked.filter((n) => n !== name) : [...ticked, name]
    setTicked(next)
    try { localStorage.setItem(key, JSON.stringify(next)) } catch { /* ticks are only a reminder */ }
  }
  return (
    <section className="card card-pad">
      <h3>Files to hand in</h3>
      {files.map((f) => (
        <label key={f.text} className="mock-check">
          <input type="checkbox" checked={ticked.includes(f.text)} onChange={() => toggle(f.text)} />
          <span>{f.label}: {f.text}</span>
        </label>
      ))}
    </section>
  )
}

function SelfMark({ activity, submit }: { activity: Activity; submit: (marks: Record<string, number>) => void }) {
  const [marks, setMarks] = useState<Record<string, number>>({})
  const criteria = activity.rubric!.criteria
  return (
    <div className="mock-self">
      {criteria.map((c) => (
        <div key={c.id}>
          <ul>{c.bands.map((b) => <li key={b.band}><b>{b.low === b.high ? b.low : `${b.low}–${b.high}`}</b> {b.text}</li>)}</ul>
          <label className="mock-check">
            {c.label}, out of {c.max}
            <select className="input" value={marks[c.id] ?? ''} onChange={(e) => setMarks({ ...marks, [c.id]: Number(e.target.value) })}>
              <option value="" disabled>Pick</option>
              {Array.from({ length: c.max + 1 }, (_, n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
        </div>
      ))}
      <button className="btn btn-primary" disabled={criteria.some((c) => marks[c.id] === undefined)} onClick={() => submit(marks)}>Save my mark</button>
    </div>
  )
}

function Marking({ mock, setMock }: { mock: MockView; setMock: (m: MockView) => void }) {
  const [busy, setBusy] = useState('')
  const [progress, setProgress] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const activities = mock.activities!
  const waiting = activities.filter((a) => a.id !== 'u4-flowchart' && a.result?.status !== 'marked')

  const markOne = async (activity: string, marks?: Record<string, number>) => {
    setBusy(activity)
    setErrors((e) => ({ ...e, [activity]: '' }))
    try {
      const res = await post(`/mocks/${mock.id}/mark`, { activity, marks })
      setMock(res.mock)
      if (res.reward) window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'mock' } }))
    } catch (e: any) {
      setErrors((old) => ({ ...old, [activity]: e.message }))
    } finally { setBusy('') }
  }
  const markAll = async () => {
    for (const [i, a] of waiting.entries()) {
      setProgress(`Marking ${i + 1} of ${waiting.length}…`)
      await markOne(a.id)
    }
    setProgress('')
  }

  const t = mock.totals
  return (
    <>
      <section className="card card-pad">
        {t ? (
          <>
            <h2>{t.low === t.high ? t.high : `${t.low}–${t.high}`} out of {t.max}</h2>
            <p>Likely grade: {t.grade_low === t.grade_high ? t.grade_low : `${t.grade_low} to ${t.grade_high}`}</p>
            <h3>Where the marks went</h3>
            <ul className="mock-lost">
              {t.activities.map((a) => (
                <li key={a.activity}><span>{a.label}: {a.lost} of {a.max} lost</span><Link className="btn btn-secondary" to={a.practise}>Practise</Link></li>
              ))}
            </ul>
          </>
        ) : (
          <>
            <h2>Mark your mock</h2>
            {mock.ai && waiting.length > 0 && <button className="btn btn-primary" onClick={markAll} disabled={!!busy || !!progress}>{progress || 'Mark my paper'}</button>}
            {!mock.ai && <p>AI is off, so mark each activity yourself against the bands.</p>}
          </>
        )}
        <p className="mock-muted">These marks and grades are estimates.</p>
      </section>
      {activities.map((a) => {
        const local = localCopy(mock.id, a.id)
        const marked = a.result?.status === 'marked'
        const self = !marked && (a.id === 'u4-flowchart' || !mock.ai || a.result?.reason === 'error')
        return (
          <section key={a.id} className="card card-pad mock-answer">
            <h3>{a.label}</h3>
            <details>
              <summary>Your answer</summary>
              <pre>{a.answer.text || 'Nothing written.'}</pre>
              {local && local.rev > a.answer.rev && <><p>This later copy on this device missed the deadline and isn’t marked:</p><pre>{local.text}</pre></>}
            </details>
            {a.result && <MarkResult result={a.result} />}
            {errors[a.id] && <p className="mock-error" role="alert">{errors[a.id]}</p>}
            {busy === a.id && <p role="status">Marking. This can take a minute.</p>}
            {!marked && mock.ai && a.id !== 'u4-flowchart' && (a.result || errors[a.id]) && (
              <button className="btn btn-secondary" disabled={!!busy || !!progress} onClick={() => markOne(a.id)}>Try again</button>
            )}
            {self && <details open={a.id === 'u4-flowchart' || !mock.ai}><summary>Mark it myself</summary><SelfMark activity={a} submit={(m) => markOne(a.id, m)} /></details>}
          </section>
        )
      })}
    </>
  )
}

export default function Mock() {
  const [params, setParams] = useSearchParams()
  const unit: Unit = params.get('unit') === 'unit3' ? 'unit3' : 'unit4'
  const id = params.get('id')
  const [mock, setMock] = useState<MockView | null>(null)
  const [list, setList] = useState<any[]>([])
  const [papers, setPapers] = useState<{ id: string; title: string; seen: boolean }[]>([])
  const [paperId, setPaperId] = useState('')
  const [short, setShort] = useState(params.get('short') === '1')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setError('')
    if (id) return setMock(await get<MockView>(`/mocks/${encodeURIComponent(id)}`))
    const [l, p] = await Promise.all([get('/mocks'), get(`/mocks/papers?unit=${unit}`)])
    setMock(null)
    setList(l.mocks.filter((m: any) => m.unit === unit))
    setPapers(p.papers)
    setPaperId('')
  }, [id, unit])
  useEffect(() => { load().catch((e) => setError(e.message)) }, [load])

  const act = async (run: () => Promise<MockView>) => {
    setBusy(true)
    setError('')
    try {
      const next = await run()
      setMock(next)
      setParams({ unit: next.unit, id: next.id })
    } catch (e: any) { setError(e.message) } finally { setBusy(false) }
  }

  if (id && mock?.id !== id) {
    return <div className="page">{error ? <ErrorState message={error} onRetry={() => load().catch((e) => setError(e.message))} /> : <Spinner size={24} />}</div>
  }

  return (
    <div className="page mock">
      {id && mock ? (
        <>
          {mock.status !== 'running' && <Link to={`/mock?unit=${mock.unit}`} className="btn btn-ghost">All mocks</Link>}
          <h1 className="page-title">{unitLabel(mock.unit)} mock{mock.short && ' (short version)'}</h1>
          {error && <p className="mock-error" role="alert">{error}</p>}
          {mock.status === 'ready' && (
            <section className="card card-pad">
              <h2>{mock.sittings[mock.sitting!].label}: {hours(mock.sittings[mock.sitting!].seconds)}</h2>
              <p>{mock.title}</p>
              <p>The clock starts when you press start and keeps going if you close the page.</p>
              <button className="btn btn-primary" disabled={busy} onClick={() => act(() => post(`/mocks/${mock.id}/start`))}>Start</button>
            </section>
          )}
          {mock.status === 'running' && <Running key={`${mock.id}-${mock.sitting}`} mock={mock} reload={load} />}
          {(mock.status === 'marking' || mock.status === 'done') && <Marking mock={mock} setMock={setMock} />}
        </>
      ) : (
        <>
          <h1 className="page-title">Timed mock</h1>
          <div className="seg">
            {(['unit4', 'unit3'] as const).map((u) => (
              <button key={u} className={cls(unit === u && 'active')} onClick={() => setParams({ unit: u })}>{unitLabel(u)}</button>
            ))}
          </div>
          {error && <p className="mock-error" role="alert">{error}</p>}
          <section className="card card-pad mock-setup">
            <p>{unit === 'unit4' ? 'Three sittings of 2 hours, 68 marks.' : 'Part A is 3 hours, Part B is 2 hours, 66 marks.'}</p>
            <label>
              Paper
              <select className="input" value={paperId} onChange={(e) => setPaperId(e.target.value)}>
                <option value="">Next unseen paper</option>
                <option value="new">Make me a new paper</option>
                {papers.map((p) => <option key={p.id} value={p.id}>{p.title}{p.seen ? ' (sat before)' : ''}</option>)}
              </select>
            </label>
            <label className="mock-check">
              <input type="checkbox" checked={short} onChange={(e) => setShort(e.target.checked)} />
              <span>Short version: a third of the time, not the real exam length</span>
            </label>
            <button className="btn btn-primary" disabled={busy} onClick={() => act(() => post('/mocks', { unit, paper_id: paperId, short }))}>Set up mock</button>
          </section>
          {list.length > 0 && (
            <section className="card card-pad">
              <h2>Your mocks</h2>
              <ul className="mock-lost">
                {list.map((m) => (
                  <li key={m.id}>
                    <span>
                      {m.title}{m.short && ' (short)'}<br />
                      <small className="mock-muted">
                        {m.totals ? `${m.totals.low}–${m.totals.high} out of ${m.totals.max}` : m.status === 'running' ? 'Running now' : m.status === 'marking' ? 'Ready to mark' : `${m.sittings[m.sitting].label} to sit`}
                      </small>
                    </span>
                    <Link className="btn btn-secondary" to={`/mock?unit=${unit}&id=${m.id}`}>Open</Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </div>
  )
}
