import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowRight, BookOpen, CheckCircle2, RotateCcw, Send, Sparkles, Trophy } from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, ScoreRing, Spinner } from '../components/ui'
import { cls, unitLabel } from '../utils'
import { RoundReward } from '../game/Momentum'
import { burst } from '../game/fx'
import type { GameState } from '../game/game'
import { sound } from '../game/sound'

type Rating = 'again' | 'hard' | 'good' | 'easy'
interface Mark { score: number | null; feedback: string; reason?: 'off' | 'error'; message?: string }
/** What happened to the card on screen once it was saved. */
interface Saved { rating: Rating; feel: Rating; due: string; last: boolean }

const RATINGS: { key: Rating; label: string; hint: string; cls: string; keyHint: string }[] = [
  { key: 'again', label: 'Again', hint: 'No idea yet', cls: 'again', keyHint: '1' },
  { key: 'hard', label: 'Hard', hint: 'Shaky', cls: 'hard', keyHint: '2' },
  { key: 'good', label: 'Good', hint: 'Got it', cls: 'good', keyHint: '3' },
  { key: 'easy', label: 'Easy', hint: 'Instant', cls: 'easy', keyHint: '4' },
]

const MAX_ANSWER = 600
const labelOf = (key: Rating) => RATINGS.find(r => r.key === key)!.label
const comesBack = (due: string) => {
  const hours = (Date.parse(due) - Date.now()) / 3600_000
  const days = Math.round(hours / 24)
  return hours < 1 ? 'Back in your next round' : hours < 20 ? `Back in ${Math.round(hours)} hours` : `Back in ${days} day${days === 1 ? '' : 's'}`
}

