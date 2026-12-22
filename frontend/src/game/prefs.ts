import { useSyncExternalStore } from 'react'

export interface GamePrefs { sound: boolean; volume: number; effects: 'full' | 'calm' }

const KEY = 'atlas-game-prefs'
const listeners = new Set<() => void>()
let prefs: GamePrefs = { sound: true, volume: 0.6, effects: 'full' }
try { prefs = { ...prefs, ...JSON.parse(localStorage.getItem(KEY) || '{}') } } catch {}

export const getPrefs = () => prefs
export function setPrefs(change: Partial<GamePrefs>) {
  prefs = { ...prefs, ...change }
  try { localStorage.setItem(KEY, JSON.stringify(prefs)) } catch {}
  listeners.forEach(l => l())
}
export function usePrefs(): GamePrefs {
  return useSyncExternalStore(l => { listeners.add(l); return () => listeners.delete(l) }, getPrefs)
}
/** Particles, shake and glow. Off in calm mode and whenever the device asks for reduced motion. */
export const showEffects = () => prefs.effects === 'full' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
