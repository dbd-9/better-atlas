import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { get, patch, post } from './api'

export type Prefs = {
  profile: { preferred_unit: 'unit3' | 'unit4' }
  study_schedule: { default_minutes: number; weekdays: Record<string, number>; rest_days: string[]; flexible: boolean }
  exam_practice: {
    timer_enabled: boolean; duration_mode: 'custom' | 'official'; custom_minutes: number; extra_time_percent: number
    reminders: boolean; sound: boolean; allow_pause: boolean; hide_clock: boolean; warnings: number[]
  }
  holdmyhand: {
    starting_mode: 'watch' | 'guided' | 'exam'; explanation_depth: 'concise' | 'standard' | 'detailed' | 'extremely_detailed'
    demo_speed: number; manual_stepping: boolean; hint_frequency: 'on_request' | 'after_mistake' | 'frequent' | 'off'
    paper_annotations: boolean; examiner_comparisons: boolean
  }
  paper: {
    page_fit: 'width' | 'page'; paper_position: 'left' | 'right'; pen_colour: string; highlighter_colour: string
    show_teacher_layer: boolean; show_learner_layer: boolean; font_scale: number; print_layers: string[]
  }
  gantt: {
    ribbon_collapsed: boolean; row_density: 'compact' | 'comfortable'; timescale: 'weeks_days' | 'months_weeks'
    visible_columns: string[]; editor_font_size: number; flowchart_grid: number; stay_under_budget: boolean
  }
  appearance: {
    theme: 'light' | 'dark' | 'system'; text_scale: number; contrast: 'normal' | 'high'; reduced_motion: boolean
    reduced_transparency: boolean; larger_touch_targets: boolean
  }
  ai_privacy: { online_coaching: boolean }
  offline: { download_quality: 'full' | 'compact'; auto_sync: boolean; sync_on_reconnect: boolean }
  exports: {
    export_type: 'revision' | 'clean'; page_size: 'A4' | 'Letter'; orientation: 'portrait' | 'landscape'
    include_annotations: boolean; include_worked: boolean; include_feedback: boolean
  }
}

export type DevicePrefs = {
  text_scale: number
  contrast: 'normal' | 'high'
  reduced_motion: boolean
  reduced_transparency: boolean
  larger_touch_targets: boolean
}

const DEFAULT_DEVICE: DevicePrefs = {
  text_scale: 1, contrast: 'normal', reduced_motion: false, reduced_transparency: false, larger_touch_targets: false,
}

const SETTINGS_CACHE = 'atlas:settings-cache:v2'
const DEVICE_CACHE = 'atlas:device-prefs:v2'

interface PrefCtx {
  settings: any | null
  prefs: Prefs | null
  loading: boolean
  error: string
  offlineFallback: boolean
  reload: () => void
  saveSection: <K extends keyof Prefs>(section: K, patchValue: Partial<Prefs[K]>) => Promise<any>
  resetSection: (section: keyof Prefs) => Promise<any>
  device: DevicePrefs
  deviceOverrides: Partial<DevicePrefs>
  setDevicePref: <K extends keyof DevicePrefs>(key: K, value: DevicePrefs[K]) => void
  resetDevicePrefs: () => void
}

const Ctx = createContext<PrefCtx | null>(null)

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? { ...fallback, ...JSON.parse(raw) } : fallback
  } catch { return fallback }
}

function applyDevice(prefs: DevicePrefs) {
  const root = document.documentElement
  root.style.setProperty('--ui-scale', String(prefs.text_scale || 1))
  root.style.setProperty('--flow-grid', '10px')
  root.setAttribute('data-contrast', prefs.contrast || 'normal')
  root.setAttribute('data-reduced-motion', prefs.reduced_motion ? 'true' : 'false')
  root.setAttribute('data-reduced-transparency', prefs.reduced_transparency ? 'true' : 'false')
  root.setAttribute('data-large-touch', prefs.larger_touch_targets ? 'true' : 'false')
  root.classList.toggle('atlas-reduced-motion', !!prefs.reduced_motion)
}

