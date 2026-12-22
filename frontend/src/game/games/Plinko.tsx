import { useState } from 'react'
import { motion } from 'motion/react'
import { cls } from '../../utils'
import { setGame } from '../game'
import { showEffects } from '../prefs'
import { sound } from '../sound'
import { Machine, blocked, celebrate, payNote, shareFor, times, useMove, wait, type GameProps, type Note } from './shared'

const GAP = 20, DROP = 15, HOP = 0.19

export default function Plinko({ rules, game, stake }: GameProps) {
  const { busy, move } = useMove()
  const [ball, setBall] = useState<{ id: number; path: number[] } | null>(null)
  const [landed, setLanded] = useState<number | null>(null)
  const [note, setNote] = useState<Note>({ text: 'The edges are rare and pay the most' })
  const slots = rules.plinko, rows = slots.length - 1, width = slots.length * GAP
  const share = shareFor(game.wallet.luck)
  const why = blocked(game, stake)

  const drop = () => move('plinko', { stake }, async r => {
    setNote({ text: 'Dropping…' }); setLanded(null)
    setBall(b => ({ id: (b?.id || 0) + 1, path: r.path }))
    if (showEffects()) for (let i = 0; i <= rows; i++) { await wait(HOP * 1000); sound.tick() }
    setLanded(r.path.reduce((a: number, b: number) => a + b, 0)); sound.stop(); setGame(r.game)
    setNote(payNote(r.won, stake)); celebrate(r.won, stake)
  })

  // Where the ball is after each row: one half-gap left or right every time it hits a peg.
  const xs = [width / 2], ys = [2]
  ball?.path.forEach((step, i) => { xs.push(xs[i] + (step ? GAP / 2 : -GAP / 2)); ys.push((i + 1) * DROP + 4) })
  if (ball) { xs.push(xs[rows]); ys.push(rows * DROP + 22) }

  return (
    <Machine title="Plinko" hot={game.wallet.luck >= 80} note={note} board={
      <div className="plinko">
        <svg viewBox={`0 0 ${width} ${rows * DROP + 26}`} aria-hidden>
          {Array.from({ length: rows }, (_, r) => Array.from({ length: r + 1 }, (_, c) => (
            <circle key={`${r}-${c}`} className="peg" cx={width / 2 + (c - r / 2) * GAP} cy={(r + 1) * DROP} r="1.9" />
          )))}
          {ball && <motion.circle key={ball.id} className="ball" r="4.6" initial={{ cx: xs[0], cy: ys[0] }} animate={{ cx: xs, cy: ys }}
            transition={showEffects() ? { duration: HOP * (rows + 1), cx: { duration: HOP * (rows + 1), ease: 'linear' }, cy: { duration: HOP * (rows + 1), ease: 'easeIn' } } : { duration: 0 }} />}
        </svg>
        <ol style={{ gridTemplateColumns: `repeat(${slots.length}, 1fr)` }}>
          {slots.map((pays, i) => {
            const real = pays * share
            return <li key={i} className={cls(pays >= 10 ? 'top' : pays > 1 ? 'mid' : 'low', landed === i && 'hit')}>{real >= 10 ? Math.round(real) : real.toFixed(1)}</li>
          })}
        </ol>
      </div>
    }>
      <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={drop}>{why || `Drop for ${stake}`}</button>
      <small className="machine-odds">Top prize {times(slots[0] * share)}, about 1 drop in {2 ** (rows - 1)}. About 1 in 9 drops beats your stake</small>
    </Machine>
  )
}
