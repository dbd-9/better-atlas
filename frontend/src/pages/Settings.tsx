import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Accessibility, BookOpen, CalendarDays, Check, ChevronLeft, Clock, Copy, Download, FileText, GanttChartSquare,
  GraduationCap, HardDrive, Info, Loader2, Monitor, Moon, Palette, Pause, Play, RefreshCw, RotateCcw, Save,
  Search, Settings2, Sparkles, Sun, Timer, User, WandSparkles, WifiOff, X,
} from 'lucide-react'
import ProviderForm, { type AIInfo } from '../components/ProviderForm'
import { get, patch, post } from '../api'
import { useTheme, type ThemePref } from '../theme'
import { useToast } from '../components/toast'
import { ErrorState, Spinner } from '../components/ui'
import { cls, formatBytes, formatDateWithDay, plural } from '../utils'
import { usePreferences, WEEKDAY_KEYS, WEEKDAY_LABELS, effectiveTimerFor, type Prefs } from '../preferences'
import { useHmUiPrefs } from '../holdmyhand/hmUi'
import './settings.css'

const THEMES: { key: ThemePref; label: string; desc: string; icon: React.ComponentType<any> }[] = [
  { key: 'light', label: 'Light', desc: 'Bright graphite & white glass', icon: Sun },
  { key: 'dark', label: 'Dark', desc: 'Deep graphite with soft glow', icon: Moon },
  { key: 'system', label: 'System', desc: 'Follows your device', icon: Monitor },
]

type CategoryId = 'profile' | 'sessions' | 'timer' | 'holdmyhand' | 'paper' | 'gantt' | 'appearance' | 'ai' | 'offline' | 'library'

interface Category {
  id: CategoryId
  label: string
  sub: string
  icon: React.ComponentType<any>
  keywords: string
  scope: 'My Atlas' | 'This device' | 'Mixed'
  reset?: keyof Prefs
}

const CATEGORIES: Category[] = [
  { id: 'profile', label: 'Profile & study plan', sub: 'Name, daily target, weekdays, rest days', icon: User, keywords: 'profile name preferred unit daily target minutes study plan weekdays rest days pause flexible schedule 90 120', scope: 'My Atlas', reset: 'study_schedule' },
  { id: 'sessions', label: 'Exam schedule', sub: 'Real exam dates, times and rooms', icon: CalendarDays, keywords: 'exam schedule dates times rooms calendar sessions countdown', scope: 'My Atlas' },
  { id: 'timer', label: 'Exam practice', sub: 'Optional timer, extra time, reminders', icon: Timer, keywords: 'timer clock duration custom official extra time access arrangements pause reminders warnings exam practice untimed', scope: 'My Atlas', reset: 'exam_practice' },
  { id: 'holdmyhand', label: 'HoldMyHand', sub: 'Mode, explanation depth, speed, hints', icon: GraduationCap, keywords: 'holdmyhand teaching mode watch guided exam explanation depth concise standard detailed extremely detailed speed hints annotations examiner comparisons', scope: 'My Atlas', reset: 'holdmyhand' },
  { id: 'paper', label: 'Paper & annotations', sub: 'Page fit, pens, highlights, print layers', icon: FileText, keywords: 'paper pdf annotation highlight pen colour page fit position font scale layers clean revision export', scope: 'My Atlas', reset: 'paper' },
  { id: 'gantt', label: 'Gantt & editors', sub: 'Ribbon, density, columns, grid, budget', icon: GanttChartSquare, keywords: 'gantt project ribbon density timescale columns editor font grid budget flowchart', scope: 'My Atlas', reset: 'gantt' },
  { id: 'appearance', label: 'Appearance & accessibility', sub: 'Theme, text size, contrast, motion', icon: Palette, keywords: 'appearance theme light dark system text size contrast reduced motion transparency touch accessibility', scope: 'Mixed' },
  { id: 'ai', label: 'AI & privacy', sub: 'Providers, key, online coaching, context', icon: Sparkles, keywords: 'ai provider opencode openai deepseek gemini ollama api key model effort privacy coaching online offline', scope: 'My Atlas' },
  { id: 'offline', label: 'Offline & sync', sub: 'Downloads, Python, sync, conflicts', icon: WifiOff, keywords: 'offline sync download python pyodide conflicts pending edits retry storage airplane disconnected', scope: 'Mixed' },
  { id: 'library', label: 'Library, storage & exports', sub: 'Inbox, storage, PDF exports, setup', icon: HardDrive, keywords: 'library storage inbox scan folder paths export pdf clean revision setup about version', scope: 'Mixed' },
]

const localToday = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function ScopeBadge({ scope }: { scope: string }) {
  return <span className={cls('scope-badge', scope === 'My Atlas' ? 'shared' : scope === 'This device' ? 'device' : 'mixed')}>{scope === 'My Atlas' ? 'My Atlas' : scope === 'This device' ? 'This device' : 'My Atlas + device'}</span>
}

function Row({ title, desc, children, scope }: { title: string; desc?: string; children: React.ReactNode; scope?: string }) {
  return (
    <div className="set-row">
      <div className="set-row-copy">
        <strong>{title} {scope && <ScopeBadge scope={scope} />}</strong>
        {desc && <span>{desc}</span>}
      </div>
      <div className="set-row-control">{children}</div>
    </div>
  )
}

