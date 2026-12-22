import { useState, type ReactNode } from 'react'
import { post } from '../../api'
import { useToast } from '../../components/toast'
import { cls } from '../../utils'
import { burst, flyCoins, shake } from '../fx'
import type { GameState } from '../game'
import { sound } from '../sound'

export type Face = 'summit' | 'gem' | 'flame' | 'book' | 'boot'
export interface Hand {
  stake: number; share: number; player: string[]; dealer: string[]; total: number; dealer_total: number
  can_double: boolean; result: '' | 'win' | 'lose' | 'push' | 'bust' | 'blackjack'; won: number
}
export interface MinesRound {
  stake: number; share: number; mines: number; picked: number[]; pays: number; next: number; bombs: number[]; result: '' | 'win' | 'lose'; won: number
}
export interface CrashRound { stake: number; share: number; elapsed: number; crashed: number | null }
export interface Rounds { blackjack: Hand | null; mines: MinesRound | null; crash: CrashRound | null }
export interface GameRules {
  climb: { chance: number; steps: number }
  reels: { symbol: Face | 'pair'; chance: number; pays: number }[]
  plinko: number[]
  mines: number[]
  crash_growth: number
  rounds: Rounds
}
export interface GameProps {
  rules: GameRules
  game: GameState
  stake: number
  /** Keeps an open round alive while another game is on screen. */
  setRound: <K extends keyof Rounds>(name: K, round: Rounds[K]) => void
}

export const wait = (ms: number) => new Promise(r => window.setTimeout(r, ms))
/** Matches fair_share() on the server. */
export const shareFor = (luck: number) => 0.75 + 0.23 * luck / 100
export const times = (n: number) => `${n >= 100 ? Math.round(n) : n >= 10 ? n.toFixed(1) : n.toFixed(2)}×`

/** Why a new game can't start, or nothing. */
export const blocked = (game: GameState, stake: number) => {
  const w = game.wallet
  return w.closed ? 'Closed' : w.coins < stake ? 'Not enough coins' : !w.plays ? `${w.next_play_xp} XP for another play` : ''
}

/** One request at a time; errors become a toast. */
export function useMove() {
  const { toast } = useToast()
  const [busy, setBusy] = useState(false)
  const move = async (path: string, body: object, then: (r: any) => void | Promise<void>) => {
    if (busy) return
    setBusy(true)
    try { await then(await post(`/gambling/${path}`, body)) } catch (e: any) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  return { busy, move }
}

/** Win effects grow with how far the payout beats the stake. A loss, or less than the stake back, never celebrates. */
export function celebrate(won: number, stake: number) {
  const pays = won / stake
  if (pays <= 1) { if (pays < 1) sound.lose(); return }
  sound.win(pays)
  flyCoins(won)
  burst(pays >= 25 ? 2.4 : pays >= 8 ? 1.5 : 0.7)
  if (pays >= 8) shake(9)
}

export interface Note { text: string; kind?: 'win' | 'loss' }
export const payNote = (won: number, stake: number, what = ''): Note => {
  const lead = what && `${what} `
  return won > stake ? { text: `${lead}+${won} coins`, kind: 'win' }
    : won ? { text: `${lead}${won} of ${stake} coins back` }
      : { text: `${lead}Lost ${stake} coins`, kind: 'loss' }
}

export function Machine({ title, hot, board, note, children }: { title: string; hot: boolean; board: ReactNode; note: Note; children: ReactNode }) {
  return (
    <section className={cls('card machine', hot && 'hot')} aria-label={title}>
      <div className="machine-board">{board}</div>
      <div className="machine-side">
        <h2>{title}</h2>
        <p className={cls('machine-result', note.kind)} role="status">{note.text}</p>
        {children}
      </div>
    </section>
  )
}
