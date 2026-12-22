import { useEffect, useRef, useState, type ComponentType } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  ArrowRight, Bomb, Check, Cherry, CircleDot, Coins, Flame, Gift, Moon, Mountain, Plus, Rocket, Settings2, ShoppingBag, Snowflake, Spade, Sparkles,
  Swords, Trash2, Triangle, Volume2, VolumeX, Zap,
} from 'lucide-react'
import { get, patch, post, put } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, PageHeader, Spinner } from '../components/ui'
import { Rolling } from '../game/Chips'
import { burst } from '../game/fx'
import Blackjack from '../game/games/Blackjack'
import Climb from '../game/games/Climb'
import Crash from '../game/games/Crash'
import Mines from '../game/games/Mines'
import Plinko from '../game/games/Plinko'
import Reels from '../game/games/Reels'
import Roulette from '../game/games/Roulette'
import type { GameProps, GameRules } from '../game/games/shared'
import { clock, nextQuest, secondsTo, setGame, useGame, useTick, type BetType, type GameState } from '../game/game'
import { setPrefs, usePrefs } from '../game/prefs'
import { sound } from '../game/sound'
import { cls } from '../utils'
import '../game/gambling.css'

interface Treat { id?: string; name: string; price: number }
interface Rules extends GameRules {
  min_stake: number; max_bet: number; shop: Record<string, number>; treats: Treat[]
  bets: { type: BetType; title: string; pays: number; route: string }[]
}

const GAMES: { id: string; name: string; icon: ComponentType; Play: ComponentType<GameProps> }[] = [
  { id: 'reels', name: 'Reels', icon: Cherry, Play: Reels },
  { id: 'crash', name: 'Crash', icon: Rocket, Play: Crash },
  { id: 'blackjack', name: 'Blackjack', icon: Spade, Play: Blackjack },
  { id: 'roulette', name: 'Roulette', icon: CircleDot, Play: Roulette },
  { id: 'mines', name: 'Mines', icon: Bomb, Play: Mines },
  { id: 'plinko', name: 'Plinko', icon: Triangle, Play: Plinko },
  { id: 'climb', name: 'The Climb', icon: Mountain, Play: Climb },
]

