import { getGame, type Rarity } from './game'
import { getPrefs } from './prefs'

// Every sound is synthesised, so there are no files to load and packs only change the voice.
let ctx: AudioContext | null = null
let out: GainNode | null = null

// Browsers only allow audio after a real interaction.
const wake = () => {
  try {
    if (!ctx) {
      ctx = new AudioContext()
      out = ctx.createGain()
      out.connect(ctx.destination)
    }
    if (ctx.state === 'suspended') void ctx.resume()
  } catch {}
}
window.addEventListener('pointerdown', wake, true)
window.addEventListener('keydown', wake, true)

function tone(freq: number, at = 0, length = 0.14, gain = 0.2, slideTo?: number) {
  const prefs = getPrefs()
  if (!ctx || !out || ctx.state !== 'running' || !prefs.sound) return
  out.gain.value = prefs.volume
  const pack = getGame()?.wallet.equipped.snd
  const start = ctx.currentTime + at
  const voices: [OscillatorType, number, number, number][] =
    pack === 'snd-arcade' ? [['square', 1, 0.35, 1]]
      : pack === 'snd-bells' ? [['sine', 1, 0.8, 2.6], ['sine', 2.76, 0.25, 1.6], ['sine', 5.4, 0.1, 0.9]]
        : [['triangle', 1, 0.8, 1.2], ['sine', 2, 0.25, 0.8]]
  for (const [type, ratio, level, sustain] of voices) {
    const osc = ctx.createOscillator(), env = ctx.createGain(), end = start + length * sustain
    osc.type = type
    osc.frequency.setValueAtTime(freq * ratio, start)
    if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo * ratio, end)
    env.gain.setValueAtTime(0, start)
    env.gain.linearRampToValueAtTime(gain * level, start + 0.008)
    env.gain.exponentialRampToValueAtTime(0.0001, end)
    osc.connect(env).connect(out)
    osc.start(start)
    osc.stop(end + 0.02)
  }
}

function rumble(length: number, gain = 0.35) {
  const prefs = getPrefs()
  if (!ctx || !out || ctx.state !== 'running' || !prefs.sound) return
  out.gain.value = prefs.volume
  const buffer = ctx.createBuffer(1, ctx.sampleRate * length, ctx.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 2
  const noise = ctx.createBufferSource(), low = ctx.createBiquadFilter(), env = ctx.createGain()
  noise.buffer = buffer
  low.type = 'lowpass'
  low.frequency.value = 420
  env.gain.value = gain
  noise.connect(low).connect(env).connect(out)
  noise.start()
}

const SCALE = [0, 2, 4, 7, 9]
const note = (step: number, base = 523.25) => base * 2 ** ((SCALE[step % 5] + 12 * Math.floor(step / 5)) / 12)
const run = (steps: number[], gap = 0.08, length = 0.18, gain = 0.2, base?: number) => steps.forEach((s, i) => tone(note(s, base), i * gap, length, gain))

export const sound = {
  /** Climbs a scale as the combo builds, which is what makes a streak of answers feel like one run. */
  xp: (combo: number) => { const s = Math.min(combo, 12); tone(note(s), 0, 0.12); tone(note(s + 2), 0.06, 0.16, 0.14) },
  coin: () => { tone(988, 0, 0.07, 0.12); tone(1319, 0.07, 0.22, 0.12) },
  miss: () => tone(233, 0, 0.18, 0.12, 196),
  drop: (r: Rarity) => run({ common: [5, 7], rare: [4, 6, 8], epic: [3, 5, 7, 9, 10], legendary: [0, 2, 4, 5, 7, 9, 10, 12] }[r], 0.07),
  quest: () => run([0, 2, 4, 7]),
  big: () => { run([0, 2, 4, 5, 7, 9, 10], 0.09, 0.3); tone(261, 0.5, 0.9, 0.14); tone(392, 0.5, 0.9, 0.12) },
  start: () => run([0, 3, 5], 0.1, 0.2, 0.16),
  done: () => run([5, 4, 5, 7], 0.16, 0.4),
  back: () => run([2, 2, 5], 0.18, 0.25),
  tick: () => tone(1400, 0, 0.025, 0.05),
  /** Crash: the pitch climbs with the multiplier. */
  rise: (multiplier: number) => tone(260 * Math.min(6, multiplier ** 0.6), 0, 0.09, 0.09),
  stop: () => tone(330, 0, 0.07, 0.18, 220),
  step: (n: number) => { tone(note(n), 0, 0.12); tone(note(n) / 2, 0, 0.16, 0.12) },
  win: (pays: number) => run(Array.from({ length: Math.min(14, 4 + pays) }, (_, i) => i), 0.065, 0.2),
  lose: () => { tone(294, 0, 0.16, 0.12, 262); tone(220, 0.14, 0.3, 0.12, 165) },
  avalanche: () => { rumble(1.3); tone(180, 0, 0.7, 0.2, 55) },
}
