import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle, ArrowLeft, ArrowRight, BookOpen, Check, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, Clock, CloudOff, Download,
  FileText, GitCompare, HandHeart, HardDriveDownload, Info, Lightbulb, Loader2, Lock, MoreHorizontal, RefreshCw, Settings2, ShieldAlert,
  Sparkles, Timer, Trash2, X,
} from 'lucide-react'
import { get, patch, post } from '../api'
import { useToast } from '../components/toast'
import { usePreferences, effectiveTimerFor, type Prefs } from '../preferences'
import { cls } from '../utils'
import type {
  HmActivity, HmAnnotation, HmDepth, HmEvaluation as HmEvaluationResult, HmLesson, HmMode, HmScope, HmSession,
  HmSubmissionResult, HmTimer as HmTimerState,
} from '../holdmyhand/types'
import { evaluateActivityOffline, evaluateSubmissionOffline } from '../holdmyhand/evaluate'
import { runPythonTestsOffline } from '../holdmyhand/pyodideRunner'
import {
  cacheCatalog, downloadJsonBlob, downloadLessonPack, enqueueSessionOp, getCachedCatalog, getDeviceId, getLocalConflicts, getOfflineFileBlob,
  getOfflineLesson, isLessonDownloaded, listLocalDownloads, listQueuedOps, localGetProgress, localGetSession,
  localListSessions, localSaveSession, localSetProgress, localUpdateProgress, pendingOpsCount, registerServiceWorker, removeLessonPack, resolveConflictOnline, syncPendingOps,
} from '../offline'
import HmPaperPane from '../holdmyhand/HmPaperPane'
import HmFlowchart from '../holdmyhand/HmFlowchart'
import HmPseudocode from '../holdmyhand/HmPseudocode'
import HmPython from '../holdmyhand/HmPython'
import HmTestPlan from '../holdmyhand/HmTestPlan'
import HmEvaluation from '../holdmyhand/HmEvaluation'
import HmPid from '../holdmyhand/HmPid'
import HmCheckpoint from '../holdmyhand/HmCheckpoint'
import HmEmail from '../holdmyhand/HmEmail'
import HmFeedback from '../holdmyhand/HmFeedback'
import HmCoach from '../holdmyhand/HmCoach'
import HmTimer from '../holdmyhand/HmTimer'
import HmWorkedSolution from '../holdmyhand/HmWorkedSolution'
import {
  cleanInlineText,
  getStepPageLabel,
  PaperCueStrip,
  resolveStepAnnotation,
  type HmStepExt,
} from '../holdmyhand/hmUi'
import GanttStudio from '../gantt/GanttStudio'
import './holdmyhand.css'

type Stage = 'choose' | 'work' | 'review'
type Surface = null | 'activity' | 'more' | 'help' | 'options' | 'sources' | 'download' | 'conflicts' | 'confirm'
type HelpTab = 'why' | 'worked' | 'examiner'

const MODE_META: Record<HmMode, { label: string; short: string; desc: string; setup: string }> = {
  watch: { label: 'Watch', short: 'Demonstration', desc: 'Watch the complete reviewed solution build progressively. Pause, rewind and replay; nothing is recorded as an attempt.', setup: 'Watch the reviewed solution build step by step. Nothing is recorded.' },
  guided: { label: 'Guided', short: 'Build with help', desc: 'Build your own answer with steps, hints, checks and corrections. Assisted work is tracked separately from independent mastery.', setup: 'Build your own answer with hints, instant checks and worked help.' },
  exam: { label: 'Exam', short: 'Independent attempt', desc: 'Work independently with normal tools. Coaching, checks and worked answers stay hidden until you submit manually.', setup: 'Work independently. Coaching, worked answers and feedback unlock after manual submission.' },
}

const NODE_ANNOTATION_MAP: Record<string, string> = {
  'Random group': 'generate', 'Display target': 'show', 'Time taken': 'start_timer', 'Accuracy': 'match_dec', 'Required outputs': 'out',
  'Lower limit': 'range_dec', 'Upper limit': 'range_dec', 'Activity 1': 'start', 'Activity 2': 'count', 'Activity 3': 'range_dec', 'Activity 4 testing': 'attempt', 'Activity 5': 'out',
}

function clone<T>(v: T): T { return JSON.parse(JSON.stringify(v)) }
function localId(prefix: string) { return `${prefix}_local_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}` }

function makeLocalTimer(lesson: HmLesson, prefs: Prefs, part = '', force = false): HmTimerState {
  const cfg = prefs.exam_practice
  if (!cfg.timer_enabled && !force) return { enabled: false, label: 'Untimed — no deadline', rule: 'No timer, no reminders, no automatic submission. Work stays editable until you submit manually.' }
  let base = cfg.custom_minutes || 60
  let sourceLabel = `Custom duration · ${base} minutes`
  if (cfg.duration_mode === 'official' && lesson.duration?.verified && lesson.source_kind !== 'generated') {
    if (lesson.unit_id === 'unit3') {
      const p = (lesson.duration.parts || []).find((x: any) => String(x.part || '').toLowerCase().includes(part ? part.toLowerCase() : 'a'))
      base = Number(p?.minutes || 180); sourceLabel = `${p?.part || 'Part A'} · ${p?.label || 'Official duration'}`
    } else {
      base = Number(lesson.duration.minutes || 360); sourceLabel = lesson.duration.label || 'Verified paper duration'
    }
  }
  const pct = Number(cfg.extra_time_percent || 0)
  const extra = Math.round(base * pct / 100)
  const effective = base + extra
  return {
    enabled: true, duration_mode: cfg.duration_mode, source_label: sourceLabel, base_minutes: base, extra_time_percent: pct, extra_minutes: extra,
    effective_minutes: effective, formula: `${base} min + ${pct}% extra time (${extra} min) = ${effective} min`,
    reminders: cfg.reminders, sound: cfg.sound, allow_pause: cfg.allow_pause, hide_clock: cfg.hide_clock, warnings: cfg.warnings,
    started_at: null, paused: false, paused_at: null, paused_seconds: 0, elapsed_seconds: 0, expired: false, expired_reminder_shown: false,
    rule: 'Reminder only. At zero, work remains editable; Atlas never auto-submits, locks work or reveals answers.',
  }
}

function makeLocalSession(lesson: HmLesson, mode: HmMode, scope: HmScope, activityId: string, prefs: Prefs): HmSession {
  const now = new Date().toISOString()
  const id = localId('hm')
  const part = lesson.unit_id === 'unit3' ? (activityId.startsWith('u3-a1') || activityId.startsWith('u3-a2') || (activityId === '' && scope === 'full') ? 'Part A' : 'Part B') : ''
  return {
    id, lesson_id: lesson.id, paper_id: lesson.file_id || lesson.paper_code, unit_id: lesson.unit_id, mode, scope,
    activity_id: scope === 'focused' ? activityId : '', scenario_id: lesson.series, paper_version: lesson.lesson_version,
    device_id: getDeviceId(), status: 'in_progress', version: 1, timer: makeLocalTimer(lesson, prefs, part),
    state: {
      answers: {}, annotations: [], active_activity: activityId || lesson.activities[0]?.id || '', step_index: 0, hints_used: 0,
      hint_level: 0, run_evidence: [], exports: [], transfer_prompted: false, started_offline: true,
    },
    result: {}, created_at: now, updated_at: now, submitted_at: '', pending: true, offline_only: true,
  }
}

function variantLessonFor(lesson: HmLesson): string {
  const next = ((Number(lesson.variant_seed || 0)) % 4) + 1
  return lesson.unit_id === 'unit4' ? `u4-typing-variant-${next}` : `u3-smart-town-variant-${next}`
}