export default function Gambling() {
  const game = useGame()
  const [params, setParams] = useSearchParams()
  const [rules, setRules] = useState<Rules | null>(null)
  const [error, setError] = useState('')
  const [stake, setStake] = useState(10)
  const load = () => { setError(''); get('/gambling').then(d => { setRules(d); setGame(d.game) }).catch(e => setError(e.message)) }
  useEffect(load, [])
  useTick(!!game?.session.block)

  if (error) return <div className="page"><div className="card"><ErrorState message={error} onRetry={load} /></div></div>
  if (!rules || !game) return <div className="page"><div className="card empty-state"><Spinner size={22} /></div></div>
  const w = game.wallet, quest = nextQuest(game)
  const block = game.session.block
  const current = GAMES.find(g => g.id === params.get('game')) || GAMES[0]
  const open = new Set([...Object.entries(rules.rounds).filter(([, r]) => r).map(([k]) => k), w.climb && 'climb'])
  const setRound: GameProps['setRound'] = (name, round) => setRules(r => r && { ...r, rounds: { ...r.rounds, [name]: round } })
  const chosen = Math.min(stake, Math.max(w.coins, rules.min_stake))

  return (
    <div className="page gambling">
      <PageHeader title="Gambling" sub="Coins come from studying. So do plays, and so does luck." />

      {w.closed && (
        <div className="card gambling-closed">
          {w.closed === 'focus' ? <Zap /> : <Moon />}
          <div>
            <strong>{w.closed === 'focus' ? `Opens in ${clock(block ? secondsTo(block.ends_at) : 0)}` : 'Closed until 6am'}</strong>
            <p>{w.closed === 'focus' ? 'You’re mid-block. Finish it and you’ll walk in with more coins and 3 extra plays.' : 'Sleep is when today’s revision sticks. The machines will be here tomorrow.'}</p>
          </div>
          {w.closed === 'focus' && <Link className="btn btn-primary" to={quest?.route || '/practice'}>Back to it <ArrowRight /></Link>}
        </div>
      )}

      <section className="card gambling-bank" aria-label="Your balance">
        <div className="bank-coins"><Coins /><strong><Rolling value={w.coins} /></strong><small>coins</small></div>
        <div className="bank-meter">
          <span>Plays <b>{w.plays}/{w.max_plays}</b></span>
          <div className="play-pips" aria-hidden>{Array.from({ length: w.max_plays }, (_, i) => <i key={i} className={cls(i < w.plays && 'on')} />)}</div>
          <small>{w.plays < w.max_plays ? `${w.next_play_xp} XP earns another` : 'Full. Use one before you earn more'}</small>
        </div>
        <div className="bank-meter">
          <span>Luck <b>{w.luck}%</b></span>
          <div className="progress orange"><span style={{ width: `${w.luck}%` }} /></div>
          <small>{w.luck >= 80 ? 'Red hot. The best odds you can get' : w.luck >= 40 ? 'Warm. Study to heat it up' : 'Cold. The odds are poor until you study'}</small>
        </div>
        {quest && <Link className="btn btn-secondary" to={quest.route}>{quest.title} <ArrowRight /></Link>}
      </section>

      <nav className="game-picker" aria-label="Games">
        {GAMES.map(({ id, name, icon: Icon }) => (
          <button key={id} className={cls(id === current.id && 'active')} aria-pressed={id === current.id} onClick={() => { setParams({ game: id }, { replace: true }); sound.tick() }}>
            <Icon /> {name}{open.has(id) && <i title="Round in progress" />}
          </button>
        ))}
      </nav>
      <StakePicker value={chosen} onChange={setStake} coins={w.coins} min={rules.min_stake} />
      <current.Play key={current.id} rules={rules} game={game} stake={chosen} setRound={setRound} />
      <Bets rules={rules} game={game} />
      <div className="gambling-shops">
        <Shop rules={rules} game={game} />
        <div className="stack">
          <Treats rules={rules} game={game} onSaved={treats => setRules({ ...rules, treats })} />
          <Preferences game={game} />
        </div>
      </div>
    </div>
  )
}

function StakePicker({ value, onChange, coins, min }: { value: number; onChange: (n: number) => void; coins: number; min: number }) {
  const options = [10, 50, 100, 250].filter(n => n < coins)
  return (
    <div className="stakes" role="group" aria-label="Stake">
      <span>Stake</span>
      {options.map(n => <button key={n} className={cls(value === n && 'active')} aria-pressed={value === n} onClick={() => { onChange(n); sound.tick() }}>{n}</button>)}
      <button className={cls('all-in', value === coins && 'active')} aria-pressed={value === coins} disabled={coins < min} onClick={() => { onChange(coins); sound.tick() }}>All in · {coins}</button>
    </div>
  )
}

function Bets({ rules, game }: { rules: Rules; game: GameState }) {
  const { toast } = useToast()
  const [stake, setStake] = useState(25)
  const w = game.wallet, most = Math.min(rules.max_bet, w.coins)
  const amount = Math.min(stake, Math.max(most, rules.min_stake))
  const place = async (type: BetType) => {
    try { setGame((await post('/gambling/bet', { type, stake: amount })).game); sound.coin() } catch (e: any) { toast(e.message, 'error') }
  }
  return (
    <section className="card card-pad bets" aria-labelledby="bets-title">
      <div className="card-header">
        <div><h2 className="card-title" id="bets-title"><Swords /> Back yourself</h2><div className="card-sub">The only bets where the odds are in your favour. Each once a day, refunded at midnight if unsettled.</div></div>
        <div className="stakes" role="group" aria-label="Bet stake">
          {[25, 100, 250].map(n => <button key={n} disabled={n > w.coins} className={cls(amount === n && 'active')} aria-pressed={amount === n} onClick={() => setStake(n)}>{n}</button>)}
        </div>
      </div>
      {w.bet ? (
        <div className="bet-live">
          <div><strong>{w.bet.title}</strong><p>{w.bet.stake} coins down, {w.bet.pays} back if you do it.{w.bet.target > 1 && ` ${w.bet.progress}/${w.bet.target} so far.`}</p></div>
          <Link className="btn btn-primary" to={w.bet.route}>Go and win it <ArrowRight /></Link>
        </div>
      ) : (
        <div className="bet-list">
          {rules.bets.map(b => {
            const used = w.bets_used.includes(b.type)
            return (
              <button key={b.type} disabled={used || !!w.closed || w.coins < amount} onClick={() => place(b.type)}>
                <strong>{b.title}</strong>
                <span>{used ? 'Back tomorrow' : <>{amount} → <b>{Math.round(amount * b.pays)}</b></>}</span>
              </button>
            )
          })}
        </div>
      )}
    </section>
  )
}

