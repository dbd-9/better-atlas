import { useState } from 'react'
import { Bomb, Gem } from 'lucide-react'
import { cls } from '../../utils'
import { burst, shake } from '../fx'
import { setGame } from '../game'
import { sound } from '../sound'
import { Machine, blocked, celebrate, payNote, useMove, type GameProps, type MinesRound, type Note } from './shared'

const TILES = 25

export default function Mines({ rules, game, stake, setRound }: GameProps) {
  const { busy, move } = useMove()
  const [shown, setShown] = useState<MinesRound | null>(rules.rounds.mines)
  const [mines, setMines] = useState(rules.rounds.mines?.mines ?? 5)
  const live = shown && !shown.result ? shown : null
  const why = blocked(game, stake)

  const apply = (r: { round: MinesRound; game: typeof game }) => {
    setShown(r.round); setRound('mines', r.round.result ? null : r.round); setGame(r.game)
    if (r.round.result === 'lose') { sound.avalanche(); shake(12) }
    else if (r.round.result) celebrate(r.round.won, r.round.stake)
    else if (r.round.picked.length) { sound.step(r.round.picked.length); burst(0.12 + r.round.picked.length * 0.04) }
    else sound.start()
  }
  const left = live ? TILES - live.picked.length : TILES
  const note: Note = !shown ? { text: 'Every safe tile raises the payout. One mine ends it' }
    : live ? { text: live.pays ? `${live.pays} coins if you stop now` : `${live.stake} coins staked. Pick a tile` }
      : shown.result === 'lose' ? { text: `Boom. Lost ${shown.stake} coins`, kind: 'loss' } : payNote(shown.won, shown.stake)

  return (
    <Machine title="Mines" hot={game.wallet.luck >= 80} note={note} board={
      <div className="mines" role="group" aria-label="Tiles">
        {Array.from({ length: TILES }, (_, i) => {
          const picked = shown?.picked.includes(i), bomb = shown?.bombs.includes(i)
          return (
            <button key={i} className={cls(picked && 'open', bomb && 'bomb')} disabled={!live || busy || picked || !!game.wallet.closed}
              aria-label={`Tile ${i + 1}${bomb ? ', mine' : picked ? ', safe' : ''}`} onClick={() => move('mines/pick', { tile: i }, apply)}>
              {bomb ? <Bomb /> : picked && <Gem />}
            </button>
          )
        })}
      </div>
    }>
      {live ? <>
        <button className="btn btn-primary btn-lg btn-block" disabled={busy || !live.pays} onClick={() => move('mines/cash', {}, apply)}>{live.pays ? `Bank ${live.pays}` : 'Bank'}</button>
        <small className="machine-odds">Next safe tile makes it {live.next}. {Math.round((left - live.mines) / left * 100)}% chance it’s safe</small>
      </> : <>
        <div className="stakes" role="group" aria-label="Mines">
          <span>Mines</span>
          {rules.mines.map(n => <button key={n} className={cls(mines === n && 'active')} aria-pressed={mines === n} onClick={() => { setMines(n); sound.tick() }}>{n}</button>)}
        </div>
        <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={() => move('mines/start', { stake, mines }, apply)}>{why || `Start with ${stake}`}</button>
      </>}
    </Machine>
  )
}
