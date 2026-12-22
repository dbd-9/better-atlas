import { useEffect, useRef, useState, type ComponentType } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { Award, Coins, Flame, Gem, Gift, ListChecks, Mountain, Snowflake, Swords, Target, Timer } from 'lucide-react'
import type { Reward, RewardEvent, RewardKind } from './game'
import { burst, flyCoins, shake } from './fx'
import { showEffects } from './prefs'
import { sound } from './sound'
import './game.css'

// Most exciting first: the first match becomes the headline, the rest are listed under it.
const HEADLINES: [RewardKind, ComponentType][] = [
  ['level', Mountain], ['drop', Gem], ['badge', Award], ['chest', Gift], ['bet_won', Swords], ['block', Timer], ['goal', Target],
  ['streak', Flame], ['freeze', Snowflake], ['quest', ListChecks], ['bet_lost', Swords],
]
// Small wins get small effects. If everything explodes, nothing feels like a win.
const POWER: Partial<Record<RewardKind, number>> = { level: 2, drop: 1.6, badge: 1.3, chest: 1.5, bet_won: 1.4, block: 1.2, goal: 1.1, streak: 0.8, quest: 0.6 }
const COMBO_WINDOW = 90_000

const headline = (e: RewardEvent) => HEADLINES.some(([k]) => k === e.kind) && (e.kind !== 'drop' || e.rarity === 'epic' || e.rarity === 'legendary')

type Shown = Reward & { id: number; combo: number }
let nextId = 1

/** Shows and sounds what each action earned. Never takes focus or clicks, so study keeps flowing underneath. */
export default function RewardHost() {
  const [pop, setPop] = useState<Shown | null>(null)
  const [card, setCard] = useState<Shown | null>(null)
  const [takeover, setTakeover] = useState<{ id: number; title: string; sub: string } | null>(null)
  const [combo, setCombo] = useState(0)
  const comboRef = useRef({ n: 0, at: 0 })

  useEffect(() => {
    const onReward = ({ detail }: CustomEvent<Reward>) => {
      if (!detail.events.length) return
      const c = comboRef.current, missed = detail.events[0].label.startsWith('Trap spotted')
      if (detail.events.some(e => e.kind === 'base')) {
        c.n = missed ? 0 : Date.now() - c.at < COMBO_WINDOW ? c.n + 1 : 1
        c.at = Date.now()
        setCombo(c.n)
      }
      const shown = { ...detail, id: nextId++, combo: c.n }
      const lead = HEADLINES.map(([k]) => detail.events.find(e => e.kind === k && headline(e))).find(Boolean)
      const drop = detail.events.find(e => e.kind === 'drop')
      if (lead) { setCard(shown); setPop(null) } else setPop(shown)

      if (lead?.kind === 'bet_lost') sound.lose()
      else if (lead?.kind === 'drop' || (!lead && drop)) sound.drop(drop!.rarity!)
      else if (lead?.kind === 'block') sound.done()
      else if (lead) (POWER[lead.kind]! > 1 ? sound.big : sound.quest)()
      else if (missed) sound.miss()
      else sound.xp(c.n)
      if (lead && POWER[lead.kind]) burst(POWER[lead.kind])
      else if (drop) burst(0.5)
      if (detail.coins) flyCoins(detail.coins)
      const level = detail.events.find(e => e.kind === 'level')
      if (level || drop?.rarity === 'legendary') {
        shake()
        setTakeover(level ? { id: shown.id, title: `Level ${detail.game.level.number}`, sub: detail.game.level.title } : { id: shown.id, title: 'Legendary find', sub: `+${drop!.coins} coins` })
      }
    }
    window.addEventListener('atlas:reward', onReward)
    return () => window.removeEventListener('atlas:reward', onReward)
  }, [])
  useExpiry(pop, 1900, setPop)
  useExpiry(card, 5200, setCard)
  useExpiry(takeover, 2300, setTakeover)
  useEffect(() => {
    if (!combo) return
    const t = window.setTimeout(() => setCombo(0), COMBO_WINDOW)
    return () => window.clearTimeout(t)
  }, [combo, pop, card])

  return (
    <>
      {combo >= 4 && showEffects() && <div className="heat-glow" style={{ opacity: Math.min(1, combo / 14) }} aria-hidden />}
      <AnimatePresence>
        {takeover && (
          <motion.div key={takeover.id} className="takeover" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} aria-hidden>
            {showEffects() && <span className="takeover-rays" />}
            <motion.div initial={{ scale: 0.4, y: 30 }} animate={{ scale: 1, y: 0 }} transition={{ type: 'spring', bounce: 0.45, duration: 0.7 }}>
              <strong>{takeover.title}</strong><span>{takeover.sub}</span>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="reward-host" role="status">
        <AnimatePresence>
          {card && <RewardCard key={`card-${card.id}`} reward={card} />}
          {pop && (
            <motion.div
              key={`pop-${pop.id}`} className="reward-pop"
              initial={{ opacity: 0, y: -10, scale: 0.7 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, transition: { duration: 0.1 } }}
              transition={{ type: 'spring', bounce: 0.5, duration: 0.4 }}
            >
              <strong>+{pop.xp} XP</strong>
              <CoinAmount n={pop.coins} />
              {pop.combo >= 2 && <em>Combo {pop.combo}</em>}
              {pop.events.filter(e => e.kind !== 'base').map(e => <span key={e.label} className={e.rarity}>{e.label}</span>)}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </>
  )
}

function useExpiry<T>(value: T | null, ms: number, clear: (v: null) => void) {
  useEffect(() => {
    if (!value) return
    const t = window.setTimeout(() => clear(null), ms)
    return () => window.clearTimeout(t)
  }, [value])
}

export function CoinAmount({ n, sign = '+' }: { n: number; sign?: string }) {
  return n ? <span className="coin-amount"><Coins aria-hidden /> {sign}{n}<span className="sr-only"> coins</span></span> : null
}

function RewardCard({ reward }: { reward: Shown }) {
  const [kind, Icon] = HEADLINES.find(([k]) => reward.events.some(e => e.kind === k && headline(e)))!
  const lead = reward.events.find(e => e.kind === kind)!
  const rest = reward.events.filter(e => e !== lead && e.kind !== 'base')
  return (
    <motion.div
      className={`reward-card ${kind}`}
      initial={{ opacity: 0, y: -26, scale: 0.86 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, transition: { duration: 0.15 } }}
      transition={{ type: 'spring', bounce: 0.38, duration: 0.55 }}
    >
      <span className="reward-icon"><Icon /></span>
      <div className="reward-body">
        <strong>{lead.label}</strong>
        {rest.length > 0 && <ul>{rest.map((e, i) => <li key={i}>{e.label}{e.xp > 0 && <b>+{e.xp} XP</b>}</li>)}</ul>}
      </div>
      <div className="reward-sum">
        {reward.xp > 0 && <span className="reward-xp">+{reward.xp} XP</span>}
        <CoinAmount n={reward.coins} />
      </div>
    </motion.div>
  )
}
