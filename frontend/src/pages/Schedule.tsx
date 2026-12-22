import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowRight, Calendar as CalendarIcon, Check, CheckCircle2, ChevronLeft, ChevronRight,
  Clock, Compass, ListChecks, MapPin, Pause, Play, Sparkles, Timer, Zap,
} from 'lucide-react'
import { get, patch, post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, Spinner } from '../components/ui'
import { useGuidedSession, type GuidedSessionPlan } from '../sessionContext'
import { cls, formatDateWithDay, formatTime, unitLabel } from '../utils'
import './schedule.css'

interface CalendarTask {
  key: string
  slot: string
  title: string
  unit_id: string
  minutes: number
  route: string
  detail: string
  kind: string
  date: string
  done: boolean
  activity: string
  start_offset: number
  end_offset: number
  start_clock: string
  end_clock: string
  goal: string
  steps: string[]
  done_criteria: string
}

interface CalendarDay {
  date: string
  weekday: string
  day_num: number
  month_label: string
  is_today: boolean
  is_past: boolean
  phase: string
  phase_label: string
  paused: boolean
  daily_cap: number
  has_custom_cap: boolean
  preferred_start_time: string
  exams: any[]
  tasks: CalendarTask[]
  total_minutes: number
  done_minutes: number
  task_count: number
  completed_count: number
  all_done: boolean
  split_label: string
}

interface CalendarResponse {
  today: string
  start_date: string
  end_date: string
  default_daily_minutes: number
  prefs: { preferred_start_time: string; day_minutes: Record<string, number> }
  sessions: any[]
  days: CalendarDay[]
}

const PRESET_MINUTES = [15, 30, 45, 60, 90, 120]

