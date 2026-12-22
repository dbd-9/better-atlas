import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useOutletContext } from 'react-router-dom'
import { motion } from 'motion/react'
import {
  ArrowRight, BookOpen, Calendar, Check, CheckCircle2, ChevronRight, ClipboardCheck, Clock, Code2, Compass, Flame, FolderOpen,
  GraduationCap, History, Layers, MapPin, Pause, Play, RotateCcw, Sparkles, Target, Timer, TrendingUp, Upload, Zap,
} from 'lucide-react'
import { get, post } from '../api'
import { useGuidedSession, type GuidedSessionPlan } from '../sessionContext'
import { useActiveUnit } from '../unitContext'
import { useToast } from '../components/toast'
import { ErrorState, LessonIcon, Progress } from '../components/ui'
import Momentum from '../game/Momentum'
import SessionCard from '../game/SessionCard'
import { setGame, useGame } from '../game/game'
import { cls, countdownParts, formatDateLong, formatDateShort, formatDateWithDay, formatTime, formatWhen, unitLabel } from '../utils'

function gradeClass(grade?: string | null): string {
  if (!grade) return 'outline'
  if (grade === 'D') return 'green'
  if (grade === 'M') return 'unit4'
  if (grade === 'P') return 'outline'
  if (grade === 'Near Pass') return 'orange'
  return 'red'
}

