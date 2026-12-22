import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { get, patch, post } from './api'
import { useToast } from './components/toast'

export interface GuidedBlock {
  step_index?: number
  /** Daily-plan task key and date, when the block came from the calendar. Finishing it ticks the plan. */
  key?: string
  date?: string
  title: string
  unit_id: string
  minutes: number
  route: string
  detail: string
  kind: string
  activity: string
  start_offset: number
  end_offset: number
  start_clock: string
  end_clock: string
  goal: string
  steps: string[]
  done_criteria: string
  done?: boolean
}

export interface GuidedSessionPlan {
  id?: string
  title?: string
  source?: string
  total_minutes: number
  requested_minutes?: number
  focus?: string
  energy?: string
  phase?: string
  phase_label?: string
  start_clock?: string
  end_clock?: string
  blocks: GuidedBlock[]
}

export interface ActiveGuidedSession {
  id: string
  title: string
  source: string
  total_minutes: number
  focus: string
  energy: string
  started_at: string
  updated_at: string
  current_index: number
  paused: boolean
  status: 'active' | 'completed' | 'ended'
  step_seconds_left: number
  checked_steps: Record<string, number[]>
  blocks: GuidedBlock[]
}

interface SessionContextValue {
  session: ActiveGuidedSession | null
  loading: boolean
  justCompleted: ActiveGuidedSession | null
  clearCompleted: () => void
  refreshSession: () => Promise<void>
  startGuidedSession: (plan: GuidedSessionPlan) => Promise<ActiveGuidedSession>
  nextStep: () => Promise<void>
  prevStep: () => Promise<void>
  jumpToStep: (idx: number) => Promise<void>
  togglePause: () => Promise<void>
  addMinutes: (mins: number) => Promise<void>
  toggleMicroStep: (stepIdx: number, microIdx: number) => Promise<void>
  endSession: (status?: 'completed' | 'ended') => Promise<void>
}

const SessionContext = createContext<SessionContextValue | null>(null)

