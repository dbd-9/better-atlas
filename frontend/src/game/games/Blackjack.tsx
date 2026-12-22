import { useState } from 'react'
import { motion } from 'motion/react'
import { cls } from '../../utils'
import { setGame } from '../game'
import { showEffects } from '../prefs'
import { sound } from '../sound'
import { Machine, blocked, celebrate, payNote, shareFor, useMove, wait, type GameProps, type Hand, type Note } from './shared'

const SUITS: Record<string, string> = { S: '♠', H: '♥', D: '♦', C: '♣' }
const NAMES: Record<string, string> = { S: 'spades', H: 'hearts', D: 'diamonds', C: 'clubs' }

export default function Blackjack({ rules, game, stake, setRound }: GameProps) {
  const { busy, move } = useMove()
  const [shown, setShown] = useState<Hand | null>(rules.rounds.blackjack)
  const [deal, setDeal] = useState(0)
  const live = shown && !shown.result
  const why = blocked(game, stake)
  const share = live ? shown.share : shareFor(game.wallet.luck)

  const apply = async ({ round, game: next }: { round: Hand; game: typeof game }) => {
    // The dealer turns cards one at a time, however fast the server decided.
    if (round.result && round.dealer.length > 1 && showEffects()) {
      for (let n = 2; n <= round.dealer.length; n++) {
        setShown({ ...round, dealer: round.dealer.slice(0, n), dealer_total: 0, result: '' })
        sound.stop(); await wait(520)
      }
    } else sound.tick()
    setShown(round); setRound('blackjack', round.result ? null : round); setGame(next)
    if (round.result && round.result !== 'push') celebrate(round.won, round.stake)
  }
  const start = () => move('blackjack/deal', { stake }, r => { setDeal(d => d + 1); return apply(r) })
  const act = (what: 'hit' | 'stand' | 'double') => move(`blackjack/${what}`, {}, apply)

  const said = { win: 'You win.', lose: 'Dealer wins.', bust: 'Bust.', blackjack: 'Blackjack!', push: '' }
  const note: Note = !shown ? { text: 'Get closer to 21 than the dealer without going over' }
    : !shown.result ? { text: busy ? 'Dealer’s turn…' : `You have ${shown.total}` }
      : shown.result === 'push' ? { text: 'A draw. Stake back' } : payNote(shown.won, shown.stake, said[shown.result])

  return (
    <Machine title="Blackjack" hot={game.wallet.luck >= 80} note={note} board={
      <div className="blackjack">
        <Cards key={`d${deal}`} label="Dealer" cards={shown?.dealer || []} total={shown?.dealer_total} hidden={!shown ? 2 : shown.dealer.length < 2 ? 1 : 0} />
        <Cards key={`p${deal}`} label="You" cards={shown?.player || []} total={shown?.total} hidden={shown ? 0 : 2} />
      </div>
    }>
      {live ? (
        <div className="machine-actions">
          <button className="btn btn-primary btn-lg" disabled={busy} onClick={() => act('hit')}>Hit</button>
          <button className="btn btn-secondary btn-lg" disabled={busy} onClick={() => act('stand')}>Stand</button>
          {shown.can_double && <button className="btn btn-secondary btn-lg wide" disabled={busy || game.wallet.coins < shown.stake} onClick={() => act('double')}>Double for {shown.stake} more</button>}
        </div>
      ) : <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={start}>{why || `Deal for ${stake}`}</button>}
      <small className="machine-odds">A win pays {(1 + share).toFixed(2)}×, blackjack {(1 + 1.5 * share).toFixed(2)}×. The dealer stops at 17</small>
    </Machine>
  )
}

function Cards({ label, cards, total, hidden }: { label: string; cards: string[]; total?: number; hidden: number }) {
  return (
    <div className="hand">
      <span>{label}{!!total && <b>{total}</b>}</span>
      <div>
        {[...cards, ...Array<string>(hidden).fill('')].map((c, i) => c ? (
          <motion.span key={`${i}${c}`} className={cls('playing-card', 'HD'.includes(c.slice(-1)) && 'red')} role="img" aria-label={`${c.slice(0, -1)} of ${NAMES[c.slice(-1)]}`}
            initial={showEffects() ? { rotateY: 90, y: -26, opacity: 0 } : false} animate={{ rotateY: 0, y: 0, opacity: 1 }} transition={{ type: 'spring', bounce: 0.25, duration: 0.5, delay: i < 2 ? i * 0.12 : 0 }}>
            <b>{c.slice(0, -1)}</b><i>{SUITS[c.slice(-1)]}</i>
          </motion.span>
        ) : <span key={`${i}back`} className="playing-card back" role="img" aria-label="Face-down card" />)}
      </div>
    </div>
  )
}
