import { useEffect, useRef, useState, type ComponentType } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'motion/react'
import {
  ArrowRight, BookOpen, Check, Coins, Flame, Footprints, Gem, Gift, Moon, Mountain, Plus, Settings2, ShoppingBag, Snowflake, Sparkles,
  Swords, Trash2, Volume2, VolumeX, Zap,
} from 'lucide-react'
import { get, patch, post, put } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, PageHeader, Spinner } from '../components/ui'
import { Rolling } from '../game/Chips'
import { burst, flyCoins, shake } from '../game/fx'
import { clock, nextQuest, secondsTo, setGame, useGame, useTick, type BetType, type GameState } from '../game/game'
import { setPrefs, showEffects, usePrefs } from '../game/prefs'
import { sound } from '../game/sound'
import { cls } from '../utils'
import '../game/arcade.css'

type Face = 'summit' | 'gem' | 'flame' | 'book' | 'boot'
interface Treat { id?: string; name: string; price: number }
interface Rules {
  min_stake: number; max_bet: number; shop: Record<string, number>; treats: Treat[]
  climb: { chance: number; steps: number }
  reels: { symbol: Face | 'pair'; chance: number; pays: number }[]
  bets: { type: BetType; title: string; pays: number; route: string }[]
}

const FACES: Record<Face, ComponentType> = { summit: Mountain, gem: Gem, flame: Flame, book: BookOpen, boot: Footprints }
const FACE_KEYS = Object.keys(FACES) as Face[]
const wait = (ms: number) => new Promise(r => window.setTimeout(r, ms))
/** Matches fair_share() on the server. */
const shareFor = (luck: number) => 0.75 + 0.23 * luck / 100

