import { useState } from 'react'
import { Footprints, Mountain } from 'lucide-react'
import { cls } from '../../utils'
import { burst, flyCoins, shake } from '../fx'
import { setGame } from '../game'
import { showEffects } from '../prefs'
import { sound } from '../sound'
import { Machine, blocked, shareFor, times, useMove, wait, type GameProps, type Note } from './shared'

export default function Climb({ rules, game, stake }: GameProps) {
  const { busy, move } = useMove()
  const [note, setNote] = useState<Note | null>(null)
  const [fallen, setFallen] = useState(0)
  const climb = game.wallet.climb
  const { chance, steps } = rules.climb
  const share = climb?.share ?? shareFor(game.wallet.luck)
  const bet = climb?.stake ?? stake, at = climb?.step ?? 0
  const pays = (n: number) => Math.round(bet * share / chance ** n)
  const why = blocked(game, stake)

  const begin = () => move('climb/start', { stake }, r => { setNote(null); setFallen(0); setGame(r.game); sound.start() })
  const up = () => move('climb/step', {}, async r => {
    if (showEffects()) await wait(450 + at * 70)
    if (!r.safe) { setFallen(r.step); setNote({ text: `Avalanche on step ${r.step}. Lost ${bet} coins`, kind: 'loss' }); sound.avalanche(); shake(12) }
    else if (r.won) { setNote({ text: `Summit! +${r.won} coins`, kind: 'win' }); sound.win(12); burst(2.4); flyCoins(r.won) }
    else { sound.step(r.step); burst(0.15 + r.step * 0.05) }
    setGame(r.game)
  })
  const bank = () => move('climb/cash', {}, r => {
    setNote({ text: `Banked ${r.won} coins`, kind: r.won > bet ? 'win' : undefined }); sound.win(at); flyCoins(r.won); setGame(r.game)
  })

  return (
    <Machine title="The Climb" hot={game.wallet.luck >= 80}
      note={note || { text: climb ? (at ? `${pays(at)} coins if you stop now` : `${bet} coins staked. Take the first step`) : `Each step has a ${Math.round(chance * 100)}% chance. Bank it before the avalanche` }}
      board={
        <ol className={cls('climb', busy && climb && 'tense')}>
          {Array.from({ length: steps }, (_, i) => steps - i).map(n => (
            <li key={n} className={cls(n < at && 'past', n === at && 'here', n === at + 1 && climb && 'next', n === fallen && !climb && 'fell')} style={{ marginLeft: `${(n - 1) * 4.2}%` }}>
              <span>{n === at && at > 0 ? <Footprints /> : n === steps ? <Mountain /> : n}</span><b>{pays(n)}</b><small>{times(pays(n) / bet)}</small>
            </li>
          ))}
        </ol>
      }>
      {climb ? (
        <div className="machine-actions">
          <button className="btn btn-primary btn-lg" disabled={busy || !!game.wallet.closed} onClick={up}>Climb for {pays(at + 1)}</button>
          <button className="btn btn-secondary btn-lg" disabled={busy || !at} onClick={bank}>{at ? `Bank ${pays(at)}` : 'Bank'}</button>
        </div>
      ) : <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={begin}>{why || `Start with ${stake}`}</button>}
    </Machine>
  )
}