export default function FlashcardsLab() {
  const { toast } = useToast()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialUnit = searchParams.get('unit')
  const [unit, setUnit] = useState<'all' | 'unit4' | 'unit3'>(initialUnit === 'unit4' || initialUnit === 'unit3' ? initialUnit : 'all')
  const [data, setData] = useState<any | null>(null)
  const [error, setError] = useState('')
  const [idx, setIdx] = useState(0)
  const [answer, setAnswer] = useState('')
  const [revealed, setRevealed] = useState(false)
  const [mark, setMark] = useState<Mark | null>(null)
  const [feel, setFeel] = useState<Rating | null>(null)
  const [saved, setSaved] = useState<Saved | null>(null)
  const attempt = useRef(0)
  const input = useRef<HTMLTextAreaElement>(null)
  const actions = useRef<HTMLDivElement>(null)
  const [busy, setBusy] = useState(false)
  const [finished, setFinished] = useState(false)
  const [reviewed, setReviewed] = useState(0)
  const [correctish, setCorrectish] = useState(0)
  const [xp, setXp] = useState(0)
  const [game, setGame] = useState<GameState | null>(null)

  const fresh = useCallback(() => {
    attempt.current += 1 // a mark still on its way belongs to the old card
    setAnswer(''); setRevealed(false); setMark(null); setFeel(null); setSaved(null)
  }, [])

  const load = useCallback((u = unit) => {
    setError('')
    setData(null)
    get(`/practice/flashcards?limit=30${u !== 'all' ? `&unit=${u}` : ''}`)
      .then((d) => { setData(d); setIdx(0); fresh(); setFinished(false); setReviewed(0); setCorrectish(0); setXp(0) })
      .catch((e) => setError(e.message))
  }, [unit, fresh])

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

  const save = useCallback(async (rating: Rating, score: number | null) => {
    if (!card || busy) return
    setBusy(true)
    const wasFresh = !card.review
    const dueMs = card.review?.due ? Date.parse(card.review.due) : NaN
    const wasDue = Boolean(card.review && Number.isFinite(dueMs) && dueMs <= Date.now())
    try {
      const res = await post('/practice/flashcards/review', { card_id: card.id, rating, ai_score: score })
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
      setSaved({ rating: res.rating, feel: rating, due: res.due, last: idx >= total - 1 })
      if (res.rating === 'good' || res.rating === 'easy') setCorrectish((n) => n + 1)
      if (res.plan_completed?.length) toast(`Plan task ticked: ${res.plan_completed[0].title}`)
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'flashcards', card_id: card.id } }))
    } catch (e: any) {
      setFeel(null)
      toast(e.message || 'Could not save this card. Rate it again to retry.', 'error')
    } finally {
      setBusy(false)
    }
  }, [card, busy, idx, total, toast])

  // The AI marks in the background, so rating how it felt hides most of the wait and isn't swayed by the score.
  const submit = async () => {
    const text = answer.trim()
    if (!card || !text || revealed) return
    const mine = attempt.current
    setRevealed(true)
    let result: Mark
    try { result = await post<Mark>('/practice/flashcards/mark', { card_id: card.id, answer: text }) }
    catch (e: any) { result = { score: null, feedback: '', reason: 'error', message: e.message } }
    if (attempt.current !== mine) return
    setMark(result)
    if (result.score !== null) {
      if (result.score >= 8) { sound.quest(); burst(result.score / 14) } else if (result.score >= 5) sound.coin()
      else sound.miss()
    }
  }
  const giveUp = () => {
    setRevealed(true); setMark({ score: 0, feedback: '' }); setFeel('again')
  }

  // Save as soon as both opinions are in.
  useEffect(() => {
    if (feel && mark && !saved && !busy) void save(feel, mark.score)
  }, [feel, mark]) // eslint-disable-line react-hooks/exhaustive-deps

  const next = useCallback(() => {
    if (!saved) return
    if (saved.last) setFinished(true)
    else { setIdx(i => i + 1); fresh() }
  }, [saved, fresh])

  useEffect(() => { if (card && !revealed) { input.current?.focus({ preventScroll: true }); if (idx) input.current?.form?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) } }, [card?.id, revealed])

  // On a phone, keep the next thing to tap on screen as the card grows.
  useEffect(() => {
    if (!revealed) return
    const t = window.setTimeout(() => actions.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 320)
    return () => window.clearTimeout(t)
  }, [revealed, feel, mark, saved])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return
      if (saved && e.key === 'Enter' && tag !== 'BUTTON' && tag !== 'A') { e.preventDefault(); next() }
      if (revealed && !feel && ['1', '2', '3', '4'].includes(e.key)) { e.preventDefault(); setFeel(RATINGS[Number(e.key) - 1].key) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [revealed, feel, saved, next])

  if (error) return <div className="card"><ErrorState message={error} onRetry={() => load()} /></div>
  if (!data) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Shuffling your deck…</p></div></div>

  return (
    <div className="flashcards-lab">
      <div className="card card-pad flashcards-head">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flex: 1, minWidth: 220 }}>
          <div className="stat-icon purple"><BookOpen /></div>
          <div>
            <strong>Active recall</strong>
            <p className="card-sub">Type what you remember. The AI marks it, then you say how it felt. Shaky cards come back sooner.</p>
          </div>
        </div>
        <div className="traps-head-right">
          <span className="chip"><Sparkles /> {data.due_count} due · {data.fresh_count} new{data.later_count ? ` · ${data.later_count} scheduled` : ''}</span>
          <span className="chip"><CheckCircle2 /> {data.reviewed_today ?? 0} answered today · {data.reviewed_total ?? 0} saved</span>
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
                {!revealed ? (
                  <form className="flashcard-answer" onSubmit={(e) => { e.preventDefault(); void submit() }}>
                    <textarea
                      ref={input} className="textarea" rows={3} maxLength={MAX_ANSWER} value={answer} placeholder="Type your answer. Short notes are fine"
                      aria-label="Your answer" onChange={(e) => setAnswer(e.target.value)}
                      onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void submit() } }}
                    />
                    <div>
                      <button className="btn btn-primary btn-lg" disabled={!answer.trim()}><Send /> Check my answer</button>
                      <button type="button" className="btn btn-ghost btn-lg" onClick={giveUp}>I don’t know</button>
                    </div>
                  </form>
                ) : (
                  <motion.div className="flashcard-back-wrap" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}>
                    {answer.trim() && <><div className="flashcard-section-label">You wrote</div><p className="flashcard-mine">{answer.trim()}</p></>}
                    <div className="flashcard-divider" />
                    <div className="flashcard-section-label">Answer</div>
                    <div className="flashcard-back">{card.back}</div>
                    {!(mark && !answer.trim()) && <MarkResult mark={mark} />}
                    <div ref={actions} className="flashcard-actions">{saved ? (
                      <div className="flashcard-verdict" role="status">
                        <div>
                          <strong>{labelOf(saved.rating)} · {comesBack(saved.due)}</strong>
                          {mark?.score != null && answer.trim() && <small>AI {mark.score}/10 counts for 75%, your “{labelOf(saved.feel)}” for 25%</small>}
                        </div>
                        <button className="btn btn-primary btn-lg" onClick={next}>{saved.last ? 'Finish' : 'Next card'} <ArrowRight /></button>
                      </div>
                    ) : feel ? (
                      <div className="flashcard-verdict" role="status">
                        <span>{mark ? 'Saving…' : 'Waiting for the AI’s mark…'}</span>
                        {!mark && <button className="btn btn-secondary btn-sm" onClick={() => { attempt.current += 1; setMark({ score: null, feedback: '' }) }}>Use only my rating</button>}
                      </div>
                    ) : (
                      <>
                        <div className="flashcard-section-label flashcard-feel">How did that feel?</div>
                        <div className="flashcard-ratings">
                          {RATINGS.map((r) => (
                            <button key={r.key} className={cls('rate-btn', r.cls)} onClick={() => setFeel(r.key)} disabled={busy}>
                              <strong>{r.label}</strong>
                              <small>{r.hint}</small>
                              <span className="rate-key">{r.keyHint}</span>
                            </button>
                          ))}
                        </div>
                      </>
                    )}</div>
                  </motion.div>
                )}
              </motion.div>
            </AnimatePresence>
          </div>
          <p className="flashcard-hint"><kbd>Enter</kbd> checks and moves on · <kbd>1</kbd>–<kbd>4</kbd> rate. An AI mark of 8 or more earns 3 extra XP.</p>
        </>
      )}
    </div>
  )
}

function MarkResult({ mark }: { mark: Mark | null }) {
  if (!mark) return <div className="flashcard-mark" role="status"><Spinner size={22} /><p>Marking your answer…</p></div>
  if (mark.score === null) {
    if (!mark.reason) return null
    return (
      <div className="flashcard-mark" role="status">
        <p>{mark.reason === 'off'
          ? <>AI marking is off, so only your rating counts. <Link to="/settings#ai">Connect an AI</Link></>
          : <>The AI couldn’t mark this one, so only your rating counts. {mark.message}</>}</p>
      </div>
    )
  }
  return (
    <motion.div className="flashcard-mark" role="status" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
      <ScoreRing score={mark.score} size={62} stroke={6} />
      <p>{mark.feedback}</p>
    </motion.div>
  )
}
