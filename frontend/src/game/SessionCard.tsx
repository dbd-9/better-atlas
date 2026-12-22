import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Bell, Check, Coffee, Coins, Dices, Mountain, Play, Square, Zap } from 'lucide-react'
import { post } from '../api'
import { useToast } from '../components/toast'
import { Modal } from '../components/ui'
import { cls } from '../utils'
import { clock, nextQuest, secondsTo, setGame, useTick, type BlockMode, type GameState } from './game'
import { rememberBlock } from './Chips'
import { sound } from './sound'

const canAsk = () => 'Notification' in window && Notification.permission === 'default'

/** Overview card: start a burst or a deep block, then watch it, rest, and carry on. */
export default function SessionCard({ game }: { game: GameState }) {
  const { toast } = useToast()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const [asked, setAsked] = useState(!canAsk())
  const s = game.session
  useTick(!!s.block || !!s.break || !!s.spaced_at)

  const start = async (mode: BlockMode, minutes: number) => {
    setBusy(true)
    try {
      const { game: next } = await post<{ game: GameState }>('/session/start', { mode, minutes })
      rememberBlock(next.session.block!.id)
      setGame(next)
      sound.start()
      const quest = nextQuest(next)
      if (quest) navigate(quest.route)
    } catch (e: any) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  const stop = async () => {
    rememberBlock(null)
    try { setGame((await post('/session/stop')).game) } catch (e: any) { toast(e.message, 'error') }
    setLeaving(false)
  }

  if (s.block) {
    const b = s.block, left = secondsTo(b.ends_at), quest = nextQuest(game), ready = b.xp >= b.min_xp
    return (
      <section className="card session-card running" aria-label="Focus block">
        <div className="session-clock"><strong>{clock(left)}</strong><small>{b.mode === 'deep' ? `Deep block ${b.chain + 1}` : 'Quick burst'}</small></div>
        <div className="session-main">
          <h2>{b.coins ? <>{b.coins} coins on the line</> : 'Study time'}</h2>
          <p>{ready ? `${b.xp} XP so far. See it through and they’re yours.` : `Earn ${b.min_xp - b.xp} more XP before the timer ends or the block pays nothing.`}</p>
          <div className="progress orange"><span style={{ width: `${100 - (left / (b.minutes * 60)) * 100}%` }} /></div>
        </div>
        <div className="session-actions">
          <Link className="btn btn-primary" to={quest?.route || '/practice'}>{quest ? quest.title : 'Keep practising'} <ArrowRight /></Link>
          <button className="btn btn-ghost btn-sm" onClick={() => setLeaving(true)}><Square /> Stop early</button>
        </div>
        <Modal open={leaving} onClose={() => setLeaving(false)} labelledBy="leave-title" className="leave-modal">
          <h2 id="leave-title">Walk away from {b.coins} coins?</h2>
          <p>There {left < 120 ? 'is under 2 minutes' : `are ${Math.ceil(left / 60)} minutes`} left{b.chain > 0 && ', and your block chain resets'}. The XP you’ve earned is safe either way.</p>
          <div className="leave-actions">
            <button className="btn btn-primary" onClick={() => setLeaving(false)} autoFocus>Keep going</button>
            <button className="btn btn-ghost" onClick={stop}>Stop and lose them</button>
          </div>
        </Modal>
      </section>
    )
  }

  if (s.break) {
    const r = s.break, left = secondsTo(r.ends_at)
    return (
      <section className={cls('card session-card', left ? 'resting' : 'ready')} aria-label="Break">
        <div className="session-clock"><strong>{clock(left || secondsTo(r.resume_by))}</strong><small>{left ? 'Break' : 'Bonus expires'}</small></div>
        <div className="session-main">
          <h2>{left ? 'Step away for a bit' : 'Break’s over'}</h2>
          <p>{left ? `Stand up, get water, or spend your coins. Your next block pays ×${r.multiplier}, but only if you take the whole break.` : `Start now and your next block pays ×${r.multiplier}. Leave it and the chain resets.`}</p>
        </div>
        <div className="session-actions">
          {left > 0 && <Link className="btn btn-secondary" to="/arcade"><Dices /> Play the arcade</Link>}
          <button className={cls('btn', left ? 'btn-ghost btn-sm' : 'btn-primary pulse')} disabled={busy} onClick={() => start('deep', r.block_minutes)}>
            <Play /> {left ? 'Skip break, lose the bonus' : `Start ${r.block_minutes} minutes`}
          </button>
        </div>
      </section>
    )
  }

  const wait = s.spaced_at ? secondsTo(s.spaced_at) : 0
  return (
    <section className="card session-card idle" aria-label="Start studying">
      <div className="session-half">
        <h2><Zap /> Quick bursts</h2>
        <p>Spread them out. Each burst today pays more than the last if there are 45 minutes between them.</p>
        <ol className="ladder">
          {s.ladder.map((coins, i) => (
            <li key={i} className={cls(i < s.today.bursts && 'done', i === s.today.bursts && 'next')}>{i < s.today.bursts ? <Check /> : <Coins />}<b>{coins}</b><small>Burst {i + 1}</small></li>
          ))}
        </ol>
        {wait > 0 && <p className="session-wait"><Coffee /> Full bonus back in {clock(wait)}</p>}
        <div className="session-buttons">
          {[15, 20].map(m => <StartButton key={m} minutes={m} coins={s.offers[`burst-${m}`]} disabled={busy} onClick={() => start('burst', m)} />)}
        </div>
      </div>
      <div className="session-half">
        <h2><Mountain /> Deep session</h2>
        <p>Hours at a time, with real breaks. Take every break and your blocks pay ×1.25, ×1.5, then ×2.</p>
        <div className="session-plan" aria-hidden>{[1, 1.25, 1.5, 2].map((x, i) => <span key={x}><i>×{x}</i>{i < 3 && <Coffee />}</span>)}</div>
        <div className="session-buttons">
          {[25, 50].map(m => <StartButton key={m} minutes={m} coins={s.offers[`deep-${m}`]} note={m === 25 ? '5 min break' : '10 min break'} disabled={busy} onClick={() => start('deep', m)} />)}
        </div>
      </div>
      {!asked && (
        <button className="session-notify" onClick={() => Notification.requestPermission().finally(() => setAsked(true))}><Bell /> Tell me when a block, break or streak is about to end</button>
      )}
    </section>
  )
}

function StartButton({ minutes, coins, note, disabled, onClick }: { minutes: number; coins: number; note?: string; disabled: boolean; onClick: () => void }) {
  return (
    <button className="start-block" disabled={disabled} onClick={onClick}>
      <strong>{minutes} min</strong>
      <span><Coins /> {coins ? `+${coins}` : 'Daily limit reached'}</span>
      {note && <small>{note}</small>}
    </button>
  )
}