export function formatSessionClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds))
  const m = Math.floor(s / 60)
  const rem = s % 60
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`
}

export function GuidedSessionProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<ActiveGuidedSession | null>(null)
  const [loading, setLoading] = useState(true)
  const [justCompleted, setJustCompleted] = useState<ActiveGuidedSession | null>(null)
  const { toast } = useToast()
  const secondsRef = useRef<number | null>(null)

  const refreshSession = useCallback(async () => {
    try {
      const res = await get<{ session: ActiveGuidedSession | null }>('/schedule/session/active')
      setSession(res.session)
    } catch {
      // Ignore transient errors on startup
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshSession()
  }, [refreshSession])

  // 1-second local countdown when the session is running. The updater stays pure (StrictMode runs it twice).
  const running = !!session && !session.paused && session.status === 'active'
  useEffect(() => {
    if (!running) return
    const timer = window.setInterval(() => {
      setSession((prev) => (prev && !prev.paused && prev.step_seconds_left > 0
        ? { ...prev, step_seconds_left: prev.step_seconds_left - 1 }
        : prev))
    }, 1000)
    return () => window.clearInterval(timer)
  }, [running, session?.id])

  // Save the clock every 15 s so a reload resumes close to where you were.
  secondsRef.current = session ? session.step_seconds_left : null
  useEffect(() => {
    if (!running) return
    const sync = window.setInterval(() => {
      if (secondsRef.current !== null) patch('/schedule/session/active', { step_seconds_left: secondsRef.current }).catch(() => {})
    }, 15000)
    return () => window.clearInterval(sync)
  }, [running, session?.id])

  // Tell the user once when a step's time is up, wherever they are in the app.
  const outOfTime = running && session!.step_seconds_left === 0
  const stepKey = session ? `${session.id}:${session.current_index}` : ''
  useEffect(() => {
    if (!outOfTime) return
    const block = session!.blocks[session!.current_index]
    const last = session!.current_index + 1 >= session!.blocks.length
    toast(`Time's up for "${block?.title}". ${last ? 'Finish the session' : 'Press Done → Next'} or add 2 minutes.`, 'info')
    try {
      if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
        new Notification('Atlas: time for the next step', { body: block?.title })
      }
    } catch { /* notifications are optional */ }
    patch('/schedule/session/active', { step_seconds_left: 0 }).catch(() => {})
  }, [outOfTime, stepKey])

  const startGuidedSession = useCallback(async (plan: GuidedSessionPlan) => {
    setJustCompleted(null)
    const res = await post<{ session: ActiveGuidedSession }>('/schedule/session/start', { plan })
    setSession(res.session)
    return res.session
  }, [])

  const syncPatch = useCallback(async (body: Record<string, any>) => {
    const res = await patch<{ session: ActiveGuidedSession }>('/schedule/session/active', body)
    setSession(res.session)
  }, [])

  const endSession = useCallback(async (status: 'completed' | 'ended' = 'ended') => {
    const snapshot = session
    await post('/schedule/session/end', { status })
    setSession(null)
    if (status === 'completed' && snapshot) {
      setJustCompleted({ ...snapshot, status: 'completed' })
    }
    window.dispatchEvent(new CustomEvent('atlas:progress-updated'))
  }, [session])

  const jumpToStep = useCallback(async (idx: number) => {
    if (!session) return
    const clamped = Math.max(0, Math.min(session.blocks.length - 1, idx))
    const secs = (session.blocks[clamped]?.minutes || 5) * 60
    setSession((prev) => prev ? { ...prev, current_index: clamped, step_seconds_left: secs } : prev)
    await syncPatch({ current_index: clamped, step_seconds_left: secs })
  }, [session, syncPatch])

  const nextStep = useCallback(async () => {
    if (!session) return
    const current = session.blocks[session.current_index]
    // A block from today's plan ticks that plan task too, so the Overview and streak agree.
    if (current?.key && !current.done) {
      post('/schedule/plan/complete', { task_key: current.key })
        .then(() => window.dispatchEvent(new CustomEvent('atlas:progress-updated')))
        .catch(() => {})
    }
    const blocks = session.blocks.map((b, i) => (i === session.current_index ? { ...b, done: true } : b))
    if (session.current_index + 1 >= blocks.length) {
      setSession((prev) => prev ? { ...prev, blocks } : prev)
      await patch('/schedule/session/active', { blocks }).catch(() => {})
      await endSession('completed')
      return
    }
    const nextIdx = session.current_index + 1
    const secs = (blocks[nextIdx]?.minutes || 5) * 60
    setSession((prev) => prev ? { ...prev, blocks, current_index: nextIdx, step_seconds_left: secs } : prev)
    await syncPatch({ blocks, current_index: nextIdx, step_seconds_left: secs })
  }, [session, syncPatch, endSession])

  const prevStep = useCallback(async () => {
    if (!session || session.current_index <= 0) return
    await jumpToStep(session.current_index - 1)
  }, [session, jumpToStep])

  const togglePause = useCallback(async () => {
    if (!session) return
    const nextPaused = !session.paused
    setSession((prev) => prev ? { ...prev, paused: nextPaused } : prev)
    await syncPatch({ paused: nextPaused, step_seconds_left: session.step_seconds_left })
  }, [session, syncPatch])

  const addMinutes = useCallback(async (mins: number) => {
    if (!session) return
    const nextSec = Math.max(0, session.step_seconds_left + mins * 60)
    setSession((prev) => prev ? { ...prev, step_seconds_left: nextSec } : prev)
    await syncPatch({ step_seconds_left: nextSec })
  }, [session, syncPatch])

  const toggleMicroStep = useCallback(async (stepIdx: number, microIdx: number) => {
    if (!session) return
    const key = String(stepIdx)
    const current = session.checked_steps[key] || []
    const nextList = current.includes(microIdx)
      ? current.filter((i) => i !== microIdx)
      : [...current, microIdx].sort((a, b) => a - b)
    const nextMap = { ...session.checked_steps, [key]: nextList }
    setSession((prev) => prev ? { ...prev, checked_steps: nextMap } : prev)
    await syncPatch({ checked_steps: nextMap })
  }, [session, syncPatch])

  return (
    <SessionContext.Provider value={{
      session,
      loading,
      justCompleted,
      clearCompleted: () => setJustCompleted(null),
      refreshSession,
      startGuidedSession,
      nextStep,
      prevStep,
      jumpToStep,
      togglePause,
      addMinutes,
      toggleMicroStep,
      endSession,
    }}>
      {children}
    </SessionContext.Provider>
  )
}

export function useGuidedSession() {
  const ctx = useContext(SessionContext)
  if (!ctx) throw new Error('useGuidedSession must be used inside GuidedSessionProvider')
  return ctx
}
