import React, { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { BookOpen, CheckCircle2, Eye, RotateCcw, Sparkles, Trophy } from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, Progress, Spinner } from '../components/ui'
import { cls, unitLabel } from '../utils'
import { RoundReward } from '../game/Momentum'
import type { GameState } from '../game/game'

const RATINGS = [
  { key: 'again', label: 'Again', hint: 'No idea yet', cls: 'again', keyHint: '1' },
  { key: 'hard', label: 'Hard', hint: 'Shaky', cls: 'hard', keyHint: '2' },
  { key: 'good', label: 'Good', hint: 'Got it', cls: 'good', keyHint: '3' },
  { key: 'easy', label: 'Easy', hint: 'Instant', cls: 'easy', keyHint: '4' },
]

export default function FlashcardsLab() {
  const { toast } = useToast()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialUnit = searchParams.get('unit')
  const [unit, setUnit] = useState<'all' | 'unit4' | 'unit3'>(initialUnit === 'unit4' || initialUnit === 'unit3' ? initialUnit : 'all')
  const [data, setData] = useState<any | null>(null)
  const [error, setError] = useState('')
  const [idx, setIdx] = useState(0)
  const [revealed, setRevealed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [finished, setFinished] = useState(false)
  const [reviewed, setReviewed] = useState(0)
  const [correctish, setCorrectish] = useState(0)
  const [xp, setXp] = useState(0)
  const [game, setGame] = useState<GameState | null>(null)

  const load = useCallback((u = unit) => {
    setError('')
    setData(null)
    get(`/practice/flashcards?limit=30${u !== 'all' ? `&unit=${u}` : ''}`)
      .then((d) => { setData(d); setIdx(0); setRevealed(false); setFinished(false); setReviewed(0); setCorrectish(0); setXp(0) })
      .catch((e) => setError(e.message))
  }, [unit])

  useEffect(() => {
    const p = searchParams.get('unit')
    const nextUnit: 'all' | 'unit4' | 'unit3' = p === 'unit4' || p === 'unit3' ? p : 'all'
    if (nextUnit !== unit) setUnit(nextUnit)
  }, [searchParams, unit])

  useEffect(() => { load(unit) }, [unit, load])

  const changeUnit = (u: 'all' | 'unit4' | 'unit3') => {
    const next = new URLSearchParams(searchParams)
    if (u === 'all') next.delete('unit'); else next.set('unit', u)
    setSearchParams(next, { replace: true })
    setUnit(u)
  }

  const card = data?.cards?.[idx]
  const total = data?.cards?.length || 0

  const rate = useCallback(async (rating: string) => {
    if (!card || busy || !revealed) return
    setBusy(true)
    const wasFresh = !card.review
    const dueMs = card.review?.due ? Date.parse(card.review.due) : NaN
    const wasDue = Boolean(card.review && Number.isFinite(dueMs) && dueMs <= Date.now())
    try {
      const res = await post('/practice/flashcards/review', { card_id: card.id, rating })
      setData((prev: any) => (prev ? {
        ...prev,
        fresh_count: Math.max(0, (prev.fresh_count || 0) - (wasFresh ? 1 : 0)),
        due_count: Math.max(0, (prev.due_count || 0) - (wasDue ? 1 : 0)),
        later_count: (prev.later_count || 0) + (wasFresh || wasDue ? 1 : 0),
        reviewed_today: res.reviewed_today ?? prev.reviewed_today,
        reviewed_total: res.reviewed_total ?? prev.reviewed_total,
      } : prev))
      setReviewed((n) => n + 1)
      setXp((n) => n + res.reward.xp)
      setGame(res.reward.game)
      if (rating === 'good' || rating === 'easy') setCorrectish((n) => n + 1)
      if (res.plan_completed?.length) toast(`Plan task ticked: ${res.plan_completed[0].title}`)
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'flashcards', card_id: card.id } }))
      if (idx >= total - 1) setFinished(true)
      else { setIdx(idx + 1); setRevealed(false) }
    } catch (e: any) {
      toast(e.message || 'Could not save review — rating was not recorded. Try again.', 'error')
    } finally {
      setBusy(false)
    }
  }, [card, busy, revealed, idx, total, toast])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      if (e.code === 'Space' || e.key === 'Enter') {
        if (!revealed && card) { e.preventDefault(); setRevealed(true) }
      }
      if (revealed && ['1', '2', '3', '4'].includes(e.key)) {
        e.preventDefault()
        rate(RATINGS[Number(e.key) - 1].key)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [revealed, card, rate])

  if (error) return <div className="card"><ErrorState message={error} onRetry={() => load()} /></div>
  if (!data) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Shuffling your deck…</p></div></div>

  return (
    <div className="flashcards-lab">
      <div className="card card-pad flashcards-head">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flex: 1, minWidth: 220 }}>
          <div className="stat-icon purple"><BookOpen /></div>
          <div>
            <strong>Active recall</strong>
            <p className="card-sub">Reveal the answer in your head first, then rate honestly. Easy cards come back later; shaky ones come back soon.</p>
          </div>
        </div>
        <div className="traps-head-right">
          <span className="chip"><Sparkles /> {data.due_count} due · {data.fresh_count} new{data.later_count ? ` · ${data.later_count} scheduled` : ''}</span>
          <span className="chip"><CheckCircle2 /> {data.reviewed_today ?? 0} rated today · {data.reviewed_total ?? 0} saved</span>
          <div className="seg">
            <button className={cls(unit === 'all' && 'active')} onClick={() => changeUnit('all')}>All</button>
            <button className={cls(unit === 'unit4' && 'active')} onClick={() => changeUnit('unit4')}>Unit 4</button>
            <button className={cls(unit === 'unit3' && 'active')} onClick={() => changeUnit('unit3')}>Unit 3</button>
          </div>
        </div>
      </div>

      {total === 0 ? (
        <div className="card empty-state">
          <div className="empty-icon"><CheckCircle2 /></div>
          <h3>Deck cleared</h3>
          <p>No cards are due for this filter right now. Come back later or switch units.</p>
          <button className="btn btn-secondary btn-sm" onClick={() => load()}><RotateCcw /> Refresh deck</button>
        </div>
      ) : finished ? (
        <motion.div className="card card-pad traps-summary" initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }}>
          <div className="complete-trophy"><Trophy /></div>
          <h2>Review session complete</h2>
          <p>You reviewed {reviewed} card{reviewed === 1 ? '' : 's'} — {correctish} felt solid, {reviewed - correctish} will return sooner.</p>
          <RoundReward xp={xp} game={game} />
          <div className="complete-actions">
            <button className="btn btn-primary" onClick={() => load()}><RotateCcw /> Load next due cards</button>
          </div>
        </motion.div>
      ) : (
        <>
          <div className="traps-progress">
            <div className="progress" style={{ flex: 1 }}><span style={{ width: `${total ? ((idx + (revealed ? 0.5 : 0)) / total) * 100 : 0}%` }} /></div>
            <span>Card {idx + 1} of {total} · {reviewed} reviewed</span>
          </div>
          <div className="flashcard-stage">
            <AnimatePresence mode="wait">
              <motion.div
                key={card.id}
                className={cls('flashcard', revealed && 'revealed')}
                initial={{ opacity: 0, y: 16, rotateX: -6 }}
                animate={{ opacity: 1, y: 0, rotateX: 0 }}
                exit={{ opacity: 0, y: -14, rotateX: 5 }}
                transition={{ type: 'spring', bounce: 0.12, duration: 0.45 }}
              >
                <div className="flashcard-top">
                  <div className="module-badges">
                    <span className={cls('badge', card.unit_id === 'unit3' ? 'unit3' : 'unit4')}>{unitLabel(card.unit_id)}</span>
                    {card.tag && <span className="badge">{card.tag}</span>}
                  </div>
                  {card.review?.reviews > 0 && <span className="card-sub">Seen {card.review.reviews}×</span>}
                </div>
                <div className="flashcard-section-label">Question</div>
                <div className="flashcard-front">{card.front}</div>
                <AnimatePresence>
                  {revealed && (
                    <motion.div className="flashcard-back-wrap" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}>
                      <div className="flashcard-divider" />
                      <div className="flashcard-section-label">Answer</div>
                      <div className="flashcard-back">{card.back}</div>
                    </motion.div>
                  )}
                </AnimatePresence>
                {!revealed ? (
                  <button className="btn btn-primary btn-lg flashcard-reveal" onClick={() => setRevealed(true)}>
                    <Eye /> Show answer <kbd>Space</kbd>
                  </button>
                ) : (
                  <div className="flashcard-ratings">
                    {RATINGS.map((r) => (
                      <button key={r.key} className={cls('rate-btn', r.cls)} onClick={() => rate(r.key)} disabled={busy}>
                        <strong>{r.label}</strong>
                        <small>{r.hint}</small>
                        <span className="rate-key">{r.keyHint}</span>
                      </button>
                    ))}
                  </div>
                )}
              </motion.div>
            </AnimatePresence>
          </div>
          <p className="flashcard-hint">Every rating earns the same XP, so be honest. <kbd>Space</kbd> reveals · <kbd>1</kbd>–<kbd>4</kbd> rate.</p>
        </>
      )}
    </div>
  )
}
