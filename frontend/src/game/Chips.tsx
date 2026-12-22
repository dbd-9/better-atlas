import { useEffect, useRef, useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { animate } from 'motion/react'
import { Coffee, Coins, Play, Timer } from 'lucide-react'
import { get } from '../api'
import { useToast } from '../components/toast'
import { cls } from '../utils'
import { clock, refreshGame, secondsTo, useTick, type GameState } from './game'
import { showEffects } from './prefs'
import { sound } from './sound'

const TITLE = document.title
const PENDING = 'atlas-focus-block'
export const rememberBlock = (id: number | null) => {
  try { id ? localStorage.setItem(PENDING, String(id)) : localStorage.removeItem(PENDING) } catch {}
}
const pendingBlock = () => { try { return Number(localStorage.getItem(PENDING)) || null } catch { return null } }

export function notify(title: string, body: string) {
  if (document.visibilityState === 'hidden' && 'Notification' in window && Notification.permission === 'granted') {
    try { new Notification(title, { body, icon: '/atlas-icon-v2.png' }) } catch {}
  }
}

/** A number that rolls to its new value. */
export function Rolling({ value }: { value: number }) {
  const [shown, setShown] = useState(value)
  const from = useRef(value)
  useEffect(() => {
    if (from.current === value) return
    if (!showEffects()) { from.current = value; setShown(value); return }
    const run = animate(from.current, value, { duration: 0.8, delay: 0.25, onUpdate: v => { from.current = v; setShown(Math.round(v)) } })
    return () => run.stop()
  }, [value])
  return <>{shown.toLocaleString('en-GB')}</>
}

export function CoinChip({ game }: { game: GameState }) {
  const { coins, boost_until } = game.wallet
  useTick(!!boost_until)
  const boost = boost_until ? secondsTo(boost_until) : 0
  return (
    <Link to="/gambling" className={cls('coin-chip', boost > 0 && 'boosted')} aria-label={`${coins} coins. Open gambling`} title="Open gambling">
      <Coins /> <span key={coins} className="coin-bump"><Rolling value={coins} /></span>
      {boost > 0 && <small>2× {clock(boost)}</small>}
    </Link>
  )
}

/** The timer that follows you around, and everything that has to happen when it reaches zero. */
export function SessionChip({ game }: { game: GameState }) {
  const navigate = useNavigate()
  const { toast } = useToast()
  const { block, break: rest, last, spaced_at } = game.session
  const evening = new Date().getHours() >= 18
  const atRisk = evening && game.streak.days > 0 && !game.streak.safe_today && !game.streak.rest_today
  useTick(!!block || !!rest || !!spaced_at || atRisk)
  const left = block ? secondsTo(block.ends_at) : 0
  const restLeft = rest ? secondsTo(rest.ends_at) : 0
  const resumeLeft = rest ? secondsTo(rest.resume_by) : 0

  // Zero: ask the server, which decides whether the block counted.
  const over = !!block && left === 0
  useEffect(() => {
    if (!over) return
    const t = window.setInterval(refreshGame, 1000)
    return () => window.clearInterval(t)
  }, [over])
  // Also catches a block that finished while Atlas was closed.
  useEffect(() => {
    if (!last || last.id !== pendingBlock()) return
    rememberBlock(null)
    if (last.paid) {
      notify('Block complete', 'Your coins are in. Time for a break.')
      get('/session/result').catch(() => {})
    } else {
      notify('Time’s up', 'Nothing was saved in that block, so it paid nothing.')
      toast(`Time’s up, but it needed 10 XP of saved work and had ${last.xp}.`, 'info')
    }
  }, [last?.id])

  const breakOver = !!rest && restLeft === 0
  const wasResting = useRef(false)
  useEffect(() => {
    if (rest && restLeft > 0) wasResting.current = true
    if (breakOver && wasResting.current) {
      wasResting.current = false
      sound.back()
      notify('Break’s over', `Your next block pays ×${rest!.multiplier}, but only if you start in the next 15 minutes.`)
    }
  }, [breakOver, !!rest])
  useEffect(() => { if (rest && resumeLeft === 0) refreshGame() }, [resumeLeft === 0])
  const spacedLeft = spaced_at ? secondsTo(spaced_at) : 0
  useEffect(() => {
    if (!spaced_at || spacedLeft) return
    if (!rest && !block) notify('Next burst is ready', 'The full spacing bonus is back.')
    refreshGame()
  }, [spaced_at, spacedLeft === 0])

  useEffect(() => {
    const hours = 24 - new Date().getHours()
    document.title = block ? `${clock(left)} · Atlas`
      : rest ? (restLeft ? `Break ${clock(restLeft)} · Atlas` : 'Break’s over · Atlas')
        : atRisk ? `Streak ends in ${hours}h · Atlas` : TITLE
    if (atRisk) {
      const key = `atlas-risk-${game.date}`
      try { if (!localStorage.getItem(key) && document.hidden) { localStorage.setItem(key, '1'); notify(`Your ${game.streak.days} day streak ends tonight`, `${game.streak_xp - game.today_xp} XP saves it. That’s about four flashcards.`) } } catch {}
    }
  })

  if (block) {
    return <button className="session-chip" onClick={() => navigate('/')} aria-label={`Focus block, ${clock(left)} left`}><Timer /> {clock(left)}</button>
  }
  if (rest) {
    return (
      <button className={cls('session-chip rest', breakOver && 'ready')} onClick={() => navigate(breakOver ? '/' : '/gambling')} aria-label={breakOver ? 'Break over, start the next block' : `Break, ${clock(restLeft)} left`}>
        {breakOver ? <Play /> : <Coffee />} {breakOver ? `×${rest.multiplier}` : clock(restLeft)}
      </button>
    )
  }
  return null
}