export function PreferencesProvider({ children }: { children: React.ReactNode }) {
  const [settings, setSettings] = useState<any | null>(() => {
    try { const raw = localStorage.getItem(SETTINGS_CACHE); return raw ? JSON.parse(raw) : null } catch { return null }
  })
  const [loading, setLoading] = useState(!settings)
  const [error, setError] = useState('')
  const [offlineFallback, setOfflineFallback] = useState(false)
  const [deviceOverrides, setDeviceOverrides] = useState<Partial<DevicePrefs>>(() => readJson<Partial<DevicePrefs>>(DEVICE_CACHE, {}))
  const [tick, setTick] = useState(0)
  const loadedRef = useRef(false)

  const reload = useCallback(() => setTick(t => t + 1), [])

  useEffect(() => {
    let cancelled = false
    const controller = new AbortController()
    if (!loadedRef.current) setLoading(true)
    get('/settings', controller.signal).then((data) => {
      if (cancelled) return
      setSettings(data); setError(''); setOfflineFallback(false); loadedRef.current = true
      try { localStorage.setItem(SETTINGS_CACHE, JSON.stringify(data)) } catch {}
    }).catch((e) => {
      if (cancelled || e?.name === 'AbortError') return
      // Offline start: keep the cached profile so downloaded lessons and settings still open.
      try {
        const raw = localStorage.getItem(SETTINGS_CACHE)
        if (raw) { setSettings(JSON.parse(raw)); setOfflineFallback(true); setError('') }
        else setError(e?.message || 'Cannot reach the Atlas server')
      } catch { setError(e?.message || 'Cannot reach the Atlas server') }
    }).finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true; controller.abort() }
  }, [tick])

  useEffect(() => {
    const onOnline = () => reload()
    window.addEventListener('online', onOnline)
    return () => window.removeEventListener('online', onOnline)
  }, [reload])

  const prefs = (settings?.preferences || null) as Prefs | null
  const device: DevicePrefs = useMemo(() => {
    const base = { ...DEFAULT_DEVICE, ...(prefs?.appearance || {}) } as DevicePrefs
    return { ...base, ...deviceOverrides }
  }, [prefs, deviceOverrides])

  useEffect(() => { applyDevice(device) }, [device])

  const saveSection = useCallback(async <K extends keyof Prefs>(section: K, value: Partial<Prefs[K]>) => {
    try {
      const data = await patch('/settings', { preferences: { [section]: value } })
      setSettings(data); setOfflineFallback(false)
      try { localStorage.setItem(SETTINGS_CACHE, JSON.stringify(data)) } catch {}
      window.dispatchEvent(new CustomEvent('atlas:preferences-updated', { detail: { section, data } }))
      return data
    } catch (e) {
      // Cache a pending local preference for reconnect sync; API sync layer picks it up.
      setSettings((cur: any) => {
        if (!cur) return cur
        const next = { ...cur, preferences: { ...(cur.preferences || {}), [section]: { ...(cur.preferences?.[section] || {}), ...value } } }
        try {
          localStorage.setItem(SETTINGS_CACHE, JSON.stringify(next))
          const queue = readJson<any[]>('atlas:pending-pref-sync', [])
          queue.push({ section, value, at: Date.now() })
          localStorage.setItem('atlas:pending-pref-sync', JSON.stringify(queue.slice(-50)))
        } catch {}
        return next
      })
      throw e
    }
  }, [])

  const resetSection = useCallback(async (section: keyof Prefs) => {
    const data = await post('/settings/reset', { section })
    setSettings(data); setOfflineFallback(false)
    try { localStorage.setItem(SETTINGS_CACHE, JSON.stringify(data)) } catch {}
    window.dispatchEvent(new CustomEvent('atlas:preferences-updated', { detail: { section, data, reset: true } }))
    return data
  }, [])

  const setDevicePref = useCallback(<K extends keyof DevicePrefs>(key: K, value: DevicePrefs[K]) => {
    setDeviceOverrides((cur) => {
      const next = { ...cur, [key]: value }
      try { localStorage.setItem(DEVICE_CACHE, JSON.stringify(next)) } catch {}
      return next
    })
  }, [])

  const resetDevicePrefs = useCallback(() => {
    setDeviceOverrides({})
    try { localStorage.removeItem(DEVICE_CACHE) } catch {}
  }, [])

  const value: PrefCtx = {
    settings, prefs, loading, error, offlineFallback, reload, saveSection, resetSection,
    device, deviceOverrides, setDevicePref, resetDevicePrefs,
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function usePreferences(): PrefCtx {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('usePreferences outside PreferencesProvider')
  return ctx
}

export const WEEKDAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const
export const WEEKDAY_LABELS: Record<string, string> = {
  mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday', sun: 'Sunday',
}

export function effectiveTimerFor(prefs: Prefs | null, baseMinutes: number | null, extraOverride?: { enabled?: boolean; custom_minutes?: number; extra_time_percent?: number }) {
  const cfg = { ...(prefs?.exam_practice || {}), ...(extraOverride || {}) } as Prefs['exam_practice']
  if (!cfg.timer_enabled) return { enabled: false, label: 'Untimed — no deadline' }
  const base = baseMinutes || cfg.custom_minutes || 60
  const extraPct = cfg.extra_time_percent || 0
  const extra = Math.round(base * extraPct / 100)
  return {
    enabled: true, base, extraPct, extra, effective: base + extra,
    formula: `${base} min + ${extraPct}% extra time (${extra} min) = ${base + extra} min`,
    allowPause: cfg.allow_pause, reminders: cfg.reminders, sound: cfg.sound, hideClock: cfg.hide_clock, warnings: cfg.warnings || [5, 1],
  }
}
