import React, { useEffect, useRef, useState } from 'react'
import { AlertTriangle, Clock, Eye, EyeOff, Pause, Play, RotateCcw, Timer } from 'lucide-react'
import { cls } from '../utils'
import type { HmTimer as HmTimerType } from './types'

interface Props {
  timer: HmTimerType
  status: string
  mode: string
  onSubmit: () => void
  onUpdateTimer: (timer: HmTimerType) => void
}

function fmtClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}` : `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
}

function beep() {
  try {
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext
    if (!Ctx) return
    const ctx = new Ctx()
    const osc = ctx.createOscillator(); const gain = ctx.createGain()
    osc.frequency.value = 660; gain.gain.value = 0.03
    osc.connect(gain); gain.connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + 0.12)
  } catch {}
}

export default function HmTimer({ timer, status, mode, onSubmit, onUpdateTimer }: Props) {
  const [now, setNow] = useState(() => Date.now())
  const [showClock, setShowClock] = useState(!timer.hide_clock)
  const [dismissedReminder, setDismissedReminder] = useState<string>('')
  const savedExpiredRef = useRef(false)
  const beepedRef = useRef<Set<number>>(new Set())
  const active = timer.enabled && status === 'in_progress'

  useEffect(() => {
    if (!active) return
    const t = window.setInterval(() => setNow(Date.now()), 500)
    return () => window.clearInterval(t)
  }, [active])

  // Compute display values before any early return so hook order stays stable when the
  // optional timer is switched on or off for an attempt (React rules of hooks).
  const effectiveMinutes = Number(timer.effective_minutes || timer.base_minutes || 60)
  const totalSeconds = effectiveMinutes * 60
  const started = !!timer.started_at
  const running = started && !timer.paused
  const elapsed = !started ? 0 : running
    ? Math.max(0, Math.floor((now - new Date(timer.started_at!).getTime()) / 1000 - Number(timer.paused_seconds || 0)))
    : Number(timer.elapsed_seconds || 0)
  const remaining = Math.max(0, totalSeconds - elapsed)
  const expired = started && remaining <= 0
  const continuedUntimed = !!timer.continued_untimed
  const warnings = [...(timer.warnings || [5, 1])].sort((a, b) => b - a)
  const activeWarning = active && !expired && started && running ? warnings.find(w => remaining <= w * 60 && remaining > (warnings[warnings.indexOf(w) + 1] || 0) * 60) : undefined

  useEffect(() => {
    if (!active) return
    if (expired && !timer.expired && !savedExpiredRef.current) {
      savedExpiredRef.current = true
      onUpdateTimer({ ...timer, expired: true, paused: true, elapsed_seconds: totalSeconds })
      if (timer.sound) beep()
    }
  }, [expired, active, timer, totalSeconds, onUpdateTimer])

  useEffect(() => {
    if (!active || !activeWarning) return
    if (!beepedRef.current.has(activeWarning)) {
      beepedRef.current.add(activeWarning)
      if (timer.sound) beep()
    }
  }, [activeWarning, active, timer.sound])

  if (!active) return null

  const start = () => {
    const t = { ...timer, started_at: new Date().toISOString(), paused: false, paused_at: null, paused_seconds: 0, elapsed_seconds: 0, expired: false, expired_reminder_shown: false }
    savedExpiredRef.current = false
    onUpdateTimer(t)
  }
  const pause = () => {
    if (!timer.allow_pause || timer.paused || expired) return
    onUpdateTimer({ ...timer, paused: true, paused_at: new Date().toISOString(), elapsed_seconds: elapsed })
  }
  const resume = () => {
    if (!timer.paused || expired) return
    const pauseMs = timer.paused_at ? Math.max(0, Date.now() - new Date(timer.paused_at).getTime()) : 0
    onUpdateTimer({ ...timer, paused: false, paused_at: null, paused_seconds: Number(timer.paused_seconds || 0) + Math.floor(pauseMs / 1000) })
  }
  const continueUntimed = () => {
    onUpdateTimer({ ...timer, paused: true, continued_untimed: true, elapsed_seconds: elapsed })
  }
  const restartTimer = () => {
    if (!window.confirm('Restart the timer from the full duration? This changes the timing for this attempt only.')) return
    onUpdateTimer({ ...timer, started_at: new Date().toISOString(), paused: false, paused_at: null, paused_seconds: 0, elapsed_seconds: 0, expired: false, expired_reminder_shown: false, continued_untimed: false })
  }

  return (
    <div className={cls('hm-timer', expired && !continuedUntimed && 'expired', timer.paused && !expired && 'paused')} role="region" aria-label="Optional exam practice timer">
      <div className="hm-timer-main">
        <Timer size={16} />
        {!started ? (
          <>
            <div className="hm-timer-copy"><strong>Optional timer ready — {effectiveMinutes} min</strong><span>{timer.formula || timer.source_label} · Reminder only; it never submits or locks your work.</span></div>
            <button type="button" className="btn btn-primary btn-sm" onClick={start}><Play size={13} /> Begin timed attempt</button>
          </>
        ) : continuedUntimed ? (
          <>
            <div className="hm-timer-copy"><strong>Continuing untimed</strong><span>{mode === 'exam' ? 'Your work stays editable; coaching, worked answers and feedback stay locked until you submit manually.' : 'Your work stays editable. Submit manually when you are ready for final feedback.'}</span></div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={onSubmit}>Submit for review</button>
          </>
        ) : (
          <>
            <div className="hm-timer-copy">
              <strong>{expired ? "Time's up — reminder only" : timer.paused ? 'Timer paused' : 'Timed attempt'}</strong>
              <span>{timer.source_label} · {timer.formula || `${effectiveMinutes} min`}</span>
            </div>
            <div className="hm-timer-clock" aria-live="polite">
              {showClock ? <><strong>{expired ? '00:00' : fmtClock(remaining)}</strong><span>{timer.paused ? 'paused' : 'remaining'}</span></> : <span className="hm-timer-hidden">Clock hidden</span>}
            </div>
            <div className="hm-timer-actions">
              {!expired && timer.allow_pause && (timer.paused ? <button type="button" className="btn btn-primary btn-sm" onClick={resume}><Play size={13} /> Resume</button> : <button type="button" className="btn btn-secondary btn-sm" onClick={pause}><Pause size={13} /> Pause</button>)}
              {!expired && <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowClock(s => !s)} title={showClock ? 'Hide clock' : 'Show clock'}>{showClock ? <EyeOff size={13} /> : <Eye size={13} />} {showClock ? 'Hide clock' : 'Show clock'}</button>}
              <button type="button" className="btn btn-secondary btn-sm" onClick={restartTimer} title="Restart timer for this attempt only"><RotateCcw size={13} /> Restart</button>
            </div>
          </>
        )}
      </div>
      {activeWarning && !timer.paused && (
        <div className="hm-timer-warning"><AlertTriangle size={14} /> <span>{Math.ceil(remaining / 60)} minute{Math.ceil(remaining / 60) === 1 ? '' : 's'} remaining. Keep working; the timer will not submit for you.</span></div>
      )}
      {expired && !continuedUntimed && (
        <div className="hm-timer-expired" role="alert">
          <div><AlertTriangle size={16} /><p><strong>Time is up.</strong> Your work is saved and remains editable. Continue untimed or submit manually for review. {mode === 'exam' ? 'Coaching, worked answers and feedback stay locked until you choose Submit.' : 'Nothing is submitted or revealed automatically.'}</p></div>
          <div className="hm-timer-expired-actions">
            <button type="button" className="btn btn-secondary btn-sm" onClick={continueUntimed}>Continue untimed</button>
            <button type="button" className="btn btn-primary btn-sm" onClick={onSubmit}>Submit for review</button>
          </div>
        </div>
      )}
    </div>
  )
}
