import React, { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Flame, RotateCcw, Target, Trophy, X, XCircle, Zap } from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, Progress, ScoreRing, Spinner } from '../components/ui'
import { cls, formatWhen, unitLabel } from '../utils'
import { RoundReward } from '../game/Momentum'
import type { GameState } from '../game/game'

interface SessionAnswer { selected: number; correct: boolean; correct_index: number; explain: string; source: string }

export default function TrapsLab() {
  const [searchParams, setSearchParams] = useSearchParams()
  const unitFilter = ['unit4', 'unit3'].includes(searchParams.get('unit') || '') ? (searchParams.get('unit') as string) : 'all'
  const { toast } = useToast()
  const [traps, setTraps] = useState<any[] | null>(null)
  const [progress, setProgress] = useState<Record<string, any>>({})
  const [idx, setIdx] = useState(0)
  const [session, setSession] = useState<Record<string, SessionAnswer>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [finished, setFinished] = useState(false)
  const [xp, setXp] = useState(0)
  const [game, setGame] = useState<GameState | null>(null)

  const load = () => {
    setError('')
    setTraps(null)
    get(`/practice/traps${unitFilter !== 'all' ? `?unit=${unitFilter}` : ''}`)
      .then((d) => {
        setTraps(d.traps)
        setProgress(d.progress || {})
        setIdx(0); setSession({}); setFinished(false); setXp(0)
      })
      .catch((e) => setError(e.message))
  }
  useEffect(() => { load() }, [unitFilter])

  const setUnit = (u: string) => {
    const next = new URLSearchParams(searchParams)
    if (u === 'all') next.delete('unit'); else next.set('unit', u)
    setSearchParams(next, { replace: true })
  }

  const trap = traps?.[idx]
  const ans = trap ? session[trap.id] : undefined
  const correctIds = useMemo(() => Object.keys(session).filter((id) => session[id].correct), [session])
  const mastered = useMemo(() => (traps || []).filter((t) => progress[t.id]?.correct).length, [traps, progress])

  const answer = async (i: number) => {
    if (!trap || ans || busy) return
    setBusy(true)
    try {
      const r = await post('/practice/traps/answer', { trap_id: trap.id, answer: i })
      setSession((prev) => ({ ...prev, [trap.id]: { selected: i, correct: r.correct, correct_index: r.correct_index, explain: r.explain, source: r.source } }))
      setProgress((prev) => ({ ...prev, [trap.id]: { correct: r.correct ? 1 : prev[trap.id]?.correct || 0, attempts: r.attempts } }))
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'traps', trap_id: trap.id } }))
      setXp((n) => n + r.reward.xp)
      setGame(r.reward.game)
      if (r.plan_completed?.length) toast(`Plan task ticked: ${r.plan_completed[0].title}`)
    } catch (e: any) {
      toast(e.message || 'Could not save answer', 'error')
    } finally {
      setBusy(false)
    }
  }

  const next = () => {
    if (!traps) return
    if (idx >= traps.length - 1) { setFinished(true); return }
    setIdx(idx + 1)
  }

  const restart = (onlyMissed = false) => {
    if (!traps) return
    if (onlyMissed) {
      const firstMissed = traps.findIndex((t) => session[t.id] && !session[t.id].correct)
      setSession((prev) => {
        const copy = { ...prev }
        traps.forEach((t) => { if (copy[t.id] && !copy[t.id].correct) delete copy[t.id] })
        return copy
      })
      setFinished(false)
      setIdx(firstMissed >= 0 ? firstMissed : 0)
    } else {
      setSession({}); setIdx(0); setFinished(false); setXp(0)
    }
  }

  if (error) return <div className="card"><ErrorState message={error} onRetry={load} /></div>
  if (!traps) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading examiner traps…</p></div></div>

  const answeredCount = Object.keys(session).length
  const correctCount = correctIds.length
  const pct = answeredCount ? Math.round((correctCount / answeredCount) * 100) : 0

  return (
    <div className="traps-lab">
      <div className="card card-pad traps-head">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flex: 1, minWidth: 220 }}>
          <div className="stat-icon orange"><Zap /></div>
          <div>
            <strong>Examiner traps</strong>
            <p className="card-sub">Quick questions taken straight from examiner-report warnings. Choose an answer to see why.</p>
          </div>
        </div>
        <div className="traps-head-right">
          <span className="chip"><CheckCircle2 /> {mastered}/{traps.length} mastered</span>
          <div className="seg">
            <button className={cls(unitFilter === 'all' && 'active')} onClick={() => setUnit('all')}>All</button>
            <button className={cls(unitFilter === 'unit4' && 'active')} onClick={() => setUnit('unit4')}>Unit 4</button>
            <button className={cls(unitFilter === 'unit3' && 'active')} onClick={() => setUnit('unit3')}>Unit 3</button>
          </div>
        </div>
      </div>

      {finished ? (
        <motion.div className="card card-pad traps-summary" initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }}>
          <div className="complete-trophy"><Trophy /></div>
          <h2>{correctCount === traps.length ? 'Perfect run — every trap avoided.' : 'Round complete.'}</h2>
          <p>You answered {correctCount} of {answeredCount} correctly on this pass.</p>
          <ScoreRing score={pct} max={100} size={104} subtitle="%" />
          <RoundReward xp={xp} game={game} />
          <div className="complete-actions">
            {correctCount < answeredCount && <button className="btn btn-primary" onClick={() => restart(true)}><RotateCcw /> Retry missed</button>}
            <button className="btn btn-secondary" onClick={() => restart(false)}><RotateCcw /> Restart all</button>
          </div>
        </motion.div>
      ) : trap ? (
        <>
          <div className="traps-progress">
            <div className="progress" style={{ flex: 1 }}><span style={{ width: `${traps.length > 1 ? (idx / (traps.length - 1)) * 100 : 100}%` }} /></div>
            <span>Question {idx + 1} of {traps.length} · {correctCount}/{answeredCount || 0} correct</span>
            {game && game.run >= 2 && <span className={cls('chip run-chip', game.run >= 4 && 'hot')}><Flame /> {game.run} in a row</span>}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={trap.id} className="card trap-card" initial={{ opacity: 0, x: 18 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -14 }} transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}>
              <div className="trap-top">
                <div className="module-badges">
                  <span className={cls('badge', trap.unit_id === 'unit3' ? 'unit3' : 'unit4')}>{unitLabel(trap.unit_id)}</span>
                  <span className="badge">{trap.tag}</span>
                </div>
                {progress[trap.id]?.correct ? <span className="badge green"><Check size={12} /> Mastered</span> : null}
              </div>
              <h2 className="trap-question">{trap.question}</h2>
              <div className="trap-options">
                {trap.options.map((opt: string, i: number) => {
                  const correctIdx = ans ? ans.correct_index : trap.answer
                  let name = 'trap-option'
                  if (ans) {
                    if (i === correctIdx) name += ' correct'
                    else if (i === ans.selected) name += ' wrong'
                    else name += ' dim'
                  }
                  return (
                    <button key={i} className={name} disabled={Boolean(ans) || busy} onClick={() => answer(i)}>
                      <span className="quick-option-letter">{String.fromCharCode(65 + i)}</span>
                      <span style={{ flex: 1 }}>{opt}</span>
                      {ans && i === correctIdx && <CheckCircle2 size={18} />}
                      {ans && i === ans.selected && !ans.correct && <XCircle size={18} />}
                    </button>
                  )
                })}
              </div>
              <AnimatePresence>
                {ans && (
                  <motion.div className={cls('trap-feedback', ans.correct ? 'correct' : 'wrong')} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
                    <div className="trap-feedback-title">{ans.correct ? <CheckCircle2 size={19} /> : <XCircle size={19} />} <strong>{ans.correct ? 'Correct.' : `Not quite — ${String.fromCharCode(65 + ans.correct_index)} is the examiner-safe answer.`}</strong></div>
                    <p>{ans.explain}</p>
                    <div className="trap-source">Source: {ans.source}</div>
                  </motion.div>
                )}
              </AnimatePresence>
              <div className="trap-foot">
                <button className="btn btn-ghost" onClick={() => setIdx(Math.max(0, idx - 1))} disabled={idx === 0}><ArrowLeft /> Previous</button>
                <div style={{ flex: 1 }} />
                {ans && (
                  <button className="btn btn-primary" onClick={next}>{idx === traps.length - 1 ? 'See results' : 'Next question'} <ArrowRight /></button>
                )}
                {!ans && idx < traps.length - 1 && <button className="btn btn-ghost" onClick={() => setIdx(idx + 1)}>Skip <ArrowRight /></button>}
              </div>
            </motion.div>
          </AnimatePresence>
        </>
      ) : (
        <div className="card empty-state"><div className="empty-icon"><Zap /></div><h3>No traps for this filter</h3></div>
      )}
    </div>
  )
}
