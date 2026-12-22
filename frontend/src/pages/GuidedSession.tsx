import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowLeft, ArrowRight, Calendar, Check, CheckCircle2, Clock, Compass,
  Pause, Play, Plus, Sparkles, Square, Target, Timer,
} from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { Spinner } from '../components/ui'
import { formatSessionClock, useGuidedSession, type GuidedSessionPlan } from '../sessionContext'
import { cls, unitLabel } from '../utils'
import './session.css'

const QUICK_TIMES = [15, 30, 45, 60, 90, 120]

export default function GuidedSession() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const {
    session,
    loading,
    justCompleted,
    clearCompleted,
    startGuidedSession,
    nextStep,
    prevStep,
    jumpToStep,
    togglePause,
    addMinutes,
    toggleMicroStep,
    endSession,
  } = useGuidedSession()

  const [minutes, setMinutes] = useState(45)
  const [focus, setFocus] = useState<'auto' | 'unit4' | 'unit3'>('auto')
  const [energy, setEnergy] = useState<'normal' | 'light'>('normal')
  const [busy, setBusy] = useState(false)

  const startCustom = async (mins = minutes) => {
    setBusy(true)
    try {
      const plan = await post<GuidedSessionPlan>('/schedule/session/plan', {
        minutes: Math.max(10, Math.min(240, Number(mins) || 45)),
        focus,
        energy,
      })
      await startGuidedSession({ ...plan, title: `${plan.total_minutes}-min Guided Session` })
    } catch (e: any) {
      toast(e.message || 'Could not start session', 'error')
    } finally {
      setBusy(false)
    }
  }

  const startTodayPlan = async () => {
    setBusy(true)
    try {
      const cal = await get<any>('/schedule/calendar?days=7')
      const today = cal.days?.[0]
      if (!today || !today.tasks?.length) {
        toast('Today has no tasks scheduled — try entering your available minutes instead.', 'info')
        return
      }
      await startGuidedSession({
        id: `today-${today.date}`,
        title: "Today's Guided Plan",
        source: 'daily_plan',
        total_minutes: today.total_minutes,
        blocks: today.tasks,
      })
    } catch (e: any) {
      toast(e.message || 'Could not load today’s plan', 'error')
    } finally {
      setBusy(false)
    }
  }

  if (loading) {
    return <div className="page" style={{ display: 'flex', justifyContent: 'center', padding: 60 }}><Spinner size={28} /></div>
  }

  if (!session && justCompleted) {
    return (
      <div className="page session-page">
        <section className="card card-pad session-complete-card">
          <div className="complete-badge"><CheckCircle2 size={34} /></div>
          <h1>Session complete</h1>
          <p className="card-sub">
            You finished <strong>{justCompleted.title}</strong> ({justCompleted.total_minutes} minutes across {justCompleted.blocks.length} guided steps).
          </p>
          <div className="complete-actions">
            <button className="btn btn-primary" onClick={() => { clearCompleted(); navigate('/schedule') }}>
              <Calendar /> View calendar &amp; schedule
            </button>
            <button className="btn btn-secondary" onClick={() => { clearCompleted(); navigate('/') }}>
              Back to Overview
            </button>
          </div>
        </section>
      </div>
    )
  }

  if (!session) {
    return (
      <div className="page session-page">
        <div className="session-empty-head">
          <div>
            <h1 className="page-title">Guided Study Session</h1>
            <p className="page-sub">No guesswork. Tell Atlas how much time you have and it will walk you through every step with a live timer and checklist.</p>
          </div>
          <button className="btn btn-secondary" onClick={() => navigate('/schedule')}>
            <Calendar /> Full calendar
          </button>
        </div>

        <div className="session-start-grid">
          <section className="card card-pad session-start-card">
            <h2><Timer size={18} /> How much time do you have right now?</h2>
            <p className="card-sub">Pick a preset or enter exact minutes (10–240).</p>

            <div className="quick-times">
              {QUICK_TIMES.map((m) => (
                <button
                  key={m}
                  type="button"
                  className={cls('preset-pill', minutes === m && 'active')}
                  onClick={() => setMinutes(m)}
                >
                  {m} min
                </button>
              ))}
              <div className="custom-min-wrap">
                <input
                  type="number"
                  min={10}
                  max={240}
                  value={minutes}
                  onChange={(e) => setMinutes(Number(e.target.value))}
                  aria-label="Custom minutes"
                />
                <span>min</span>
              </div>
            </div>

            <div className="session-option-row">
              <div>
                <span className="opt-label">Focus</span>
                <div className="seg-row">
                  {([['auto', 'Smart mix'], ['unit4', 'Unit 4'], ['unit3', 'Unit 3']] as const).map(([v, l]) => (
                    <button key={v} type="button" className={cls('seg-btn', focus === v && 'active')} onClick={() => setFocus(v)}>{l}</button>
                  ))}
                </div>
              </div>
              <div>
                <span className="opt-label">Energy</span>
                <div className="seg-row">
                  {([['normal', 'Normal'], ['light', 'Light / Tired']] as const).map(([v, l]) => (
                    <button key={v} type="button" className={cls('seg-btn', energy === v && 'active')} onClick={() => setEnergy(v)}>{l}</button>
                  ))}
                </div>
              </div>
            </div>

            <button className="btn btn-primary btn-block" onClick={() => startCustom()} disabled={busy}>
              <Play /> {busy ? 'Building session…' : `Plan & start ${minutes}-min guided session`}
            </button>
          </section>

          <section className="card card-pad session-start-card">
            <h2><Sparkles size={18} /> Follow today’s scheduled plan</h2>
            <p className="card-sub">
              Load today’s tasks from your study calendar into the guided coach with step-by-step checklists and timers.
            </p>
            <div style={{ flex: 1 }} />
            <button className="btn btn-secondary btn-block" onClick={startTodayPlan} disabled={busy}>
              <Compass /> Start Today’s Plan
            </button>
          </section>
        </div>
      </div>
    )
  }

  const idx = session.current_index
  const block = session.blocks[idx] || session.blocks[0]
  const checked = session.checked_steps[String(idx)] || []
  const totalSecs = (block.minutes || 5) * 60
  const pct = Math.max(0, Math.min(100, ((totalSecs - session.step_seconds_left) / totalSecs) * 100))
  const nextUnchecked = block.steps.findIndex((_, i) => !checked.includes(i))

  return (
    <div className="page session-page">
      <div className="session-top-bar">
        <div>
          <span className="badge unit4">Step {idx + 1} of {session.blocks.length}</span>
          <h1 className="page-title" style={{ marginTop: 6 }}>{session.title}</h1>
        </div>
        <div className="session-top-actions">
          <button className="btn btn-ghost btn-sm" onClick={() => navigate('/schedule')}><Calendar /> Schedule</button>
          <button className="btn btn-ghost btn-sm" onClick={() => endSession('ended')}><Square /> End session</button>
        </div>
      </div>

      <div className="session-runner-grid">
        {/* Stepper */}
        <aside className="card card-pad session-stepper" aria-label="Session steps">
          <div className="stepper-head">
            <strong>Session timeline</strong>
            <span>{session.total_minutes} min total</span>
          </div>
          <div className="stepper-list">
            {session.blocks.map((b, i) => {
              const isCurrent = i === idx
              const isDone = Boolean(b.done) || i < idx
              return (
                <button
                  key={i}
                  type="button"
                  onClick={() => jumpToStep(i)}
                  className={cls('stepper-item', isCurrent && 'current', isDone && 'done')}
                >
                  <span className="stepper-num">{isDone && !isCurrent ? <Check size={13} /> : i + 1}</span>
                  <div className="stepper-body">
                    <div className="stepper-title">{b.title}</div>
                    <div className="stepper-meta">
                      <Clock size={11} /> {b.start_clock}–{b.end_clock} · {b.minutes}m · {b.kind === 'break' ? 'Break' : unitLabel(b.unit_id)}
                    </div>
                  </div>
                </button>
              )
            })}
          </div>
        </aside>

        {/* Active Coach Card */}
        <section className="card card-pad coach-main-card">
          <div className="coach-timer-row">
            <div>
              <span className={cls('badge', block.unit_id === 'unit3' ? 'unit3' : 'unit4')}>
                {block.kind === 'break' ? 'Guided Break' : unitLabel(block.unit_id)}
              </span>
              <h2>{block.title}</h2>
              <p className="card-sub">{block.detail}</p>
            </div>
            <div className="coach-clock-box">
              <div className={cls('coach-clock', session.paused && 'paused')}>
                {formatSessionClock(session.step_seconds_left)}
              </div>
              <div className="coach-clock-controls">
                <button className="btn btn-secondary btn-sm" onClick={togglePause}>
                  {session.paused ? <><Play size={14} /> Resume</> : <><Pause size={14} /> Pause</>}
                </button>
                <button className="btn btn-ghost btn-sm" onClick={() => addMinutes(2)}>
                  <Plus size={14} /> 2 min
                </button>
              </div>
            </div>
          </div>

          <div className="progress" style={{ margin: '6px 0 14px' }}>
            <span style={{ width: `${pct}%` }} />
          </div>

          <div className="coach-goal-box">
            <Target size={16} />
            <div>
              <strong>Goal for this block</strong>
              <p>{block.goal}</p>
            </div>
          </div>

          <div className="coach-checklist-box">
            <div className="coach-checklist-head">
              <strong>Do these steps in order</strong>
              <span>{checked.length} / {block.steps.length} done</span>
            </div>
            <div className="coach-steps">
              {block.steps.map((stepText, mIdx) => {
                const isChecked = checked.includes(mIdx)
                const isNext = mIdx === nextUnchecked
                return (
                  <button
                    key={mIdx}
                    type="button"
                    onClick={() => toggleMicroStep(idx, mIdx)}
                    className={cls('coach-step-row', isChecked && 'checked', isNext && 'next-up')}
                  >
                    <span className="coach-check">{isChecked ? <Check size={14} /> : mIdx + 1}</span>
                    <span className="coach-step-text">{stepText}</span>
                    {isNext && <span className="badge unit4">Do now</span>}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="coach-done-criteria">
            <CheckCircle2 size={15} /> <span><strong>Done when:</strong> {block.done_criteria}</span>
          </div>

          <div className="coach-footer-actions">
            <button className="btn btn-ghost" onClick={prevStep} disabled={idx === 0}>
              <ArrowLeft /> Previous
            </button>
            <div className="coach-footer-right">
              {block.route && (
                <button className="btn btn-secondary" onClick={() => navigate(block.route)}>
                  Open task (Coach Bar stays on top) <ArrowRight />
                </button>
              )}
              <button className="btn btn-primary" onClick={nextStep}>
                <CheckCircle2 /> {idx + 1 >= session.blocks.length ? 'Finish session' : 'Mark step done & Next'}
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
