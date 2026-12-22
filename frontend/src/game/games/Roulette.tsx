import { useState } from 'react'
import { motion } from 'motion/react'
import { cls } from '../../utils'
import { setGame } from '../game'
import { showEffects } from '../prefs'
import { sound } from '../sound'
import { Machine, blocked, celebrate, payNote, shareFor, times, useMove, wait, type GameProps, type Note } from './shared'

const WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
const RED = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36])
const colour = (n: number) => n === 0 ? 'green' : RED.has(n) ? 'red' : 'black'
const GROUPS: [string, string, number][] = [
  ['red', 'Red', 18], ['black', 'Black', 18], ['odd', 'Odd', 18], ['even', 'Even', 18],
  ['first', '1–12', 12], ['second', '13–24', 12], ['third', '25–36', 12],
]
const CELL = 58, LAPS = 5
const TAPE = Array.from({ length: LAPS + 2 }, () => WHEEL).flat()
const offset = (index: number) => -(index * CELL + CELL / 2)

export default function Roulette({ game, stake }: GameProps) {
  const { busy, move } = useMove()
  const [bet, setBet] = useState('red')
  const [spin, setSpin] = useState({ id: 0, from: 37, to: 37 }) // one lap in, so both sides are full
  const [note, setNote] = useState<Note>({ text: 'Pick a colour, a group or a single number' })
  const [landed, setLanded] = useState<number | null>(null)
  const why = blocked(game, stake)
  const group = GROUPS.find(g => g[0] === bet)
  const pays = 36 / (group?.[2] ?? 1) * shareFor(game.wallet.luck)

  const go = () => move('roulette', { stake, bet }, async r => {
    setNote({ text: 'Spinning…' }); setLanded(null)
    const at = WHEEL.indexOf(r.number)
    setSpin(s => ({ id: s.id + 1, from: 37 + s.to % 37, to: LAPS * 37 + at }))
    if (showEffects()) {
      // Ticks slow down with the tape.
      for (let gap = 45; gap < 420; gap *= 1.16) { sound.tick(); await wait(gap) }
      await wait(700)
    }
    sound.stop(); setLanded(r.number); setGame(r.game)
    setNote(payNote(r.won, stake, `${r.number} ${colour(r.number)}.`)); celebrate(r.won, stake)
  })
  const pick = (id: string) => { setBet(id); sound.tick() }

  return (
    <Machine title="Roulette" hot={game.wallet.luck >= 80} note={note} board={
      <div className="roulette">
        <div className={cls('tape', landed !== null && 'landed')} role="img" aria-label={landed === null ? 'Wheel' : `Landed on ${landed} ${colour(landed)}`}>
          <motion.div key={spin.id} initial={{ x: offset(spin.from) }} animate={{ x: offset(spin.to) }} transition={{ duration: showEffects() && spin.id ? 3.6 : 0, ease: [0.1, 0.65, 0.12, 1] }}>
            {TAPE.map((n, i) => <span key={i} className={colour(n)}>{n}</span>)}
          </motion.div>
        </div>
        <div className="roulette-numbers" role="group" aria-label="Single numbers">
          {Array.from({ length: 37 }, (_, n) => (
            <button key={n} className={cls(colour(n), bet === String(n) && 'active', landed === n && 'hit')} aria-pressed={bet === String(n)} disabled={busy} onClick={() => pick(String(n))}>{n}</button>
          ))}
        </div>
      </div>
    }>
      <div className="stakes" role="group" aria-label="Groups">
        {GROUPS.map(([id, label]) => <button key={id} className={cls(bet === id && 'active')} aria-pressed={bet === id} disabled={busy} onClick={() => pick(id)}>{label}</button>)}
      </div>
      <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={go}>{why || `${stake} on ${group?.[1] ?? bet}`}</button>
      <small className="machine-odds">Pays {times(pays)} · {group?.[2] ?? 1} in 37 chance</small>
    </Machine>
  )
}