function Segmented<T extends string>({ value, options, onChange, ariaLabel }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; ariaLabel?: string }) {
  return (
    <div className="seg seg-sm set-seg" role="group" aria-label={ariaLabel}>
      {options.map((o) => (
        <button key={o.value} type="button" className={cls(value === o.value && 'active')} aria-pressed={value === o.value} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  )
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} className={cls('set-switch', checked && 'on')} onClick={() => onChange(!checked)}>
      <span />
    </button>
  )
}

export default function Settings() {
  const { toast } = useToast()
  const navigate = useNavigate()
  const { hash } = useLocation()
  const [hmUiPrefs, updateHmUiPrefs] = useHmUiPrefs()
  const { pref, setPref } = useTheme()
  const { settings: data, prefs, loading, error: prefError, offlineFallback, reload, saveSection, resetSection, device, deviceOverrides, setDevicePref, resetDevicePrefs } = usePreferences()
  const [error, setError] = useState('')
  const [active, setActive] = useState<CategoryId>('profile')
  const [mobileDetail, setMobileDetail] = useState(false)
  const [query, setQuery] = useState('')
  const [name, setName] = useState('')
  const [savingName, setSavingName] = useState(false)
  const [sessions, setSessions] = useState<any[]>([])
  const [savingSessions, setSavingSessions] = useState(false)
  const [pausedDates, setPausedDates] = useState<string[]>([])
  const [scanning, setScanning] = useState(false)
  const [savingKey, setSavingKey] = useState('')
  const [downloads, setDownloads] = useState<any[]>([])
  const [syncBusy, setSyncBusy] = useState(false)
  const [lastSync, setLastSync] = useState('')
  const [pendingCount, setPendingCount] = useState(0)
  const [conflictCount, setConflictCount] = useState(0)
  const [draftMinutes, setDraftMinutes] = useState(60)
  const [draftCustomTimer, setDraftCustomTimer] = useState(60)

  // Sync editable drafts only when the server value actually changes, so an unrelated reload
  // (for example saving an AI provider) never discards unsaved name, exam-date or pause edits.
  const lastServerRef = useRef<{ name: string | null; sessions: string; paused: string }>({ name: null, sessions: '', paused: '' })
  useEffect(() => {
    if (!data) return
    const serverName = data.user_name || ''
    const serverSessions = JSON.stringify(data.sessions || [])
    const serverPaused = JSON.stringify(data.paused_dates || [])
    if (lastServerRef.current.name === null || lastServerRef.current.name !== serverName) { setName(serverName); lastServerRef.current.name = serverName }
    if (lastServerRef.current.sessions !== serverSessions) { setSessions(data.sessions || []); lastServerRef.current.sessions = serverSessions }
    if (lastServerRef.current.paused !== serverPaused) { setPausedDates(data.paused_dates || []); lastServerRef.current.paused = serverPaused }
  }, [data])
  useEffect(() => {
    if (prefs) {
      setDraftMinutes(prefs.study_schedule.default_minutes)
      setDraftCustomTimer(prefs.exam_practice.custom_minutes)
    }
  }, [prefs?.study_schedule.default_minutes, prefs?.exam_practice.custom_minutes])

  // Deep links: /settings#ai and /settings#sessions must open the right category.
  useEffect(() => {
    if (hash === '#ai') { setActive('ai'); setMobileDetail(true) }
    else if (hash === '#sessions') { setActive('sessions'); setMobileDetail(true) }
    else if (hash === '#timer' || hash === '#exam-practice') { setActive('timer'); setMobileDetail(true) }
    else if (hash === '#holdmyhand') { setActive('holdmyhand'); setMobileDetail(true) }
    else if (hash === '#offline') { setActive('offline'); setMobileDetail(true) }
    else if (hash === '#library') { setActive('library'); setMobileDetail(true) }
    else if (hash === '#profile') { setActive('profile'); setMobileDetail(true) }
    else if (hash === '#appearance') { setActive('appearance'); setMobileDetail(true) }
    if (hash) window.setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'center' }), 80)
  }, [hash])

  useEffect(() => {
    const updateAI = ({ detail: ai }: CustomEvent<AIInfo>) => {
      // ProviderForm dispatches updates; trigger a reload of cached settings so other cards stay current.
      reload()
    }
    window.addEventListener('atlas:ai-updated', updateAI)
    return () => window.removeEventListener('atlas:ai-updated', updateAI)
  }, [reload])

  const refreshOfflineInfo = () => {
    try {
      const q = JSON.parse(localStorage.getItem('atlas:pending-pref-sync') || '[]')
      const pendingOps = JSON.parse(localStorage.getItem('atlas:pending-sync-ops') || '[]')
      setPendingCount((Array.isArray(q) ? q.length : 0) + (Array.isArray(pendingOps) ? pendingOps.length : 0))
      setLastSync(localStorage.getItem('atlas:last-sync') || '')
    } catch { setPendingCount(0) }
    get('/holdmyhand/downloads').then((d) => setDownloads(d.downloads || [])).catch(() => {})
    get('/holdmyhand/conflicts').then((d) => setConflictCount((d.conflicts || []).length)).catch(() => {})
  }
  useEffect(() => { refreshOfflineInfo() }, [active])

  const categoryMatches = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return CATEGORIES
    return CATEGORIES.filter((c) => `${c.label} ${c.sub} ${c.keywords}`.toLowerCase().includes(q))
  }, [query])

  useEffect(() => {
    if (!query.trim()) return
    const q = query.trim().toLowerCase()
    if (categoryMatches.length && !categoryMatches.some((c) => c.id === active)) {
      setActive(categoryMatches[0].id)
    }
  }, [query, categoryMatches, active])

  const activeCategory = CATEGORIES.find((c) => c.id === active) || CATEGORIES[0]

  const openCategory = (id: CategoryId) => {
    setActive(id); setMobileDetail(true)
    window.setTimeout(() => {
      if (window.innerWidth <= 860) window.scrollTo({ top: 0, behavior: 'auto' })
      else document.getElementById('settings-detail')?.scrollIntoView({ block: 'start' })
    }, 30)
  }

  const update = async <K extends keyof Prefs>(section: K, value: Partial<Prefs[K]>, key = section) => {
    setSavingKey(String(key))
    try {
      await saveSection(section, value)
    } catch (e: any) {
      toast(e?.message || 'Could not save setting', 'error')
    } finally {
      setSavingKey('')
    }
  }

  const reset = async (category: Category) => {
    if (!category.reset) return
    setSavingKey(`reset-${category.id}`)
    try {
      await resetSection(category.reset)
      toast(`${category.label} reset to defaults — papers, work, grades and exam dates preserved`)
    } catch (e: any) { toast(e?.message || 'Could not reset section', 'error') } finally { setSavingKey('') }
  }

  const saveName = async () => {
    setSavingName(true)
    try { const d = await patch('/settings', { user_name: name }); setName(d.user_name); toast(name.trim() ? 'Name saved' : 'Name cleared'); reload() }
    catch (e: any) { toast(e.message || 'Could not save', 'error') } finally { setSavingName(false) }
  }

  const saveSessions = async () => {
    setSavingSessions(true)
    try {
      const d = await patch('/settings', { sessions: sessions.map((s: any) => ({ id: s.id, date: s.date, start_time: s.start_time, end_time: s.end_time, room: s.room })) })
      setSessions(d.sessions); toast('Exam schedule updated'); window.dispatchEvent(new CustomEvent('atlas:library-updated')); reload()
    } catch (e: any) { toast(e.message || 'Could not save schedule', 'error') } finally { setSavingSessions(false) }
  }

  const updateSession = (id: string, field: string, value: string) => setSessions((prev) => prev.map((s) => s.id === id ? { ...s, [field]: value } : s))

  const chooseTheme = (p: ThemePref) => { setPref(p); toast(`${p === 'system' ? 'System' : p[0].toUpperCase() + p.slice(1)} appearance applied`) }

  const scanInbox = async () => {
    setScanning(true)
    try {
      const r = await post('/library/scan-inbox')
      toast(r.files ? `Inbox scanned: ${plural(r.files, 'new file')}` : 'Inbox scanned — no new files')
      window.dispatchEvent(new CustomEvent('atlas:library-updated')); reload()
    } catch (e: any) { toast(e.message || 'Could not scan inbox', 'error') } finally { setScanning(false) }
  }

  const togglePauseToday = async () => {
    const today = localToday()
    try {
      const r = await post('/plan/pause', { date: today, paused: !pausedDates.includes(today) })
      setPausedDates((prev) => r.paused ? [...new Set([...prev, today])] : prev.filter((d) => d !== today))
      toast(r.paused ? 'Today paused — your weekly schedule is unchanged' : 'Today resumed'); reload()
    } catch (e: any) { toast(e.message || 'Could not update', 'error') }
  }

  const copy = (text: string, label: string) => { navigator.clipboard?.writeText(text); toast(`${label} copied`) }

  const retrySync = async () => {
    setSyncBusy(true)
    try {
      window.dispatchEvent(new CustomEvent('atlas:sync-now'))
      const mod = await import('../offline')
      const res = await mod.syncPendingOps()
      setLastSync(res?.server_time || new Date().toISOString())
      toast(res?.conflicts?.length ? `${res.conflicts.length} conflict(s) preserved for review` : 'Sync complete')
      refreshOfflineInfo()
    } catch (e: any) { toast(e?.message || 'Sync failed — work stays saved on this device', 'error') } finally { setSyncBusy(false) }
  }

  if (prefError && !data) return <div className="page"><div className="card"><ErrorState message={prefError} onRetry={reload} /></div></div>
  if (loading && !data) return <div className="page"><div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading settings…</p></div></div></div>
  if (!data || !prefs) return <div className="page"><div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading settings…</p></div></div></div>

  const today = localToday()
  const isPausedToday = pausedDates.includes(today)
  const storage = data.storage
  const ai = data.ai
  const statusBadge = ai.status === 'online' ? { cls: 'green', label: 'Online' } : ai.status === 'offline' ? { cls: 'outline', label: 'Offline mode' } : { cls: 'orange', label: 'Online · key needed' }
  const schedule = prefs.study_schedule
  const timerPreview = effectiveTimerFor(prefs, null)
  const hasDeviceOverrides = Object.keys(deviceOverrides || {}).length > 0
  const selectedWeekday = new Date().getDay() // 0 Sun
  const dayKey = WEEKDAY_KEYS[(selectedWeekday + 6) % 7]
  const todayTarget = schedule.rest_days.includes(dayKey) ? 0 : (schedule.weekdays[dayKey] ?? schedule.default_minutes)

  const setWeekday = (day: string, value: number | null) => {
    const next = { ...schedule.weekdays }
    if (value === null) delete next[day]
    else next[day] = value
    update('study_schedule', { weekdays: next })
  }
  const toggleRestDay = (day: string) => {
    const set = new Set(schedule.rest_days)
    if (set.has(day)) set.delete(day); else set.add(day)
    update('study_schedule', { rest_days: Array.from(set) })
  }

  const renderCategory = () => {
    switch (active) {
      case 'profile': return (
        <>
          <section className="set-card card" id="profile">
            <div className="set-card-head"><div><h2>Profile</h2><p>Used across Atlas for greetings, planning and exports.</p></div><ScopeBadge scope="My Atlas" /></div>
            <Row title="Your name" desc="Leave blank to remove the name from greetings.">
              <div className="settings-inline"><input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" aria-label="Your name" maxLength={40} /><button className="btn btn-primary" onClick={saveName} disabled={savingName || name.trim() === (data.user_name || '')}>{savingName ? <Loader2 className="spin" /> : <Save />} Save</button></div>
            </Row>
            <Row title="Preferred unit" desc="Sets the default workspace when you open Atlas. Switching unit tabs also updates this.">
              <Segmented value={prefs.profile.preferred_unit} options={[{ value: 'unit4', label: 'Unit 4 · Software' }, { value: 'unit3', label: 'Unit 3 · Projects' }]} onChange={(v) => update('profile', { preferred_unit: v })} ariaLabel="Preferred unit" />
            </Row>
            <Row title="Setup assistant" desc="Reopen the onboarding assistant. Existing marks, files and settings are preserved unless you change them.">
              <button className="btn btn-secondary" onClick={() => navigate('/setup')}><WandSparkles /> Open setup</button>
            </Row>
          </section>

          <section className="set-card card" id="study-plan">
            <div className="set-card-head"><div><h2>Daily target & weekly plan</h2><p>Choose a usual target and optional weekday overrides or rest days. Targets guide the plan; they never lock a paper or stop extra practice.</p></div><ScopeBadge scope="My Atlas" /></div>
            <div className="set-target-hero">
              <div><span className="eyebrow">Usual daily target</span><div className="set-big-number">{draftMinutes}<small> min</small></div></div>
              <div className="set-target-today"><span className="eyebrow">Today · {WEEKDAY_LABELS[dayKey]}</span><strong>{todayTarget === 0 ? 'Rest day' : `${todayTarget} min`}</strong><span>{isPausedToday ? 'Paused for today only' : schedule.rest_days.includes(dayKey) ? 'No tasks scheduled' : `Source: ${schedule.weekdays[dayKey] ? 'weekday override' : 'usual target'}`}</span></div>
            </div>
            <div className="settings-slider-row">
              <input type="range" min={5} max={300} step={5} value={Math.min(300, draftMinutes)} onChange={(e) => setDraftMinutes(Number(e.target.value))} aria-label="Usual daily target minutes" />
              <input className="input input-sm set-min-input" type="number" min={5} max={600} step={5} value={draftMinutes} onChange={(e) => setDraftMinutes(Math.max(5, Math.min(600, Number(e.target.value) || 5)))} aria-label="Custom daily target minutes" />
              <div className="settings-presets">{[30, 45, 60, 90, 120].map((m) => <button key={m} className={cls('chip', draftMinutes === m && 'active')} onClick={() => setDraftMinutes(m)}>{m} min</button>)}</div>
            </div>
            <div className="settings-slider-foot">
              <span className="card-sub">No 60-minute ceiling: enter any target from 5 to 600 minutes. The plan stops at your target and never pads with duplicate tasks.</span>
              <button className="btn btn-primary btn-sm" onClick={() => update('study_schedule', { default_minutes: draftMinutes })} disabled={savingKey === 'study_schedule' || draftMinutes === schedule.default_minutes}>{savingKey === 'study_schedule' ? <Loader2 className="spin" /> : <Save />} Save target</button>
            </div>
            <div className="set-week-grid" role="group" aria-label="Weekday targets">
              {WEEKDAY_KEYS.map((day) => {
                const isRest = schedule.rest_days.includes(day)
                const override = schedule.weekdays[day]
                return (
                  <div key={day} className={cls('set-week-day', isRest && 'rest', day === dayKey && 'today')}>
                    <div className="set-week-day-head"><strong>{WEEKDAY_LABELS[day].slice(0, 3)}</strong>{day === dayKey && <span className="badge outline">Today</span>}</div>
                    <div className="set-week-day-body">
                      {isRest ? <span className="set-rest-label">Rest day</span> : (
                        <label className="set-week-min"><input className="input input-sm" type="number" min={5} max={600} step={5} value={override ?? schedule.default_minutes} onChange={(e) => setWeekday(day, Math.max(5, Math.min(600, Number(e.target.value) || schedule.default_minutes)))} aria-label={`${WEEKDAY_LABELS[day]} target minutes`} /><span>min</span></label>
                      )}
                    </div>
                    <div className="set-week-day-foot">
                      <button type="button" className={cls('chip', override !== undefined && !isRest && 'active')} onClick={() => setWeekday(day, override === undefined ? schedule.default_minutes : null)} disabled={isRest}>{override === undefined ? 'Use usual' : 'Custom'}</button>
                      <button type="button" className={cls('chip', isRest && 'active')} onClick={() => toggleRestDay(day)}>{isRest ? 'Working day' : 'Rest'}</button>
                    </div>
                  </div>
                )
              })}
            </div>
            <Row title="Flexible schedule" desc="Allow the plan to redistribute unfinished optional work across the week instead of cramming it into one day. Rest days stay rest days.">
              <Toggle checked={schedule.flexible} onChange={(v) => update('study_schedule', { flexible: v })} label="Flexible schedule" />
            </Row>
            <div className="settings-pause-row">
              <div><strong>Pause today only</strong><span className="card-sub">Skip the plan for {formatDateWithDay(today)} — tomorrow and next week keep the same schedule.</span></div>
              <button className={cls('btn btn-sm', isPausedToday ? 'btn-primary' : 'btn-secondary')} onClick={togglePauseToday}>{isPausedToday ? <Play /> : <Pause />} {isPausedToday ? 'Resume today' : 'Pause today'}</button>
            </div>
            {pausedDates.length > 0 && <div className="paused-chips"><span className="card-sub">Paused dates:</span>{pausedDates.map((d) => <span className="chip" key={d}>{formatDateWithDay(d)}</span>)}</div>}
          </section>
        </>
      )
      case 'sessions': return (
        <section className="set-card card" id="sessions">
          <div className="set-card-head"><div><h2>Exam schedule</h2><p>Real exam dates, times and rooms. These drive the dashboard countdown and are never changed by practice timers or daily targets.</p></div><ScopeBadge scope="My Atlas" /></div>
          <div className="set-card-actions"><button className="btn btn-primary btn-sm" onClick={saveSessions} disabled={savingSessions}>{savingSessions ? <Loader2 className="spin" /> : <Save />} Save schedule</button></div>
          <div className="session-edit-list">
            {sessions.map((s: any) => (
              <div key={s.id} className={cls('session-edit-row', s.unit_id)}>
                <div className="session-edit-label"><span className={cls('dot', s.unit_id === 'unit3' ? 'unit3' : 'unit4')} /> <strong>{s.label}</strong><small>{s.part} · {s.code}</small></div>
                <label><span>Date</span><input className="input input-sm" type="date" value={s.date} onChange={(e) => updateSession(s.id, 'date', e.target.value)} /></label>
                <label><span>Start</span><input className="input input-sm" type="time" value={s.start_time} onChange={(e) => updateSession(s.id, 'start_time', e.target.value)} /></label>
                <label><span>End</span><input className="input input-sm" type="time" value={s.end_time} onChange={(e) => updateSession(s.id, 'end_time', e.target.value)} /></label>
                <label><span>Room</span><input className="input input-sm" value={s.room} onChange={(e) => updateSession(s.id, 'room', e.target.value)} /></label>
              </div>
            ))}
          </div>
          <div className="grade-note"><Info size={14} /> Leave a date blank to hide that slot from the countdown. Resetting other Settings sections never changes these real exam dates.</div>
        </section>
      )
      case 'timer': return (
        <section className="set-card card" id="exam-practice">
          <div className="set-card-head"><div><h2>Exam practice timer</h2><p>Off by default. Untimed rehearsals have no deadline, clock or reminders. When enabled, timing is a reminder only — it never locks work, submits automatically or reveals answers.</p></div><ScopeBadge scope="My Atlas" /></div>
          <div className={cls('set-timer-preview', prefs.exam_practice.timer_enabled ? 'on' : 'off')}>
            <Timer size={20} />
            <div><strong>{prefs.exam_practice.timer_enabled ? timerPreview.formula : 'Untimed — no deadline'}</strong><span>{prefs.exam_practice.timer_enabled ? 'At zero: save progress and offer Continue untimed or Submit for review. Edits stay open until manual submission.' : 'No timer badge, ticking or reminders. Start a rehearsal straight away.'}</span></div>
          </div>
          <Row title="Enable optional timer" desc="Applies to new attempts only. Existing attempts keep the timing rules saved with them." scope="My Atlas">
            <Toggle checked={prefs.exam_practice.timer_enabled} onChange={(v) => update('exam_practice', { timer_enabled: v })} label="Enable optional exam timer" />
          </Row>
          {prefs.exam_practice.timer_enabled && (
            <>
              <Row title="Duration source" desc="Official duration is offered only where the paper or verified lesson provides one. Otherwise use custom minutes.">
                <Segmented value={prefs.exam_practice.duration_mode} options={[{ value: 'custom', label: 'Custom minutes' }, { value: 'official', label: 'Official duration' }]} onChange={(v) => update('exam_practice', { duration_mode: v })} ariaLabel="Duration source" />
              </Row>
              {prefs.exam_practice.duration_mode === 'custom' && (
                <Row title="Custom duration" desc="Used when you opt into timing for an attempt. Enter 5–600 minutes.">
                  <div className="settings-inline">
                    <input className="input input-sm set-min-input" type="number" min={5} max={600} step={5} value={draftCustomTimer} onChange={(e) => setDraftCustomTimer(Math.max(5, Math.min(600, Number(e.target.value) || 5)))} aria-label="Custom timer minutes" />
                    <button className="btn btn-secondary btn-sm" onClick={() => update('exam_practice', { custom_minutes: draftCustomTimer })} disabled={draftCustomTimer === prefs.exam_practice.custom_minutes}>Save minutes</button>
                  </div>
                </Row>
              )}
              <Row title="Extra time" desc="Calculated on the base duration and shown before an attempt starts. Example: 80 min + 25% = 100 min.">
                <div className="settings-inline"><input className="input input-sm set-min-input" type="number" min={0} max={100} step={5} value={prefs.exam_practice.extra_time_percent} onChange={(e) => update('exam_practice', { extra_time_percent: Math.max(0, Math.min(100, Number(e.target.value) || 0)) })} aria-label="Extra time percent" /><span className="card-sub">% extra time</span></div>
              </Row>
              <Row title="Reminders" desc="Optional visual warnings. Sound is silent by default.">
                <div className="set-inline-toggles"><label className="set-check"><input type="checkbox" checked={prefs.exam_practice.reminders} onChange={(e) => update('exam_practice', { reminders: e.target.checked })} /> Visual reminders</label><label className="set-check"><input type="checkbox" checked={prefs.exam_practice.sound} onChange={(e) => update('exam_practice', { sound: e.target.checked })} /> Sound</label></div>
              </Row>
              <Row title="Allow pause & resume" desc="Pausing stores the paused state; closing and reopening restores it as paused. A running timer counts time away from the page.">
                <Toggle checked={prefs.exam_practice.allow_pause} onChange={(v) => update('exam_practice', { allow_pause: v })} label="Allow pause" />
              </Row>
              <Row title="Hide clock by default" desc="Keep the clock hidden while it runs; reminders still appear. You can always reveal it on the attempt.">
                <Toggle checked={prefs.exam_practice.hide_clock} onChange={(v) => update('exam_practice', { hide_clock: v })} label="Hide clock" />
              </Row>
              <Row title="Warning points" desc="Minutes remaining when reminders appear. Separate with commas (for example 10, 5, 1).">
                <input className="input input-sm set-warning-input" value={prefs.exam_practice.warnings.join(', ')} onChange={(e) => {
                  const nums = e.target.value.split(',').map(x => Number(x.trim())).filter(n => Number.isFinite(n) && n >= 1 && n <= 120)
                  if (nums.length) update('exam_practice', { warnings: nums })
                }} aria-label="Warning points in minutes" />
              </Row>
            </>
          )}
          <div className="grade-note"><Info size={14} /> One-off override: before starting an attempt you can turn timing off or choose a different duration for that attempt without changing this saved preference. Real exam dates and the daily study target are never altered by this timer.</div>
        </section>
      )
      case 'holdmyhand': return (
        <section className="set-card card" id="holdmyhand">
          <div className="set-card-head"><div><h2>HoldMyHand teaching</h2><p>Choose how demonstrations start and how much explanation appears. Exam mode always withholds coaching until manual submission, at every depth.</p></div><ScopeBadge scope="My Atlas" /></div>
          <Row title="Starting mode" desc="You can still switch mode before starting an attempt. Watch never records an attempt or mastery.">
            <Segmented value={prefs.holdmyhand.starting_mode} options={[{ value: 'watch', label: 'Watch' }, { value: 'guided', label: 'Guided' }, { value: 'exam', label: 'Exam' }]} onChange={(v) => update('holdmyhand', { starting_mode: v })} ariaLabel="Starting HoldMyHand mode" />
          </Row>
          <Row title="Explanation depth" desc="Same verified requirement and checks at every depth. Changing depth keeps your selected step, answers and annotations.">
            <select className="input input-sm" value={prefs.holdmyhand.explanation_depth} onChange={(e) => update('holdmyhand', { explanation_depth: e.target.value as any })} aria-label="Explanation depth">
              <option value="concise">Concise — short nudge</option>
              <option value="standard">Standard — explanation + evidence</option>
              <option value="detailed">Detailed — prediction + repair + trace</option>
              <option value="extremely_detailed">Extremely detailed — full reasoning + transfer</option>
            </select>
          </Row>
          <Row title="Demonstration speed" desc={`${prefs.holdmyhand.demo_speed.toFixed(2)}× — affects animated playback only; calculations and dates never change.`}>
            <input type="range" min={0.5} max={2} step={0.25} value={prefs.holdmyhand.demo_speed} onChange={(e) => update('holdmyhand', { demo_speed: Number(e.target.value) })} aria-label="Demonstration speed" />
          </Row>
          <Row title="Manual stepping" desc="Pause animations and reveal each edit only when you press Next.">
            <Toggle checked={prefs.holdmyhand.manual_stepping} onChange={(v) => update('holdmyhand', { manual_stepping: v })} label="Manual stepping" />
          </Row>
          <Row title="Hint frequency" desc="Hints are always small nudges, never the finished answer in Exam mode before submission.">
            <select className="input input-sm" value={prefs.holdmyhand.hint_frequency} onChange={(e) => update('holdmyhand', { hint_frequency: e.target.value as any })} aria-label="Hint frequency">
              <option value="on_request">When I ask</option>
              <option value="after_mistake">After a mistake</option>
              <option value="frequent">Offer hints often</option>
              <option value="off">No proactive hints</option>
            </select>
          </Row>
          <Row title="Paper annotations" desc="Show Atlas teaching highlights and link requirements to answer elements. Original papers stay unchanged.">
            <Toggle checked={prefs.holdmyhand.paper_annotations} onChange={(v) => update('holdmyhand', { paper_annotations: v })} label="Paper annotations" />
          </Row>
          <Row title="Examiner comparisons" desc="Show matched official examples and examiner commentary where available. Unavailable or cross-series evidence is labelled clearly.">
            <Toggle checked={prefs.holdmyhand.examiner_comparisons} onChange={(v) => update('holdmyhand', { examiner_comparisons: v })} label="Examiner comparisons" />
          </Row>
          <Row title="Auto-follow active step" desc="Frame the active flowchart shape or code block as you step through Watch mode. Pauses when you pan or scroll manually." scope="This device">
            <Toggle checked={hmUiPrefs.autoFollow} onChange={(v) => updateHmUiPrefs({ autoFollow: v })} label="Auto-follow active step" />
          </Row>
          <Row title="Code & pseudocode font size" desc={`${hmUiPrefs.codeFontSize}px — applies to both Watch and Guided code/pseudocode views.`} scope="This device">
            <input type="range" min={12} max={20} step={1} value={hmUiPrefs.codeFontSize} onChange={(e) => updateHmUiPrefs({ codeFontSize: Number(e.target.value) })} aria-label="Code font size" />
          </Row>
          <Row title="Syntax colours" desc="Highlight keywords, strings, numbers and comments in Python and pseudocode." scope="This device">
            <Toggle checked={hmUiPrefs.syntaxColours} onChange={(v) => updateHmUiPrefs({ syntaxColours: v })} label="Syntax colours" />
          </Row>
          <div className="grade-note"><Info size={14} /> Complete reviewed solutions are authorised only inside these designated lessons and practice booklets. The unrestricted AI Tutor keeps its existing eight-line and anti-cheating limits.</div>
        </section>
      )
      case 'paper': return (
        <section className="set-card card" id="paper-annotations">
          <div className="set-card-head"><div><h2>Paper & annotations</h2><p>How original PDFs and generated booklets appear in HoldMyHand and exports. Learner work and teacher highlights are separate layers.</p></div><ScopeBadge scope="My Atlas" /></div>
          <Row title="Default page fit">
            <Segmented value={prefs.paper.page_fit} options={[{ value: 'width', label: 'Fit width' }, { value: 'page', label: 'Fit page' }]} onChange={(v) => update('paper', { page_fit: v })} ariaLabel="Default page fit" />
          </Row>
          <Row title="Paper position" desc="Desktop split view. On phones you switch between Paper, Work and Feedback tabs.">
            <Segmented value={prefs.paper.paper_position} options={[{ value: 'left', label: 'Paper left' }, { value: 'right', label: 'Paper right' }]} onChange={(v) => update('paper', { paper_position: v })} ariaLabel="Paper position" />
          </Row>
          <Row title="Annotation tools">
            <div className="set-colour-row">
              <label>Pen <input type="color" value={prefs.paper.pen_colour} onChange={(e) => update('paper', { pen_colour: e.target.value })} aria-label="Pen colour" /></label>
              <label>Highlighter <input type="color" value={prefs.paper.highlighter_colour} onChange={(e) => update('paper', { highlighter_colour: e.target.value })} aria-label="Highlighter colour" /></label>
            </div>
          </Row>
          <Row title="Visible layers" desc="A hidden layer is still saved and can be shown again later.">
            <div className="set-inline-toggles">
              <label className="set-check"><input type="checkbox" checked={prefs.paper.show_teacher_layer} onChange={(e) => update('paper', { show_teacher_layer: e.target.checked })} /> Atlas teaching layer</label>
              <label className="set-check"><input type="checkbox" checked={prefs.paper.show_learner_layer} onChange={(e) => update('paper', { show_learner_layer: e.target.checked })} /> My highlights & notes</label>
            </div>
          </Row>
          <Row title="Paper font scale" desc={`${Math.round(prefs.paper.font_scale * 100)}% — affects readability of the paper pane.`}>
            <input type="range" min={0.8} max={1.6} step={0.05} value={prefs.paper.font_scale} onChange={(e) => update('paper', { font_scale: Number(e.target.value) })} aria-label="Paper font scale" />
          </Row>
          <Row title="Preferred print layers" desc="Used for export defaults. A clean export never includes worked answers, examiner examples or AI comments.">
            <div className="set-inline-toggles">
              {[['teacher', 'Atlas highlights'], ['learner', 'My annotations'], ['answers', 'Worked answers & feedback']].map(([key, label]) => (
                <label className="set-check" key={key}><input type="checkbox" checked={prefs.paper.print_layers.includes(key)} onChange={(e) => {
                  const next = new Set(prefs.paper.print_layers)
                  if (e.target.checked) next.add(key); else next.delete(key)
                  update('paper', { print_layers: Array.from(next) })
                }} /> {label}</label>
              ))}
            </div>
          </Row>
        </section>
      )
      case 'gantt': return (
        <section className="set-card card" id="gantt-editors">
          <div className="set-card-head"><div><h2>Gantt Studio & editors</h2><p>Display and editing preferences only. Changing density, font size or columns never alters a wage, dependency, calendar, task date or scenario constraint.</p></div><ScopeBadge scope="My Atlas" /></div>
          <Row title="Ribbon starts collapsed" desc="Gain vertical space; the Task/Project tabs remain one click away.">
            <Toggle checked={prefs.gantt.ribbon_collapsed} onChange={(v) => update('gantt', { ribbon_collapsed: v })} label="Ribbon collapsed" />
          </Row>
          <Row title="Row density">
            <Segmented value={prefs.gantt.row_density} options={[{ value: 'compact', label: 'Compact (25 px)' }, { value: 'comfortable', label: 'Comfortable (32 px)' }]} onChange={(v) => update('gantt', { row_density: v })} ariaLabel="Gantt row density" />
          </Row>
          <Row title="Default timescale">
            <Segmented value={prefs.gantt.timescale} options={[{ value: 'weeks_days', label: 'Weeks over days' }, { value: 'months_weeks', label: 'Months over weeks' }]} onChange={(v) => update('gantt', { timescale: v })} ariaLabel="Gantt timescale" />
          </Row>
          <Row title="Visible columns" desc="Choose which fields appear in the task sheet. Work and Cost can be added for reconciliation.">
            <div className="set-inline-toggles set-columns">
              {[['mode', 'Task Mode'], ['name', 'Task Name'], ['duration', 'Duration'], ['start', 'Start'], ['finish', 'Finish'], ['predecessors', 'Predecessors'], ['resources', 'Resource Names'], ['work', 'Work'], ['cost', 'Cost']].map(([key, label]) => (
                <label className="set-check" key={key}><input type="checkbox" checked={prefs.gantt.visible_columns.includes(key)} disabled={key === 'name'} onChange={(e) => {
                  const next = new Set(prefs.gantt.visible_columns)
                  if (e.target.checked) next.add(key); else next.delete(key)
                  update('gantt', { visible_columns: Array.from(next) })
                }} /> {label}</label>
              ))}
            </div>
          </Row>
          <Row title="Editor text size" desc={`${prefs.gantt.editor_font_size}px — task sheet, code and pseudocode editors.`}>
            <input type="range" min={10} max={20} step={1} value={prefs.gantt.editor_font_size} onChange={(e) => update('gantt', { editor_font_size: Number(e.target.value) })} aria-label="Editor text size" />
          </Row>
          <Row title="Flowchart grid snap" desc={`${prefs.gantt.flowchart_grid}px grid for HoldMyHand and Flowchart Studio editing.`}>
            <input type="range" min={5} max={25} step={5} value={prefs.gantt.flowchart_grid} onChange={(e) => update('gantt', { flowchart_grid: Number(e.target.value) })} aria-label="Flowchart grid snap" />
          </Row>
          <Row title="Stay under budget guard" desc="Warn before over-budget edits in practice, offer affordable alternatives, allow explicit override and support Undo. In Exam, suggestions wait until submission.">
            <Toggle checked={prefs.gantt.stay_under_budget} onChange={(v) => update('gantt', { stay_under_budget: v })} label="Stay under budget guard" />
          </Row>
        </section>
      )
      case 'appearance': return (
        <>
          <section className="set-card card" id="appearance">
            <div className="set-card-head"><div><h2>Appearance</h2><p>Theme choice is stored on this device and used as the default for new sessions.</p></div><ScopeBadge scope="This device" /></div>
            <div className="theme-options">
              {THEMES.map((t) => {
                const Icon = t.icon
                return (
                  <button key={t.key} className={cls('theme-option', pref === t.key && 'active')} onClick={() => chooseTheme(t.key)}>
                    <span className={cls('theme-swatch', t.key)}><Icon /></span>
                    <strong>{t.label}</strong>
                    <small>{t.desc}</small>
                    {pref === t.key && <span className="theme-check"><Check size={13} /></span>}
                  </button>
                )
              })}
            </div>
          </section>
          <section className="set-card card" id="accessibility">
            <div className="set-card-head"><div><h2>Accessibility & device layout</h2><p>These overrides stay on this device and are not synced to your other devices. They never change saved work or project calculations.</p></div><ScopeBadge scope="This device" /></div>
            <Row title="Text size" desc={`${Math.round((device.text_scale || 1) * 100)}% — enlarges interface text on this device.`} scope="This device">
              <input type="range" min={0.85} max={1.5} step={0.05} value={device.text_scale || 1} onChange={(e) => setDevicePref('text_scale', Number(e.target.value))} aria-label="Text size" />
            </Row>
            <Row title="High contrast" desc="Stronger borders and text contrast for readability." scope="This device">
              <Toggle checked={device.contrast === 'high'} onChange={(v) => setDevicePref('contrast', v ? 'high' : 'normal')} label="High contrast" />
            </Row>
            <Row title="Reduce motion" desc="Remove animations and make playback step-by-step. Text alternatives remain available." scope="This device">
              <Toggle checked={device.reduced_motion} onChange={(v) => setDevicePref('reduced_motion', v)} label="Reduce motion" />
            </Row>
            <Row title="Reduce transparency" desc="Turn off translucent glass effects." scope="This device">
              <Toggle checked={device.reduced_transparency} onChange={(v) => setDevicePref('reduced_transparency', v)} label="Reduce transparency" />
            </Row>
            <Row title="Larger touch controls" desc="At least 44 px targets for buttons, fields and selectors on touch screens." scope="This device">
              <Toggle checked={device.larger_touch_targets} onChange={(v) => setDevicePref('larger_touch_targets', v)} label="Larger touch controls" />
            </Row>
            <div className="set-card-foot"><span className="card-sub">{hasDeviceOverrides ? 'Some accessibility overrides are set on this device.' : 'Using synced appearance defaults on this device.'}</span><button className="btn btn-secondary btn-sm" onClick={() => { resetDevicePrefs(); toast('Device accessibility overrides reset') }}><RotateCcw /> Reset this device</button></div>
          </section>
        </>
      )
      case 'ai': return (
        <>
          <section className="set-card card ai-settings-card" id="ai">
            <div className="set-card-head"><div><h2>AI provider & mode</h2><p>{ai.mode === 'offline' ? 'Offline study — no external AI or web requests.' : `${ai.provider_label} · ${ai.model_label}`}</p></div><span className={cls('badge', statusBadge.cls)}>{statusBadge.label}</span></div>
            <ProviderForm initial={ai} />
          </section>
          <section className="set-card card" id="ai-privacy">
            <div className="set-card-head"><div><h2>Online coaching & privacy</h2><p>Offline HoldMyHand lessons are complete without a key. Online coaching is optional and only sends the selected requirement, relevant evidence and current attempt.</p></div><ScopeBadge scope="My Atlas" /></div>
            <Row title="Allow online HoldMyHand coaching" desc="If the provider is unavailable, the reviewed offline explanation appears immediately and your work is never lost or charged twice. No setting disables the study policy or Exam restrictions.">
              <Toggle checked={prefs.ai_privacy.online_coaching} onChange={(v) => update('ai_privacy', { online_coaching: v })} label="Online HoldMyHand coaching" />
            </Row>
            <div className="set-card-foot"><span className="card-sub">Keys stay masked and local. Provider secrets are excluded from downloads, PDFs and learner preference sync.</span></div>
            <div className="grade-note"><Info size={14} /> The exact refusal message for prohibited AI requests is preserved: <strong>It goes against Atlas' anti-cheating confidence law.</strong></div>
          </section>
        </>
      )
      case 'offline': return (
        <section className="set-card card" id="offline-sync">
          <div className="set-card-head"><div><h2>Offline & sync</h2><p>A downloaded lesson includes its paper, reviewed teaching, annotations, worked solutions, checks and supported Python runtime so it can be reopened with the Mac off and the phone in airplane mode.</p></div><ScopeBadge scope="Mixed" /></div>
          <Row title="Download quality" desc="Full includes all source PDFs, reviewed pages and the offline Python runtime. Compact keeps lesson text, checks and exercises.">
            <Segmented value={prefs.offline.download_quality} options={[{ value: 'full', label: 'Full (with PDFs & Python)' }, { value: 'compact', label: 'Compact' }]} onChange={(v) => update('offline', { download_quality: v })} ariaLabel="Offline download quality" />
          </Row>
          <Row title="Sync automatically on reconnection" desc="Queues annotations, answers, attempts and progress for the same Atlas profile. Pending work is never sent to an AI provider automatically.">
            <Toggle checked={prefs.offline.sync_on_reconnect} onChange={(v) => update('offline', { sync_on_reconnect: v })} label="Sync on reconnect" />
          </Row>
          <Row title="Conflict handling" desc="If the same answer changed on two devices while disconnected, both copies are kept with device names and edit times. Nothing is overwritten silently.">
            <span className="badge outline">Preserve both versions</span>
          </Row>
          <div className="set-sync-box">
            <div><span className="eyebrow">Last successful sync</span><strong>{lastSync ? new Date(lastSync).toLocaleString() : 'Not synced yet'}</strong></div>
            <div><span className="eyebrow">Pending edits on this device</span><strong>{pendingCount}</strong></div>
            <div><span className="eyebrow">Unresolved conflicts</span><strong>{conflictCount}</strong></div>
            <button className="btn btn-secondary btn-sm" onClick={retrySync} disabled={syncBusy}>{syncBusy ? <Loader2 className="spin" /> : <RefreshCw />} Sync now</button>
          </div>
          <div className="set-downloads">
            <div className="set-downloads-head"><strong>Installed lesson packs</strong><span className="card-sub">{downloads.length ? `${downloads.length} on this profile` : 'No lesson packs recorded yet'}</span></div>
            {downloads.length === 0 ? <p className="card-sub">Open HoldMyHand and choose <strong>Download lesson</strong> to install a pack. A half-downloaded lesson is never shown as ready.</p> : (
              <ul className="set-download-list">
                {downloads.map((d) => <li key={d.lesson_id}><div><strong>{d.lesson_id}</strong><span className="card-sub">v{d.version} · {d.size_bytes ? formatBytes(d.size_bytes) : 'size recorded on device'} · {d.downloaded_at ? new Date(d.downloaded_at).toLocaleString() : ''}</span></div><a className="btn btn-secondary btn-sm" href={`/holdmyhand?lesson=${encodeURIComponent(d.lesson_id)}`}>Open</a></li>)}
              </ul>
            )}
          </div>
          <div className="grade-note"><Info size={14} /> Offline Python runs locally with WebAssembly (Pyodide) after the lesson pack finishes downloading. Capabilities such as third-party packages not bundled in the pack are listed before an exercise starts.</div>
        </section>
      )
      case 'library': return (
        <>
          <section className="set-card card" id="library-storage">
            <div className="set-card-head"><div><h2>Library & storage</h2><p>The server Library is separate from lesson packs downloaded to this device.</p></div><span className="badge outline">{formatBytes(storage.library_bytes)} / {formatBytes(storage.limit_bytes)}</span></div>
            <div className="progress" style={{ marginBottom: 12 }}><span style={{ width: `${Math.min(100, (storage.library_bytes / storage.limit_bytes) * 100)}%` }} /></div>
            <div className="storage-stats">
              <div><span>Files indexed</span><strong>{storage.file_count}</strong></div>
              <div><span>Waiting confirmation</span><strong>{storage.pending_sort}</strong></div>
              <div><span>Uploaded material</span><strong>{formatBytes(storage.uploaded_bytes)}</strong></div>
            </div>
            <div className="path-row">
              <div><span className="eyebrow">Bulk inbox folder</span><code>{data.paths.inbox}</code></div>
              <div className="path-actions"><button className="icon-btn" title="Copy inbox path" onClick={() => copy(data.paths.inbox, 'Inbox path')}><Copy /></button><button className="btn btn-secondary btn-sm" onClick={scanInbox} disabled={scanning}>{scanning ? <Loader2 className="spin" /> : <RefreshCw />} Scan inbox</button></div>
            </div>
            <div className="path-row">
              <div><span className="eyebrow">Data folder (SQLite + library)</span><code>{data.paths.data}</code></div>
              <div className="path-actions"><button className="icon-btn" title="Copy data path" onClick={() => copy(data.paths.data, 'Data path')}><Copy /></button></div>
            </div>
          </section>
          <section className="set-card card" id="exports">
            <div className="set-card-head"><div><h2>PDF exports</h2><p>Defaults for HoldMyHand revision and clean exports. The same attempt can be previewed in both types.</p></div><ScopeBadge scope="My Atlas" /></div>
            <Row title="Default export type" desc="Revision includes annotated pages, worked solutions, examiner feedback and personal mistakes. Clean contains only your own work and annotations.">
              <Segmented value={prefs.exports.export_type} options={[{ value: 'revision', label: 'Revision PDF' }, { value: 'clean', label: 'Clean PDF' }]} onChange={(v) => update('exports', { export_type: v })} ariaLabel="Default export type" />
            </Row>
            <Row title="Page setup">
              <div className="settings-inline">
                <select className="input input-sm" value={prefs.exports.page_size} onChange={(e) => update('exports', { page_size: e.target.value as any })} aria-label="Export page size"><option value="A4">A4</option><option value="Letter">Letter</option></select>
                <select className="input input-sm" value={prefs.exports.orientation} onChange={(e) => update('exports', { orientation: e.target.value as any })} aria-label="Export orientation"><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select>
              </div>
            </Row>
            <Row title="Revision export contents" desc="Clean exports always exclude worked answers, examiner examples, hidden feedback layers and AI comments.">
              <div className="set-inline-toggles">
                <label className="set-check"><input type="checkbox" checked={prefs.exports.include_annotations} onChange={(e) => update('exports', { include_annotations: e.target.checked })} /> Annotated pages & notes</label>
                <label className="set-check"><input type="checkbox" checked={prefs.exports.include_worked} onChange={(e) => update('exports', { include_worked: e.target.checked })} /> Worked solutions</label>
                <label className="set-check"><input type="checkbox" checked={prefs.exports.include_feedback} onChange={(e) => update('exports', { include_feedback: e.target.checked })} /> Feedback & personal mistakes</label>
              </div>
            </Row>
            <div className="set-export-preview">
              <div><span className="eyebrow">Preview: {prefs.exports.export_type === 'clean' ? 'Clean PDF' : 'Revision PDF'}</span><strong>{prefs.exports.page_size} · {prefs.exports.orientation}</strong><span>{prefs.exports.export_type === 'clean' ? 'Your answers, diagrams and annotations only.' : `${[prefs.exports.include_annotations && 'annotated pages', prefs.exports.include_worked && 'worked solutions', prefs.exports.include_feedback && 'feedback'].filter(Boolean).join(' · ') || 'learner work only'}`}</span></div>
            </div>
          </section>
          <section className="set-card card about-card">
            <div className="brand-mark" style={{ width: 42, height: 42, borderRadius: 13 }}><img src="/atlas-icon-v2.png" alt="" /></div>
            <div><strong>Atlas · v{data.version}</strong><p className="card-sub">Personal revision hub for Pearson BTEC L3 Computing Units 3 (31770H) and 4 (31771H). Local-first, single-user, Docker-ready.</p></div>
          </section>
        </>
      )
    }
  }

  return (
    <div className="page settings-page set-centre">
      <div className="page-header set-page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-sub">Study preferences, exam practice, teaching, accessibility, AI, offline sync and exports — inspired by System Settings.</p>
        </div>
        {offlineFallback && <span className="badge orange"><WifiOff size={12} /> Offline · using cached settings</span>}
      </div>

      <div className="set-layout">
        <aside className="set-sidebar card" aria-label="Settings categories">
          <div className="set-search">
            <Search size={15} />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search settings…" aria-label="Search settings" />
            {query && <button type="button" className="icon-btn" onClick={() => setQuery('')} aria-label="Clear settings search"><X size={14} /></button>}
          </div>
          {query && <div className="set-search-hint">{categoryMatches.length ? `${categoryMatches.length} matching section${categoryMatches.length === 1 ? '' : 's'}` : 'No matching settings'}</div>}
          <nav className="set-nav">
            {categoryMatches.map((c) => {
              const Icon = c.icon
              return (
                <button key={c.id} type="button" className={cls('set-nav-item', active === c.id && !query.trim() && 'active', active === c.id && query.trim() && 'match')} onClick={() => openCategory(c.id)} aria-current={active === c.id ? 'page' : undefined}>
                  <span className="set-nav-icon"><Icon size={16} /></span>
                  <span className="set-nav-copy"><strong>{c.label}</strong><small>{c.sub}</small></span>
                </button>
              )
            })}
          </nav>
          <div className="set-sidebar-foot"><span className="card-sub">Scope labels show what syncs with My Atlas and what stays on this device.</span></div>
        </aside>

        <main className={cls('set-content', mobileDetail && 'show-mobile')} id="settings-detail">
          <div className="set-mobile-head">
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setMobileDetail(false)}><ChevronLeft /> All settings</button>
            <strong>{activeCategory.label}</strong>
          </div>
          <div className="set-section-head">
            <div>
              <div className="eyebrow"><activeCategory.icon size={13} /> {activeCategory.label}</div>
              <h2>{activeCategory.label}</h2>
              <p>{activeCategory.sub}. <ScopeBadge scope={activeCategory.scope} /></p>
            </div>
            <div className="set-section-actions">
              {activeCategory.reset && (
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => reset(activeCategory)} disabled={savingKey === `reset-${activeCategory.id}`}><RotateCcw /> Reset section</button>
              )}
            </div>
          </div>
          {renderCategory()}
          <div className="set-foot-note"><Info size={14} /> Section resets restore only that preference section. Papers, learner work, annotations, grades, provider credentials, library files and real exam dates are never touched.</div>
        </main>
      </div>
    </div>
  )
}
