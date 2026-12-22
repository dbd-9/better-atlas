import { useEffect, useRef } from 'react'
import { getGame } from './game'
import { showEffects } from './prefs'

interface Bit {
  x: number; y: number; vx: number; vy: number; spin: number; turn: number; size: number; colour: string
  shape: 'paper' | 'dot' | 'coin'; gravity: number; life: number; age: number; to?: { x: number; y: number }
}

const PACKS: Record<string, { colours: string[]; shape: Bit['shape']; gravity: number }> = {
  'fx-confetti': { colours: ['#2997ff', '#ffb340', '#40c463', '#9d8cff', '#ff6961'], shape: 'paper', gravity: 900 },
  'fx-embers': { colours: ['#ff5a1f', '#ff8a00', '#ffc266', '#d70015'], shape: 'dot', gravity: -160 },
  'fx-snow': { colours: ['#7cc4ff', '#b7defd', '#5aa9ee', '#dbeeff'], shape: 'dot', gravity: 130 },
  'fx-gold': { colours: ['#ffcf4a', '#f2a900', '#ffe08a'], shape: 'coin', gravity: 1000 },
}
let bits: Bit[] = []
let wake = () => {}
let pointer = { x: 0, y: 0, at: 0 }
window.addEventListener('pointerdown', e => { pointer = { x: e.clientX, y: e.clientY, at: Date.now() } }, true)

/** Where the last action happened, or the middle of the screen for keyboard play. */
const origin = () => Date.now() - pointer.at < 1500 ? pointer : { x: innerWidth / 2, y: innerHeight * 0.45 }

/** `power` runs from about 0.3 (a nice touch) to 2 (jackpot), so big effects stay rare and mean something. */
export function burst(power = 1, from = origin()) {
  if (!showEffects()) return
  const pack = PACKS[getGame()?.wallet.equipped.fx || ''] || PACKS['fx-confetti']
  for (let i = 0; i < 46 * power; i++) {
    const angle = Math.random() * Math.PI * 2, speed = (120 + Math.random() * 520) * Math.sqrt(power)
    bits.push({
      ...pack, colour: pack.colours[i % pack.colours.length], x: from.x, y: from.y,
      vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed - 220 * power, spin: Math.random() * 6, turn: Math.random() * 12 - 6,
      size: 4 + Math.random() * 6, life: 1.1 + Math.random() * 1.1, age: 0,
    })
  }
  wake()
}

/** Coins leave the action and land on the balance in the top bar. */
export function flyCoins(coins: number, from = origin()) {
  const target = document.querySelector('.coin-chip')?.getBoundingClientRect()
  if (!coins || !target?.width || !showEffects()) return
  const to = { x: target.left + 16, y: target.top + target.height / 2 }
  for (let i = 0; i < Math.min(18, 2 + coins / 5); i++) {
    bits.push({
      x: from.x, y: from.y, vx: (Math.random() - 0.5) * 420, vy: -120 - Math.random() * 260, spin: 0, turn: 9, size: 7, colour: '#f2a900',
      shape: 'coin', gravity: 0, life: 0.65 + Math.random() * 0.35, age: 0, to,
    })
  }
  wake()
}

export function shake(strength = 6) {
  if (!showEffects()) return
  const s = strength
  document.querySelector('.page-transition')?.animate(
    [0, -s, s, -s * 0.6, s * 0.6, 0].map(x => ({ transform: `translate(${x}px, ${x / 3}px)` })), { duration: 380, composite: 'add' },
  )
}

export function FxLayer() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current!, g = canvas.getContext('2d')
    if (!g) return
    let frame = 0, last = 0
    const draw = (now: number) => {
      const dt = Math.min(0.04, (now - last) / 1000)
      last = now
      g.clearRect(0, 0, innerWidth, innerHeight)
      bits = bits.filter(b => (b.age += dt) < b.life)
      for (const b of bits) {
        const t = b.age / b.life
        b.vy += b.gravity * dt; b.vx *= 1 - 1.4 * dt
        b.x += b.vx * dt; b.y += b.vy * dt; b.spin += b.turn * dt
        if (b.to) { const pull = t ** 3; b.x += (b.to.x - b.x) * pull; b.y += (b.to.y - b.y) * pull }
        g.save()
        g.translate(b.x, b.y)
        g.globalAlpha = b.to ? 1 : 1 - t ** 2
        g.fillStyle = b.colour
        if (b.shape === 'paper') { g.rotate(b.spin); g.fillRect(-b.size / 2, -b.size, b.size, b.size * 1.6) }
        else {
          g.scale(b.shape === 'coin' ? Math.max(0.25, Math.abs(Math.cos(b.spin))) : 1, 1)
          g.beginPath(); g.arc(0, 0, b.size * (b.shape === 'coin' ? 0.9 : 0.6), 0, 7); g.fill()
          if (b.shape === 'coin') { g.lineWidth = 1.5; g.strokeStyle = '#b97a00'; g.stroke() }
        }
        g.restore()
      }
      frame = bits.length ? requestAnimationFrame(draw) : 0
    }
    wake = () => {
      if (frame) return
      const scale = Math.min(2, devicePixelRatio)
      canvas.width = innerWidth * scale; canvas.height = innerHeight * scale
      g.setTransform(scale, 0, 0, scale, 0, 0)
      last = performance.now()
      frame = requestAnimationFrame(draw)
    }
    return () => { cancelAnimationFrame(frame); wake = () => {}; bits = [] }
  }, [])
  return <canvas ref={ref} className="fx-layer" aria-hidden />
}
