import { useState, type ComponentType } from 'react'
import { motion } from 'motion/react'
import { BookOpen, Flame, Footprints, Gem, Mountain } from 'lucide-react'
import { cls } from '../../utils'
import { setGame, type GameState } from '../game'
import { showEffects } from '../prefs'
import { sound } from '../sound'
import { Machine, blocked, celebrate, shareFor, useMove, wait, type Face, type GameProps, type Note } from './shared'

const FACES: Record<Face, ComponentType> = { summit: Mountain, gem: Gem, flame: Flame, book: BookOpen, boot: Footprints }
const FACE_KEYS = Object.keys(FACES) as Face[]

export default function Reels({ rules, game, stake }: GameProps) {
  const { busy, move } = useMove()
  const [spin, setSpin] = useState<{ id: number; faces: Face[]; from: Face[] }>({ id: 0, faces: ['summit', 'summit', 'summit'], from: [] })
  const [result, setResult] = useState<{ won: number; pays: number; stake: number } | null>(null)
  const share = shareFor(game.wallet.luck)
  const why = blocked(game, stake)

  const pull = () => {
    setResult(null)
    move('spin', { stake }, async (r: { faces: Face[]; pays: number; won: number; game: GameState }) => {
      setSpin(s => ({ id: s.id + 1, faces: r.faces, from: s.faces }))
      // Matching first two reels: hold the third a little longer. The result is already decided.
      const stops = showEffects() ? [800, 1300, r.faces[0] === r.faces[1] ? 2700 : 1800] : [0, 0, 60]
      const ticking = window.setInterval(sound.tick, 75)
      let past = 0
      for (const at of stops) { await wait(at - past); past = at; sound.stop() }
      window.clearInterval(ticking)
      setGame(r.game)
      setResult({ won: r.won, pays: r.pays, stake })
      celebrate(r.won, stake)
    })
  }
  const note: Note = busy ? { text: 'Spinning…' } : !result ? { text: 'Three of a kind wins' }
    : result.pays > 1 ? { text: `${result.pays}× · +${result.won} coins`, kind: 'win' }
      : result.pays ? { text: 'A pair. Stake back' } : { text: `Lost ${result.stake} coins`, kind: 'loss' }

  return (
    <Machine title="Reels" hot={game.wallet.luck >= 80} note={note} board={
      <div className={cls('reels', result && result.pays > 1 && 'won')} role="img" aria-label={busy ? 'Spinning' : spin.faces.join(', ')}>
        {spin.faces.map((f, i) => <Reel key={`${spin.id}-${i}`} face={f} from={spin.from[i]} index={i} slow={i === 2 && spin.faces[0] === spin.faces[1]} />)}
      </div>
    }>
      <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={pull}>{why || `Spin for ${stake}`}</button>
      <table className="odds">
        <caption>Odds right now, at {game.wallet.luck}% luck</caption>
        <tbody>{rules.reels.map(r => {
          const Icon = r.symbol === 'pair' ? null : FACES[r.symbol]
          return <tr key={r.symbol}><td>{Icon ? <><Icon /><Icon /><Icon /></> : 'Any pair'}</td><td>{r.pays}×</td><td>1 in {(1 / (r.chance * share)).toFixed(r.chance > 0.05 ? 1 : 0)}</td></tr>
        })}</tbody>
      </table>
    </Machine>
  )
}

function Reel({ face, from, index, slow }: { face: Face; from?: Face; index: number; slow: boolean }) {
  const [strip] = useState<Face[]>(() => from
    ? [from, ...Array.from({ length: 14 + index * 7 + (slow ? 8 : 0) }, () => FACE_KEYS[Math.floor(Math.random() * FACE_KEYS.length)]), face]
    : [face])
  const still = !showEffects()
  return (
    <div className="reel">
      <motion.div
        initial={{ y: 0 }} animate={{ y: `${-(strip.length - 1) * 100}%` }} style={{ height: '100%' }}
        transition={{ duration: still ? 0 : [0.8, 1.3, slow ? 2.7 : 1.8][index], ease: slow ? [0.1, 0.55, 0.15, 1] : [0.2, 0.7, 0.3, 1.03] }}
      >
        {strip.map((f, i) => { const Icon = FACES[f]; return <span key={i} className="face" data-face={f}><Icon /></span> })}
      </motion.div>
    </div>
  )
}
