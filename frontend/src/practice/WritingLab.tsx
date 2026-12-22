import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CheckCircle2, Loader2, Plus, X } from 'lucide-react'
import { get, post } from '../api'
import { ErrorState, Markdown, Spinner } from '../components/ui'
import { MarkResult, type Marked } from '../exam/Marks'
import { cls } from '../utils'
import './writing.css'

type TaskId = 'pseudocode' | 'testing' | 'evaluation'
interface Field { id: string; label: string; hint: string }
interface Task { id: TaskId; title: string; marks: number; time: string; instruction: string; starter: string; fields: Field[] }
interface Scenario { id: string; topic: string; series: string; context: string; key_facts: string[] }
interface Rubric { criteria: { id: string; label: string; bands: { band: number; low: number; high: number; text: string }[] }[]; notes: string }
interface Data { tasks: Task[]; scenarios: Scenario[]; rubrics: Record<TaskId, Rubric>; latest: Partial<Record<TaskId, { score: number }>> }
type Row = Record<string, string>
interface Draft { fields: Record<string, string>; rows: Row[]; result?: Marked; previous?: Marked }

const MAX_ANSWER = 24000
const MAX_CODE = 9000

// Kept outside the component so typed work and in-flight marking survive switching tabs, even if storage is full.
const cache = new Map<string, Draft>()
const marking = new Set<string>()
const notes = new Map<string, Marked>()
const listeners = new Set<() => void>()
let version = 0
const changed = () => { version += 1; listeners.forEach((l) => l()) }
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l) } }

function load(key: string): Draft {
  let draft = cache.get(key)
  if (!draft) {
    draft = { fields: {}, rows: [{}] }
    try {
      const saved = JSON.parse(localStorage.getItem(key) || 'null')
      if (saved?.fields && Array.isArray(saved.rows)) draft = saved as Draft
    } catch {}
    cache.set(key, draft)
  }
  return draft
}

function update(key: string, change: (d: Draft) => Draft) {
  const next = change(load(key))
  cache.set(key, next)
  try { localStorage.setItem(key, JSON.stringify(next)) } catch {}
  changed()
}

/** The draft as the readable text the marker sees. Empty boxes are left out. */
function toText(task: Task, draft: Draft): string {
  if (task.id === 'pseudocode') return draft.fields.text || ''
  const filled = (values: Record<string, string>) =>
    task.fields.filter((f) => values[f.id]?.trim()).map((f) => `${f.label}:\n${values[f.id].trim()}`)
  if (task.id === 'evaluation') return filled(draft.fields).join('\n\n')
  return draft.rows.map(filled).filter((lines) => lines.length).map((lines, i) => `Test ${i + 1}\n${lines.join('\n')}`).join('\n\n')
}

const range = (r: Marked) => (r.low === r.high ? `${r.high}` : `${r.low}–${r.high}`)