export default function Schedule() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const { session, startGuidedSession } = useGuidedSession()

  const [cal, setCal] = useState<CalendarResponse | null>(null)
  const [error, setError] = useState('')
  const [selectedDate, setSelectedDate] = useState('')
  const [weekOffset, setWeekOffset] = useState(0)
  const [expandedTask, setExpandedTask] = useState<string>('')

  // Custom time-boxed session builder state
  const [minutesInput, setMinutesInput] = useState(45)
  const [focusInput, setFocusInput] = useState<'auto' | 'unit4' | 'unit3'>('auto')
  const [energyInput, setEnergyInput] = useState<'normal' | 'light'>('normal')
  const [previewPlan, setPreviewPlan] = useState<GuidedSessionPlan | null>(null)
  const [planning, setPlanning] = useState(false)
  const [starting, setStarting] = useState(false)

  // Day customization state
  const [startTimeInput, setStartTimeInput] = useState('17:00')
  const [dayCapInput, setDayCapInput] = useState<string>('')
  const [savingPrefs, setSavingPrefs] = useState(false)

  const loadCalendar = useCallback(() => {
    setError('')
    get<CalendarResponse>('/schedule/calendar?days=42')
      .then((d) => {
        setCal(d)
        setStartTimeInput(d.prefs?.preferred_start_time || '17:00')
        setSelectedDate((prev) => prev || d.today)
      })
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    loadCalendar()
    const onUpdate = () => loadCalendar()
    window.addEventListener('atlas:progress-updated', onUpdate)
    return () => window.removeEventListener('atlas:progress-updated', onUpdate)
  }, [loadCalendar])

  const selectedDay = useMemo(() => {
    if (!cal) return null
    return cal.days.find((d) => d.date === selectedDate) || cal.days[0] || null
  }, [cal, selectedDate])

  useEffect(() => {
    if (selectedDay) {
      setDayCapInput(String(selectedDay.daily_cap))
    }
  }, [selectedDay?.date, selectedDay?.daily_cap])

  const visibleDays = useMemo(() => {
    if (!cal) return []
    // Show 28 days (4 weeks) starting at weekOffset * 7
    const start = Math.max(0, Math.min(cal.days.length - 28, weekOffset * 7))
    return cal.days.slice(start, start + 28)
  }, [cal, weekOffset])

  const generatePlan = async (mins = minutesInput, focus = focusInput, energy = energyInput) => {
    const clamped = Math.max(10, Math.min(240, Number(mins) || 45))
    setMinutesInput(clamped)
    setPlanning(true)
    try {
      const plan = await post<GuidedSessionPlan>('/schedule/session/plan', {
        minutes: clamped,
        focus,
        energy,
      })
      setPreviewPlan(plan)
    } catch (e: any) {
      toast(e.message || 'Could not build session plan', 'error')
    } finally {
      setPlanning(false)
    }
  }

  useEffect(() => {
    generatePlan(45, 'auto', 'normal')
  }, [])

  const launchGuided = async (plan: GuidedSessionPlan, title?: string) => {
    if (session && !window.confirm(`You already have "${session.title}" running. Replace it with this session?`)) return
    setStarting(true)
    try {
      await startGuidedSession({ ...plan, title: title || `${plan.total_minutes}-min Guided Session` })
      navigate('/session')
    } catch (e: any) {
      toast(e.message || 'Could not start guided session', 'error')
    } finally {
      setStarting(false)
    }
  }

  const launchDayAsSession = async (day: CalendarDay) => {
    if (!day.tasks.length) return
    const blocks = day.tasks.map((t, i) => ({
      step_index: i,
      // Only today's tasks can be ticked, and keys repeat across days.
      key: day.is_today ? t.key : undefined,
      date: t.date,
      title: t.title,
      unit_id: t.unit_id,
      minutes: t.minutes,
      route: t.route,
      detail: t.detail,
      kind: t.kind,
      activity: t.activity,
      start_offset: t.start_offset,
      end_offset: t.end_offset,
      start_clock: t.start_clock,
      end_clock: t.end_clock,
      goal: t.goal,
      steps: t.steps,
      done_criteria: t.done_criteria,
      done: t.done,
    }))
    await launchGuided(
      {
        id: `day-${day.date}`,
        title: day.is_today ? "Today's Guided Plan" : `Schedule for ${formatDateWithDay(day.date)}`,
        source: 'calendar',
        total_minutes: day.total_minutes,
        blocks,
      },
      day.is_today ? "Today's Guided Plan" : `${formatDateWithDay(day.date)} Plan`,
    )
  }

  const togglePauseDay = async (day: CalendarDay) => {
    try {
      await post('/plan/pause', { date: day.date, paused: !day.paused })
      toast(day.paused ? `Resumed ${formatDateWithDay(day.date)}` : `Paused ${formatDateWithDay(day.date)}`)
      loadCalendar()
    } catch (e: any) {
      toast(e.message || 'Could not update day', 'error')
    }
  }

  const saveDaySettings = async () => {
    if (!selectedDay) return
    setSavingPrefs(true)
    try {
      const cap = Math.max(15, Math.min(240, Number(dayCapInput) || cal?.default_daily_minutes || 60))
      await patch('/schedule/prefs', {
        preferred_start_time: startTimeInput,
        day_minutes: { [selectedDay.date]: cap },
      })
      toast('Schedule preferences saved')
      loadCalendar()
    } catch (e: any) {
      toast(e.message || 'Could not save preferences', 'error')
    } finally {
      setSavingPrefs(false)
    }
  }

  if (error) return <div className="page"><div className="card"><ErrorState message={error} onRetry={loadCalendar} /></div></div>
  if (!cal) return <div className="page" style={{ display: 'flex', justifyContent: 'center', padding: 60 }}><Spinner size={28} /></div>

  return (
    <div className="page schedule-page">
      <div className="schedule-header">
        <div>
          <h1 className="page-title">Calendar &amp; Study Schedule</h1>
          <p className="page-sub">
            Tell Atlas how much time you have right now for a step-by-step session, or inspect your full day-by-day calendar leading up to your exams.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => navigate('/session')}>
          <Compass /> Open Guided Coach
        </button>
      </div>

      {/* Section 1: Time-input session planner */}
      <section className="card card-pad builder-card">
        <div className="builder-head">
          <div>
            <h2><Timer size={18} /> How much time do you have right now?</h2>
            <p className="card-sub">Enter your available minutes and Atlas will build an exact, minute-by-minute session telling you what to do at each step.</p>
          </div>
          {previewPlan && (
            <span className="badge unit4">{previewPlan.start_clock} – {previewPlan.end_clock} · {previewPlan.blocks.length} steps</span>
          )}
        </div>

        <div className="builder-controls">
          <div className="builder-field">
            <label htmlFor="session-minutes">Minutes available</label>
            <div className="preset-row">
              {PRESET_MINUTES.map((m) => (
                <button
                  key={m}
                  type="button"
                  className={cls('preset-pill', minutesInput === m && 'active')}
                  onClick={() => generatePlan(m, focusInput, energyInput)}
                >
                  {m}m
                </button>
              ))}
              <div className="custom-min-wrap">
                <input
                  id="session-minutes"
                  type="number"
                  min={10}
                  max={240}
                  value={minutesInput}
                  onChange={(e) => setMinutesInput(Number(e.target.value))}
                />
                <span>min</span>
              </div>
            </div>
          </div>

          <div className="builder-field">
            <label>Focus</label>
            <div className="seg-row">
              {([
                ['auto', 'Smart mix'],
                ['unit4', 'Unit 4'],
                ['unit3', 'Unit 3'],
              ] as const).map(([val, label]) => (
                <button
                  key={val}
                  type="button"
                  className={cls('seg-btn', focusInput === val && 'active')}
                  onClick={() => { setFocusInput(val); generatePlan(minutesInput, val, energyInput) }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="builder-field">
            <label>Energy</label>
            <div className="seg-row">
              {([
                ['normal', 'Normal'],
                ['light', 'Light / Tired'],
              ] as const).map(([val, label]) => (
                <button
                  key={val}
                  type="button"
                  className={cls('seg-btn', energyInput === val && 'active')}
                  onClick={() => { setEnergyInput(val); generatePlan(minutesInput, focusInput, val) }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="builder-submit">
            <button type="button" className="btn btn-secondary" onClick={() => generatePlan()} disabled={planning}>
              <Sparkles /> {planning ? 'Planning…' : 'Plan session'}
            </button>
            {previewPlan && (
              <button type="button" className="btn btn-primary" onClick={() => launchGuided(previewPlan)} disabled={starting}>
                <Play /> {starting ? 'Starting…' : 'Start Guided Session'}
              </button>
            )}
          </div>
        </div>

        {previewPlan && (
          <div className="preview-timeline">
            {previewPlan.blocks.map((b, i) => (
              <div key={i} className={cls('preview-block', b.kind === 'break' && 'is-break')}>
                <div className="preview-time">
                  <span>{b.start_clock}</span>
                  <small>{b.minutes}m</small>
                </div>
                <div className="preview-body">
                  <div className="preview-title-row">
                    <span className={cls('dot', b.unit_id === 'unit3' ? 'unit3' : 'unit4')} />
                    <strong>{b.title}</strong>
                    <span className="badge outline">{b.kind === 'break' ? 'Break' : unitLabel(b.unit_id)}</span>
                  </div>
                  <p className="preview-goal">{b.goal}</p>
                  <div className="preview-first-step">
                    <Zap size={12} /> <span>Step 1: {b.steps[0]}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Section 2: Multi-day Calendar + Detailed Day Schedule */}
      <div className="schedule-split">
        <section className="card card-pad calendar-card">
          <div className="calendar-head">
            <div>
              <h2><CalendarIcon size={18} /> 4-Week Study Calendar</h2>
              <p className="card-sub">Click any day to see its time-slotted schedule and exact step-by-step instructions.</p>
            </div>
            <div className="calendar-nav">
              <button className="icon-btn" onClick={() => setWeekOffset((w) => Math.max(0, w - 1))} disabled={weekOffset === 0} aria-label="Earlier week"><ChevronLeft /></button>
              <button className="btn btn-ghost btn-sm" onClick={() => { setWeekOffset(0); setSelectedDate(cal.today) }}>Today</button>
              <button className="icon-btn" onClick={() => setWeekOffset((w) => Math.min(2, w + 1))} disabled={weekOffset >= 2} aria-label="Later week"><ChevronRight /></button>
            </div>
          </div>

          <div className="calendar-grid">
            {visibleDays.map((d) => {
              const selected = d.date === selectedDay?.date
              const hasExam = d.exams.length > 0
              return (
                <button
                  key={d.date}
                  type="button"
                  onClick={() => setSelectedDate(d.date)}
                  className={cls(
                    'cal-cell',
                    selected && 'selected',
                    d.is_today && 'today',
                    d.paused && 'paused',
                    hasExam && 'has-exam',
                    d.all_done && 'all-done',
                  )}
                >
                  <div className="cal-cell-top">
                    <span className="cal-weekday">{d.weekday}</span>
                    <span className="cal-daynum">{d.day_num} {d.day_num === 1 || d.is_today ? d.month_label.split(' ')[0] : ''}</span>
                  </div>

                  {d.exams.map((ex) => (
                    <div key={ex.id} className={cls('cal-exam-tag', ex.unit_id)}>
                      {ex.unit_id === 'unit4' ? 'U4 Exam' : 'U3 Exam'} · {formatTime(ex.start_time)}
                    </div>
                  ))}

                  <div className="cal-cell-meta">
                    {d.paused ? (
                      <span className="cal-status paused">Paused</span>
                    ) : d.all_done ? (
                      <span className="cal-status done"><Check size={11} /> Done</span>
                    ) : (
                      <span className="cal-mins">{d.total_minutes}m · {d.task_count} tasks</span>
                    )}
                  </div>

                  <div className="cal-dots">
                    {d.tasks.slice(0, 4).map((t) => (
                      <span key={t.key} className={cls('dot', t.unit_id === 'unit3' ? 'unit3' : 'unit4', t.done && 'done')} />
                    ))}
                  </div>
                </button>
              )
            })}
          </div>
        </section>

        {/* Detailed Day Schedule Panel */}
        {selectedDay && (
          <aside className="card card-pad day-detail-card" aria-label="Selected day schedule">
            <div className="day-detail-head">
              <div>
                <span className={cls('badge', selectedDay.is_today ? 'unit4' : 'outline')}>
                  {selectedDay.is_today ? 'Today' : selectedDay.phase_label}
                </span>
                <h2>{formatDateWithDay(selectedDay.date)}</h2>
                <p className="card-sub">{selectedDay.split_label} · {selectedDay.total_minutes} min planned</p>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => togglePauseDay(selectedDay)}>
                {selectedDay.paused ? <><Play size={14} /> Resume</> : <><Pause size={14} /> Pause day</>}
              </button>
            </div>

            {selectedDay.exams.length > 0 && (
              <div className="day-exams-box">
                {selectedDay.exams.map((ex) => (
                  <div key={ex.id} className={cls('day-exam-row', ex.unit_id)}>
                    <strong>{ex.label}</strong>
                    <span><Clock size={12} /> {formatTime(ex.start_time)} – {formatTime(ex.end_time)} {ex.room && <><MapPin size={12} /> Room {ex.room}</>}</span>
                  </div>
                ))}
              </div>
            )}

            <div className="day-prefs-row">
              <label>
                <span>Start time</span>
                <input type="time" value={startTimeInput} onChange={(e) => setStartTimeInput(e.target.value)} />
              </label>
              <label>
                <span>Day budget (min)</span>
                <input type="number" min={15} max={240} value={dayCapInput} onChange={(e) => setDayCapInput(e.target.value)} />
              </label>
              <button className="btn btn-secondary btn-sm" onClick={saveDaySettings} disabled={savingPrefs}>
                {savingPrefs ? 'Saving…' : 'Update'}
              </button>
            </div>

            {selectedDay.paused ? (
              <div className="day-paused-empty">
                <Pause size={24} />
                <p>This day is paused for rest. Resume it anytime to schedule study blocks.</p>
              </div>
            ) : (
              <>
                <div className="day-timeline">
                  {selectedDay.tasks.map((t) => {
                    const isOpen = expandedTask === t.key
                    return (
                      <div key={t.key} className={cls('day-task', t.done && 'done')}>
                        <div className="day-task-top">
                          <span className="day-task-clock">{t.start_clock} – {t.end_clock}</span>
                          <span className="badge outline">{t.minutes} min</span>
                        </div>
                        <div className="day-task-title-row">
                          <span className={cls('dot', t.unit_id === 'unit3' ? 'unit3' : 'unit4')} />
                          <strong>{t.title}</strong>
                          {t.done && <CheckCircle2 size={15} className="done-icon" />}
                        </div>
                        <p className="day-task-goal">{t.goal}</p>

                        <div className="day-task-actions">
                          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setExpandedTask(isOpen ? '' : t.key)}>
                            <ListChecks size={14} /> {isOpen ? 'Hide steps' : `Exact steps (${t.steps.length})`}
                          </button>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => navigate(t.route)}>
                            Open <ArrowRight size={14} />
                          </button>
                        </div>

                        {isOpen && (
                          <ol className="day-task-steps">
                            {t.steps.map((s, idx) => <li key={idx}>{s}</li>)}
                          </ol>
                        )}
                      </div>
                    )
                  })}
                </div>

                {selectedDay.tasks.length > 0 && (
                  <button className="btn btn-primary btn-block" onClick={() => launchDayAsSession(selectedDay)} disabled={starting}>
                    <Play /> Start this day as Guided Session
                  </button>
                )}
              </>
            )}
          </aside>
        )}
      </div>
    </div>
  )
}