export default function HoldMyHand() {
  const { toast } = useToast()
  const { prefs, saveSection } = usePreferences()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialSearchRef = useRef(searchParams)
  const initialHasParams = !!(initialSearchRef.current.get('lesson') || initialSearchRef.current.get('mode') || initialSearchRef.current.get('scope') || initialSearchRef.current.get('activity'))
  const initialStage: Stage = initialHasParams ? (initialSearchRef.current.get('stage') === 'review' ? 'review' : 'work') : 'choose'
  const requestedReviewRef = useRef(initialSearchRef.current.get('stage') === 'review')
  const requestedActivityRef = useRef(initialSearchRef.current.get('activity') || '')
  const initialModeParam = initialSearchRef.current.get('mode')
  const initialMode = initialModeParam === 'watch' || initialModeParam === 'guided' || initialModeParam === 'exam' ? initialModeParam : null

  const [stage, setStage] = useState<Stage>(initialStage)
  const [catalog, setCatalog] = useState<any | null>(null)
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [serverReachable, setServerReachable] = useState<boolean>(() => typeof navigator === 'undefined' ? true : navigator.onLine !== false)
  const [lessonId, setLessonId] = useState<string>(() => initialSearchRef.current.get('lesson') || '')
  const [explicitMode, setExplicitMode] = useState<HmMode | null>(initialMode)
  const [scope, setScope] = useState<HmScope>(() => initialSearchRef.current.get('scope') === 'focused' ? 'focused' : 'full')
  const [focusedActivityId, setFocusedActivityId] = useState<string>(() => initialSearchRef.current.get('activity') || '')
  const [activeActivityId, setActiveActivityId] = useState<string>(() => initialSearchRef.current.get('activity') || '')
  const [lesson, setLesson] = useState<HmLesson | null>(null)
  const [lessonLoading, setLessonLoading] = useState(Boolean(lessonId))
  const [lessonError, setLessonError] = useState('')
  const [lessonOffline, setLessonOffline] = useState(false)
  const [session, setSession] = useState<HmSession | null>(null)
  const [sessionLoading, setSessionLoading] = useState(false)
  const [instantEval, setInstantEval] = useState<HmEvaluationResult | null>(null)
  const [checking, setChecking] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [stepIndex, setStepIndex] = useState(0)
  const [selectedRequirementId, setSelectedRequirementId] = useState<string | null>(null)
  const [highlightNodeId, setHighlightNodeId] = useState<string | null>(null)
  const [surface, setSurface] = useState<Surface>(null)
  const [helpTab, setHelpTab] = useState<HelpTab>('why')
  const [paperView, setPaperView] = useState<'closed' | 'split' | 'full'>('closed')
  const [paperMounted, setPaperMounted] = useState(false)
  const [splitPct, setSplitPct] = useState<number>(() => { try { return Math.max(28, Math.min(64, Number(localStorage.getItem('atlas:hm-split')) || 42)) } catch { return 42 } })
  const [exporting, setExporting] = useState('')
  const [downloaded, setDownloaded] = useState(false)
  const [downloadMeta, setDownloadMeta] = useState<any | null>(null)
  const [downloadProgress, setDownloadProgress] = useState<{ step: string; pct: number } | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [offlineFileUrl, setOfflineFileUrl] = useState<string | null>(null)
  const [oneOffMinutes, setOneOffMinutes] = useState(60)
  const [oneOffExtra, setOneOffExtra] = useState(0)
  const [pendingCount, setPendingCount] = useState(0)
  const [lastSync, setLastSync] = useState('')
  const [conflicts, setConflicts] = useState<any[]>([])
  const [syncBusy, setSyncBusy] = useState(false)
  const [progressMap, setProgressMap] = useState<Record<string, any>>({})
  const [localDownloadIds, setLocalDownloadIds] = useState<string[]>([])
  const [recentSessions, setRecentSessions] = useState<HmSession[]>([])
  const [setupStep, setSetupStep] = useState<1 | 2>(1)
  const [setupPaper, setSetupPaper] = useState<string>(() => initialSearchRef.current.get('lesson') || 'u4-jan2026-typing')
  const [setupMode, setSetupMode] = useState<HmMode>(initialMode || 'watch')
  const [setupScope, setSetupScope] = useState<HmScope>(() => initialSearchRef.current.get('scope') === 'focused' ? 'focused' : 'full')
  const [setupActivity, setSetupActivity] = useState<string>(() => initialSearchRef.current.get('activity') || '')
  const [setupTimer, setSetupTimer] = useState(false)
  const [workNonce, setWorkNonce] = useState(0)

  const sessionRef = useRef<HmSession | null>(null)
  const saveTimerRef = useRef<number | null>(null)
  const pendingLoadRef = useRef<Map<string, Promise<HmSession>>>(new Map())
  const paperSplitRef = useRef<HTMLDivElement>(null)
  const splitPctRef = useRef(splitPct)
  const openerRef = useRef<HTMLElement | null>(null)
  const moreBtnRef = useRef<HTMLButtonElement>(null)
  const pendingTimerSetupRef = useRef<boolean | null>(null)
  const urlPushRef = useRef(false)
  const lastWrittenSearchRef = useRef('')
  const searchString = searchParams.toString()
  const prevSearchRef = useRef(searchString)

  const effectiveMode: HmMode = explicitMode || (prefs?.holdmyhand?.starting_mode as HmMode) || 'watch'
  const effectiveFocusedActivity = focusedActivityId || lesson?.activities[0]?.id || ''
  const activeActivity: HmActivity | null = lesson ? (lesson.activities.find(a => a.id === activeActivityId) || lesson.activities.find(a => a.id === effectiveFocusedActivity) || lesson.activities[0]) : null
  const state = session?.state || {}
  const answers = state.answers || {}
  const submitted = session?.status === 'submitted'
  const submissionResult: HmSubmissionResult | null = submitted ? ((session?.result as HmSubmissionResult) || null) : null
  const lessonDownloaded = downloaded
  const offlineActive = !serverReachable || lessonOffline
  const annotationList: HmAnnotation[] = [...(lesson?.annotations || []), ...((state.annotations || []) as HmAnnotation[])]
  const examLocked = effectiveMode === 'exam' && !submitted
  const currentAnswer = activeActivity ? answers[activeActivity.id] : null
  const activeStep: HmStepExt | null = activeActivity ? (((activeActivity.steps || [])[Math.max(0, Math.min(Math.max(0, (activeActivity.steps || []).length - 1), stepIndex))] as HmStepExt) || null) : null
  const stepCueAnn = useMemo(
    () => (lesson && activeActivity && !examLocked ? resolveStepAnnotation(lesson, activeActivity, activeStep) : null),
    [lesson, activeActivity, activeStep, examLocked],
  )
  const stepCuePageLabel = getStepPageLabel(activeStep, stepCueAnn)
  const paperInitialPage = Math.max(1, Number(stepCueAnn?.page) || Number(String((activeStep?.evidence as any)?.page ?? '').match(/\d+/)?.[0]) || Number((lesson?.annotations || []).find(a => a.activity_id === activeActivity?.id)?.page) || 1)
  const attemptSummaryText = activeActivity ? JSON.stringify(currentAnswer || {}).slice(0, 1500) : ''

  // Keep the setup mode default aligned with saved preferences until the learner chooses.
  useEffect(() => {
    if (!explicitMode && prefs?.holdmyhand?.starting_mode && stage === 'choose') setSetupMode(prefs.holdmyhand.starting_mode as HmMode)
  }, [prefs?.holdmyhand?.starting_mode, explicitMode, stage])

  // ---------- Surface / popup discipline ----------
  const openSurface = useCallback((name: Surface, e?: React.SyntheticEvent) => {
    const target = e?.currentTarget as HTMLElement | undefined
    if (target) openerRef.current = target
    if (name === 'options') {
      setOneOffMinutes(Number(sessionRef.current?.timer?.base_minutes || prefs?.exam_practice.custom_minutes || 60))
      setOneOffExtra(Number(sessionRef.current?.timer?.extra_time_percent ?? prefs?.exam_practice.extra_time_percent ?? 0))
    }
    setSurface(name)
  }, [prefs?.exam_practice.custom_minutes, prefs?.exam_practice.extra_time_percent])

  const closeSurface = useCallback((restoreFocus = true) => {
    setSurface(null)
    if (!restoreFocus) return
    requestAnimationFrame(() => {
      const el = openerRef.current
      if (el && document.contains(el)) el.focus()
      else moreBtnRef.current?.focus()
    })
  }, [])

  useEffect(() => {
    if (!surface) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeSurface(true) }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [surface, closeSurface])

  // ---------- Catalog & lesson loading ----------
  useEffect(() => { registerServiceWorker() }, [])

  useEffect(() => {
    let cancelled = false
    get('/holdmyhand/catalog').then(async (data) => {
      if (cancelled) return
      setCatalog(data); setServerReachable(true); setCatalogLoading(false)
      await cacheCatalog(data)
    }).catch(async () => {
      if (cancelled) return
      const cached = await getCachedCatalog()
      setCatalog(cached); setCatalogLoading(false)
      if (!navigator.onLine) setServerReachable(false)
    })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    let cancelled = false
    if (!lessonId) { setLesson(null); setLessonLoading(false); setLessonError(''); return }
    setLessonLoading(true); setLessonError('')
    const load = async () => {
      if (serverReachable) {
        try {
          const data = await get(`/holdmyhand/lessons/${lessonId}`)
          if (cancelled) return
          setLesson(data); setLessonOffline(false); setLessonLoading(false)
          return
        } catch { if (!cancelled) setServerReachable(false) }
      }
      const local = await getOfflineLesson(lessonId)
      if (cancelled) return
      if (local) { setLesson(local); setLessonOffline(true); setLessonLoading(false) }
      else { setLesson(null); setLessonError('This lesson has not been downloaded on this device and the Atlas server is unreachable. Reconnect, or choose a downloaded lesson.'); setLessonLoading(false) }
    }
    load()
    return () => { cancelled = true }
  }, [lessonId, serverReachable])

  // Offline status / downloads / progress for current lesson.
  const refreshOfflineState = useCallback(async () => {
    try {
      setPendingCount(await pendingOpsCount())
      setLastSync(localStorage.getItem('atlas:last-sync') || '')
      setLocalDownloadIds(await listLocalDownloads().then(list => list.map((d: any) => d.lesson_id)))
    } catch {}
    try {
      const localConf = await getLocalConflicts()
      if (serverReachable) {
        const r = await get('/holdmyhand/conflicts')
        setConflicts(r.conflicts || [])
      } else setConflicts(localConf)
    } catch { setConflicts(await getLocalConflicts()) }
  }, [serverReachable])

  useEffect(() => { refreshOfflineState() }, [refreshOfflineState, lessonId, session?.id, session?.status, stage])

  useEffect(() => {
    let cancelled = false
    if (!lesson) return
    isLessonDownloaded(lesson.id).then(async (ok) => {
      if (cancelled) return
      setDownloaded(ok)
      if (ok) { const meta = (await listLocalDownloads()).find((d: any) => d.lesson_id === lesson.id); setDownloadMeta(meta || null) } else setDownloadMeta(null)
    })
    localGetProgress(lesson.id).then(rows => {
      if (cancelled) return
      const map: Record<string, any> = {}
      for (const r of rows) map[r.activity_id] = r
      setProgressMap(map)
    })
    return () => { cancelled = true }
  }, [lesson?.id, session?.id, session?.status])

  // Recent sessions for the Choose / Resume screen (never starts or mutates anything).
  useEffect(() => {
    if (stage !== 'choose') return
    let cancelled = false
    localListSessions().then(list => {
      if (cancelled) return
      const rank = (s: HmSession) => (s.status === 'in_progress' ? 1 : 0)
      setRecentSessions([...list].sort((a, b) => rank(b) - rank(a) || String(b.updated_at || '').localeCompare(String(a.updated_at || ''))).slice(0, 4))
    }).catch(() => {})
    return () => { cancelled = true }
  }, [stage, catalog])

  // Offline PDF blob URL.
  useEffect(() => {
    let url: string | null = null; let cancelled = false
    const doc = lesson?.source_docs?.find(d => d.role === 'question_paper')
    const needOffline = lesson && (lessonOffline || !serverReachable || !doc?.available || downloaded)
    if (lesson && doc?.file_id && needOffline) {
      getOfflineFileBlob(doc.file_id).then(blob => {
        if (cancelled || !blob) return
        url = URL.createObjectURL(blob); setOfflineFileUrl(url)
      }).catch(() => {})
    } else setOfflineFileUrl(null)
    return () => { cancelled = true; if (url) URL.revokeObjectURL(url) }
  }, [lesson?.id, lessonOffline, serverReachable, downloaded])

  // Online/offline events + automatic sync.
  const runSync = useCallback(async (silent = false) => {
    if (!navigator.onLine) { if (!silent) toast('You are offline. Work is saved on this device and will sync when connected.', 'info'); return }
    setSyncBusy(true)
    try {
      const res = await syncPendingOps()
      setLastSync(res.server_time || new Date().toISOString())
      const localConf = await getLocalConflicts()
      setConflicts(res.conflicts || localConf)
      setPendingCount(await pendingOpsCount())
      if (sessionRef.current) {
        const refreshed = await localGetSession(sessionRef.current.id)
        if (refreshed && refreshed.version >= sessionRef.current.version) { setSession(refreshed); sessionRef.current = refreshed }
      }
      if (!silent) toast(res.conflicts?.length ? `${res.conflicts.length} conflict(s) preserved — review both versions` : 'Sync complete — work and preferences are up to date')
      refreshOfflineState()
      return res
    } catch (e: any) {
      if (!silent) toast(e?.message || 'Sync failed — work remains saved on this device', 'error')
    } finally { setSyncBusy(false) }
  }, [refreshOfflineState, toast])

  useEffect(() => {
    const onOnline = () => { setServerReachable(true); if (prefs?.offline?.sync_on_reconnect !== false) runSync(true) }
    const onOffline = () => { setServerReachable(false); toast('Offline — downloaded lessons and local work stay available', 'info') }
    const onSyncNow = () => { runSync(false) }
    window.addEventListener('online', onOnline); window.addEventListener('offline', onOffline)
    window.addEventListener('atlas:sync-now', onSyncNow)
    return () => { window.removeEventListener('online', onOnline); window.removeEventListener('offline', onOffline); window.removeEventListener('atlas:sync-now', onSyncNow) }
  }, [runSync, prefs?.offline?.sync_on_reconnect, toast])

  useEffect(() => {
    if (serverReachable && navigator.onLine) runSync(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverReachable])

  // ---------- URL sync + browser history ----------
  useEffect(() => {
    if (stage === 'choose' || !lessonId) return
    const params = new URLSearchParams()
    params.set('lesson', lessonId); params.set('mode', effectiveMode); params.set('scope', scope)
    if (scope === 'focused' && effectiveFocusedActivity) params.set('activity', effectiveFocusedActivity)
    else if (activeActivityId) params.set('activity', activeActivityId)
    if (stage === 'review') params.set('stage', 'review')
    const next = params.toString()
    if (next === searchString) { lastWrittenSearchRef.current = next; return }
    lastWrittenSearchRef.current = next
    setSearchParams(params, { replace: !urlPushRef.current })
    urlPushRef.current = false
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lessonId, effectiveMode, scope, effectiveFocusedActivity, activeActivityId, stage])

  useEffect(() => {
    const prev = prevSearchRef.current
    prevSearchRef.current = searchString
    if (searchString === lastWrittenSearchRef.current) return
    if (prev && !searchString) {
      // Browser Back to the clean Choose screen.
      if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
      setSurface(null); setStage('choose'); setSetupStep(1); setSetupPaper(lessonId || 'u4-jan2026-typing')
      return
    }
    if (searchString) {
      // Direct link, forward navigation, or history entry with different lesson/mode/scope.
      const p = new URLSearchParams(searchString)
      const nextLesson = p.get('lesson') || lessonId
      const m = p.get('mode'); const nextMode = m === 'watch' || m === 'guided' || m === 'exam' ? m : null
      const nextScope: HmScope = p.get('scope') === 'focused' ? 'focused' : 'full'
      const nextActivity = p.get('activity') || ''
      setLessonId(nextLesson)
      if (nextMode) setExplicitMode(nextMode)
      requestedActivityRef.current = nextActivity
      setScope(nextScope); setFocusedActivityId(nextScope === 'focused' ? nextActivity : ''); setActiveActivityId(nextActivity)
      setStage(p.get('stage') === 'review' ? 'review' : 'work')
      setWorkNonce(n => n + 1)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchString])

  // ---------- Session load / create (only after Begin or on a direct work link) ----------
  const sessionKey = lesson && prefs && stage !== 'choose' ? `${lesson.id}|${effectiveMode}|${scope}|${scope === 'focused' ? effectiveFocusedActivity : ''}` : ''

  useEffect(() => {
    if (!lesson || !prefs || !sessionKey) return
    let cancelled = false
    setSessionLoading(true)
    const load = async (): Promise<HmSession> => {
      const cached = pendingLoadRef.current.get(sessionKey)
      if (cached) return cached
      const promise = (async () => {
        let sessions = await localListSessions(lesson.id)
        if (serverReachable) {
          try {
            const r = await get(`/holdmyhand/sessions?lesson_id=${encodeURIComponent(lesson.id)}&limit=80`)
            const serverSessions: HmSession[] = r.sessions || []
            for (const s of serverSessions) {
              const local = await localGetSession(s.id)
              if (!local || (local.version <= s.version && !local.pending)) await localSaveSession({ ...s, server_version: s.version })
            }
            sessions = await localListSessions(lesson.id)
          } catch { /* offline fallback below */ }
        }
        const matching = sessions.filter(s => s.lesson_id === lesson.id && s.mode === effectiveMode && s.scope === scope && (scope === 'full' || s.activity_id === effectiveFocusedActivity))
        const inProgress = matching.filter(s => s.status === 'in_progress')
        const chosenMatch = inProgress[0] || matching[0]
        if (chosenMatch) {
          const refreshed = await localGetSession(chosenMatch.id)
          return (refreshed || chosenMatch) as HmSession
        }
        if (serverReachable) {
          try {
            const r = await post('/holdmyhand/sessions', { lesson_id: lesson.id, mode: effectiveMode, scope, activity_id: scope === 'focused' ? effectiveFocusedActivity : '', device_id: getDeviceId() })
            const created: HmSession = { ...r.session, server_version: r.session.version }
            await localSaveSession(created)
            return created
          } catch { /* fall through to local */ }
        }
        const local = makeLocalSession(lesson, effectiveMode, scope, scope === 'focused' ? effectiveFocusedActivity : '', prefs)
        await localSaveSession(local)
        return local
      })()
      pendingLoadRef.current.set(sessionKey, promise)
      try { return await promise } finally { pendingLoadRef.current.delete(sessionKey) }
    }
    load().then(async (loaded) => {
      if (cancelled) return
      let current: HmSession = loaded
      // Optional reminder timer chosen in the setup step (off by default, applied only after Begin).
      if (pendingTimerSetupRef.current === true && loaded.status !== 'submitted' && prefs) {
        const part = lesson.unit_id === 'unit3' ? (activeActivityId.startsWith('u3-a1') || activeActivityId.startsWith('u3-a2') || (!activeActivityId && scope === 'full') ? 'Part A' : 'Part B') : ''
        const timer = makeLocalTimer(lesson, prefs, part, true)
        timer.enabled = true
        timer.label = timer.label || 'Optional timer — reminder only'
        current = { ...loaded, timer, updated_at: new Date().toISOString(), pending: true }
        await localSaveSession(current)
      }
      pendingTimerSetupRef.current = null
      setSession(current); sessionRef.current = current; setSessionLoading(false)
      const requestedActivity = requestedActivityRef.current
      const actId = scope === 'focused'
        ? effectiveFocusedActivity
        : (requestedActivity && lesson.activities.some(a => a.id === requestedActivity)
          ? requestedActivity
          : (current.state?.active_activity && lesson.activities.some(a => a.id === current.state.active_activity) ? current.state.active_activity : activeActivityId || lesson.activities[0].id))
      setActiveActivityId(actId)
      const actObj = lesson.activities.find(a => a.id === actId)
      const savedStepId = current.state?.teaching_steps?.[actId]
      const savedIdx = savedStepId && actObj ? actObj.steps.findIndex(s => s.id === savedStepId) : -1
      setStepIndex(savedIdx >= 0 ? savedIdx : Number(current.state?.step_index || 0))
      setInstantEval(null); setSelectedRequirementId(null); setHighlightNodeId(null)
      if (requestedReviewRef.current) {
        setStage(current.status === 'submitted' ? 'review' : 'work')
        requestedReviewRef.current = false
      }
      // Mark viewed (never creates an attempt); only happens after Begin or on a direct work link.
      localUpdateProgress(lesson.id, actId, { viewed: true }).then(refreshProgress)
      if (serverReachable) post('/holdmyhand/mark-viewed', { lesson_id: lesson.id, activity_id: actId }).catch(() => {})
    }).catch((e) => {
      if (cancelled) return
      setSessionLoading(false); toast(e?.message || 'Could not open session', 'error')
    })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionKey, workNonce])

  const refreshProgress = useCallback(async () => {
    if (!lesson) return
    const rows = await localGetProgress(lesson.id)
    const map: Record<string, any> = {}
    for (const r of rows) map[r.activity_id] = r
    setProgressMap(map)
  }, [lesson?.id])

  // ---------- Persistence ----------
  const flushSessionSave = useCallback(async (target?: HmSession | null) => {
    if (saveTimerRef.current) { window.clearTimeout(saveTimerRef.current); saveTimerRef.current = null }
    const cur = target || sessionRef.current
    if (!cur || cur.status === 'submitted') return
    await localSaveSession(cur)
    if (serverReachable && cur.server_version && !cur.offline_only) {
      try {
        const res = await patch(`/holdmyhand/sessions/${cur.id}`, { state: cur.state, timer: cur.timer, activity_id: cur.state?.active_activity || activeActivityId, device_id: getDeviceId() })
        if (res?.conflict) {
          setConflicts(prev => [{ id: res.conflict_id, session_id: cur.id, device_id: getDeviceId(), local_payload: { state: cur.state }, server_payload: res.server_session }, ...prev])
          toast('A newer version exists on another device. Both versions are preserved — review conflicts.', 'info')
          refreshOfflineState()
        } else if (res?.session) {
          const updated: HmSession = { ...cur, version: res.session.version, server_version: res.session.version, updated_at: res.session.updated_at, pending: false }
          setSession(prev => prev && prev.id === cur.id ? { ...prev, version: updated.version, server_version: updated.server_version, pending: false } : prev)
          sessionRef.current = { ...sessionRef.current!, version: updated.version, server_version: updated.server_version, pending: false }
          await localSaveSession({ ...cur, version: updated.version, server_version: updated.server_version, pending: false })
        }
        return
      } catch (e: any) {
        // A 4xx (for example a session missing after a server reset) is not an outage:
        // keep the work queued so the next sync can recreate it server-side.
        if (typeof e?.status !== 'number' || e.status >= 500) setServerReachable(false)
      }
    }
    await enqueueSessionOp({ ...cur, pending: true }, 'save')
    setPendingCount(await pendingOpsCount())
  }, [activeActivityId, refreshOfflineState, serverReachable, toast])

  const schedulePersist = useCallback((next: HmSession, immediate = false) => {
    if (saveTimerRef.current) { window.clearTimeout(saveTimerRef.current); saveTimerRef.current = null }
    if (immediate) { flushSessionSave(next); return }
    saveTimerRef.current = window.setTimeout(() => { flushSessionSave(sessionRef.current).catch(() => {}) }, 650)
  }, [flushSessionSave])

  const updateState = useCallback((updater: ((s: any) => any) | Record<string, any>, immediate = false) => {
    const cur = sessionRef.current
    if (!cur || cur.status === 'submitted') return
    const nextState = typeof updater === 'function' ? updater(cur.state || {}) : { ...(cur.state || {}), ...updater }
    const next: HmSession = { ...cur, state: nextState, updated_at: new Date().toISOString(), pending: true }
    setSession(next); sessionRef.current = next
    localSaveSession(next).catch(() => {})
    schedulePersist(next, immediate)
  }, [schedulePersist])

  useEffect(() => {
    const onHide = () => { if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {}) }
    window.addEventListener('pagehide', onHide); window.addEventListener('beforeunload', onHide)
    return () => { window.removeEventListener('pagehide', onHide); window.removeEventListener('beforeunload', onHide) }
  }, [flushSessionSave])

  // ---------- Stage transitions ----------
  const markViewed = async (activityId: string) => {
    if (!lesson) return
    await localUpdateProgress(lesson.id, activityId, { viewed: true })
    refreshProgress()
    if (serverReachable) post('/holdmyhand/mark-viewed', { lesson_id: lesson.id, activity_id: activityId }).catch(() => {})
  }

  const handleToolStepChange = useCallback((idx: number, step?: HmStepExt | null) => {
    setStepIndex(prev => (prev === idx ? prev : idx))
    const actId = activeActivity?.id
    if (!actId) return
    const cur = sessionRef.current
    if (!cur || cur.status === 'submitted') return
    const curSavedId = cur.state?.teaching_steps?.[actId]
    if (cur.state?.step_index === idx && (!step?.id || curSavedId === step.id)) return
    updateState(s => ({
      ...s,
      step_index: idx,
      teaching_steps: {
        ...(s.teaching_steps || {}),
        ...(step?.id ? { [actId]: step.id } : {}),
      },
    }), false)
  }, [activeActivity?.id, updateState])

  const selectActivity = (id: string) => {
    if (!lesson) return
    requestedActivityRef.current = ''
    closeSurface(false)
    const nextAct = lesson.activities.find(a => a.id === id)
    const savedStepId = sessionRef.current?.state?.teaching_steps?.[id]
    const savedIdx = savedStepId && nextAct ? nextAct.steps.findIndex(s => s.id === savedStepId) : -1
    const nextStepIdx = savedIdx >= 0 ? savedIdx : 0
    if (scope === 'focused') {
      if (id === effectiveFocusedActivity) return
      setFocusedActivityId(id); setActiveActivityId(id); setSelectedRequirementId(null); setHighlightNodeId(null); setInstantEval(null); setStepIndex(nextStepIdx); setStage('work')
      return
    }
    setActiveActivityId(id); setSelectedRequirementId(null); setHighlightNodeId(null); setInstantEval(null); setStepIndex(nextStepIdx); setStage('work')
    updateState(s => ({ ...s, active_activity: id, step_index: nextStepIdx }), true)
    markViewed(id)
  }

  const goChoose = (presetPaper?: string) => {
    requestedActivityRef.current = ''
    if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
    closeSurface(false)
    setStage('choose'); setSetupStep(1)
    setSetupPaper(presetPaper || lessonId || 'u4-jan2026-typing')
    setSetupMode(explicitMode || effectiveMode); setSetupScope(scope); setSetupActivity(effectiveFocusedActivity || ''); setSetupTimer(false)
    setPaperView('closed')
    lastWrittenSearchRef.current = ''
    setSearchParams({}, { replace: true })
  }

  const beginWork = (opts: { lessonId: string; mode: HmMode; scope: HmScope; activityId?: string; timer?: boolean | null }) => {
    if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
    closeSurface(false)
    const id = opts.lessonId
    if (id !== lessonId) {
      setLesson(null); setLessonOffline(false); setLessonError(''); setLessonLoading(true)
    }
    setLessonId(id); setExplicitMode(opts.mode); setScope(opts.scope)
    setFocusedActivityId(opts.scope === 'focused' ? (opts.activityId || '') : '')
    setActiveActivityId(opts.activityId || '')
    setSession(null); sessionRef.current = null; setInstantEval(null); setSelectedRequirementId(null); setHighlightNodeId(null); setStepIndex(0)
    requestedActivityRef.current = opts.activityId || ''
    setStage('work'); setPaperView('closed'); setPaperMounted(false)
    pendingTimerSetupRef.current = opts.timer ?? null
    requestedReviewRef.current = false
    urlPushRef.current = true
    setWorkNonce(n => n + 1)
  }

  const resumeSession = (s: HmSession) => {
    const act = s.scope === 'focused' ? (s.activity_id || s.state?.active_activity || '') : (s.state?.active_activity || s.activity_id || '')
    beginWork({ lessonId: s.lesson_id, mode: s.mode, scope: s.scope, activityId: act, timer: null })
  }

  const changeMode = (m: HmMode) => {
    if (m === effectiveMode) { closeSurface(false); return }
    if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
    closeSurface(false)
    setSession(null); sessionRef.current = null; setSessionLoading(true); setExplicitMode(m); setInstantEval(null); setSelectedRequirementId(null); setHighlightNodeId(null); setStepIndex(0); setStage('work')
  }

  const changeScope = (s: HmScope) => {
    if (s === scope) { closeSurface(false); return }
    if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
    closeSurface(false)
    setSession(null); sessionRef.current = null; setSessionLoading(true); setScope(s); setInstantEval(null); setStage('work')
    if (s === 'focused' && !focusedActivityId && activeActivity) setFocusedActivityId(activeActivity.id)
  }

  const startTransfer = (variantLessonId: string) => {
    closeSurface(false)
    if (sessionRef.current && sessionRef.current.status !== 'submitted') flushSessionSave(sessionRef.current).catch(() => {})
    setLessonId(variantLessonId); setLesson(null); setSession(null); sessionRef.current = null
    setExplicitMode('exam'); setScope('full'); setFocusedActivityId(''); setActiveActivityId(''); setInstantEval(null); setStage('work'); setPaperView('closed'); setPaperMounted(false)
    setWorkNonce(n => n + 1)
    toast('Changed scenario opened in Exam mode — solve it without help to demonstrate independent mastery')
  }

  // ---------- Answers / tools ----------
  const setAnswer = (activityId: string, value: any) => {
    updateState(s => ({ ...s, answers: { ...(s.answers || {}), [activityId]: value } }))
  }
  const addRunEvidence = (run: any) => {
    updateState(s => ({ ...s, run_evidence: [...(s.run_evidence || []), run] }), true)
    toast('Real run saved to your testing evidence')
  }
  const addAnnotation = (ann: any) => {
    updateState(s => ({ ...s, annotations: [...(s.annotations || []), { ...ann, activity_id: ann.activity_id || activeActivityId }] }), true)
  }
  const deleteAnnotation = (id: string) => {
    updateState(s => ({ ...s, annotations: (s.annotations || []).filter((a: any) => a.id !== id) }), true)
  }
  const addExport = (kind: string) => {
    updateState(s => ({ ...s, exports: Array.from(new Set([...(s.exports || []), kind])) }), true)
  }
  const applyTimer = (timer: HmTimerState) => {
    const cur = sessionRef.current
    if (!cur) return
    const next = { ...cur, timer, updated_at: new Date().toISOString(), pending: true }
    setSession(next); sessionRef.current = next
    localSaveSession(next).catch(() => {})
    flushSessionSave(next).catch(() => {})
  }
  const applyOneOffTimer = () => {
    if (!prefs) return
    const cur = sessionRef.current
    if (!cur) return
    if (cur.timer.started_at) { toast('The timer rules are already saved with this attempt.', 'error'); return }
    const base = Math.max(5, Math.min(600, Number(oneOffMinutes) || 60))
    const extraPct = Math.max(0, Math.min(100, Number(oneOffExtra) || 0))
    const extra = Math.round(base * extraPct / 100)
    const effective = base + extra
    const cfg = prefs.exam_practice
    const timer: HmTimerState = {
      enabled: true, label: `Optional timer · ${effective} min — reminder only`, duration_mode: 'custom', source_label: `One-off attempt override · ${base} minutes`, base_minutes: base, extra_time_percent: extraPct,
      extra_minutes: extra, effective_minutes: effective, formula: `${base} min + ${extraPct}% extra time (${extra} min) = ${effective} min`,
      reminders: cfg.reminders, sound: cfg.sound, allow_pause: cfg.allow_pause, hide_clock: cfg.hide_clock, warnings: cfg.warnings,
      started_at: null, paused: false, paused_at: null, paused_seconds: 0, elapsed_seconds: 0, expired: false, expired_reminder_shown: false,
      rule: 'Reminder only. At zero, work remains editable; Atlas never auto-submits, locks work or reveals answers.',
    }
    applyTimer(timer); closeSurface(true); toast(`One-off timer set for this attempt: ${effective} minutes. Saved Settings are unchanged.`)
  }
  const disableTimerForAttempt = () => {
    const cur = sessionRef.current
    if (!cur) return
    if (cur.timer.started_at) { toast('Cannot turn off timing after the attempt timer has started.', 'error'); return }
    applyTimer({ enabled: false, label: 'Untimed — no deadline', rule: 'No timer, no reminders, no automatic submission. Work stays editable until you submit manually.' })
    closeSurface(true); toast('Timer turned off for this attempt only')
  }

  // ---------- Checks & submission ----------
  const runCheck = async (overrideAnswer?: any) => {
    if (!lesson || !activeActivity || !session || !prefs) return
    if (effectiveMode === 'exam' && !submitted) { toast('Checks are withheld in Exam mode until you submit manually.', 'info'); return }
    if (submitted) return
    setChecking(true)
    const checkState = overrideAnswer !== undefined ? { ...state, answers: { ...answers, [activeActivity.id]: overrideAnswer } } : state
    if (overrideAnswer !== undefined) updateState({ answers: { ...answers, [activeActivity.id]: overrideAnswer } }, true)
    try {
      if (serverReachable && !offlineActive) {
        try {
          const res = await post('/holdmyhand/check', { lesson_id: lesson.id, activity_id: activeActivity.id, answer: checkState.answers?.[activeActivity.id], state: checkState, mode: effectiveMode })
          setInstantEval(res); setStage('review'); return
        } catch (e: any) {
          if (typeof e?.status !== 'number' || e.status >= 500) setServerReachable(false)
        }
      }
      const res = evaluateActivityOffline(lesson, activeActivity, checkState, effectiveMode)
      setInstantEval(res); setStage('review')
    } finally { setChecking(false) }
  }

  const submitAttempt = async (confirmed = false) => {
    if (!lesson || !session || !prefs) return
    if (session.mode === 'watch') { toast('Watch mode never records an attempt. Switch to Guided or Exam to practise.', 'info'); return }
    if (session.status === 'submitted') return
    if (!confirmed) { openSurface('confirm'); return }
    closeSurface(false)
    setSubmitting(true)
    try {
      await flushSessionSave(sessionRef.current)
      let cur = sessionRef.current!
      if (serverReachable && navigator.onLine && !cur.server_version) {
        try { await syncPendingOps(); const refreshed = await localGetSession(cur.id); if (refreshed?.server_version) { cur = refreshed; setSession(cur); sessionRef.current = cur } } catch {}
      }
      if (serverReachable && cur.server_version && !cur.offline_only) {
        try {
          const res = await post(`/holdmyhand/sessions/${cur.id}/submit`, { state: cur.state, timer: cur.timer })
          const next: HmSession = { ...cur, ...res.session, server_version: res.session.version, pending: false, offline_only: false }
          setSession(next); sessionRef.current = next
          await localSaveSession(next)
          setInstantEval(null); setStage('review')
          for (const p of res.progress?.progress || []) await localSetProgress(p)
          refreshProgress()
          toast(res.duplicate ? 'Already submitted — original result preserved' : 'Submitted — feedback and comparison unlocked')
          return
        } catch (e: any) {
          if (typeof e?.status !== 'number' || e.status >= 500) setServerReachable(false)
          else { toast(e?.message || 'Could not submit', 'error'); return }
        }
      }
      // Offline submission: run supported Python tests locally, evaluate deterministically, queue idempotent sync.
      let offlineState = clone(cur.state || {})
      const targetActs = cur.scope === 'focused' ? lesson.activities.filter(a => a.id === cur.activity_id) : lesson.activities
      for (const act of targetActs) {
        if (act.tool !== 'python') continue
        const ans = offlineState.answers?.[act.id]
        const code = typeof ans === 'object' ? ans?.code : ''
        const tests = act.worked?.python?.tests || []
        if (code && tests.length) {
          const results = await runPythonTestsOffline(tests, code, 8000)
          offlineState.answers = { ...(offlineState.answers || {}), [act.id]: { ...(typeof ans === 'object' ? ans : {}), code, offlineTestResults: results } }
        }
      }
      const result = evaluateSubmissionOffline(lesson, offlineState, cur.mode, cur.scope, cur.activity_id)
      const submissionId = `sub_${cur.id}_${Date.now().toString(36)}`
      result.submission_id = submissionId
      result.recorded = true
      const hintsUsed = Number(offlineState.hints_used || 0)
      const assisted = cur.mode === 'guided' || hintsUsed > 0
      const independentPass = cur.mode === 'exam' && hintsUsed === 0 && !!result.summary.complete
      result.mastery = {
        independent: independentPass, assisted,
        label: independentPass ? 'Independently demonstrated' : assisted ? 'Solved with help' : 'Attempted — not yet independent',
        note: 'Independent mastery is awarded only for an Exam attempt that passes every reviewed check without hints. Guided work is recorded as assisted.',
        transfer_required: assisted || !independentPass, transfer_lesson_id: variantLessonFor(lesson),
      }
      const now = new Date().toISOString()
      const next: HmSession = { ...cur, state: offlineState, status: 'submitted', result, submitted_at: now, updated_at: now, pending: true, offline_only: true }
      setSession(next); sessionRef.current = next
      await localSaveSession(next)
      for (const act of targetActs) {
        const ar = result.activities.find(a => a.activity_id === act.id)
        const indep = independentPass && ar?.status === 'complete'
        await localUpdateProgress(lesson.id, act.id, { viewed: true, attempted: true, helped: assisted || !indep, independent: indep, best: ar?.passed || 0 })
      }
      refreshProgress()
      await enqueueSessionOp(next, 'submit')
      setPendingCount(await pendingOpsCount())
      setInstantEval(null); setStage('review')
      toast('Submitted offline — feedback unlocked and saved. It will sync automatically when Atlas reconnects.')
      if (navigator.onLine) runSync(true)
    } catch (e: any) {
      toast(e?.message || 'Could not submit attempt', 'error')
    } finally { setSubmitting(false) }
  }

  const startNewAttempt = async () => {
    if (!lesson || !prefs) return
    if (sessionRef.current) { await flushSessionSave(sessionRef.current) }
    closeSurface(false)
    const mode = effectiveMode === 'watch' ? 'guided' : effectiveMode
    const fresh = makeLocalSession(lesson, mode, scope, scope === 'focused' ? effectiveFocusedActivity : '', prefs)
    if (serverReachable) {
      try {
        const r = await post('/holdmyhand/sessions', { lesson_id: lesson.id, mode, scope, activity_id: scope === 'focused' ? effectiveFocusedActivity : '', device_id: getDeviceId() })
        const created: HmSession = { ...r.session, server_version: r.session.version }
        await localSaveSession(created)
        setSession(created); sessionRef.current = created; setExplicitMode(mode); setInstantEval(null); setSelectedRequirementId(null); setHighlightNodeId(null); setStepIndex(0); setStage('work')
        toast('New attempt started — your previous submission is preserved')
        return
      } catch {}
    }
    await localSaveSession(fresh)
    setSession(fresh); sessionRef.current = fresh; setExplicitMode(mode); setInstantEval(null); setSelectedRequirementId(null); setHighlightNodeId(null); setStepIndex(0); setStage('work')
    toast('New attempt started — your previous submission is preserved')
  }

  // ---------- Downloads & export ----------
  const handleDownload = async () => {
    if (!lesson || !prefs) return
    setDownloading(true); setDownloadProgress({ step: 'Preparing lesson pack…', pct: 2 })
    try {
      const meta = await downloadLessonPack(lesson.id, prefs.offline.download_quality, (p) => setDownloadProgress(p))
      setDownloadMeta(meta); setDownloaded(true); setDownloadProgress({ step: 'Lesson pack ready — available offline', pct: 100 })
      toast('Lesson downloaded. You can now switch off the Mac / enable airplane mode and reopen it.')
      refreshOfflineState()
    } catch (e: any) {
      setDownloadProgress(null); toast(e?.message || 'Download failed — no partial pack was marked ready', 'error')
    } finally { setDownloading(false) }
  }
  const handleExportPdf = async (type: 'revision' | 'clean') => {
    const cur = sessionRef.current
    if (!cur || !lesson) return
    if (type === 'revision' && effectiveMode === 'exam' && cur.status !== 'submitted') {
      toast('Revision exports containing worked solutions are locked until you submit the Exam attempt manually. Use Clean PDF for your own work.', 'info'); return
    }
    if (!serverReachable || !navigator.onLine) { toast('PDF export needs the Atlas server. Your work is saved and will sync when you reconnect.', 'info'); return }
    setExporting(type)
    try {
      if (cur.status !== 'submitted') await flushSessionSave(cur)
      const res = await fetch(`/api/holdmyhand/sessions/${cur.id}/export?type=${type}`)
      if (!res.ok) {
        let message = `Export failed (${res.status})`
        try { const data = await res.json(); if (data?.detail) message = String(data.detail) } catch {}
        throw new Error(message)
      }
      const blob = await res.blob()
      const safe = `${lesson.id}-${type}.pdf`.replace(/[^a-z0-9._-]/gi, '-')
      downloadJsonBlob(blob, safe)
      closeSurface(true)
      toast(type === 'clean' ? 'Clean PDF downloaded — your answers, diagrams and annotations only' : 'Revision PDF downloaded — includes annotations, worked solutions and feedback')
    } catch (e: any) {
      toast(e?.message || 'Could not export the PDF', 'error')
    } finally { setExporting('') }
  }

  const handleRemoveDownload = async () => {
    if (!lesson) return
    const queued = (await listQueuedOps()).filter((op: any) => op.entity === 'session' && op.payload?.lesson_id === lesson.id)
    if (queued.length || sessionRef.current?.pending) {
      if (!window.confirm(`This lesson has ${queued.length || 1} unsynced edit(s) on this device. Remove the offline pack anyway? Your local draft remains until you clear site data, but offline access is removed.`)) return
    } else if (!window.confirm('Remove the downloaded lesson pack from this device? Your answers remain saved in Atlas sessions.')) return
    await removeLessonPack(lesson.id); setDownloaded(false); setDownloadMeta(null); setDownloadProgress(null)
    toast('Offline lesson pack removed from this device'); refreshOfflineState()
  }

  const resolveConflict = async (c: any, resolution: 'keep_server' | 'keep_local' | 'keep_both') => {
    try {
      const res = await resolveConflictOnline(c.id, resolution)
      toast(resolution === 'keep_both' ? `Both kept — local copy saved as ${res.copied_session_id || 'separate attempt'}` : resolution === 'keep_local' ? 'This device’s version applied' : 'Server version kept')
      closeSurface(true); refreshOfflineState()
      if (sessionRef.current) {
        const refreshed = await localGetSession(sessionRef.current.id)
        if (refreshed) { setSession(refreshed); sessionRef.current = refreshed }
      }
    } catch (e: any) { toast(e?.message || 'Resolve failed — reconnect to resolve', 'error') }
  }

  // ---------- Requirement ↔ answer linking ----------
  const handleSelectRequirement = (activityId: string, ann?: HmAnnotation | null) => {
    if (activityId && activityId !== activeActivityId) {
      if (scope === 'focused') { setFocusedActivityId(activityId); setActiveActivityId(activityId) } else selectActivity(activityId)
    }
    setSelectedRequirementId(ann?.id || null)
    const node = ann?.label ? NODE_ANNOTATION_MAP[ann.label] || null : null
    setHighlightNodeId(node)
  }
  const handleFlowNodeSelect = (nodeId: string | null) => {
    setHighlightNodeId(nodeId)
    if (!nodeId) { setSelectedRequirementId(null); return }
    const ann = (lesson?.annotations || []).find(a => a.activity_id === activeActivityId && NODE_ANNOTATION_MAP[a.label] === nodeId)
    setSelectedRequirementId(ann?.id || null)
  }

  // ---------- Paper controls / split drag ----------
  const togglePaper = () => {
    closeSurface(false)
    if (paperView !== 'closed') { setPaperView('closed'); return }
    setPaperMounted(true)
    setPaperView(typeof window !== 'undefined' && window.innerWidth < 1024 ? 'full' : 'split')
  }
  const openPaperFull = () => { setPaperMounted(true); setPaperView('full') }
  const startSplitDrag = (e: React.PointerEvent) => {
    e.preventDefault()
    const rect = paperSplitRef.current?.getBoundingClientRect(); if (!rect) return
    const move = (ev: PointerEvent) => {
      const pct = Math.max(28, Math.min(64, ((ev.clientX - rect.left) / rect.width) * 100))
      splitPctRef.current = pct; setSplitPct(pct)
    }
    const up = () => { try { localStorage.setItem('atlas:hm-split', String(splitPctRef.current)) } catch {}; window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up) }
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up)
  }

  // ---------- Derived choices ----------
  const offlineChoices = useMemo(() => {
    const lessons = catalog?.lessons || []
    const base = lessons.filter((l: any) => !l.id.includes('-variant-') || l.id.endsWith('-1'))
    const rank = (l: any) => l.source_kind === 'original' ? 0 : l.practice ? 1 : 2
    return [...base].sort((a: any, b: any) => `${a.unit_id}-${rank(a)}-${a.family_title || a.title}`.localeCompare(`${b.unit_id}-${rank(b)}-${b.family_title || b.title}`))
  }, [catalog])
  const originalChoices = offlineChoices.filter((l: any) => l.source_kind === 'original')
  const practiceChoices = offlineChoices.filter((l: any) => l.source_kind !== 'original')
  const selectedPaper = offlineChoices.find((l: any) => l.id === setupPaper) || null
  const setupActivities: any[] = selectedPaper?.activities || []
  const resumeCandidate = recentSessions.find(s => s.status === 'in_progress') || recentSessions[0] || null
  const progressFor = (id: string) => progressMap[id] || null
  const activityStatusIcon = (id: string) => {
    const p = progressFor(id)
    if (!p) return null
    if (p.independently_demonstrated) return <span className="hm-act-status independent" title="Independently demonstrated"><CheckCircle2 size={11} /> Independent</span>
    if (p.attempted) return <span className="hm-act-status helped" title="Attempted / solved with help"><Check size={11} /> {p.solved_with_help ? 'With help' : 'Attempted'}</span>
    if (p.viewed) return <span className="hm-act-status viewed" title="Viewed"><BookOpen size={11} /> Viewed</span>
    return null
  }

  // ---------- Choose / Resume screen ----------
  if (stage === 'choose') {
    const modeOrder: HmMode[] = ['watch', 'guided', 'exam']
    return (
      <div className="hm-choose-screen">
        <header className="hm-choose-top">
          <Link to="/" className="hm-back-atlas"><ArrowLeft size={15} /><span>Atlas</span></Link>
          <span className="hm-choose-brand"><HandHeart size={16} /> HoldMyHand</span>
          <Link to="/settings" className="hm-choose-settings">Settings</Link>
        </header>
        <main className="hm-choose-main">
          {catalogLoading && !catalog ? (
            <div className="hm-choose-loading"><Loader2 className="spin" size={22} /><span>Opening HoldMyHand…</span></div>
          ) : setupStep === 1 ? (
            <div className="hm-choose-step">
              <div className="hm-choose-heading">
                <span className="eyebrow">Step 1 · Paper</span>
                <h1>Choose a paper to learn from.</h1>
                <p>Work through a real exam paper one step at a time, with a teacher beside you.</p>
              </div>

              {resumeCandidate && (
                <button type="button" className="hm-resume-card" onClick={() => resumeSession(resumeCandidate)}>
                  <span className="hm-resume-icon"><Clock size={18} /></span>
                  <span className="hm-resume-text">
                    <span className="eyebrow">Continue where you left off</span>
                    <strong>{offlineChoices.find((l: any) => l.id === resumeCandidate.lesson_id)?.title || resumeCandidate.lesson_id}</strong>
                    <small>{MODE_META[resumeCandidate.mode]?.label || resumeCandidate.mode} · {resumeCandidate.scope === 'focused' ? 'one activity' : 'full paper'} · {resumeCandidate.status === 'submitted' ? 'submitted' : 'in progress'}</small>
                  </span>
                  <span className="hm-resume-action">Resume <ArrowRight size={16} /></span>
                </button>
              )}

              <div className="hm-paper-choices" role="radiogroup" aria-label="Choose a paper">
                {originalChoices.map((l: any) => {
                  const active = setupPaper === l.id
                  const children = practiceChoices.filter((p: any) => p.unit_id === l.unit_id)
                  return (
                    <div key={l.id} className="hm-paper-group">
                      <button type="button" role="radio" aria-checked={active} className={cls('hm-paper-choice', active && 'selected')} onClick={() => setSetupPaper(l.id)}>
                        <span className="hm-choice-radio" aria-hidden="true">{active && <Check size={13} />}</span>
                        <span className="hm-choice-body">
                          <span className="hm-choice-kicker">Unit {l.unit_id === 'unit3' ? '3' : '4'} · Past paper</span>
                          <strong>{l.title}</strong>
                          <small>{l.subtitle}</small>
                          <span className="hm-choice-meta">{l.marks} marks · {l.activity_count || l.activities?.length} activities{l.has_mark_scheme ? ' · matched mark scheme' : ' · no matched scheme'}</span>
                        </span>
                      </button>
                      {children.length > 0 && (
                        <details className="hm-practice-disclosure hm-practice-nested">
                          <summary><span>{children.length} Atlas practice paper{children.length === 1 ? '' : 's'}</span><small>New scenarios · not official</small><ChevronDown size={14} /></summary>
                          <div className="hm-paper-choices hm-practice-choices" role="radiogroup" aria-label={`Practice variants for ${l.title}`}>
                            {children.map((v: any) => {
                              const vActive = setupPaper === v.id
                              return (
                                <button key={v.id} type="button" role="radio" aria-checked={vActive} className={cls('hm-paper-choice compact', vActive && 'selected')} onClick={() => setSetupPaper(v.id)}>
                                  <span className="hm-choice-radio" aria-hidden="true">{vActive && <Check size={13} />}</span>
                                  <span className="hm-choice-body">
                                    <span className="hm-choice-kicker">{v.practice ? `Atlas practice · ${v.family_title || 'new scenario'}` : v.unit_id === 'unit4' ? 'Typing-speed variant · same scenario, new limits' : 'Smart-town variant · same scenario, new dates'}</span>
                                    <strong>{v.title}</strong>
                                    <span className="hm-choice-meta">{v.marks} marks · {v.activity_count || v.activities?.length} activities</span>
                                  </span>
                                </button>
                              )
                            })}
                          </div>
                        </details>
                      )}
                    </div>
                  )
                })}
              </div>

              <div className="hm-choose-actions">
                <button type="button" className="btn btn-primary btn-lg" onClick={() => { if (!setupPaper) return; setSetupStep(2); setSetupActivity(setupActivities[0]?.id || setupActivity) }} disabled={!setupPaper}>Continue <ArrowRight size={16} /></button>
              </div>
            </div>
          ) : (
            <div className="hm-choose-step hm-setup-step">
              <div className="hm-choose-heading">
                <button type="button" className="hm-text-back" onClick={() => setSetupStep(1)}><ArrowLeft size={14} /> Paper</button>
                <span className="eyebrow">Step 2 · How to work</span>
                <h1>How do you want to work?</h1>
                <p className="hm-setup-paper">{selectedPaper?.title || setupPaper}</p>
              </div>

              <fieldset className="hm-choice-group">
                <legend>Mode</legend>
                <div className="hm-mode-choices" role="radiogroup" aria-label="Learning mode">
                  {modeOrder.map(m => (
                    <button key={m} type="button" role="radio" aria-checked={setupMode === m} className={cls('hm-mode-choice', setupMode === m && 'selected')} onClick={() => setSetupMode(m)}>
                      <span className="hm-choice-radio" aria-hidden="true">{setupMode === m && <Check size={13} />}</span>
                      <span><strong>{MODE_META[m].label}</strong><small>{MODE_META[m].setup}</small></span>
                    </button>
                  ))}
                </div>
              </fieldset>

              <fieldset className="hm-choice-group">
                <legend>Scope</legend>
                <div className="hm-scope-choices" role="radiogroup" aria-label="Practice scope">
                  <button type="button" role="radio" aria-checked={setupScope === 'full'} className={cls('hm-scope-choice', setupScope === 'full' && 'selected')} onClick={() => setSetupScope('full')}>
                    <span className="hm-choice-radio" aria-hidden="true">{setupScope === 'full' && <Check size={13} />}</span>
                    <span><strong>Full paper</strong><small>{selectedPaper?.activity_count || setupActivities.length || ''} activities in order</small></span>
                  </button>
                  <button type="button" role="radio" aria-checked={setupScope === 'focused'} className={cls('hm-scope-choice', setupScope === 'focused' && 'selected')} onClick={() => setSetupScope('focused')}>
                    <span className="hm-choice-radio" aria-hidden="true">{setupScope === 'focused' && <Check size={13} />}</span>
                    <span><strong>One activity</strong><small>Practise a single skill</small></span>
                  </button>
                </div>
                {setupScope === 'focused' && (
                  <label className="hm-setup-activity"><span>Activity</span>
                    <select className="input" value={setupActivity || setupActivities[0]?.id || ''} onChange={(e) => setSetupActivity(e.target.value)} aria-label="Choose activity">
                      {setupActivities.map((a: any) => <option key={a.id} value={a.id}>{a.title} · {a.marks} marks</option>)}
                    </select>
                  </label>
                )}
              </fieldset>

              <label className="hm-timer-choice">
                <input type="checkbox" checked={setupTimer} onChange={(e) => setSetupTimer(e.target.checked)} />
                <span><strong><Timer size={14} /> Optional reminder timer</strong><small>Off by default. At zero your work stays editable; nothing is submitted or unlocked automatically.</small></span>
              </label>

              <div className="hm-choose-actions">
                <button type="button" className="btn btn-secondary" onClick={() => setSetupStep(1)}>Back</button>
                <button type="button" className="btn btn-primary btn-lg" onClick={() => beginWork({
                  lessonId: setupPaper, mode: setupMode, scope: setupScope,
                  activityId: setupScope === 'focused' ? (setupActivity || setupActivities[0]?.id || '') : '',
                  timer: setupTimer,
                })}>Begin <ArrowRight size={16} /></button>
              </div>
            </div>
          )}
        </main>
      </div>
    )
  }

  // ---------- Work / Review shell ----------
  const activeIndex = lesson && activeActivity ? lesson.activities.findIndex(a => a.id === activeActivity.id) : -1
  const paperOpen = paperView !== 'closed'
  const stageReview = stage === 'review'
  const showTool = activeActivity && session && !sessionLoading

  const renderHelpPanel = () => {
    if (!activeActivity) return null
    if (examLocked) {
      return (
        <div className="hm-lock-card" data-exam-locked="true">
          <Lock size={22} />
          <h3>Help is locked during the Exam attempt</h3>
          <p>Read the question and use the ordinary tools and your own notes. Explanations, hints, worked examples and examiner comparisons unlock after you submit manually.</p>
          <p className="card-sub">The optional timer is reminder-only. It never submits, unlocks help or locks your work.</p>
        </div>
      )
    }
    return (
      <>
        <div className="hm-drawer-tabs" role="tablist" aria-label="Help sections">
          <button type="button" role="tab" aria-selected={helpTab === 'why'} className={cls(helpTab === 'why' && 'active')} onClick={() => setHelpTab('why')}>Why & hints</button>
          <button type="button" role="tab" aria-selected={helpTab === 'worked'} className={cls(helpTab === 'worked' && 'active')} onClick={() => setHelpTab('worked')}>Worked answer</button>
          <button type="button" role="tab" aria-selected={helpTab === 'examiner'} className={cls(helpTab === 'examiner' && 'active')} onClick={() => setHelpTab('examiner')}>Examiner guidance</button>
        </div>
        <div className="hm-drawer-body">
          {helpTab === 'why' && <HmCoach lesson={lesson!} activity={activeActivity} mode={effectiveMode} submitted={!!submitted} sessionId={session?.id} stepIndex={stepIndex} onStepIndex={(i) => { const st = activeActivity.steps[i] as HmStepExt | undefined; handleToolStepChange(i, st) }} attemptText={attemptSummaryText} offline={offlineActive || !prefs?.ai_privacy?.online_coaching} />}
          {helpTab === 'worked' && <HmWorkedSolution lesson={lesson!} activity={activeActivity} mode={effectiveMode} />}
          {helpTab === 'examiner' && (
            <div className="hm-examiner-panel">
              {activeActivity.mark_bands?.length > 0 ? (
                <div className="hm-band-table">
                  <h4>Published mark bands — {activeActivity.title}</h4>
                  <p className="card-sub">Descriptors from the matched mark scheme. Atlas never converts practice checks into an official mark.</p>
                  {activeActivity.mark_bands.map((b, i) => <div key={i} className="hm-band-row"><div><strong>{b.band}</strong><span>{b.marks}</span></div><p>{b.descriptor}</p></div>)}
                </div>
              ) : <div className="hm-unassessed-note"><Info size={14} /><span>{activeActivity.assessment_note || 'No matched mark scheme is available for this activity. Verified feedback is shown; no band or submark estimate is invented.'}</span></div>}
              {activeActivity.examiner_evidence?.length > 0 && <div className="hm-examiner-list"><h4>Examiner evidence</h4>{activeActivity.examiner_evidence.map((e, i) => <div key={i} className={cls('hm-examiner-card', e.cross_series && 'cross')}><div className="hm-examiner-head"><strong>{e.label}</strong>{e.cross_series && <span className="badge orange">Cross-series advice</span>}</div><span className="card-sub">{e.source}</span><p>{e.finding}</p>{e.lesson && <p className="hm-examiner-lesson"><strong>Lesson:</strong> {e.lesson}</p>}</div>)}</div>}
              {activeActivity.common_mistakes?.length > 0 && <div className="hm-mistakes-list"><h4>Common mistakes</h4>{activeActivity.common_mistakes.map((m, i) => <div key={i} className="hm-mistake-row"><div><strong>{m.mistake}</strong><p>{m.why}</p></div><div><span>Correction</span><p>{m.fix}</p></div></div>)}</div>}
            </div>
          )}
        </div>
      </>
    )
  }

  return (
    <div className={cls('hm-app', `mode-${effectiveMode}`, stageReview && 'stage-review', paperOpen && 'paper-open')}>
      <header className="hm-appbar">
        <div className="hm-appbar-left">
          <Link to="/" className="hm-appbar-atlas" title="Return to Atlas"><ArrowLeft size={16} /><span>Atlas</span></Link>
          <span className="hm-appbar-brand">HoldMyHand</span>
        </div>
        <div className="hm-appbar-center">
          <button
            type="button" className="hm-activity-picker" aria-haspopup="menu" aria-expanded={surface === 'activity'}
            onClick={(e) => { if (surface === 'activity') closeSurface(); else openSurface('activity', e) }}
            disabled={!lesson || !activeActivity}
          >
            <span className="hm-activity-picker-main">{activeActivity?.short_title || 'Activity'} · {activeIndex >= 0 ? `${activeIndex + 1} of ${lesson?.activities.length}` : 'Loading'}</span>
            <ChevronDown size={14} />
          </button>
          <span className="hm-appbar-mode">{MODE_META[effectiveMode].label}</span>
          {stageReview && <span className="hm-appbar-review">Review</span>}
        </div>
        <div className="hm-appbar-right">
          {conflicts.length > 0 && <button type="button" className="hm-conflict-link" onClick={(e) => openSurface('conflicts', e)}><AlertTriangle size={14} /><span>{conflicts.length} conflict{conflicts.length === 1 ? '' : 's'}</span></button>}
          {!stageReview && <button type="button" className={cls('hm-appbar-btn', paperOpen && 'active')} onClick={togglePaper} aria-pressed={paperOpen} aria-label="Paper"><FileText size={15} /><span>Paper</span></button>}
          {!stageReview && <button type="button" className="hm-appbar-btn" aria-haspopup="dialog" aria-expanded={surface === 'help'} aria-label="Help" onClick={(e) => { if (surface === 'help') closeSurface(); else openSurface('help', e) }}><Lightbulb size={15} /><span>Help</span></button>}
          <button ref={moreBtnRef} type="button" className="hm-appbar-btn hm-more-btn" aria-haspopup="menu" aria-expanded={surface === 'more'} aria-label="More" onClick={(e) => { if (surface === 'more') closeSurface(); else openSurface('more', e) }}><MoreHorizontal size={17} /><span className="hm-more-label">More</span></button>
        </div>
      </header>

      {lessonError && !lesson ? (
        <main className="hm-state-screen">
          <div className="hm-state-card">
            <CloudOff size={28} />
            <h2>Lesson not available offline yet</h2>
            <p>{lessonError}</p>
            <div className="hm-state-actions">
              <button type="button" className="btn btn-primary" onClick={() => { setServerReachable(true); setLessonError('') }}><RefreshCw size={14} /> Retry connection</button>
              <button type="button" className="btn btn-secondary" onClick={() => goChoose()}>Choose a paper</button>
            </div>
          </div>
        </main>
      ) : lessonLoading && !lesson ? (
        <main className="hm-state-screen"><div className="hm-choose-loading"><Loader2 className="spin" size={22} /><span>Loading reviewed lesson…</span></div></main>
      ) : lesson && activeActivity ? (
        <>
          <main className={cls('hm-work-view', `tool-${activeActivity.tool}`, stageReview && 'hm-view-hidden')} aria-hidden={stageReview}>
            <div
              className={cls('hm-workspace', paperView === 'split' && 'paper-split', paperView === 'full' && 'paper-full', paperMounted && 'paper-mounted')}
              ref={paperSplitRef}
              style={paperView === 'split' ? { gridTemplateColumns: `${splitPct}% 8px minmax(0, 1fr)` } : undefined}
            >
              {paperMounted && (
                <section className={cls('hm-pane hm-pane-paper', paperView === 'closed' && 'hm-pane-hidden')} aria-label="Exam paper and annotations" aria-hidden={paperView === 'closed'}>
                  <HmPaperPane
                    lesson={lesson} activeActivity={activeActivity} activeStep={activeStep} annotations={annotationList}
                    onAddAnnotation={addAnnotation} onDeleteAnnotation={deleteAnnotation}
                    onSelectRequirement={handleSelectRequirement} offlineFileUrl={offlineFileUrl}
                    selectedRequirementId={selectedRequirementId}
                    onOpenActivity={(id) => { selectActivity(id); setPaperView('closed') }}
                    examLocked={examLocked}
                    initialPage={paperInitialPage}
                    view={paperView === 'full' ? 'full' : 'split'}
                    onClose={() => setPaperView('closed')}
                    onToggleFull={() => setPaperView(v => v === 'full' ? 'split' : 'full')}
                  />
                </section>
              )}
              {paperMounted && paperView === 'split' && (
                <div className="hm-splitter" role="separator" aria-orientation="vertical" aria-label="Drag to resize paper and answer panes" onPointerDown={startSplitDrag} title="Drag to resize Paper and Work panes"><span /></div>
              )}
              <section className="hm-pane hm-pane-work" aria-label="Answer workspace">
                <div className="hm-work-scroll">
                  <div className="hm-instruction">
                    <div className="hm-instruction-text">
                      {effectiveMode === 'exam' ? (
                        <div className="hm-instruction-title-row">
                          <p className="hm-instruction-req">{activeActivity.requirement}</p>
                          <span className="hm-instruction-meta">{activeActivity.marks} marks · {activeActivity.advised_minutes} min</span>
                        </div>
                      ) : (
                        <>
                          <details className="hm-task-details">
                            <summary>What this paper asks · {activeActivity.short_title} · {activeActivity.marks} marks · {activeActivity.advised_minutes} min</summary>
                            <p>{activeActivity.requirement}</p>
                          </details>
                          {!examLocked && (stepCuePageLabel || stepCueAnn?.quote || activeStep?.evidence?.quote) && (
                            <PaperCueStrip
                              pageLabel={stepCuePageLabel}
                              quote={stepCueAnn?.quote || activeStep?.evidence?.quote}
                              label={stepCueAnn?.label}
                              onOpenPaper={() => {
                                if (stepCueAnn?.id) setSelectedRequirementId(stepCueAnn.id)
                                setPaperMounted(true)
                                setPaperView(typeof window !== 'undefined' && window.innerWidth < 1024 ? 'full' : 'split')
                              }}
                            />
                          )}
                        </>
                      )}
                    </div>
                  </div>

                  {submitted ? (
                    <div className="hm-submitted-work">
                      <CheckCircle2 size={28} />
                      <h3>Attempt submitted</h3>
                      <p>Submitted {session?.submitted_at ? new Date(session.submitted_at).toLocaleString() : ''}. Your original work is preserved and read-only. Your review and worked comparison are ready.</p>
                      <div className="hm-submitted-actions">
                        <button type="button" className="btn btn-primary" onClick={() => setStage('review')}><CheckCircle2 size={15} /> Open review</button>
                        <button type="button" className="btn btn-secondary" onClick={startNewAttempt}><RefreshCw size={15} /> Start a new / correction attempt</button>
                      </div>
                      <p className="card-sub">Submitting never changes your recorded grades. A correction attempt keeps this original submission untouched.</p>
                    </div>
                  ) : (
                    <>
                      <HmTimer timer={session?.timer || { enabled: false }} status={session?.status || 'in_progress'} mode={effectiveMode} onSubmit={() => openSurface('confirm')} onUpdateTimer={applyTimer} />
                      {effectiveMode === 'guided' && activeActivity.tool !== 'python' && activeStep && (activeActivity.steps || []).length > 0 && (() => {
                        const steps = activeActivity.steps as HmStepExt[]
                        const total = steps.length
                        const idx = Math.max(0, Math.min(total - 1, stepIndex))
                        const step = steps[idx]
                        const frame: any = step.frame || {}
                        const pauseLabel = step.pause_for === 'prediction' ? 'Predict before revealing' : step.pause_for === 'input' ? 'Check input' : step.pause_for === 'retry' ? 'Retry loop' : step.pause_for === 'output' ? 'Check output' : ''
                        const workedPseudoCount = (activeActivity.worked?.pseudocode || []).length
                        const learnerFlow: any = (currentAnswer as any)?.flowchart || currentAnswer
                        const learnerShapes = Array.isArray(learnerFlow?.nodes) ? learnerFlow.nodes.length : 0
                        const learnerArrows = Array.isArray(learnerFlow?.edges) ? learnerFlow.edges.length : 0
                        const wShapes = (frame.node_ids || []).length
                        const wArrows = (frame.edge_ids || []).length
                        const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
                        const lookChip = activeActivity.tool === 'flowchart'
                          ? `Your chart: ${plural(learnerShapes, 'shape')}, ${plural(learnerArrows, 'arrow')}. Worked chart at this step: ${plural(wShapes, 'shape')}, ${plural(wArrows, 'arrow')}. Add shapes from the palette, then drag from any of the 4 dots on a shape to draw an arrow.`
                          : activeActivity.tool === 'pseudocode' && frame.pseudocode_lines
                            ? `Look at worked pseudocode lines ${frame.pseudocode_lines[0]}–${frame.pseudocode_lines[1]} of ${workedPseudoCount} (open Paper or Help → Worked if you need to compare).`
                            : activeActivity.tool === 'testplan'
                              ? `Plan ${frame.tool_state?.rows_visible ?? 0} row(s) first; keep Expected Result separate from Actual Result.`
                              : activeActivity.tool === 'gantt' && frame.tool_state?.stage
                                ? `Gantt stage: ${String(frame.tool_state.stage).replace(/_/g, ' ')}. Use the ribbon and sheet, then check the forecast bar.`
                                : frame.tool_state?.section
                                  ? `Section: ${String(frame.tool_state.section).replace(/_/g, ' ')}. Write one clear paragraph at a time.`
                                  : ''
                        const goStep = (next: number) => {
                          const clamped = Math.max(0, Math.min(total - 1, next))
                          handleToolStepChange(clamped, steps[clamped])
                        }
                        return (
                          <section className="hm-code-guide hm-guided-guide" aria-label="Guided step">
                            <div className="hm-code-guide-top">
                              <div className="hm-code-guide-title-row">
                                <span className="hm-code-guide-eyebrow">Guided step</span>
                                <strong className="hm-code-guide-title">{step.title}</strong>
                                <span className="hm-code-guide-count">Step {idx + 1} of {total}</span>
                                {pauseLabel && <span className={cls('hm-pause-pill', step.pause_for)}>{pauseLabel}</span>}
                              </div>
                              <div className="hm-code-guide-nav">
                                <button type="button" className="btn btn-secondary btn-sm" onClick={(e) => { setHelpTab('why'); openSurface('help', e) }}><Lightbulb size={13} /> Hint</button>
                                <button type="button" className="btn btn-secondary btn-sm" onClick={() => goStep(idx - 1)} disabled={idx <= 0}><ChevronLeft size={13} /> Back</button>
                                <button type="button" className="btn btn-primary btn-sm" onClick={() => goStep(idx + 1)} disabled={idx >= total - 1}>Next <ChevronRight size={13} /></button>
                              </div>
                            </div>
                            <p className="hm-code-guide-goal">{cleanInlineText(step.goal)}</p>
                            {lookChip && <div className="hm-code-guide-where"><span className="hm-guide-chip"><strong>Where to look:</strong> {lookChip}</span></div>}
                            {(step.why || step.prediction?.prompt) && (
                              <details className="hm-code-guide-ref">
                                <summary>Why this step?</summary>
                                {step.why && <p className="hm-code-guide-why">{cleanInlineText(step.why)}</p>}
                                {step.prediction?.prompt && (
                                  <details className="hm-predict">
                                    <summary>Predict first: {cleanInlineText(step.prediction.prompt)}</summary>
                                    <p><strong>{cleanInlineText(step.prediction.answer)}</strong> — {cleanInlineText(step.prediction.explanation)}</p>
                                  </details>
                                )}
                              </details>
                            )}
                          </section>
                        )
                      })()}
                      <div className="hm-tool-area">
                        {sessionLoading || !showTool ? (
                          <div className="hm-tool-loading"><Loader2 className="spin" size={20} /><span>Opening your {effectiveMode} session…</span></div>
                        ) : (
                          <>
                            {activeActivity.tool === 'flowchart' && (
                              <HmFlowchart lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onStarterUsed={() => updateState(s => ({ ...s, assisted_start: true }), true)} onSelectNode={handleFlowNodeSelect} highlightNodeId={highlightNodeId} onStepChange={handleToolStepChange} />
                            )}
                            {activeActivity.tool === 'pseudocode' && (
                              <HmPseudocode lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onSelectNode={handleFlowNodeSelect} highlightNodeId={highlightNodeId} onStepChange={handleToolStepChange} />
                            )}
                            {activeActivity.tool === 'testplan' && (
                              <HmTestPlan lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} runEvidence={state.run_evidence || []} onCheck={effectiveMode === 'guided' ? () => runCheck() : undefined} />
                            )}
                            {activeActivity.tool === 'python' && (
                              <HmPython lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} state={state} onAddRunEvidence={addRunEvidence} onCheck={(override) => runCheck(override)} offline={offlineActive} onStepChange={handleToolStepChange} stepIndex={stepIndex} onOpenHelp={(e) => { setHelpTab('why'); openSurface('help', e) }} />
                            )}
                            {activeActivity.tool === 'evaluation' && (
                              <HmEvaluation lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onCheck={effectiveMode === 'guided' ? () => runCheck() : undefined} />
                            )}
                            {activeActivity.tool === 'pid' && (
                              <HmPid lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onCheck={effectiveMode === 'guided' ? () => runCheck() : undefined} />
                            )}
                            {activeActivity.tool === 'checkpoint' && (
                              <HmCheckpoint lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onCheck={effectiveMode === 'guided' ? () => runCheck() : undefined} />
                            )}
                            {activeActivity.tool === 'email' && (
                              <HmEmail lesson={lesson} activity={activeActivity} mode={effectiveMode} value={currentAnswer} onChange={(v) => setAnswer(activeActivity.id, v)} onCheck={effectiveMode === 'guided' ? () => runCheck() : undefined} />
                            )}
                            {activeActivity.tool === 'gantt' && (
                              <div className="hm-gantt-embed">
                                <GanttStudio
                                  key={`${lesson.id}-${session?.id}-${activeActivity.id}`}
                                  initialProject={clone(currentAnswer?.project || activeActivity.worked?.project)}
                                  mode={effectiveMode === 'guided' ? 'practice' : effectiveMode} embedded lessonId={lesson.id} watchSteps={activeActivity.steps}
                                  onChange={(proj, comp) => setAnswer(activeActivity.id, { ...(typeof currentAnswer === 'object' ? currentAnswer : {}), project: proj, computed_summary: comp.summary })}
                                  onExport={(kind) => addExport(kind)}
                                />
                              </div>
                            )}
                            {!activeActivity.worked && <p className="card-sub">No interactive tool is available for this activity.</p>}
                          </>
                        )}
                      </div>
                    </>
                  )}
                </div>

                {!submitted && (
                  <footer className="hm-work-footer">
                    <span className="hm-footer-note">
                      {effectiveMode === 'watch' && 'Watching never records an attempt.'}
                      {effectiveMode === 'guided' && 'Checks are instant. Submit when you want final feedback.'}
                      {effectiveMode === 'exam' && 'Coaching and checks stay locked until you submit manually.'}
                    </span>
                    <div className="hm-footer-actions">
                      {effectiveMode === 'watch' && <button type="button" className="btn btn-secondary" onClick={() => changeMode('guided')}>Start Guided practice <ArrowRight size={14} /></button>}
                      {effectiveMode === 'guided' && <button type="button" className="btn btn-secondary" onClick={() => openSurface('confirm')} disabled={submitting}>Submit for review</button>}
                      {effectiveMode === 'guided' && <button type="button" className="btn btn-primary" onClick={() => runCheck()} disabled={checking}>{checking ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />} Check my work</button>}
                      {effectiveMode === 'exam' && <button type="button" className="btn btn-primary" onClick={() => openSurface('confirm')} disabled={submitting}>{submitting ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />} Submit for review</button>}
                    </div>
                  </footer>
                )}
              </section>
            </div>
          </main>

          {stageReview && (
            <main className="hm-review-screen">
              <div className="hm-review-container">
                <HmFeedback
                  lesson={lesson} activity={activeActivity} mode={effectiveMode} submitted={!!submitted}
                  evaluation={instantEval} submissionResult={submissionResult} checking={checking} submitting={submitting}
                  currentAnswer={currentAnswer}
                  onCheck={() => runCheck()} onSubmit={() => openSurface('confirm')}
                  onOpenWorked={() => { setHelpTab('worked'); openSurface('help') }}
                  onBackToWork={() => { closeSurface(false); setStage('work') }}
                  onStartTransfer={startTransfer} onStartNewAttempt={startNewAttempt}
                />
              </div>
            </main>
          )}
        </>
      ) : null}

      {/* Activity picker popover */}
      {surface === 'activity' && lesson && activeActivity && (
        <>
          <div className="hm-pop-backdrop" onClick={() => closeSurface(true)} />
          <div className="hm-popover hm-activity-pop" role="menu" aria-label="Activities">
            <div className="hm-popover-head"><strong>Activities</strong><button type="button" className="icon-btn" onClick={() => closeSurface(true)} aria-label="Close activity picker"><X size={15} /></button></div>
            <div className="hm-activity-list">
              {lesson.activities.map(a => {
                const active = a.id === activeActivity.id
                const disabled = scope === 'focused' && a.id !== effectiveFocusedActivity
                return (
                  <button key={a.id} type="button" role="menuitemradio" aria-checked={active} disabled={disabled} className={cls('hm-activity-item', active && 'active')} onClick={() => selectActivity(a.id)}>
                    <span className="hm-activity-item-main"><span>{a.part ? `${a.part} · ` : ''}{a.number}. {a.short_title}</span><small>{a.marks} marks</small></span>
                    {activityStatusIcon(a.id)}
                    {active && <Check size={14} />}
                  </button>
                )
              })}
            </div>
            <div className="hm-popover-foot"><button type="button" className="hm-text-btn" onClick={() => goChoose()}>Change paper or setup…</button></div>
          </div>
        </>
      )}

      {/* More menu */}
      {surface === 'more' && (
        <>
          <div className="hm-pop-backdrop" onClick={() => closeSurface(true)} />
          <div className="hm-popover hm-more-pop" role="menu" aria-label="More options">
            <div className="hm-popover-head"><strong>More</strong><button type="button" className="icon-btn" onClick={() => closeSurface(true)} aria-label="Close menu"><X size={15} /></button></div>
            <div className="hm-more-scroll">
              <section className="hm-more-section">
                <span className="hm-more-label">Mode</span>
                <div className="hm-seg hm-more-seg" role="group" aria-label="Learning mode">
                  {(['watch', 'guided', 'exam'] as HmMode[]).map(m => <button key={m} type="button" className={cls(effectiveMode === m && 'active')} aria-pressed={effectiveMode === m} onClick={() => changeMode(m)}>{MODE_META[m].label}</button>)}
                </div>
              </section>
              {lesson && (
                <section className="hm-more-section">
                  <span className="hm-more-label">Scope</span>
                  <div className="hm-seg hm-more-seg" role="group" aria-label="Practice scope">
                    <button type="button" className={cls(scope === 'full' && 'active')} aria-pressed={scope === 'full'} onClick={() => changeScope('full')}>Full paper</button>
                    <button type="button" className={cls(scope === 'focused' && 'active')} aria-pressed={scope === 'focused'} onClick={() => changeScope('focused')}>One activity</button>
                  </div>
                </section>
              )}
              <section className="hm-more-section">
                <span className="hm-more-label">This attempt</span>
                <button type="button" role="menuitem" className="hm-more-item" onClick={(e) => openSurface('options', e)}><Settings2 size={15} /><span>Session options & timer</span></button>
                <button type="button" role="menuitem" className="hm-more-item" onClick={(e) => { openerRef.current = e.currentTarget as HTMLElement; setSurface('sources') }}><FileText size={15} /><span>Sources & evidence</span></button>
                <button type="button" role="menuitem" className="hm-more-item" onClick={(e) => { openerRef.current = e.currentTarget as HTMLElement; setSurface('download') }}><HardDriveDownload size={15} /><span>{lessonDownloaded ? 'Offline pack ready' : 'Download for offline'}</span></button>
                <button type="button" role="menuitem" className="hm-more-item" onClick={() => goChoose()}><BookOpen size={15} /><span>Change paper…</span></button>
              </section>
              <section className="hm-more-section">
                <span className="hm-more-label">Export</span>
                <button type="button" role="menuitem" className="hm-more-item" onClick={() => handleExportPdf('clean')} disabled={!!exporting || !session}><Download size={15} /><span>{exporting === 'clean' ? 'Exporting clean PDF…' : 'Clean PDF — my work only'}</span></button>
                <button type="button" role="menuitem" className="hm-more-item" onClick={() => handleExportPdf('revision')} disabled={!!exporting || !session || examLocked} title={examLocked ? 'Revision exports with worked solutions unlock after manual submission in Exam' : undefined}><FileText size={15} /><span>{exporting === 'revision' ? 'Exporting revision PDF…' : examLocked ? 'Revision PDF — locked in Exam' : 'Revision PDF — feedback & solutions'}</span></button>
                {examLocked && <p className="hm-more-note">Revision exports containing solutions unlock after manual submission. Clean PDF stays available.</p>}
              </section>
              <section className="hm-more-section">
                <span className="hm-more-label">Sync</span>
                {(!serverReachable || pendingCount > 0 || conflicts.length > 0 || lastSync) && (
                  <p className="hm-more-note">
                    {!serverReachable ? 'Offline — work is saved on this device.' : pendingCount > 0 ? `${pendingCount} edit${pendingCount === 1 ? '' : 's'} waiting to sync.` : conflicts.length > 0 ? `${conflicts.length} conflict${conflicts.length === 1 ? '' : 's'} to review.` : `Synced${lastSync ? ` ${new Date(lastSync).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : ''}.`}
                  </p>
                )}
                <button type="button" role="menuitem" className="hm-more-item" onClick={() => runSync(false)} disabled={syncBusy || !serverReachable}><RefreshCw size={15} className={cls(syncBusy && 'spin')} /><span>{syncBusy ? 'Syncing…' : pendingCount > 0 ? `Sync now (${pendingCount})` : 'Sync now'}</span></button>
                {conflicts.length > 0 && <button type="button" role="menuitem" className="hm-more-item hm-more-warn" onClick={(e) => { openerRef.current = e.currentTarget as HTMLElement; setSurface('conflicts') }}><GitCompare size={15} /><span>Resolve {conflicts.length} conflict{conflicts.length === 1 ? '' : 's'}</span></button>}
              </section>
            </div>
          </div>
        </>
      )}

      {/* Help drawer */}
      {surface === 'help' && activeActivity && (
        <>
          <div className="hm-drawer-backdrop" onClick={() => closeSurface(true)} />
          <aside className="hm-drawer" role="dialog" aria-modal="true" aria-label={`Help for ${activeActivity.short_title}`}>
            <header className="hm-drawer-head">
              <div><span className="eyebrow"><Lightbulb size={13} /> Help</span><strong>{activeActivity.short_title}</strong></div>
              <button type="button" className="icon-btn" onClick={() => closeSurface(true)} aria-label="Close help"><X size={17} /></button>
            </header>
            {renderHelpPanel()}
          </aside>
        </>
      )}

      {/* Session options modal */}
      {surface === 'options' && (
        <HmModal title="Session options" eyebrow="This attempt only" onClose={() => closeSurface(true)}>
          <p className="card-sub">Temporary choices apply to this attempt and never change your saved Settings, real exam dates or daily target.</p>
          <div className="hm-oneoff-timer">
            <strong><Timer size={14} /> Optional timer override</strong>
            {session?.timer?.started_at ? (
              <p className="card-sub">The timer rules are saved with this attempt and cannot be changed after the timer has started. {session.timer.enabled ? `Active rule: ${session.timer.formula || session.timer.source_label}` : 'This attempt is untimed.'}</p>
            ) : (
              <>
                <div className="hm-oneoff-row">
                  <label><span>Minutes (5–600)</span><input className="input input-sm" type="number" min={5} max={600} value={oneOffMinutes} onChange={(e) => setOneOffMinutes(Number(e.target.value) || 5)} /></label>
                  <label><span>Extra time %</span><input className="input input-sm" type="number" min={0} max={100} value={oneOffExtra} onChange={(e) => setOneOffExtra(Number(e.target.value) || 0)} /></label>
                  <div className="hm-oneoff-formula"><span className="eyebrow">Effective duration</span><strong>{Math.max(5, Math.min(600, Number(oneOffMinutes) || 60)) + Math.round(Math.max(5, Math.min(600, Number(oneOffMinutes) || 60)) * Math.max(0, Math.min(100, Number(oneOffExtra) || 0)) / 100)} min</strong><small>{Math.max(5, Math.min(600, Number(oneOffMinutes) || 60))} min + {Math.max(0, Math.min(100, Number(oneOffExtra) || 0))}% extra time</small></div>
                </div>
                <div className="hm-oneoff-actions">
                  <button type="button" className="btn btn-primary btn-sm" onClick={applyOneOffTimer}><Timer size={13} /> Use timer for this attempt</button>
                  {session?.timer?.enabled && <button type="button" className="btn btn-secondary btn-sm" onClick={disableTimerForAttempt}>Turn timer off for this attempt</button>}
                </div>
                <p className="card-sub">Default timer setting: {prefs?.exam_practice.timer_enabled ? `on (${effectiveTimerFor(prefs, null).formula})` : 'off — untimed'}. Reminders only; at zero work stays editable and is never auto-submitted.</p>
              </>
            )}
          </div>
          <div className="hm-modal-actions"><button type="button" className="btn btn-secondary" onClick={() => closeSurface(true)}>Close</button></div>
        </HmModal>
      )}

      {/* Sources modal */}
      {surface === 'sources' && lesson && (
        <HmModal title="Evidence behind this lesson" eyebrow="Sources" onClose={() => closeSurface(true)}>
          <div className="hm-source-status"><strong>{lesson.source_status?.note}</strong></div>
          <p className="card-sub">Document identity and version are stored with the lesson. Annotations never modify the original file.</p>
          <div className="hm-source-list">
            {(lesson.source_docs || []).map((d, i) => (
              <div key={i} className={cls('hm-source-row', !d.available && 'unavailable')}>
                <div className="hm-source-role"><span className="eyebrow">{d.role.replace(/_/g, ' ')}</span><strong>{d.name}</strong><span className="card-sub">{d.pages ? `${d.pages} pages · ` : ''}{d.status === 'exact' ? 'Matched exact' : d.status === 'cross_series' ? 'Cross-series advice (not this series)' : d.status === 'generated' ? 'Atlas generated' : d.status === 'missing' ? 'Not available' : d.status}{d.sha256 ? ` · sha256 ${String(d.sha256).slice(0, 12)}…` : ''}</span></div>
                <div className="hm-source-actions">
                  {d.available && d.library_url && <a className="btn btn-secondary btn-sm" href={d.library_url}><ExternalLinkIcon /> Library</a>}
                  {d.available && d.download_url && <a className="btn btn-secondary btn-sm" href={d.download_url}><Download size={13} /> PDF</a>}
                  {!d.available && <span className="badge outline">Not in this profile</span>}
                </div>
                {(d.note || d.missing_note || d.identity_note) && <p className="card-sub hm-source-note">{d.missing_note || d.identity_note || d.note}</p>}
              </div>
            ))}
          </div>
          {lesson.planning_note_correction && <div className="hm-callout tip"><strong>Fact correction from the original paper</strong><p>{lesson.planning_note_correction}</p></div>}
          {lesson.official_document_notes?.note && <div className="hm-callout warn"><ShieldAlert size={14} /><div><strong>Evidence boundary</strong><p>{lesson.official_document_notes.note}</p></div></div>}
          <div className="hm-source-boundary"><Info size={14} /><span>Official examiner marks belong only to the original paper examples. Atlas practice checks and estimates never change recorded grades.</span></div>
        </HmModal>
      )}

      {/* Offline download modal */}
      {surface === 'download' && lesson && (
        <HmModal title={lessonDownloaded ? 'Lesson pack installed on this device' : 'Download this lesson for offline study'} eyebrow="Offline & sync" onClose={() => { if (!downloading) closeSurface(true) }} closeDisabled={downloading}>
          <p className="card-sub">Everything needed to study without the Mac or internet is stored locally on this device.</p>
          <div className="hm-download-summary">
            <div><span className="eyebrow">Lesson</span><strong>{lesson.title}</strong><span className="card-sub">{lesson.paper_code} · version {lesson.lesson_version}</span></div>
            <div><span className="eyebrow">Quality</span><strong>{prefs?.offline.download_quality === 'compact' ? 'Compact' : 'Full'}</strong><span className="card-sub">Change in Settings → Offline & sync</span></div>
            <div><span className="eyebrow">Status</span><strong>{downloaded ? 'Ready offline' : downloading ? 'Downloading…' : 'Not downloaded'}</strong><span className="card-sub">{downloadMeta?.size_bytes ? `${(downloadMeta.size_bytes / 1024 / 1024).toFixed(1)} MB of PDFs` : 'PDFs + teaching + checks + Python runtime'}</span></div>
          </div>
          <details className="hm-download-contents"><summary>The pack includes</summary><ul>
            <li>Source PDFs from this Library profile (where available) and exact/cross-series evidence labels.</li>
            <li>Atlas teaching highlights, reviewed explanations, worked answers, diagrams, checks, examiner feedback and common mistakes.</li>
            <li>Interactive flowchart, pseudocode trace lab, test plan, evaluation/PID/checkpoint/email builders and the Gantt workspace.</li>
            <li>Offline Python execution via Pyodide WebAssembly, plus the Atlas app shell so it reopens with the server unreachable.</li>
            <li>Local storage for your annotations, drafts, attempts and progress; queued changes sync automatically when connectivity returns.</li>
          </ul></details>
          {downloadProgress && (
            <div className="hm-download-progress">
              <div className="hm-download-progress-top"><span>{downloadProgress.step}</span><strong>{downloadProgress.pct}%</strong></div>
              <div className="hm-progress"><span style={{ width: `${downloadProgress.pct}%` }} /></div>
            </div>
          )}
          <div className="hm-download-note"><Info size={14} /><span>A half-downloaded lesson is never marked ready. Removing a pack with unsynced edits asks for confirmation. Provider secrets are never included.</span></div>
          <div className="hm-download-actions">
            {!lessonDownloaded ? <button type="button" className="btn btn-primary" onClick={handleDownload} disabled={downloading || !serverReachable}>{downloading ? <Loader2 size={15} className="spin" /> : <Download size={15} />} {downloading ? 'Downloading…' : serverReachable ? 'Download lesson pack' : 'Reconnect to download'}</button> : <button type="button" className="btn btn-primary" onClick={() => { closeSurface(false); changeMode('exam'); changeScope('focused') }}><BookOpen size={15} /> Practise offline</button>}
            {lessonDownloaded && <button type="button" className="btn btn-secondary" onClick={handleRemoveDownload} disabled={downloading}><Trash2 size={14} /> Remove download</button>}
            <button type="button" className="btn btn-secondary" onClick={() => closeSurface(true)} disabled={downloading}>Close</button>
          </div>
        </HmModal>
      )}

      {/* Conflicts modal */}
      {surface === 'conflicts' && (
        <HmModal title="Both versions are preserved" eyebrow="Conflict review" onClose={() => closeSurface(true)}>
          <p className="card-sub">Atlas never overwrites conflicting edits silently. Choose which version to keep, or keep both as separate attempts.</p>
          {!conflicts.length ? <p className="card-sub">No unresolved conflicts. {pendingCount > 0 ? `${pendingCount} edit(s) are waiting to sync.` : 'Everything is in sync.'}</p> : conflicts.map((c, i) => {
            const local = c.local_payload?.state?.answers ? c.local_payload.state : (c.local_payload || {})
            const server = c.server_payload?.state?.answers ? c.server_payload.state : (c.server_payload?.state || c.server_payload || {})
            return (
              <div key={c.id || i} className="hm-conflict-card">
                <div className="hm-conflict-head"><strong>Conflict on session {c.session_id}</strong><span className="badge orange">From {c.device_id || 'another device'} · {c.created_at ? new Date(c.created_at).toLocaleString() : ''}</span></div>
                <div className="hm-conflict-versions">
                  <div><span className="eyebrow">This device (local edits)</span><strong>{Object.keys(local.answers || local).length} answer(s)</strong><pre>{JSON.stringify(local.answers || local, null, 2).slice(0, 500)}</pre></div>
                  <div><span className="eyebrow">Atlas server (other device)</span><strong>Version {c.server_payload?.version || c.server_version || '—'} · {c.server_payload?.device_id || 'server'}</strong><pre>{JSON.stringify(server.answers || server, null, 2).slice(0, 500)}</pre></div>
                </div>
                <div className="hm-conflict-actions">
                  <button type="button" className="btn btn-secondary btn-sm" disabled={!serverReachable || syncBusy} onClick={() => resolveConflict(c, 'keep_server')}>Keep server version</button>
                  <button type="button" className="btn btn-secondary btn-sm" disabled={!serverReachable || syncBusy} onClick={() => resolveConflict(c, 'keep_local')}>Keep this device’s version</button>
                  <button type="button" className="btn btn-primary btn-sm" disabled={!serverReachable || syncBusy} onClick={() => resolveConflict(c, 'keep_both')}>Keep both versions</button>
                </div>
              </div>
            )
          })}
          {!serverReachable && <div className="hm-callout warn"><AlertTriangle size={14} /><div><strong>Offline:</strong> conflicts are preserved locally. Reconnect to Atlas and press Sync to resolve them.</div></div>}
        </HmModal>
      )}

      {/* Confirm submission modal */}
      {surface === 'confirm' && (
        <HmModal title="Submit this attempt?" eyebrow="Review" onClose={() => closeSurface(true)}>
          <p>Submit this <strong>{effectiveMode === 'exam' ? 'Exam' : 'Guided'}</strong> attempt for review? Your original submission is preserved; later corrections are kept separate.</p>
          <p className="card-sub">{effectiveMode === 'exam' ? 'After submission, coaching, worked answers, examiner comparisons and revision exports unlock. Recorded grades never change.' : 'You can keep working on corrections after review; the original submission stays intact.'}</p>
          <div className="hm-modal-actions">
            <button type="button" className="btn btn-secondary" onClick={() => closeSurface(true)} disabled={submitting}>Cancel</button>
            <button type="button" className="btn btn-primary" onClick={() => submitAttempt(true)} disabled={submitting}>{submitting ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />} Submit for review</button>
          </div>
        </HmModal>
      )}
    </div>
  )
}

function HmModal({ title, eyebrow, onClose, children, closeDisabled = false }: { title: string; eyebrow?: string; onClose: () => void; children: React.ReactNode; closeDisabled?: boolean }) {
  return (
    <div className="hm-modal-backdrop" role="presentation" onClick={(e) => { if (e.target === e.currentTarget && !closeDisabled) onClose() }} onPointerDown={(e) => { if (e.target === e.currentTarget) e.preventDefault() }}>
      <div className="hm-modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="hm-modal-head">
          <div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h2>{title}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} disabled={closeDisabled} aria-label={`Close ${title}`}><X size={17} /></button>
        </div>
        <div className="hm-modal-body">{children}</div>
      </div>
    </div>
  )
}

function ExternalLinkIcon() {
  return <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" /><polyline points="15 3 21 3 21 9" /><line x1="10" y1="14" x2="21" y2="3" /></svg>
}