export default function Dashboard() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const { activeUnit, unitMeta } = useActiveUnit()
  const { openUpload } = useOutletContext<{ openUpload: () => void }>()
  const { session: guided, startGuidedSession } = useGuidedSession()
  const game = useGame()
  const [data, setData] = useState<any | null>(null)
  const [error, setError] = useState('')
  const [busyKey, setBusyKey] = useState('')
  const [showAllTasks, setShowAllTasks] = useState(false)
  const [now, setNow] = useState(new Date())
  const [quickMinutes, setQuickMinutes] = useState(45)
  const [planningQuick, setPlanningQuick] = useState(false)

  const load = useCallback(() => {
    setError('')
    get('/dashboard').then((d) => { setData(d); setGame(d.game); setNow(new Date()) }).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    load()
    const t = window.setInterval(() => setNow(new Date()), 30000)
    return () => window.clearInterval(t)
  }, [load])

  useEffect(() => {
    const onLib = () => load()
    window.addEventListener('atlas:library-updated', onLib)
    window.addEventListener('atlas:progress-updated', onLib)
    window.addEventListener('atlas:ai-updated', onLib)
    return () => {
      window.removeEventListener('atlas:library-updated', onLib)
      window.removeEventListener('atlas:progress-updated', onLib)
      window.removeEventListener('atlas:ai-updated', onLib)
    }
  }, [load])

  const toggleTask = async (task: any) => {
    if (!data) return
    setBusyKey(task.key)
    try {
      const plan = await post('/plan/toggle', { date: data.plan.date, task_key: task.key })
      setData((prev: any) => ({ ...prev, plan }))
      if (!task.done && plan.all_done) toast('Daily plan complete — nice work.')
      load()
    } catch (e: any) {
      toast(e.message || 'Could not update plan', 'error')
    } finally {
      setBusyKey('')
    }
  }

  const togglePause = async () => {
    if (!data) return
    try {
      const plan = await post('/plan/pause', { date: data.plan.date, paused: !data.plan.paused })
      setData((prev: any) => ({ ...prev, plan }))
      toast(plan.paused ? 'Plan paused for today. Your streak is protected.' : 'Plan resumed')
      load()
    } catch (e: any) {
      toast(e.message || 'Could not update plan', 'error')
    }
  }

  if (error) return <div className="page"><div className="card"><ErrorState message={error} onRetry={load} /></div></div>
  if (!data || !game) return <DashboardSkeleton />

  const plan = data.plan
  const sessions = data.sessions || []
  const nowMs = now.getTime()
  const unitSessions = sessions.filter((s: any) => s.unit_id === activeUnit)
  const unitNextSession = unitSessions.find((s: any) => new Date(s.end_iso).getTime() >= nowMs) || null
  const nextSession = unitNextSession || (sessions.length ? data.next_session : null)
  const activeUnitData = data.units.find((u: any) => u.id === activeUnit) || data.units[0]
  const hour = now.getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  const dateLabel = formatDateLong(now)
  const unitTasks = plan.tasks.filter((t: any) => t.unit_id === activeUnit)
  const visibleTasks = showAllTasks || unitTasks.length === 0 ? plan.tasks : unitTasks
  const otherTaskCount = plan.tasks.length - unitTasks.length
  const firstIncomplete = unitTasks.find((t: any) => !t.done) || plan.tasks.find((t: any) => !t.done)
  const startSession = async () => {
    if (guided) { navigate('/session'); return }  // resume, never silently replace
    setPlanningQuick(true)
    try {
      const cal = await get<any>('/schedule/calendar?days=2')
      const today = cal.days?.[0]
      if (today?.tasks?.length) {
        await startGuidedSession({
          id: `today-${today.date}`,
          title: `Today's ${unitMeta.short} Guided Plan`,
          source: 'daily_plan',
          total_minutes: today.total_minutes,
          blocks: today.tasks,
        })
        navigate('/session')
        return
      }
    } catch {
      // Fallback to direct navigation
    } finally {
      setPlanningQuick(false)
    }
    if (firstIncomplete) navigate(firstIncomplete.route)
    else if (plan.tasks[0]) navigate(plan.tasks[0].route)
  }
  const startCustomMinutes = async (mins = quickMinutes) => {
    if (guided && !window.confirm(`You already have "${guided.title}" running. Replace it with a new ${mins}-minute session?`)) return
    setPlanningQuick(true)
    try {
      const customPlan = await post<GuidedSessionPlan>('/schedule/session/plan', {
        minutes: Math.max(10, Math.min(240, Number(mins) || 45)),
        focus: 'auto',
        energy: 'normal',
      })
      await startGuidedSession({ ...customPlan, title: `${customPlan.total_minutes}-min Guided Session` })
      navigate('/session')
    } catch (e: any) {
      toast(e.message || 'Could not plan session', 'error')
    } finally {
      setPlanningQuick(false)
    }
  }
  const c = nextSession ? countdownParts(nextSession.start_iso, now) : null
  const daysToActive = unitNextSession ? Math.max(0, Math.ceil((new Date(unitNextSession.start_iso).getTime() - nowMs) / 86400000)) : null
  const unitLessons = (data.continue_learning || []).filter((l: any) => l.unit_id === activeUnit)
  const isU3Attempt = (a: any) => a.tool === 'u3' || a.tool === 'unit3'
  const unitAttempts = (data.recent_attempts || []).filter((a: any) => activeUnit === 'unit3' ? isU3Attempt(a) : !isU3Attempt(a))
  const unitFiles = (data.recent_files || []).filter((f: any) => f.unit_id === activeUnit || f.unit_id === 'inbox')
  const visibleFiles = unitFiles.length ? unitFiles : (data.recent_files || []).slice(0, 4)

  return (
    <div className="page dashboard">
      <div className="dash-greeting">
        <div>
          <h1 className="page-title">{greeting}{data.user_name && ', ' + data.user_name}.</h1>
          <p className="page-sub">
            {dateLabel} · <strong style={{ color: activeUnit === 'unit3' ? 'var(--purple-text)' : 'var(--accent-text)', fontWeight: 600 }}>{unitMeta.short} ({unitMeta.title})</strong>
            {daysToActive !== null && ` · ${daysToActive} day${daysToActive === 1 ? '' : 's'} until your next ${unitMeta.short} session`}
          </p>
        </div>
        <div className="dash-greeting-actions" style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <Link to="/schedule" className="btn btn-secondary btn-sm"><Calendar /> Calendar &amp; schedule</Link>
          <span className="chip"><Clock /> {plan.total_minutes ? `${plan.total_minutes} min plan` : 'Rest day'}</span>
        </div>
      </div>

      <section className="card card-pad" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap', marginBottom: 16 }}>
        <div>
          <strong style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 15 }}><Compass size={16} /> Need handholding right now?</strong>
          <div className="card-sub">Tell Atlas how many minutes you have and get a step-by-step guided session with a live timer &amp; checklist.</div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          {[15, 30, 45, 60, 90].map((m) => (
            <button
              key={m}
              type="button"
              className={cls('btn btn-sm', quickMinutes === m ? 'btn-primary' : 'btn-secondary')}
              onClick={() => setQuickMinutes(m)}
            >
              {m}m
            </button>
          ))}
          <input
            type="number"
            min={10}
            max={240}
            value={quickMinutes}
            onChange={(e) => setQuickMinutes(Number(e.target.value))}
            aria-label="Custom session minutes"
            style={{ width: 64, padding: '5px 8px', borderRadius: 8, border: '1px solid var(--border-strong)', background: 'var(--surface)', color: 'var(--text)', fontWeight: 600 }}
          />
          <button type="button" className="btn btn-primary btn-sm" onClick={() => startCustomMinutes()} disabled={planningQuick}>
            <Play size={14} /> {planningQuick ? 'Planning…' : 'Plan & guide me'}
          </button>
        </div>
      </section>

      <SessionCard game={game} />
      <Momentum game={game} />

      <div className="dash-hero-grid">
        <motion.section className={cls('nextup-card', activeUnit === 'unit3' && 'u3-hero')} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ type: 'spring', bounce: 0.08, duration: 0.55 }}>
          <div className="nextup-top">
            <span className="nextup-kicker"><span className="pulse-dot" /> Next {unitMeta.short} session</span>
            <span className="chip" style={{ background: 'rgba(255,255,255,.12)', borderColor: 'rgba(255,255,255,.16)', color: 'rgba(255,255,255,.82)' }}>
              {nextSession ? `${nextSession.unit_id === 'unit4' ? 'Unit 4' : 'Unit 3'} · ${nextSession.code}` : sessions.length ? 'All done' : 'No dates yet'}
            </span>
          </div>
          {nextSession ? (
            <>
              <div className="nextup-main">
                <div className="nextup-label-row">
                  <span className="nextup-unit-badge"><span className={cls('dot', nextSession.unit_id === 'unit4' ? '' : 'unit3')} style={{ background: nextSession.unit_id === 'unit4' ? '#8fd0ff' : '#cbbfff' }} /> {nextSession.label}</span>
                  {nextSession.is_live && <span className="nextup-unit-badge" style={{ background: 'rgba(64,196,99,.25)' }}>Happening now</span>}
                </div>
                <h2 className="nextup-title">{nextSession.unit_id === 'unit4' ? 'Software Design & Development Project' : 'Planning & Management of Computing Projects'}</h2>
                <div className="nextup-meta">
                  <span><Calendar /> {formatDateWithDay(nextSession.date)} {nextSession.date.slice(0, 4)}</span>
                  <span><Clock /> {formatTime(nextSession.start_time)} – {formatTime(nextSession.end_time)}</span>
                  {nextSession.room && <span><MapPin /> Room {nextSession.room}</span>}
                </div>
              </div>
              <div className="nextup-bottom">
                <div className="countdown-row" aria-label="Time until next session">
                  <div className="countdown-cell"><div className="countdown-num">{c?.days ?? 0}</div><div className="countdown-unit">Days</div></div>
                  <div className="countdown-cell"><div className="countdown-num">{String(c?.hours ?? 0).padStart(2, '0')}</div><div className="countdown-unit">Hours</div></div>
                  <div className="countdown-cell"><div className="countdown-num">{String(c?.mins ?? 0).padStart(2, '0')}</div><div className="countdown-unit">Mins</div></div>
                </div>
                <button className="btn btn-glass" onClick={() => navigate(`/grades?unit=${activeUnit}`)}>Exam schedule <ArrowRight /></button>
              </div>
            </>
          ) : !sessions.length ? (
            <>
              <div className="nextup-main">
                <h2 className="nextup-title">When are your exams?</h2>
                <p style={{ marginTop: 8 }}>Add the dates you know to see your countdown and plan revision around each session.</p>
              </div>
              <div className="nextup-bottom">
                <button className="btn btn-glass" onClick={() => navigate('/settings#sessions')}><Calendar /> Add exam dates</button>
              </div>
            </>
          ) : (
            <div className="nextup-main">
              <h2 className="nextup-title">Your scheduled {unitMeta.short} sessions are complete.</h2>
              <p style={{ color: 'rgba(255,255,255,.75)', marginTop: 8 }}>Use the library and tutor whenever you want to keep your skills sharp.</p>
            </div>
          )}
          <div className="nextup-sessions">
            {(unitSessions.length ? unitSessions : sessions).map((s: any) => {
              const past = new Date(s.end_iso).getTime() < nowMs
              const next = s.id === nextSession?.id
              return (
                <span key={s.id} className={cls('session-pill', s.unit_id === 'unit3' && 'u3', past && 'done', next && 'next')} title={`${s.label} · ${s.date} ${s.start_time} · ${s.room}`}>
                  <span className="dot" /> {s.label.replace('Unit 4 · ', 'U4 ').replace('Unit 3 · ', 'U3 ')} · {formatDateShort(s.date)}
                </span>
              )
            })}
          </div>
        </motion.section>

        <motion.section className="card plan-card" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ type: 'spring', bounce: 0.08, duration: 0.55, delay: 0.05 }}>
          <div className="plan-head">
            <div>
              <h2>Today’s {unitMeta.short} plan</h2>
              <div className="plan-meta-row">
                <span className={cls('badge', activeUnit === 'unit3' ? 'unit3' : 'unit4')}>{showAllTasks ? plan.split_label : `${unitMeta.short} focus`}</span>
                {otherTaskCount > 0 && (
                  <button type="button" className="plan-scope-btn" onClick={() => setShowAllTasks((v) => !v)}>
                    {showAllTasks ? `${unitMeta.short} only` : `Show all (${plan.tasks.length})`}
                  </button>
                )}
              </div>
            </div>
            {plan.tasks.length > 0 && (
              <button className="icon-btn" onClick={togglePause} title={plan.paused ? 'Resume today’s plan' : 'Pause today'} aria-label="Pause today">
                {plan.paused ? <Play /> : <Pause />}
              </button>
            )}
          </div>

          {plan.paused ? (
            <div className="plan-paused">
              <div className="stat-icon orange" style={{ margin: '0 auto 8px' }}><Pause /></div>
              <h3>Paused for today</h3>
              <p>Rest is part of the plan. Resume whenever you’re ready — the session queue hasn’t gone anywhere.</p>
              <button className="btn btn-secondary btn-sm" onClick={togglePause}><Play /> Resume today</button>
            </div>
          ) : plan.all_done ? (
            <div className="plan-paused">
              <div className="stat-icon green" style={{ margin: '0 auto 8px' }}><Check /></div>
              <h3>Today’s plan is complete</h3>
              <p>{plan.done_minutes} focused minutes done, capped inside your hour. Anything else is optional.</p>
              <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/practice?tab=flashcards&unit=${activeUnit}`)}>Bonus: 5-min {unitMeta.short} recall</button>
            </div>
          ) : (
            <>
              <div className="plan-progress-row">
                <div className="progress"><span style={{ width: `${plan.total_minutes ? (plan.done_minutes / plan.total_minutes) * 100 : 0}%` }} /></div>
                <span className="plan-minutes">{plan.done_minutes} / {plan.total_minutes} min</span>
              </div>
              <div className="plan-tasks">
                {visibleTasks.map((t: any) => (
                  <div key={t.key} className={cls('plan-task', t.done && 'done')}>
                    <button className="plan-check" onClick={() => toggleTask(t)} disabled={busyKey === t.key} aria-label={t.done ? 'Mark not done' : 'Mark done'} aria-pressed={t.done}>
                      <Check />
                    </button>
                    <button className="plan-task-body" onClick={() => navigate(t.route)} style={{ border: 'none', background: 'transparent', padding: 0, textAlign: 'left' }}>
                      <div className="plan-task-title">{t.title}</div>
                      <div className="plan-task-meta">
                        <span className={cls('dot', t.unit_id === 'unit3' ? 'unit3' : 'unit4')} />
                        {unitLabel(t.unit_id)} · {t.minutes} min · {t.detail}
                      </div>
                    </button>
                    <button className="icon-btn plan-task-link" onClick={() => navigate(t.route)} aria-label="Open task"><ArrowRight /></button>
                  </div>
                ))}
              </div>
              <div className="plan-foot">
                <button className="btn btn-primary btn-block" onClick={startSession} disabled={planningQuick}>
                  <Play /> {planningQuick ? 'Starting guided session…' : guided ? 'Resume guided session' : plan.completed_count > 0 ? 'Continue guided session' : `Start guided ${unitMeta.short} session`} <span style={{ opacity: 0.65, fontWeight: 500 }}>· {Math.max(0, plan.total_minutes - plan.done_minutes)} min left</span>
                </button>
              </div>
            </>
          )}
        </motion.section>
      </div>


      <div className="stats-grid">
        <div className="card stat-card">
          <div className="stat-icon orange"><Flame /></div>
          <div><div className="stat-value">{game.streak.best} day{game.streak.best === 1 ? '' : 's'}</div><div className="stat-label">Best streak</div></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon blue"><GraduationCap /></div>
          <div><div className="stat-value">{data.stats.lessons_completed} <span style={{ color: 'var(--text-3)', fontWeight: 600, fontSize: 15 }}>/ {data.stats.lessons_total}</span></div><div className="stat-label">Modules completed</div></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon purple"><Target /></div>
          <div><div className="stat-value">{data.stats.attempts ? `${data.stats.avg_score} / 10` : '—'}</div><div className="stat-label">{data.stats.attempts ? `Average across ${data.stats.attempts} checked attempt${data.stats.attempts === 1 ? '' : 's'}` : 'No checked attempts yet'}</div></div>
        </div>
        <div className="card stat-card">
          <div className="stat-icon green"><Timer /></div>
          <div><div className="stat-value">{plan.done_minutes} <span style={{ color: 'var(--text-3)', fontWeight: 600, fontSize: 15 }}>/ {plan.daily_cap} min</span></div><div className="stat-label">Focused time today</div></div>
        </div>
      </div>

      <section className="card card-pad study-log-card">
        <div className="card-header">
          <div>
            <h2 className="card-title"><History /> Study log</h2>
            <div className="card-sub">Atlas saves your progress locally as you study. Matching plan tasks tick automatically.</div>
          </div>
          <span className="badge green"><CheckCircle2 size={12} /> Saved locally</span>
        </div>
        <div className="study-log-today">
          <div className="study-log-stat">
            <span>Flashcards today</span>
            <strong>{data.stats.flashcards_today ?? 0}</strong>
            <small>{data.stats.flashcards_reviewed ?? 0} cards answered in total</small>
          </div>
          <div className="study-log-stat">
            <span>Lessons today</span>
            <strong>{data.stats.lessons_today ?? 0}</strong>
            <small>{data.stats.lessons_completed}/{data.stats.lessons_total} modules complete</small>
          </div>
          <div className="study-log-stat">
            <span>Checks today</span>
            <strong>{data.stats.attempts_today ?? 0}</strong>
            <small>{data.stats.attempts} checked attempts saved</small>
          </div>
          <div className="study-log-stat">
            <span>Traps mastered</span>
            <strong>{data.stats.traps_mastered ?? 0}</strong>
            <small>{data.plan.completed_count}/{data.plan.tasks.length || 0} plan tasks ticked today</small>
          </div>
        </div>
        {data.recent_activity?.length ? (
          <div className="study-log-list">
            {data.recent_activity.slice(0, 6).map((a: any) => {
              const meta = activityMeta(a.kind, a.detail)
              return (
                <div className="study-log-row" key={a.id}>
                  <span className="study-log-icon">{meta.icon}</span>
                  <span className="study-log-text"><strong>{meta.title}</strong><small>{meta.detail}</small></span>
                  <span className="study-log-time">{formatWhen(a.created_at)}</span>
                </div>
              )
            })}
          </div>
        ) : (
          <div className="study-log-empty">
            <p className="card-sub">Nothing logged yet. Finish a lesson card, answer a flashcard or press “Check my work” — every action is written to your local database straight away and appears here.</p>
            <div className="study-log-actions">
              <button className="btn btn-primary btn-sm" onClick={() => navigate(`/learn?unit=${activeUnit}`)}><GraduationCap /> Open modules</button>
              <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/practice?tab=flashcards&unit=${activeUnit}`)}><BookOpen /> Answer flashcards</button>
            </div>
          </div>
        )}
      </section>

      <div className="unit-cards single-unit" style={{ marginBottom: 18 }}>
        {[activeUnitData].map((u: any) => (
          <motion.div key={u.id} className={cls('card unit-card', u.id === 'unit3' && 'u3')} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
            <div className="unit-card-top">
              <div className="unit-card-name"><span className={cls('dot', u.id === 'unit3' ? 'unit3' : 'unit4')} /> {u.short} · {u.code} <span style={{ color: 'var(--text-3)', fontWeight: 500 }}>· {u.max_marks} marks</span></div>
              <span className={cls('badge', gradeClass(u.grade))}>{u.grade || 'Not set'}</span>
            </div>
            <div className="unit-card-score-row">
              <div className="unit-card-score">{u.total !== null && u.total !== undefined ? u.total : '—'} <small>/ {u.max_marks}</small></div>
              <span className="badge green" style={{ marginBottom: 5 }}>Target D · {u.target_distinction}</span>
              {u.has_marks && !u.complete && <span className="badge outline">Partial score</span>}
            </div>
            <div>
              <div className="unit-card-title">{u.title}</div>
              <div className="card-sub" style={{ marginTop: 3 }}>{u.exam_window && u.exam_window + ' · '}{u.sessions_summary}</div>
            </div>
            <Progress value={u.total || 0} max={u.max_marks} variant={u.id === 'unit3' ? 'purple' : undefined} marker={u.target_distinction} />
            <div className="unit-card-foot">
              <span>{u.total !== null && u.total !== undefined ? (u.target_gap > 0 ? `${u.target_gap} marks to Distinction target` : 'At or above Distinction target') : 'Add a mock mark to start projecting'}</span>
              <button className="btn btn-ghost btn-sm" onClick={() => navigate(`/grades?unit=${u.id}`)}>{u.total === null ? 'Add marks' : `Open ${u.short} grades`} <ChevronRight /></button>
            </div>
            {u.id === 'unit4' && u.total_override == null && (
              <div className="unit-components-mini">
                {u.components.map((comp: any) => (
                  <div className="mini-bar-row" key={comp.key}>
                    <span>{comp.name.split('· ')[1] || comp.name}</span>
                    <div className="progress"><span style={{ width: `${comp.pct}%`, background: comp.pct < 40 ? 'linear-gradient(90deg,#ffb340,#e08600)' : undefined }} /></div>
                    <b>{comp.mark ?? '—'}/{comp.max}</b>
                  </div>
                ))}
              </div>
            )}
            {u.id === 'unit3' && u.total_override == null && (
              <div className="unit3-parts-mini">
                <div><span>Part A · PID + plans</span><b>{u.parts[0].mark ?? '—'} / 36</b></div>
                <div><span>Part B · Checkpoint + email</span><b>{u.parts[1].mark ?? '—'} / 30</b></div>
                <p>Two supervised sessions: 3 hrs for Part A, 2 hrs for Part B. Your target is 46/66 for a safe Distinction.</p>
              </div>
            )}
          </motion.div>
        ))}
      </div>

      <div className="dash-two-col">
        <div className="stack">
          <section className="card card-pad">
            <div className="card-header">
              <div>
                <h2 className="card-title"><GraduationCap /> Continue {unitMeta.short}</h2>
                <div className="card-sub">Short {unitMeta.short} modules, built from examiner reports and mark-scheme bands.</div>
              </div>
              <Link to={`/learn?unit=${activeUnit}`} className="btn btn-ghost btn-sm">{unitMeta.short} modules <ChevronRight /></Link>
            </div>
            {unitLessons.length ? (
              <div className="lesson-list">
                {unitLessons.map((l: any) => (
                  <Link key={l.id} to={`/learn/${l.id}`} className="lesson-row">
                    <LessonIcon name={l.icon} unit={l.unit_id} />
                    <div className="lesson-row-body">
                      <div className="lesson-row-title">{l.title}</div>
                      <div className="lesson-row-meta">
                        <span className={cls('badge', l.unit_id === 'unit3' ? 'unit3' : 'unit4')} style={{ height: 19, fontSize: 10.5 }}>{unitLabel(l.unit_id)}</span>
                        {l.minutes} min · {l.cards_done}/{l.cards_total} cards
                      </div>
                    </div>
                    <div className="progress"><span style={{ width: `${l.cards_total ? (l.cards_done / l.cards_total) * 100 : 0}%` }} /></div>
                    <ChevronRight className="lesson-row-chevron" />
                  </Link>
                ))}
              </div>
            ) : (
              <div className="empty-state" style={{ padding: '24px 10px' }}>
                <div className="empty-icon"><GraduationCap /></div>
                <h3>All queued {unitMeta.short} modules caught up</h3>
                <p>Browse every {unitMeta.short} module or practise with flashcards.</p>
                <Link to={`/learn?unit=${activeUnit}`} className="btn btn-secondary btn-sm" style={{ marginTop: 6 }}>Open {unitMeta.short} Learn</Link>
              </div>
            )}
          </section>

          <section className="card card-pad">
            <div className="card-header">
              <div>
                <h2 className="card-title"><TrendingUp /> Recent {unitMeta.short} practice</h2>
                <div className="card-sub">Every “Check my work” run is saved so you can see progress.</div>
              </div>
              <Link to={`/practice?unit=${activeUnit}`} className="btn btn-ghost btn-sm">Practise <ChevronRight /></Link>
            </div>
            {unitAttempts.length ? (
              <div className="attempt-list">
                {unitAttempts.map((a: any) => (
                  <div className="attempt-row" key={a.id}>
                    <div className={cls('attempt-score', a.score >= 8 ? 'good' : a.score >= 5 ? 'mid' : 'low')}>{a.score}<small>/10</small></div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className="attempt-title">{attemptTitle(a)}</div>
                      <div className="attempt-meta">{formatWhen(a.created_at)} · {a.feedback?.band || 'Checked'}</div>
                    </div>
                    <span className="badge outline">{toolLabel(a.tool)}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty-state" style={{ padding: '20px 10px' }}>
                <div className="empty-icon"><Code2 /></div>
                <h3>No checked {unitMeta.short} attempts yet</h3>
                <p>
                  {activeUnit === 'unit3'
                    ? 'Draft a PID, Gantt & cost plan, checkpoint report or sponsor email — each check scores out of 10.'
                    : 'Build a flowchart, plan tests, or write Python — each check gives a score out of 10 with exact fixes.'}
                </p>
                <Link to={activeUnit === 'unit3' ? '/practice?tab=unit3&task=u3-pid' : '/practice?tab=flowchart'} className="btn btn-secondary btn-sm" style={{ marginTop: 6 }}>
                  {activeUnit === 'unit3' ? 'Open PID workspace' : 'Try the Flowchart builder'}
                </Link>
              </div>
            )}
          </section>
        </div>

        <div className="stack">
          <section className="card card-pad">
            <div className="card-header">
              <h2 className="card-title"><Zap /> {unitMeta.short} quick actions</h2>
            </div>
            {activeUnit === 'unit3' ? (
              <div className="quick-actions">
                <button className="quick-action purple" onClick={() => navigate('/practice?tab=unit3&task=u3-pid')}><span className="qa-icon"><ClipboardCheck /></span> PID workspace</button>
                <button className="quick-action" onClick={() => navigate('/practice?tab=unit3&task=u3-plans')}><span className="qa-icon"><Calendar /></span> Gantt &amp; cost</button>
                <button className="quick-action orange" onClick={() => navigate('/practice?tab=unit3&task=u3-checkpoint')}><span className="qa-icon"><Target /></span> Checkpoint</button>
                <button className="quick-action green" onClick={() => navigate('/practice?tab=unit3&task=u3-email')}><span className="qa-icon"><Sparkles /></span> Sponsor email</button>
              </div>
            ) : (
              <div className="quick-actions">
                <button className="quick-action" onClick={openUpload}><span className="qa-icon"><Upload /></span> Upload files</button>
                <button className="quick-action purple" onClick={() => navigate('/practice?tab=flowchart&scenario=past-pizza-flow')}><span className="qa-icon"><Layers /></span> Flowchart builder</button>
                <button className="quick-action green" onClick={() => navigate('/practice?tab=python&scenario=past-parcel-python')}><span className="qa-icon"><Code2 /></span> Python lab</button>
                <button className="quick-action orange" onClick={() => navigate('/practice?tab=testplan')}><span className="qa-icon"><ClipboardCheck /></span> Test Plan lab</button>
              </div>
            )}
          </section>

          <section className="card card-pad">
            <div className="card-header">
              <div>
                <h2 className="card-title"><FolderOpen /> {unitMeta.short} files</h2>
                <div className="card-sub">{data.storage.file_count} total in Library · {data.storage.pending_sort ? `${data.storage.pending_sort} to confirm` : 'all sorted'}</div>
              </div>
              <Link to={`/library?filter=${activeUnit}`} className="btn btn-ghost btn-sm">Open <ChevronRight /></Link>
            </div>
            {data.storage.pending_sort > 0 && (
              <Link to="/library?filter=pending" className="pending-callout">
                <span className="stat-icon orange" style={{ width: 32, height: 32, borderRadius: 10 }}><Sparkles /></span>
                <span><strong>{data.storage.pending_sort} suggestion{data.storage.pending_sort === 1 ? '' : 's'} to confirm</strong><small>Atlas has sorted new files into Unit 3 / Unit 4 — confirm or edit.</small></span>
                <ArrowRight />
              </Link>
            )}
            {visibleFiles.length ? (
              <div>
                {visibleFiles.map((f: any) => (
                  <Link to={`/library?file=${f.id}`} key={f.id} className="recent-file-row" style={{ color: 'inherit' }}>
                    <span
                      className={cls('dot', f.sort_status === 'pending' ? 'orange' : f.unit_id === 'unit3' ? 'unit3' : f.unit_id === 'unit4' ? 'unit4' : '')}
                      style={f.sort_status !== 'pending' && f.unit_id !== 'unit3' && f.unit_id !== 'unit4' ? { background: '#0f766e' } : undefined}
                    />
                    <span className="recent-file-name">{f.name}</span>
                    <span className="recent-file-meta">{f.assignment || unitLabel(f.unit_id)}</span>
                  </Link>
                ))}
              </div>
            ) : (
              <div className="empty-state" style={{ padding: '18px 10px' }}>
                <div className="empty-icon"><FolderOpen /></div>
                <h3>No files uploaded yet</h3>
                <p>Drop PDFs, notes or ZIP archives to make them searchable in Tutor.</p>
                <button className="btn btn-secondary btn-sm" style={{ marginTop: 6 }} onClick={openUpload}><Upload /> Upload files</button>
              </div>
            )}
          </section>

          <section className="card card-pad ai-nudge">
            <div className="ai-nudge-icon"><Sparkles /></div>
            <div style={{ flex: 1 }}>
              <h2 className="card-title" style={{ fontSize: 15 }}>Ask the Tutor</h2>
              <p className="card-sub" style={{ marginTop: 3 }}>
                {data.ai?.mode === 'offline'
                  ? 'Offline mode is on — answers come from your units and lessons only.'
                  : data.ai?.configured
                    ? `Online · grounded in your sources with ${data.ai.model_label || data.ai.model}.`
                    : 'Online mode needs an API key — add it in Settings → AI.'}
              </p>
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/tutor?unit=${activeUnit}`)}>Open <ArrowRight /></button>
          </section>
        </div>
      </div>
    </div>
  )
}

function activityMeta(kind: string, detail: string): { icon: React.ReactNode; title: string; detail: string } {
  if (kind === 'lesson_completed') return { icon: <GraduationCap size={15} />, title: 'Lesson complete', detail }
  if (kind === 'flashcard') return { icon: <BookOpen size={15} />, title: 'Flashcard answered', detail }
  if (kind.startsWith('attempt:')) return { icon: <Layers size={15} />, title: `Check saved · ${toolLabel(kind.split(':')[1] || '')}`, detail }
  if (kind === 'trap') return { icon: <Zap size={15} />, title: 'Examiner trap', detail: detail.replace(' · correct', ' · mastered').replace(' · retry', ' · retry queued') }
  if (kind === 'plan_task') return { icon: <CheckCircle2 size={15} />, title: 'Plan ticked', detail }
  if (kind === 'tutor') return { icon: <Sparkles size={15} />, title: 'Tutor question', detail }
  if (kind === 'review_mistake') return { icon: <CheckCircle2 size={15} />, title: 'Review updated', detail }
  return { icon: <History size={15} />, title: 'Logged', detail }
}

function attemptTitle(a: any): string {
  if (a.feedback?.scenario_title) return String(a.feedback.scenario_title)
  const map: Record<string, string> = {
    'solar-quote': 'Flowchart · Solar quotation', 'validated-age': 'Flowchart · Age check warm-up',
    'solar-quote-testplan': 'Test plan · Solar quotation', 'py-hello': 'Python · Hello, solar customer',
    'py-length': 'Python · Validate roof length', 'py-bands': 'Python · Quote bands', 'py-full': 'Python · Full solar quote',
    'py-debug': 'Python · Debug the broken quote', 'u3-pid': 'Unit 3 · Project Initiation Document',
    'u3-plans': 'Unit 3 · Gantt, resource & cost plan', 'u3-checkpoint': 'Unit 3 · Checkpoint report', 'u3-email': 'Unit 3 · Sponsor email',
  }
  if (map[a.scenario_id]) return map[a.scenario_id]
  const lab: Record<string, string> = { pseudocode: 'Pseudocode', testing: 'Testing evidence', evaluation: 'Evaluation', costing: 'Costing drill', examiner: 'Beat the examiner' }
  if (lab[a.tool]) return lab[a.tool]
  if (a.tool === 'mock') return a.payload?.title ? `Mock · ${a.payload.title}` : 'Timed mock'
  if (typeof a.scenario_id === 'string' && a.scenario_id.startsWith('gen-')) {
    const cleaned = a.scenario_id
      .replace(/^gen-(?:u[34]-)?/, '')
      .replace(/-\d+$/, '')
      .replace(/[-_]+/g, ' ')
      .trim()
    if (cleaned) {
      return cleaned.replace(/\b\w/g, (ch: string) => ch.toUpperCase())
    }
  }
  return a.scenario_id
}

function toolLabel(tool: string): string {
  return ({ flowchart: 'Flowchart', testplan: 'Test plan', python: 'Python', u3: 'Unit 3' } as Record<string, string>)[tool] || tool
}

function DashboardSkeleton() {
  return (
    <div className="page">
      <div className="skeleton" style={{ width: 320, height: 40, marginBottom: 10 }} />
      <div className="skeleton" style={{ width: 420, height: 18, marginBottom: 26 }} />
      <div className="dash-hero-grid">
        <div className="skeleton" style={{ height: 330, borderRadius: 28 }} />
        <div className="skeleton" style={{ height: 330, borderRadius: 22 }} />
      </div>
      <div className="stats-grid">
        {[1, 2, 3, 4].map((i) => <div key={i} className="skeleton" style={{ height: 74, borderRadius: 18 }} />)}
      </div>
      <div className="skeleton" style={{ height: 190, borderRadius: 22 }} />
    </div>
  )
}