const ITEMS: { group: string; items: { id: string; name: string; what: string; icon: ComponentType }[] }[] = [
  { group: 'Power-ups', items: [
    { id: 'boost', name: 'Double coins', what: 'Everything you study pays 2× for 20 minutes', icon: Zap },
    { id: 'freeze', name: 'Streak freeze', what: 'Covers one missed day', icon: Snowflake },
  ] },
  { group: 'Effects', items: [
    { id: 'fx-confetti', name: 'Confetti', what: 'The original', icon: Sparkles },
    { id: 'fx-embers', name: 'Embers', what: 'Wins catch fire', icon: Flame },
    { id: 'fx-snow', name: 'Snowfall', what: 'Slow drifting flakes', icon: Snowflake },
    { id: 'fx-gold', name: 'Gold rush', what: 'It rains coins', icon: Coins },
  ] },
  { group: 'Sounds', items: [
    { id: 'snd-soft', name: 'Soft', what: 'The original', icon: Volume2 },
    { id: 'snd-arcade', name: '8-bit', what: 'Old console bleeps', icon: Volume2 },
    { id: 'snd-bells', name: 'Bells', what: 'Bright ringing chimes', icon: Volume2 },
  ] },
]

function Shop({ rules, game }: { rules: Rules; game: GameState }) {
  const { toast } = useToast()
  const w = game.wallet
  const act = async (path: string, item: string) => {
    try {
      setGame((await post(`/gambling/${path}`, { item })).game)
      sound.quest(); burst(item.startsWith('fx') ? 1.2 : 0.4)
    } catch (e: any) { toast(e.message, 'error') }
  }
  return (
    <section className="card card-pad" aria-labelledby="shop-title">
      <h2 className="card-title" id="shop-title"><ShoppingBag /> Shop</h2>
      {ITEMS.map(({ group, items }) => (
        <div key={group} className="shop-group">
          <h3>{group}</h3>
          {items.map(({ id, name, what, icon: Icon }) => {
            const price = rules.shop[id], slot = id.split('-')[0] as 'fx' | 'snd'
            const cosmetic = id.includes('-'), owned = !price || w.owned.includes(id)
            const on = cosmetic && (w.equipped[slot] || (slot === 'fx' ? 'fx-confetti' : 'snd-soft')) === id
            const full = (id === 'freeze' && game.streak.freezes >= game.streak.max_freezes) || (id === 'boost' && !!w.boost_until)
            return (
              <div key={id} className="shop-item">
                <span className="shop-icon"><Icon /></span>
                <div><strong>{name}</strong><small>{what}</small></div>
                {on ? <span className="badge green"><Check size={12} /> On</span>
                  : cosmetic && owned ? <button className="btn btn-secondary btn-sm" onClick={() => act('equip', id)}>Use</button>
                    : full ? <span className="badge outline">{id === 'boost' ? 'Running' : 'Full'}</span>
                      : <button className="btn btn-secondary btn-sm" disabled={w.coins < price} onClick={() => act('buy', id)} aria-label={`Buy ${name} for ${price} coins`}><Coins /> {price}</button>}
              </div>
            )
          })}
        </div>
      ))}
    </section>
  )
}

