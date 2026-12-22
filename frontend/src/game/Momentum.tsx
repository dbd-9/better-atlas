import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'motion/react'
import { ArrowRight, Award, Check, Flame, Gift, Lock, Pause, Snowflake } from 'lucide-react'
import { Modal, ModalHeader } from '../components/ui'
import { cls, formatDateWithDay, plural } from '../utils'
import { streakMessage, type Badge, type DayStatus, type GameState } from './game'
import './game.css'

const DAY_LABEL: Record<DayStatus, string> = {
  done: 'studied', frozen: 'covered by a streak freeze', paused: 'rest day', exam: 'exam day', missed: 'missed', none: 'before you started', today: 'today, not yet safe',
}

/** Overview card: today's goal and streak, the three daily quests, level and badges. */
export default function Momentum({ game }: { game: GameState }) {
  const [showBadges, setShowBadges] = useState(false)
  const { level, streak, badges, chest } = game
  const earned = badges.filter(b => b.earned)
  // The badge you're nearest to is the one worth mentioning.
  const closest = badges.filter(b => !b.earned && b.value > 0).sort((a, b) => b.value / b.target - a.value / a.target)[0]

  return (
    <section className="card momentum" aria-label="Streak, quests and level">
      <div className="momentum-today">
        <GoalRing value={game.today_xp} goal={game.goal_xp} />
        <div className="momentum-streak">
          <h2><Flame className={cls('flame', streak.safe_today && 'lit')} /> {streak.days ? `${streak.days} day streak` : 'No streak yet'}</h2>
          <p>{streakMessage(game)}</p>
          <ol className="momentum-week">
            {game.week.map(d => (
              <li key={d.date} className={d.status} title={`${formatDateWithDay(d.date)}: ${DAY_LABEL[d.status]}`}>
                <span aria-hidden>{d.status === 'done' ? <Check /> : d.status === 'frozen' ? <Snowflake /> : d.status === 'paused' || d.status === 'exam' ? <Pause /> : null}</span>
                <small aria-hidden>{formatDateWithDay(d.date)[0]}</small>
                <span className="sr-only">{formatDateWithDay(d.date)}: {DAY_LABEL[d.status]}</span>
              </li>
            ))}
          </ol>
          <span className="momentum-freezes" title="A freeze covers one missed day automatically. You earn one every 5 streak days.">
            <Snowflake /> {streak.freezes ? `${plural(streak.freezes, 'streak freeze')} ready` : 'Every 5 streak days earns a freeze'}
          </span>
        </div>
      </div>

      <div className="momentum-quests">
        <h3>Today’s quests</h3>
        {game.quests.map(q => (
          <Link key={q.id} to={q.route} className={cls('quest', q.done && 'done')}>
            <span className="quest-tick">{q.done && <Check />}</span>
            <span className="quest-title">{q.title}</span>
            {q.done ? <span className="quest-count">+15 XP</span> : q.target > 1 ? <span className="quest-count">{q.value}/{q.target}</span> : <ArrowRight className="quest-go" />}
          </Link>
        ))}
        <div className={cls('quest-chest', chest.opened && 'opened')}>
          <Gift /> {chest.opened ? <>Daily chest opened <b>+{chest.xp} XP</b></> : 'Finish all three to open a chest worth 20–100 XP'}
        </div>
      </div>

      <div className="momentum-level">
        <h3>Level {level.number}</h3>
        <strong>{level.title}</strong>
        <div className="progress"><span style={{ width: `${((game.xp - level.floor) / (level.next - level.floor)) * 100}%` }} /></div>
        <small>{level.next - game.xp} XP to level {level.number + 1}</small>
        {closest && <p className="momentum-closest">Closest badge: <b>{closest.title}</b> {closest.value}/{closest.target}</p>}
        <button className="btn btn-secondary btn-sm" onClick={() => setShowBadges(true)}><Award /> {earned.length} of {badges.length} badges</button>
      </div>

      <Modal open={showBadges} onClose={() => setShowBadges(false)} labelledBy="badges-title" className="badges-modal">
        <ModalHeader id="badges-title" title="Badges" sub={`${earned.length} earned · best streak ${plural(streak.best, 'day')} · ${game.xp} XP in total`} onClose={() => setShowBadges(false)} />
        <ul className="badge-grid">{badges.map(b => <BadgeTile key={b.id} badge={b} />)}</ul>
      </Modal>
    </section>
  )
}

function BadgeTile({ badge: b }: { badge: Badge }) {
  return (
    <li className={cls('badge-tile', b.earned && 'earned')}>
      <span className="badge-medal">{b.earned ? <Award /> : <Lock />}</span>
      <div>
        <strong>{b.title}</strong>
        <small>{b.how}</small>
        {b.earned ? <small className="badge-earned">Earned</small> : <small>{b.value}/{b.target}</small>}
      </div>
    </li>
  )
}

function GoalRing({ value, goal }: { value: number; goal: number }) {
  const r = 46, c = 2 * Math.PI * r, pct = Math.min(1, value / goal)
  return (
    <div className={cls('goal-ring', pct === 1 && 'full')} role="img" aria-label={`${value} of ${goal} XP today`}>
      <svg viewBox="0 0 108 108">
        <circle cx="54" cy="54" r={r} />
        {value > 0 && (
          <motion.circle
            className="goal-ring-fill" cx="54" cy="54" r={r} strokeDasharray={c} transform="rotate(-90 54 54)"
            initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - pct) }} transition={{ type: 'spring', bounce: 0, duration: 0.9 }}
          />
        )}
      </svg>
      <div><strong>{value}</strong><small>{pct === 1 ? 'XP today' : `of ${goal} XP`}</small></div>
    </div>
  )
}

/** End-of-round summary: what the round earned and the single next thing worth doing. */
export function RoundReward({ xp, game }: { xp: number; game: GameState | null }) {
  if (!game) return null
  const quest = game.quests.find(q => !q.done)
  return (
    <div className="round-reward">
      {xp > 0 && <span className="round-xp">+{xp} XP this round</span>}
      <p>{streakMessage(game)}</p>
      {quest && <Link className="btn btn-secondary btn-sm" to={quest.route}>Next quest: {quest.title} <ArrowRight /></Link>}
    </div>
  )
}
