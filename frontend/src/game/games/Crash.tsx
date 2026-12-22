import { useEffect, useRef, useState } from 'react'
import { get } from '../../api'
import { cls } from '../../utils'
import { shake } from '../fx'
import { refreshGame, setGame } from '../game'
import { sound } from '../sound'
import { Machine, blocked, celebrate, payNote, shareFor, useMove, type CrashRound, type GameProps, type Note } from './shared'

const W = 320, H = 190

export default function Crash({ rules, game, stake, setRound }: GameProps) {
  const { busy, move } = useMove()
  const [round, setLive] = useState(rules.rounds.crash)
  const [end, setEnd] = useState<{ at: number; won: boolean } | null>(null)
  const [note, setNote] = useState<Note>({ text: 'It climbs until it crashes. Get out first' })
  const [seconds, setSeconds] = useState(round?.elapsed ?? 0)
  const began = useRef(performance.now() - (round?.elapsed ?? 0) * 1000)
  const why = blocked(game, stake)
  const live = !!round
  const share = round?.share ?? shareFor(game.wallet.luck)
  const multiplier = (s: number) => Math.exp(rules.crash_growth * s)
  const now = end ? end.at : multiplier(seconds)

  const show = (next: CrashRound | null) => { setLive(next); setRound('crash', next) }
  const crashed = (at: number, lost: number) => {
    setEnd({ at, won: false }); setNote({ text: `Crashed at ${at.toFixed(2)}×. Lost ${lost} coins`, kind: 'loss' })
    show(null); sound.avalanche(); shake(12)
  }

  // The server's clock decides; this only draws it, and asks a few times a second whether it has crashed.
  const finish = useRef(crashed)
  finish.current = crashed
  useEffect(() => {
    if (!round) return
    let frame = 0, open = true, beep = 0
    const draw = () => {
      const s = (performance.now() - began.current) / 1000
      setSeconds(s)
      if (s - beep > 0.5) { beep = s; sound.rise(multiplier(s)) }
      frame = requestAnimationFrame(draw)
    }
    draw()
    const ask = async () => {
      try {
        const { round: r } = await get<{ round: CrashRound | null }>('/gambling/crash')
        if (!open) return
        if (r?.crashed) { finish.current(r.crashed, r.stake); return }
        if (!r) { show(null); void refreshGame(); return } // finished in another tab
        const drift = performance.now() - r.elapsed * 1000 - began.current
        if (Math.abs(drift) > 250) began.current += drift // back from another game, or a slept laptop
      } catch {}
      if (open) timer = window.setTimeout(ask, 200)
    }
    let timer = window.setTimeout(ask, 200)
    return () => { open = false; cancelAnimationFrame(frame); window.clearTimeout(timer) }
  }, [live])

  const start = () => move('crash/start', { stake }, r => {
    began.current = performance.now(); setSeconds(0); setEnd(null); setGame(r.game); sound.start()
    setNote({ text: `${stake} coins riding` }); show(r.round)
    if (r.round.crashed) crashed(r.round.crashed, stake)
  })
  const cash = () => round && move('crash/cash', {}, r => {
    setGame(r.game)
    if (r.crashed) return crashed(r.crashed, round.stake)
    setEnd({ at: r.at, won: true }); show(null)
    setNote(payNote(r.won, round.stake, `Out at ${r.at.toFixed(2)}×.`)); celebrate(r.won, round.stake)
  })

  // The curve fills the frame, then the frame zooms out with it.
  const t = Math.max(0.01, end ? Math.log(end.at) / rules.crash_growth : seconds)
  const xMax = Math.max(6, t * 1.1), yMax = Math.max(2, now * 1.15)
  const point = (s: number) => [s / xMax * W, H - (multiplier(s) - 1) / (yMax - 1) * (H - 12)] as const
  const line = Array.from({ length: 41 }, (_, i) => point(t * i / 40).map(n => n.toFixed(1)).join(',')).join(' ')
  const [x, y] = point(t)

  return (
    <Machine title="Crash" hot={game.wallet.luck >= 80} note={note} board={
      <div className={cls('crash', end && (end.won ? 'out' : 'bang'))}>
        <strong>{now.toFixed(2)}×</strong>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
          <polygon points={`0,${H} ${line} ${x.toFixed(1)},${H}`} />
          <polyline points={line} vectorEffect="non-scaling-stroke" />
        </svg>
        {(live || end) && <i style={{ left: `${x / W * 100}%`, top: `${y / H * 100}%` }} />}
      </div>
    }>
      {round
        ? <button className="btn btn-primary btn-lg btn-block" disabled={busy} onClick={cash}>Cash out {Math.floor(round.stake * now)}</button>
        : <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={start}>{why || `Launch for ${stake}`}</button>}
      <small className="machine-odds">Chance of reaching 2×: {Math.round(share / 2 * 100)}%. Of 10×: {Math.round(share / 10 * 100)}%</small>
    </Machine>
  )
}