export default function Arcade() {
  const game = useGame()
  const [rules, setRules] = useState<Rules | null>(null)
  const [error, setError] = useState('')
  const [stake, setStake] = useState(10)
  const load = () => { setError(''); get('/arcade').then(d => { setRules(d); setGame(d.game) }).catch(e => setError(e.message)) }
  useEffect(load, [])
  useTick(!!game?.session.block)

  if (error) return <div className="page"><div className="card"><ErrorState message={error} onRetry={load} /></div></div>
  if (!rules || !game) return <div className="page"><div className="card empty-state"><Spinner size={22} /></div></div>
  const w = game.wallet, quest = nextQuest(game)
  const block = game.session.block
  const chosen = Math.min(stake, Math.max(w.coins, rules.min_stake))

  return (
    <div className="page arcade">
      <PageHeader title="Arcade" sub="Coins come from studying. So do plays, and so does luck." />

      {w.closed && (
        <div className="card arcade-closed">
          {w.closed === 'focus' ? <Zap /> : <Moon />}
          <div>
            <strong>{w.closed === 'focus' ? `Opens in ${clock(block ? secondsTo(block.ends_at) : 0)}` : 'Closed until 6am'}</strong>
            <p>{w.closed === 'focus' ? 'You’re mid-block. Finish it and you’ll walk in with more coins and 3 extra plays.' : 'Sleep is when today’s revision sticks. The machines will be here tomorrow.'}</p>
          </div>
          {w.closed === 'focus' && <Link className="btn btn-primary" to={quest?.route || '/practice'}>Back to it <ArrowRight /></Link>}
        </div>
      )}

      <section className="card arcade-bank" aria-label="Your balance">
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

      <StakePicker value={chosen} onChange={setStake} coins={w.coins} min={rules.min_stake} />
      <div className="arcade-games">
        <Reels rules={rules} game={game} stake={chosen} />
        <Climb rules={rules} game={game} stake={chosen} />
      </div>
      <Bets rules={rules} game={game} />
      <div className="arcade-shops">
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

const blocked = (game: GameState, stake: number) => {
  const w = game.wallet
  return w.closed ? 'Closed' : w.coins < stake ? 'Not enough coins' : !w.plays ? `${w.next_play_xp} XP for another play` : ''
}

function Reels({ rules, game, stake }: { rules: Rules; game: GameState; stake: number }) {
  const { toast } = useToast()
  const [spin, setSpin] = useState<{ id: number; faces: Face[]; from: Face[] }>({ id: 0, faces: ['summit', 'summit', 'summit'], from: [] })
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<{ won: number; pays: number; stake: number } | null>(null)
  const share = shareFor(game.wallet.luck)
  const why = blocked(game, stake)

  const pull = async () => {
    setBusy(true); setResult(null)
    try {
      const r = await post<{ faces: Face[]; pays: number; won: number; game: GameState }>('/arcade/spin', { stake })
      setSpin(s => ({ id: s.id + 1, faces: r.faces, from: s.faces }))
      // Matching first two reels: hold the third a little longer. The result is already decided.
      const stops = showEffects() ? [800, 1300, r.faces[0] === r.faces[1] ? 2700 : 1800] : [0, 0, 60]
      const ticking = window.setInterval(sound.tick, 75)
      let past = 0
      for (const at of stops) { await wait(at - past); past = at; sound.stop() }
      window.clearInterval(ticking)
      setGame(r.game)
      setResult({ won: r.won, pays: r.pays, stake })
      if (r.pays > 1) {
        sound.win(r.pays); flyCoins(r.won); burst(r.pays >= 25 ? 2.4 : r.pays >= 8 ? 1.5 : 0.7)
        if (r.pays >= 8) shake(9)
      } else if (!r.pays) sound.lose()
    } catch (e: any) { toast(e.message, 'error') } finally { setBusy(false) }
  }

  return (
    <section className={cls('card machine', game.wallet.luck >= 80 && 'hot')} aria-labelledby="reels-title">
      <h2 id="reels-title">Reels</h2>
      <div className={cls('reels', result && result.pays > 1 && 'won')} role="img" aria-label={busy ? 'Spinning' : spin.faces.join(', ')}>
        {spin.faces.map((f, i) => <Reel key={`${spin.id}-${i}`} face={f} from={spin.from[i]} index={i} slow={i === 2 && spin.faces[0] === spin.faces[1]} />)}
      </div>
      <p className={cls('machine-result', result && (result.pays > 1 ? 'win' : !result.pays && 'loss'))} role="status">
        {busy ? 'Spinning…' : !result ? 'Three of a kind wins' : result.pays > 1 ? `${result.pays}× · +${result.won} coins` : result.pays ? 'A pair. Stake back' : `Lost ${result.stake} coins`}
      </p>
      <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={pull}>{why || `Spin for ${stake}`}</button>
      <table className="odds">
        <caption>Odds right now, at {game.wallet.luck}% luck</caption>
        <tbody>{rules.reels.map(r => {
          const Icon = r.symbol === 'pair' ? null : FACES[r.symbol]
          return <tr key={r.symbol}><td>{Icon ? <><Icon /><Icon /><Icon /></> : 'Any pair'}</td><td>{r.pays}×</td><td>1 in {(1 / (r.chance * share)).toFixed(r.chance > 0.05 ? 1 : 0)}</td></tr>
        })}</tbody>
      </table>
    </section>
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

function Climb({ rules, game, stake }: { rules: Rules; game: GameState; stake: number }) {
  const { toast } = useToast()
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<{ text: string; kind: 'win' | 'loss' } | null>(null)
  const [fallen, setFallen] = useState(0)
  const climb = game.wallet.climb
  const { chance, steps } = rules.climb
  const share = climb?.share ?? shareFor(game.wallet.luck)
  const bet = climb?.stake ?? stake, at = climb?.step ?? 0
  const pays = (n: number) => Math.round(bet * share / chance ** n)
  const why = blocked(game, stake)

  const act = async (fn: () => Promise<void>) => {
    setBusy(true)
    try { await fn() } catch (e: any) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  const begin = () => act(async () => { setNote(null); setFallen(0); setGame((await post('/arcade/climb/start', { stake })).game); sound.start() })
  const up = () => act(async () => {
    const [r] = await Promise.all([post('/arcade/climb/step'), wait(showEffects() ? 450 + at * 70 : 0)])
    if (!r.safe) { setFallen(r.step); setNote({ text: `Avalanche on step ${r.step}. Lost ${bet} coins`, kind: 'loss' }); sound.avalanche(); shake(12) }
    else if (r.won) { setNote({ text: `Summit! +${r.won} coins`, kind: 'win' }); sound.win(12); burst(2.4); flyCoins(r.won) }
    else { sound.step(r.step); burst(0.15 + r.step * 0.05) }
    setGame(r.game)
  })
  const bank = () => act(async () => {
    const r = await post('/arcade/climb/cash')
    setNote({ text: `Banked +${r.won} coins`, kind: 'win' }); sound.win(at); flyCoins(r.won); setGame(r.game)
  })

  return (
    <section className="card machine" aria-labelledby="climb-title">
      <h2 id="climb-title">The Climb</h2>
      <ol className={cls('climb', busy && climb && 'tense')}>
        {Array.from({ length: steps }, (_, i) => steps - i).map(n => (
          <li key={n} className={cls(n < at && 'past', n === at && 'here', n === at + 1 && climb && 'next', n === fallen && !climb && 'fell')} style={{ marginLeft: `${(n - 1) * 4.2}%` }}>
            <span>{n === at && at > 0 ? <Footprints /> : n === steps ? <Mountain /> : n}</span><b>{pays(n)}</b><small>{(pays(n) / bet).toFixed(1)}×</small>
          </li>
        ))}
      </ol>
      <p className={cls('machine-result', note?.kind)} role="status">
        {note?.text || (climb ? (at ? `${pays(at)} coins if you stop now` : `${bet} coins staked. Take the first step`) : 'Each step has a 70% chance. Bank it before the avalanche')}
      </p>
      {climb ? (
        <div className="climb-actions">
          <button className="btn btn-primary btn-lg" disabled={busy || !!game.wallet.closed} onClick={up}>Climb for {pays(at + 1)}</button>
          <button className="btn btn-secondary btn-lg" disabled={busy || !at} onClick={bank}>{at ? `Bank ${pays(at)}` : 'Bank'}</button>
        </div>
      ) : <button className="btn btn-primary btn-lg btn-block" disabled={busy || !!why} onClick={begin}>{why || `Start with ${stake}`}</button>}
    </section>
  )
}

function Bets({ rules, game }: { rules: Rules; game: GameState }) {
  const { toast } = useToast()
  const [stake, setStake] = useState(25)
  const w = game.wallet, most = Math.min(rules.max_bet, w.coins)
  const amount = Math.min(stake, Math.max(most, rules.min_stake))
  const place = async (type: BetType) => {
    try { setGame((await post('/arcade/bet', { type, stake: amount })).game); sound.coin() } catch (e: any) { toast(e.message, 'error') }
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
      setGame((await post(`/arcade/${path}`, { item })).game)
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
    try { onSaved((await put('/arcade/treats', { treats })).treats); setName('') } catch (e: any) { toast(e.message, 'error') }
  }
  const redeem = async (t: Treat) => {
    try { setGame((await post(`/arcade/treats/${t.id}/redeem`)).game); sound.big(); burst(1.6); toast(`Enjoy it: ${t.name}. You earned it.`) } catch (e: any) { toast(e.message, 'error') }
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
    try { setGame((await patch('/arcade/prefs', { bedtime })).game) } catch (e: any) { toast(e.message, 'error') }
  }
  return (
    <section className="card card-pad arcade-prefs" aria-labelledby="prefs-title">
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
      <small>All-time arcade result: {game.wallet.arcade_net > 0 ? '+' : ''}{game.wallet.arcade_net} coins</small>
    </section>
  )
}