export default function WritingLab() {
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState('')
  const [scenarioId, setScenarioId] = useState(() => {
    try { return localStorage.getItem('atlas:writing:scenario') || '' } catch { return '' }
  })
  const escaped = useRef(false)
  useSyncExternalStore(subscribe, () => version)

  useEffect(() => {
    get<Data>('/practice/writing').then(setData).catch((e) => setError(e.message))
  }, [])

  if (error) return <div className="card"><ErrorState message={error} /></div>
  if (!data) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading writing tasks…</p></div></div>

  const task = data.tasks.find((t) => t.id === params.get('task')) || data.tasks[0]
  const scenario = data.scenarios.find((s) => s.id === scenarioId) || data.scenarios[0]
  if (!task || !scenario) return <div className="card empty-state"><h3>No writing tasks found</h3></div>

  const key = `atlas:writing:${task.id}:${scenario.id}`
  // The program is shared by testing and evaluation for one scenario.
  const codeKey = `atlas:writing:code:${scenario.id}`
  const draft = load(key)
  const code = load(codeKey).fields.code || ''
  const busy = marking.has(key)
  const note = notes.get(key)
  const answer = toText(task, draft)
  const latest = data.latest[task.id]

  const selectTask = (id: TaskId) => {
    const next = new URLSearchParams(params)
    next.set('task', id)
    setParams(next, { replace: true })
  }
  const selectScenario = (id: string) => {
    setScenarioId(id)
    try { localStorage.setItem('atlas:writing:scenario', id) } catch {}
  }
  const setField = (id: string, value: string) => update(key, (d) => ({ ...d, fields: { ...d.fields, [id]: value } }))
  const setRows = (change: (rows: Row[]) => Row[]) => update(key, (d) => ({ ...d, rows: change(d.rows) }))

  const onTab = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Escape') { escaped.current = true; return }
    if (e.key === 'Shift') return
    const leave = escaped.current
    escaped.current = false
    if (e.key !== 'Tab' || e.shiftKey || e.altKey || e.ctrlKey || e.metaKey || leave) return
    e.preventDefault()
    // execCommand keeps undo working.
    if (!document.execCommand('insertText', false, '    ')) {
      const box = e.currentTarget
      box.setRangeText('    ', box.selectionStart, box.selectionEnd, 'end')
      setField('text', box.value)
    }
  }

  const submit = async () => {
    marking.add(key)
    notes.delete(key)
    changed()
    const fail = (message: string): Marked => ({ status: 'unmarked', reason: 'error', message, activity_id: '', label: '', max: task.marks })
    try {
      if (answer.length > MAX_ANSWER) throw new Error(`Shorten your answer to ${MAX_ANSWER.toLocaleString('en-GB')} characters or fewer.`)
      const res = await post<Marked>('/practice/writing/mark', {
        task: task.id, scenario_id: scenario.id, answer, code: task.id === 'pseudocode' ? '' : code,
      })
      if (res.status === 'marked') {
        update(key, (d) => ({ ...d, result: res, previous: d.result }))
        setData((d) => d && { ...d, latest: { ...d.latest, [task.id]: { score: res.score! } } })
        window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: task.id } }))
      } else {
        notes.set(key, res)
      }
    } catch (e: any) {
      notes.set(key, fail(e.message || 'Marking failed. Your work is still here.'))
    } finally {
      marking.delete(key)
      changed()
    }
  }

  return (
    <div className="wr">
      <div className="seg" role="group" aria-label="Writing task">
        {data.tasks.map((t) => (
          <button key={t.id} type="button" className={cls(t.id === task.id && 'active')} aria-pressed={t.id === task.id} onClick={() => selectTask(t.id)}>{t.title}</button>
        ))}
      </div>

      <div className="card card-pad wr-stack">
        <label className="wr-field">Scenario
          <select className="select" value={scenario.id} onChange={(e) => selectScenario(e.target.value)}>
            {data.scenarios.map((s) => <option key={s.id} value={s.id}>{s.topic} · {s.series}</option>)}
          </select>
        </label>
        <Markdown>{scenario.context}</Markdown>
        <Markdown>{scenario.key_facts.map((f) => `- ${f}`).join('\n')}</Markdown>
      </div>

      <div className="card card-pad wr-stack">
        <div className="wr-head">
          <h2 className="card-title">{task.title}</h2>
          <p className="wr-sub">{task.marks} marks · {task.time}{latest ? ` · last score ${latest.score}/10` : ''}</p>
        </div>
        <p>{task.instruction}</p>

        {task.id !== 'pseudocode' && (
          <details>
            <summary>Your program (optional){code.trim() ? ' · added' : ''}</summary>
            <label className="wr-field">
              <small>Paste the program you are writing about. It helps the marker and isn’t marked itself.</small>
              <textarea className="textarea wr-code" rows={10} maxLength={MAX_CODE} spellCheck={false} value={code}
                onChange={(e) => update(codeKey, (d) => ({ ...d, fields: { code: e.target.value } }))} />
            </label>
          </details>
        )}

        {task.id === 'pseudocode' && (
          <label className="wr-field">
            <small>Tab indents. Press Escape, then Tab, to move on.</small>
            <textarea key={key} className="textarea wr-code" rows={20} spellCheck={false} aria-label="Your pseudocode" placeholder={task.starter}
              value={draft.fields.text || ''} onKeyDown={onTab} onChange={(e) => setField('text', e.target.value)} />
          </label>
        )}

        {task.id === 'evaluation' && task.fields.map((f) => (
          <label key={f.id} className="wr-field">
            {f.label}
            <small>{f.hint}</small>
            <textarea className="textarea" rows={6} value={draft.fields[f.id] || ''} onChange={(e) => setField(f.id, e.target.value)} />
          </label>
        ))}

        {task.id === 'testing' && (
          <div className="wr-rows">
            <div className="wr-row wr-labels" aria-hidden="true" style={{ border: 0, padding: 0 }}>
              {task.fields.map((f) => <div key={f.id}>{f.label}</div>)}
            </div>
            {draft.rows.map((row, i) => (
              <div key={i} className="wr-row">
                {task.fields.map((f) => (
                  <label key={f.id}>
                    <span>{f.label}</span>
                    <textarea className="textarea" rows={3} placeholder={f.hint} value={row[f.id] || ''}
                      onChange={(e) => setRows((rows) => rows.map((r, j) => (j === i ? { ...r, [f.id]: e.target.value } : r)))} />
                  </label>
                ))}
                <button type="button" className="icon-btn" aria-label={`Remove test ${i + 1}`} title="Remove row" disabled={draft.rows.length === 1}
                  onClick={() => {
                    if (Object.values(row).some((v) => v.trim()) && !window.confirm(`Remove test ${i + 1}?`)) return
                    setRows((rows) => rows.filter((_, j) => j !== i))
                  }}><X size={15} /></button>
              </div>
            ))}
            <div><button type="button" className="btn btn-secondary btn-sm" onClick={() => setRows((rows) => [...rows, {}])}><Plus size={14} /> Add row</button></div>
          </div>
        )}

        <div className="wr-actions">
          <button type="button" className="btn btn-primary" onClick={submit} disabled={busy || !answer.trim()}>
            {busy ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />} Mark it
          </button>
          {busy && <span className="wr-sub" role="status">Marking… this can take up to a minute</span>}
        </div>
      </div>

      {(note || draft.result) && (
        <div className="card card-pad wr-stack">
          {note && <MarkResult result={note} />}
          {draft.result && (
            <>
              {draft.previous && <p className="wr-sub">Before: <b>{range(draft.previous)}</b> · Now: <b>{range(draft.result)}</b> out of {draft.result.max}</p>}
              <MarkResult result={draft.result} />
            </>
          )}
        </div>
      )}

      <div className="card card-pad">
        <details>
          <summary>What each band looks like</summary>
          {data.rubrics[task.id].criteria.map((c) => (
            <ul key={c.id} className="wr-bands">
              {[...c.bands].reverse().map((b) => <li key={b.band}><b>{b.low}–{b.high} marks:</b> {b.text}</li>)}
            </ul>
          ))}
          {data.rubrics[task.id].notes && <p className="wr-sub">{data.rubrics[task.id].notes}</p>}
        </details>
      </div>
    </div>
  )
}
