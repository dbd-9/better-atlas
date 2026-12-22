import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  CheckCircle2, ChevronRight, ClipboardList, Clock, FileText, History, Loader2, RotateCcw, Target, Undo2, X,
} from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { CheckStatusIcon, ErrorState, ScoreRing, Spinner } from '../components/ui'
import { MarkResult } from '../exam/Marks'
import { cls, formatWhen } from '../utils'
import type { GradeFeedback } from '../types'

type ClearedSnapshot = { fields: Record<string, string>; feedback: GradeFeedback | null }

export default function Unit3Lab() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { toast } = useToast()
  const [tasks, setTasks] = useState<any[] | null>(null)
  const [latest, setLatest] = useState<Record<string, any>>({})
  const [taskId, setTaskId] = useState(searchParams.get('task') || 'u3-pid')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [feedback, setFeedback] = useState<GradeFeedback | null>(null)
  const [cleared, setCleared] = useState<ClearedSnapshot | null>(null)
  const [attempts, setAttempts] = useState<any[]>([])
  const [checking, setChecking] = useState(false)
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)
  const resultRef = useRef<HTMLDivElement>(null)
  const [brief, setBrief] = useState(() => { try { return localStorage.getItem('atlas:u3:brief') || '' } catch { return '' } })
  useEffect(() => { try { localStorage.setItem('atlas:u3:brief', brief) } catch {} }, [brief])
  const newBrief = () => get('/practice/u3/brief').then((d) => setBrief(d.brief)).catch((e) => toast(e.message, 'error'))

  useEffect(() => {
    const paramTask = searchParams.get('task')
    if (paramTask && paramTask !== taskId && tasks?.some((t) => t.id === paramTask)) {
      setTaskId(paramTask)
    }
  }, [searchParams, tasks, taskId])

  useEffect(() => {
    get('/practice/u3/tasks')
      .then((d) => {
        setTasks(d.tasks)
        setLatest(d.latest || {})
        if (!d.tasks.find((t: any) => t.id === taskId) && d.tasks[0]) setTaskId(d.tasks[0].id)
      })
      .catch((e) => setError(e.message))
  }, [])

  const task = useMemo(() => tasks?.find((t) => t.id === taskId) || null, [tasks, taskId])

  useEffect(() => {
    if (!task) return
    setLoaded(false)
    setFeedback(null)
    let draft: Record<string, string> | null = null
    try {
      const raw = localStorage.getItem(`atlas:u3:${task.id}`)
      if (raw) draft = JSON.parse(raw)
    } catch {}
    let backup: ClearedSnapshot | null = null
    try {
      const raw = localStorage.getItem(`atlas:u3:${task.id}:cleared`)
      if (raw) {
        const parsed = JSON.parse(raw)
        if (parsed && parsed.fields && typeof parsed.fields === 'object') {
          backup = { fields: parsed.fields, feedback: parsed.feedback ?? null }
        }
      }
    } catch {}
    setCleared(backup)
    setFields(draft || {})
    get(`/attempts?tool=u3&scenario_id=${encodeURIComponent(task.id)}&limit=8`).then((d) => {
      setAttempts(d.attempts || [])
      if (d.attempts?.length) setLatest((prev) => ({ ...prev, [task.id]: { score: d.attempts[0].score, created_at: d.attempts[0].created_at } }))
    }).catch(() => {})
    window.setTimeout(() => setLoaded(true), 0)
  }, [task?.id])

  useEffect(() => {
    if (!task || !loaded) return
    try { localStorage.setItem(`atlas:u3:${task.id}`, JSON.stringify(fields)) } catch {}
  }, [fields, task?.id, loaded])

  const selectTask = (id: string) => {
    const next = new URLSearchParams(searchParams)
    next.set('task', id)
    setSearchParams(next, { replace: true })
    setTaskId(id)
  }

  const setField = (id: string, value: string) => setFields((prev) => ({ ...prev, [id]: value }))

  const reset = () => {
    if (!task) return
    const hasWork = Object.values(fields).some((v) => (v || '').trim().length > 0) || feedback !== null
    if (hasWork) {
      const snapshot: ClearedSnapshot = { fields: { ...fields }, feedback }
      setCleared(snapshot)
      try { localStorage.setItem(`atlas:u3:${task.id}:cleared`, JSON.stringify(snapshot)) } catch {}
    }
    setFields({}); setFeedback(null)
    try { localStorage.removeItem(`atlas:u3:${task.id}`) } catch {}
    toast(hasWork ? 'Workspace cleared — Restore cleared work brings it back' : 'Workspace cleared')
  }

  const restoreCleared = () => {
    if (!task || !cleared) return
    setFields(cleared.fields)
    setFeedback(cleared.feedback ?? null)
    setCleared(null)
    try { localStorage.removeItem(`atlas:u3:${task.id}:cleared`) } catch {}
    toast('Cleared work restored')
  }

  const dismissCleared = () => {
    if (!task) return
    setCleared(null)
    try { localStorage.removeItem(`atlas:u3:${task.id}:cleared`) } catch {}
  }

  const loadAttempt = (a: any) => {
    setFields(a.payload?.fields || {})
    if (a.payload?.brief) setBrief(a.payload.brief)
    setFeedback(a.feedback)
    toast(`Loaded attempt from ${formatWhen(a.created_at)}`)
  }

  const check = async () => {
    if (!task) return
    setChecking(true)
    try {
      const res = await post('/practice/u3/check', { task_id: task.id, fields, brief })
      setFeedback(res)
      setLatest((prev) => ({ ...prev, [task.id]: { score: res.score, created_at: new Date().toISOString() } }))
      const hist = await get(`/attempts?tool=u3&scenario_id=${encodeURIComponent(task.id)}&limit=8`)
      setAttempts(hist.attempts || [])
      toast(res.band)
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'u3' } }))
      if (res.plan_completed?.length) toast(`Plan task ticked: ${res.plan_completed[0].title}`)
      if (window.innerWidth < 1080) window.setTimeout(() => resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
    } catch (e: any) {
      toast(e.message || 'Could not check workspace', 'error')
    } finally {
      setChecking(false)
    }
  }

  if (error && !tasks) return <div className="card"><ErrorState message={error} /></div>
  if (!tasks) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading Unit 3 workspaces…</p></div></div>
  if (!task) return <div className="card empty-state"><h3>No Unit 3 task found</h3></div>

  const filledFields = task.fields.filter((f: any) => (fields[f.id] || '').trim().length > 3).length

  return (
    <div className="lab-shell">
      <div className="lab-top card">
        <div className="lab-scenario-switch">
          {tasks.map((t) => (
            <button key={t.id} className={cls('scenario-chip', t.id === task.id && 'active')} onClick={() => selectTask(t.id)}>
              <span className="scenario-chip-icon purple"><ClipboardList /></span>
              <span><strong>{t.title}</strong><small>{t.minutes} min · {t.marks} marks</small></span>
              {latest[t.id] && <span className={cls('scenario-score', latest[t.id].score >= 8 ? 'good' : latest[t.id].score >= 5 ? 'mid' : 'low')}>{latest[t.id].score}/10</span>}
            </button>
          ))}
        </div>
        <div className="lab-brief u3-brief">
          <label htmlFor="u3-brief">Project brief</label>
          <textarea id="u3-brief" className="textarea" rows={brief ? 7 : 2} maxLength={12000} value={brief} onChange={(e) => setBrief(e.target.value)} placeholder="Paste the brief from a past paper, or get a made-up project. Your answers are marked against it." />
          <button type="button" className="btn btn-secondary btn-sm" onClick={newBrief}>{brief ? 'Swap for a new project' : 'Give me a project'}</button>
        </div>
      </div>

      <div className="u3-grid">
        <div className="card u3-form-card">
          <div className="tp-toolbar">
            <div>
              <h2 className="card-title"><FileText /> {task.title}</h2>
              <div className="card-sub">{filledFields}/{task.fields.length} sections started · {task.description}</div>
            </div>
            <div className="tp-toolbar-actions">
              {cleared && (
                <span className="restore-clear-group">
                  <button type="button" className="btn btn-secondary btn-sm restore-cleared-btn" onClick={restoreCleared} title="Bring back the work you cleared">
                    <Undo2 /> Restore cleared work
                  </button>
                  <button type="button" className="icon-btn" onClick={dismissCleared} title="Dismiss restore" aria-label="Dismiss restore"><X /></button>
                </span>
              )}
              <button className="btn btn-ghost btn-sm" onClick={reset}><RotateCcw /> Clear</button>
              <button className="btn btn-primary" onClick={check} disabled={checking}>{checking ? <Loader2 className="spin" /> : <CheckCircle2 />} {checking ? 'Marking…' : 'Mark my work'}</button>
            </div>
          </div>
          <div className="u3-fields">
            {task.fields.map((f: any, i: number) => (
              <label key={f.id} className="u3-field">
                <div className="u3-field-head">
                  <span className="u3-field-num">{i + 1}</span>
                  <span className="u3-field-label">{f.label}</span>
                  {f.rows === 1 ? <input className="input input-sm" value={fields[f.id] || ''} onChange={(e) => setField(f.id, e.target.value)} placeholder={f.placeholder} /> : (
                    <textarea className={cls('textarea', f.id === 'tasks' || f.id === 'costs' || f.id === 'issues' ? 'mono' : '')} rows={f.rows || 3} value={fields[f.id] || ''} onChange={(e) => setField(f.id, e.target.value)} placeholder={f.placeholder} />
                  )}
                </div>
                <div className="u3-field-hint">{f.hint}</div>
              </label>
            ))}
          </div>
        </div>

        <aside className="stack u3-side" ref={resultRef}>
          <div className="card card-pad feedback-card">
            {feedback?.marked?.status === 'marked' ? <MarkResult result={feedback.marked} /> : feedback ? (
              <>
                <div className="feedback-head">
                  <ScoreRing score={feedback.score} max={10} size={86} subtitle="/ 10" />
                  <div style={{ flex: 1 }}>
                    <div className="eyebrow">Check result</div>
                    <h2 style={{ fontSize: 19 }}>{feedback.band}</h2>
                    <p>{feedback.summary}</p>
                  </div>
                </div>
                <div className="check-list compact">
                  {feedback.checks.map((c) => (
                    <div key={c.id} className={cls('check-item', c.status)}>
                      <CheckStatusIcon status={c.status} size={15} />
                      <div style={{ flex: 1 }}>
                        <div className="check-label">{c.label}</div>
                        {c.detail && <div className="check-detail">{c.detail}</div>}
                        {c.status !== 'pass' && <div className="check-hint">Fix: {c.hint}</div>}
                      </div>
                      <span className={cls('badge', c.status === 'pass' ? 'green' : c.status === 'partial' ? 'orange' : 'red')}>{c.status === 'pass' ? 'Pass' : c.status === 'partial' ? `${Math.round(c.got * 100)}%` : 'Missing'}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="feedback-empty compact-empty">
                <div className="feedback-empty-art purple"><Target /></div>
                <h2>Marked against the bands</h2>
                <p>Fill in the sections, then press <strong>Mark my work</strong>. It can take up to a minute.</p>
              </div>
            )}
          </div>

          <div className="card card-pad">
            <div className="card-header"><h3 className="card-title"><History /> Attempt history</h3><span className="card-sub">{attempts.length} saved</span></div>
            {attempts.length === 0 ? <p className="card-sub">No attempts yet. Your checks are stored here with the full feedback.</p> : (
              <div className="history-list">
                {attempts.map((a) => (
                  <button key={a.id} className="history-row" onClick={() => loadAttempt(a)}>
                    <span className={cls('attempt-score small', a.score >= 8 ? 'good' : a.score >= 5 ? 'mid' : 'low')}>{a.score}</span>
                    <span style={{ flex: 1, textAlign: 'left' }}><strong>{formatWhen(a.created_at)}</strong><small>{a.feedback?.band}</small></span>
                    <ChevronRight size={15} />
                  </button>
                ))}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  )
}