function Treats({ rules, game, onSaved }: { rules: Rules; game: GameState; onSaved: (t: Treat[]) => void }) {
  const { toast } = useToast()
  const [name, setName] = useState('')
  const [price, setPrice] = useState('200')
  const save = async (treats: Treat[]) => {
    try { onSaved((await put('/gambling/treats', { treats })).treats); setName('') } catch (e: any) { toast(e.message, 'error') }
  }
  const redeem = async (t: Treat) => {
    try { setGame((await post(`/gambling/treats/${t.id}/redeem`)).game); sound.big(); burst(1.6); toast(`Enjoy it: ${t.name}. You earned it.`) } catch (e: any) { toast(e.message, 'error') }
  }
  return (
    <section className="card card-pad" aria-labelledby="treats-title">
      <h2 className="card-title" id="treats-title"><Gift /> Real treats</h2>
      <p className="card-sub">Put a price on things you’d do anyway. A solid day of study earns roughly 300 coins.</p>
      {rules.treats.map(t => (
        <div key={t.id} className="shop-item">
          <div><strong>{t.name}</strong>{game.wallet.coins < t.price && <small>{t.price - game.wallet.coins} coins to go</small>}</div>
          <button className="btn btn-secondary btn-sm" disabled={game.wallet.coins < t.price} onClick={() => redeem(t)} aria-label={`Redeem ${t.name} for ${t.price} coins`}><Coins /> {t.price}</button>
          <button className="icon-btn" aria-label={`Remove ${t.name}`} onClick={() => save(rules.treats.filter(x => x.id !== t.id))}><Trash2 /></button>
        </div>
      ))}
      <form className="treat-add" onSubmit={e => { e.preventDefault(); if (name.trim()) save([...rules.treats, { name, price: Number(price) }]) }}>
        <input className="input input-sm" value={name} maxLength={60} onChange={e => setName(e.target.value)} placeholder="Add your own" aria-label="Treat name" />
        <input className="input input-sm" type="number" min={20} max={10000} value={price} onChange={e => setPrice(e.target.value)} aria-label="Price in coins" />
        <button className="btn btn-secondary btn-sm" disabled={!name.trim()} aria-label="Add treat"><Plus /></button>
      </form>
    </section>
  )
}

function Preferences({ game }: { game: GameState }) {
  const prefs = usePrefs()
  const { toast } = useToast()
  const [bed, setBed] = useState(game.wallet.bedtime)
  const lastBed = useRef(bed || '23:00')
  const saveBed = async (bedtime: string) => {
    setBed(bedtime)
    if (bedtime) lastBed.current = bedtime
    try { setGame((await patch('/gambling/prefs', { bedtime })).game) } catch (e: any) { toast(e.message, 'error') }
  }
  return (
    <section className="card card-pad gambling-prefs" aria-labelledby="prefs-title">
      <h2 className="card-title" id="prefs-title"><Settings2 /> Sound and effects</h2>
      <div>
        <button className="btn btn-secondary btn-sm" aria-pressed={prefs.sound} onClick={() => { setPrefs({ sound: !prefs.sound }); sound.coin() }}>{prefs.sound ? <Volume2 /> : <VolumeX />} Sound {prefs.sound ? 'on' : 'off'}</button>
        <input type="range" min={0.1} max={1} step={0.1} value={prefs.volume} disabled={!prefs.sound} aria-label="Volume" onChange={e => { setPrefs({ volume: Number(e.target.value) }); sound.coin() }} />
      </div>
      <label><input type="checkbox" checked={prefs.effects === 'full'} onChange={e => setPrefs({ effects: e.target.checked ? 'full' : 'calm' })} /> Particles, glow and screen shake</label>
      <div>
        <label><input type="checkbox" checked={!!bed} onChange={e => saveBed(e.target.checked ? lastBed.current : '')} /> Shut the games at</label>
        <input className="input input-sm" type="time" min="18:00" max="23:59" value={bed || lastBed.current} disabled={!bed} aria-label="Closing time" onChange={e => { if (e.target.value >= '18:00') saveBed(e.target.value) }} />
      </div>
      <small>All-time gambling result: {game.wallet.gambling_net > 0 ? '+' : ''}{game.wallet.gambling_net} coins</small>
    </section>
  )
}
