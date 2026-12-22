import { useEffect, useState, useSyncExternalStore } from 'react'
import { get } from '../api'

export type DayStatus = 'done' | 'frozen' | 'paused' | 'exam' | 'missed' | 'none' | 'today'
export type BlockMode = 'burst' | 'deep'
export type BetType = 'traps' | 'check' | 'block'

export interface Quest { id: string; title: string; route: string; target: number; value: number; done: boolean }
export interface Badge { id: string; title: string; how: string; value: number; target: number; earned: boolean }

export interface Wallet {
  coins: number
  plays: number
  max_plays: number
  next_play_xp: number
  boost_until: string | null
  owned: string[]
  equipped: { fx?: string; snd?: string }
  bet: { type: BetType; stake: number; progress: number; target: number; title: string; route: string; pays: number } | null
  bets_used: BetType[]
  climb: { stake: number; step: number; share: number } | null
  luck: number
  gambling_net: number
  closed: 'focus' | 'night' | null
  bedtime: string
}

export interface Session {
  now: string
  block: { id: number; mode: BlockMode; minutes: number; coins: number; chain: number; started_at: string; ends_at: string; xp: number; min_xp: number } | null
  break: { minutes: number; ends_at: string; resume_by: string; block_minutes: number; multiplier: number } | null
  last: { id: number; done: boolean; paid: boolean; xp: number } | null
  today: { bursts: number; blocks: number; minutes: number }
  ladder: number[]
  spaced_at: string | null
  offers: Record<string, number>
}

export interface GameState {
  date: string
  xp: number
  today_xp: number
  goal_xp: number
  streak_xp: number
  goal_done: boolean
  level: { number: number; title: string; floor: number; next: number }
  streak: { days: number; best: number; safe_today: boolean; freezes: number; max_freezes: number; rest_today: 'exam' | 'paused' | null }
  week: { date: string; status: DayStatus }[]
  run: number
  quests: Quest[]
  chest: { opened: boolean; xp: number | null }
  badges: Badge[]
  wallet: Wallet
  session: Session
}

export type RewardKind =
  | 'base' | 'bonus' | 'best' | 'run' | 'quest' | 'chest' | 'streak' | 'freeze' | 'goal' | 'level' | 'badge'
  | 'drop' | 'block' | 'bet_won' | 'bet_lost'
export type Rarity = 'common' | 'rare' | 'epic' | 'legendary'
export interface RewardEvent { kind: RewardKind; label: string; xp: number; coins: number; rarity?: Rarity }
export interface Reward { xp: number; coins: number; events: RewardEvent[]; game: GameState }

declare global {
  interface WindowEventMap {
    // Sent by api.ts whenever a saved action earned something.
    'atlas:reward': CustomEvent<Reward>
  }
}

// One shared copy, so the top bar, Overview and Gambling can never disagree.
let state: GameState | null = null
let clockOffset = 0
const listeners = new Set<() => void>()

export function setGame(next: GameState) {
  state = next
  clockOffset = Date.parse(next.session.now) - Date.now()
  listeners.forEach(l => l())
}
export const getGame = () => state
export const refreshGame = () => get<GameState>('/game').then(setGame).catch(() => {})

window.addEventListener('atlas:reward', ({ detail }) => setGame(detail.game))
document.addEventListener('visibilitychange', () => { if (state && document.visibilityState === 'visible') refreshGame() })

export function useGame(): GameState | null {
  return useSyncExternalStore(l => { listeners.add(l); return () => listeners.delete(l) }, getGame)
}

/** Seconds until a server time, never below zero. */
export const secondsTo = (iso: string) => Math.max(0, Math.ceil((Date.parse(iso) - Date.now() - clockOffset) / 1000))
export const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

/** Re-renders every second while something on screen is counting down. */
export function useTick(active: boolean) {
  const [, tick] = useState(0)
  useEffect(() => {
    if (!active) return
    const t = window.setInterval(() => tick(n => n + 1), 1000)
    return () => window.clearInterval(t)
  }, [active])
}

export function streakMessage(g: GameState): string {
  const { days, safe_today, rest_today } = g.streak
  if (!safe_today && rest_today === 'exam') return 'Exam day. Your streak is protected, so just focus on the paper.'
  if (!safe_today && rest_today === 'paused') return 'Rest day. Your streak is protected.'
  if (g.goal_done && g.chest.opened) return 'Everything is done for today. Tomorrow’s quests will be new.'
  if (g.goal_done) return 'Daily goal reached and your streak is safe.'
  if (safe_today) return `Streak safe. ${g.goal_xp - g.today_xp} XP to your daily goal.`
  const left = g.streak_xp - g.today_xp
  return days ? `${left} more XP today or you lose your ${days} day streak.` : `Earn ${left} XP today to start a streak.`
}

export const nextQuest = (g: GameState) => g.quests.find(q => !q.done)
