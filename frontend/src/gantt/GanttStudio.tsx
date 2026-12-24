import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle, ArrowDownToLine, ArrowLeft, ArrowUpToLine, BarChart3, Calendar, Check, ChevronDown, ChevronLeft, ChevronRight,
  CircleDollarSign, ClipboardList, Clock, Copy, Download, FileSpreadsheet, FileText, Filter, Flag, FolderOpen,
  GanttChartSquare, Grid3X3, HardDriveDownload, Indent, Info, Link2, ListTree, Maximize2, Minimize2, Minus, Pause, Play, Plus,
  Printer, Redo2, RefreshCw, RotateCcw, Rows3, Save, Settings2, ShieldAlert, Table2, Trash2, Unlink, Undo2, Users, X,
} from 'lucide-react'
import { useToast } from '../components/toast'
import { usePreferences } from '../preferences'
import { cls } from '../utils'
import {
  addWorkingDays, assignResourceToTask, budgetAlternatives, calendarOf, computeProject, countWorkingDays, daysBetween,
  fmtDate, humanDate, money, moveTask, parseDate, shiftWorking, type BudgetAlternative, type ComputedProject,
  type ComputedResource, type ComputedTask, type GanttProject, type GanttResource, type GanttTask,
} from './ganttEngine'
import { buildWatchProject, watchStage, watchViewForStage } from './watchProject'
import './gantt.css'

export interface GanttStudioProps {
  initialProject: GanttProject
  mode?: 'standalone' | 'practice' | 'exam' | 'watch'
  embedded?: boolean
  lessonId?: string
  onChange?: (project: GanttProject, computed: ComputedProject) => void
  onExport?: (kind: 'gantt' | 'resources' | 'cost' | 'xml') => void
  backHref?: string
  backLabel?: string
  onSubmitRequest?: () => void
  watchSteps?: { title: string; goal?: string; depth?: Record<string, string>; prediction?: { prompt: string; answer: string; explanation: string }; evidence?: { page?: any; quote?: string; explanation?: string }; why?: string; frame?: { tool_state?: any; [key: string]: any } }[]
}

type RibbonTab = 'file' | 'task' | 'resource' | 'report' | 'project' | 'view' | 'format'
type ViewMode = 'gantt' | 'resources' | 'reports'
type PrintKind = 'gantt' | 'resources' | 'cost'
type MobilePane = 'sheet' | 'chart' | 'details'
interface ActiveCell { taskId: string; col: string }
interface EditCell { taskId: string; col: string; value: string }
interface PendingEdit { project: GanttProject; computed: ComputedProject; label: string }

const RIBBON_TABS: { id: RibbonTab; label: string }[] = [
  { id: 'file', label: 'File' }, { id: 'task', label: 'Task' }, { id: 'resource', label: 'Resource' },
  { id: 'report', label: 'Report' }, { id: 'project', label: 'Project' }, { id: 'view', label: 'View' }, { id: 'format', label: 'Format' },
]
const ALL_COLUMNS: { id: string; label: string; width: number }[] = [
  { id: 'row', label: '', width: 34 },
  { id: 'indicator', label: 'i', width: 26 },
  { id: 'mode', label: 'Task Mode', width: 72 },
  { id: 'name', label: 'Task Name', width: 232 },
  { id: 'duration', label: 'Duration', width: 68 },
  { id: 'start', label: 'Start', width: 92 },
  { id: 'finish', label: 'Finish', width: 92 },
  { id: 'predecessors', label: 'Predecessors', width: 96 },
  { id: 'resources', label: 'Resource Names', width: 132 },
  { id: 'work', label: 'Work', width: 72 },
  { id: 'cost', label: 'Cost', width: 88 },
]

function clone<T>(v: T): T { return JSON.parse(JSON.stringify(v)) }
function uid(prefix: string): string { return `${prefix}-${Math.random().toString(36).slice(2, 9)}` }

function parsePredText(text: string, tasks: ComputedTask[], selfId: string): { id: string; type: 'FS' | 'SS' | 'FF' | 'SF'; lag: number }[] {
  const out: { id: string; type: 'FS' | 'SS' | 'FF' | 'SF'; lag: number }[] = []
  for (const part of text.split(/[;,]/).map(s => s.trim()).filter(Boolean)) {
    const m = part.match(/^(\d+|[a-z0-9-]+)\s*(FS|SS|FF|SF)?\s*([+-]\s*\d+)?$/i)
    if (!m) throw new Error(`Cannot read predecessor “${part}”. Use a row number or task id, optional FS/SS/FF/SF and lag, e.g. 3FS+1.`)
    const rawId = m[1]
    let id = rawId
    if (/^\d+$/.test(rawId)) {
      const rowTask = tasks[Number(rawId) - 1]
      if (!rowTask) throw new Error(`No task in row ${rawId}.`)
      id = rowTask.id
    } else if (!tasks.some(t => t.id === rawId)) {
      throw new Error(`Unknown predecessor “${rawId}”.`)
    }
    if (id === selfId) throw new Error('A task cannot be its own predecessor.')
    out.push({ id, type: (m[2] || 'FS').toUpperCase() as any, lag: m[3] ? Number(m[3].replace(/\s/g, '')) : 0 })
  }
  return out
}

function predText(task: ComputedTask, allTasks: ComputedTask[]): string {
  return (task.predecessors || []).map(p => {
    const idx = allTasks.findIndex(t => t.id === p.id)
    const label = idx >= 0 ? String(idx + 1) : p.id
    return `${label}${p.type !== 'FS' ? p.type : ''}${p.lag ? (p.lag > 0 ? `+${p.lag}` : p.lag) : ''}`
  }).join(', ')
}

function parseNumberList(s: string, fallback: number[]): number[] {
  const nums = s.split(',').map(x => Number(x.trim())).filter(n => Number.isFinite(n) && n >= 1 && n <= 120)
  return nums.length ? nums : fallback
}

export default function GanttStudio({
  initialProject, mode = 'standalone', embedded = false, lessonId = '', onChange, onExport, backHref = '/', backLabel = 'Back to Atlas', onSubmitRequest, watchSteps,
}: GanttStudioProps) {
  const navigate = useNavigate()
  const { toast } = useToast()
  const { prefs } = usePreferences()
  const ganttPrefs = prefs?.gantt
  const [project, setProject] = useState<GanttProject>(() => clone(initialProject))
  const [undoStack, setUndoStack] = useState<{ label: string; project: GanttProject }[]>([])
  const [redoStack, setRedoStack] = useState<{ label: string; project: GanttProject }[]>([])
  const [ribbonTab, setRibbonTab] = useState<RibbonTab>('task')
  const [ribbonCollapsed, setRibbonCollapsed] = useState(!!ganttPrefs?.ribbon_collapsed)
  const [view, setView] = useState<ViewMode>('gantt')
  const [mobilePane, setMobilePane] = useState<MobilePane>('sheet')
  const [selectedId, setSelectedId] = useState<string>(() => initialProject.tasks[0]?.id || '')
  const [selectedIds, setSelectedIds] = useState<string[]>(() => initialProject.tasks[0]?.id ? [initialProject.tasks[0].id] : [])
  const [activeCell, setActiveCell] = useState<ActiveCell | null>(null)
  const [editing, setEditing] = useState<EditCell | null>(null)
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set())
  const [splitPct, setSplitPct] = useState(48)
  const [rowHeight, setRowHeight] = useState(ganttPrefs?.row_density === 'comfortable' ? 32 : 25)
  const [editorFont, setEditorFont] = useState(ganttPrefs?.editor_font_size || 12)
  const [timescale, setTimescale] = useState<'weeks_days' | 'months_weeks'>(ganttPrefs?.timescale || 'weeks_days')
  const [dayWidth, setDayWidth] = useState(timescale === 'months_weeks' ? 12 : 22)
  const [criticalOn, setCriticalOn] = useState(false)
  const [visibleCols, setVisibleCols] = useState<string[]>(ganttPrefs?.visible_columns?.length ? ganttPrefs.visible_columns : ['mode', 'name', 'duration', 'start', 'finish', 'predecessors', 'resources', 'cost'])
  const [budgetDialog, setBudgetDialog] = useState<{ pending: PendingEdit | null; baseComputed: ComputedProject; alternatives: BudgetAlternative[] } | null>(null)
  const [taskInfoOpen, setTaskInfoOpen] = useState(false)
  const [taskInfoTab, setTaskInfoTab] = useState<'general' | 'predecessors' | 'resources' | 'notes'>('general')
  const [printPreview, setPrintPreview] = useState<PrintKind | null>(null)
  const [reportKey, setReportKey] = useState<'overview' | 'cost' | 'resource' | 'critical'>('overview')
  const [importBusy, setImportBusy] = useState(false)
  const [exportBusy, setExportBusy] = useState('')
  const [importNote, setImportNote] = useState('')
  const [projectInfoOpen, setProjectInfoOpen] = useState(false)
  const [costItemOpen, setCostItemOpen] = useState(false)
  const [newCost, setNewCost] = useState({ name: '', amount: '', task_id: '' })
  const [fullscreen, setFullscreen] = useState(false)
  const [mobileRibbonSelect, setMobileRibbonSelect] = useState<RibbonTab>('task')
  const [budgetLimitDraft, setBudgetLimitDraft] = useState(String(initialProject.budget || 0))
  const [watchIdx, setWatchIdx] = useState(0)
  const [watchPlaying, setWatchPlaying] = useState(false)
  const [watchReplayKey, setWatchReplayKey] = useState(0)
  const [watchWhy, setWatchWhy] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const chartScrollRef = useRef<HTMLDivElement>(null)
  const sheetScrollRef = useRef<HTMLDivElement>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const dragRef = useRef<{ taskId: string; startX: number; moved: boolean } | null>(null)

  const watchDisplayProject = useMemo(
    () => (mode === 'watch' && watchSteps?.length ? buildWatchProject(initialProject, watchIdx, watchSteps) : null),
    [mode, initialProject, watchSteps, watchIdx],
  )
  const displayProject = watchDisplayProject || project
  const computed = useMemo(() => computeProject(displayProject), [displayProject])
  const taskById = useMemo(() => new Map(computed.tasks.map(t => [t.id, t])), [computed])
  const selectedTask = selectedId ? taskById.get(selectedId) || null : null
  const resourceById = useMemo(() => new Map(computed.resources.map(r => [r.id, r])), [computed])
  const guardEnabled = mode !== 'exam' && (ganttPrefs?.stay_under_budget ?? true)

  useEffect(() => {
    setBudgetLimitDraft(String(project.budget ?? 0))
  }, [project.budget])

  useEffect(() => {
    if (mode === 'watch') return
    onChange?.(project, computed)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project])

  useEffect(() => {
    const onFs = () => setFullscreen(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange', onFs)
    return () => document.removeEventListener('fullscreenchange', onFs)
  }, [])

  // Watch mode builds the schedule from a blank chart, stage by stage
  // (brief → calendar → first task → function points → resource → duration → cost → dependency → full plan).
  const applyWatchStep = useCallback((idx: number) => {
    const { stage, ts } = watchStage(watchSteps as any[], idx)
    const viewPlan = watchViewForStage(stage)
    const tasks = computed.tasks
    const wanted = String(ts.task_id || '')
    const pick = wanted && tasks.some(t => t.id === wanted) ? wanted : (tasks[0]?.id || '')
    if (pick) { setSelectedId(pick); setSelectedIds([pick]) } else { setSelectedId(''); setSelectedIds([]) }
    setView(viewPlan.view)
    setMobilePane(viewPlan.pane)
    if (viewPlan.reportKey) setReportKey(viewPlan.reportKey)
    if (viewPlan.ribbon) setRibbonTab(viewPlan.ribbon)
    setCriticalOn(Boolean(viewPlan.critical))
    if (viewPlan.view === 'gantt' && viewPlan.pane === 'sheet' && pick) {
      setActiveCell({ taskId: pick, col: 'name' })
    } else {
      setActiveCell(null)
    }
  }, [computed, watchSteps])

  useEffect(() => {
    if (mode !== 'watch' || !watchSteps?.length) return
    applyWatchStep(watchIdx)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [watchIdx, mode, watchSteps?.length, watchReplayKey, computed])

  useEffect(() => {
    if (mode !== 'watch' || !watchSteps?.length || !watchPlaying) return
    if (watchIdx >= watchSteps.length - 1) { setWatchPlaying(false); return }
    const delay = Math.max(600, ((prefs?.holdmyhand?.manual_stepping ? 2400 : 1800) / (prefs?.holdmyhand?.demo_speed || 1)))
    const t = window.setTimeout(() => setWatchIdx(i => Math.min(watchSteps.length - 1, i + 1)), delay)
    return () => window.clearTimeout(t)
  }, [mode, watchSteps?.length, watchPlaying, watchIdx, prefs?.holdmyhand?.demo_speed, prefs?.holdmyhand?.manual_stepping, watchReplayKey])

  // Dialogs close on Escape without applying unconfirmed edits.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      if (budgetDialog) { e.preventDefault(); setBudgetDialog(null) }
      else if (taskInfoOpen) { e.preventDefault(); setTaskInfoOpen(false) }
      else if (projectInfoOpen) { e.preventDefault(); setProjectInfoOpen(false) }
      else if (printPreview) { e.preventDefault(); setPrintPreview(null) }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [budgetDialog, taskInfoOpen, projectInfoOpen, printPreview])

  const notify = (message: string, tone: 'info' | 'error' = 'info') => toast(message, tone)

  const commitProject = useCallback((next: GanttProject, label: string, opts: { override?: boolean } = {}): boolean => {
    let nextComputed: ComputedProject
    try {
      nextComputed = computeProject(next)
    } catch (e: any) {
      notify(e?.message || 'Scheduling error — change reverted', 'error')
      return false
    }
    const current = computed
    const overNow = nextComputed.summary.over_budget
    const newlyWorse = overNow && (nextComputed.summary.total_cost > current.summary.total_cost + 0.005 || !current.summary.over_budget)
    if (guardEnabled && overNow && newlyWorse && !opts.override) {
      const alts = budgetAlternatives(next, nextComputed)
      setBudgetDialog({ pending: { project: next, computed: nextComputed, label }, baseComputed: current, alternatives: alts })
      return false
    }
    setUndoStack(prev => [...prev.slice(-39), { label, project: clone(project) }])
    setRedoStack([])
    setProject(next)
    return true
  }, [computed, guardEnabled, notify, project])

  const undo = useCallback(() => {
    setUndoStack(prev => {
      if (!prev.length) return prev
      const last = prev[prev.length - 1]
      setRedoStack(r => [...r, { label: last.label, project: clone(project) }])
      setProject(last.project)
      notify(`Undid: ${last.label}`)
      return prev.slice(0, -1)
    })
  }, [notify, project])

  const redo = useCallback(() => {
    setRedoStack(prev => {
      if (!prev.length) return prev
      const last = prev[prev.length - 1]
      setUndoStack(u => [...u, { label: last.label, project: clone(project) }])
      setProject(last.project)
      notify(`Redid: ${last.label}`)
      return prev.slice(0, -1)
    })
  }, [notify, project])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      const inField = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT'
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z' && !inField) {
        e.preventDefault(); if (e.shiftKey) redo(); else undo()
      } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'y' && !inField) {
        e.preventDefault(); redo()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [undo, redo])

  const updateTask = (taskId: string, updater: (t: GanttTask) => void, label: string, opts: { override?: boolean } = {}) => {
    const next = clone(project)
    const t = next.tasks.find(x => x.id === taskId)
    if (!t) return
    updater(t)
    commitProject(next, label, opts)
  }

  const visibleTasks = useMemo(() => {
    const hidden = new Set<string>()
    for (const t of computed.tasks) {
      const parent = t.parent_id || ''
      if (parent && (collapsed.has(parent) || hidden.has(parent))) hidden.add(t.id)
    }
    return computed.tasks.filter(t => !hidden.has(t.id))
  }, [computed.tasks, collapsed])

  const rowIndexById = useMemo(() => new Map(visibleTasks.map((t, i) => [t.id, i])), [visibleTasks])

  // Timeline bounds.
  const timeline = useMemo(() => {
    const cal = calendarOf(project)
    const starts = computed.tasks.map(t => parseDate(t.start))
    const finishes = computed.tasks.map(t => parseDate(t.finish))
    let start = parseDate(computed.start_date)
    if (starts.length) start = new Date(Math.min(start.getTime(), ...starts.map(d => d.getTime())))
    // start at week start (Monday) for a clean timescale
    const startWd = (start.getUTCDay() + 6) % 7
    start = new Date(start.getTime() - startWd * 86400000)
    let end = finishes.length ? new Date(Math.max(...finishes.map(d => d.getTime()))) : new Date(start.getTime() + 28 * 86400000)
    if (computed.deadline) end = new Date(Math.max(end.getTime(), parseDate(computed.deadline).getTime()))
    end = new Date(end.getTime() + 10 * 86400000)
    const totalDays = Math.max(14, daysBetween(start, end) + 1)
    const days: { date: Date; iso: string; working: boolean; weekend: boolean; month: string; dayLabel: string; weekLabel: string; monthKey: string }[] = []
    for (let i = 0; i < totalDays; i++) {
      const d = new Date(start.getTime() + i * 86400000)
      const iso = fmtDate(d)
      const wd = (d.getUTCDay() + 6) % 7
      const working = cal.workdays.has(wd) && !cal.holidays.has(iso)
      days.push({
        date: d, iso, working, weekend: !cal.workdays.has(wd),
        month: d.toLocaleDateString('en-GB', { timeZone: 'UTC', month: 'long', year: 'numeric' }),
        monthKey: `${d.getUTCFullYear()}-${d.getUTCMonth()}`,
        dayLabel: String(d.getUTCDate()),
        weekLabel: `W/C ${d.getUTCDate()} ${d.toLocaleDateString('en-GB', { timeZone: 'UTC', month: 'short' })}`,
      })
    }
    const months: { key: string; label: string; span: number }[] = []
    for (const d of days) {
      const last = months[months.length - 1]
      if (last && last.key === d.monthKey) last.span++
      else months.push({ key: d.monthKey, label: d.month, span: 1 })
    }
    return { start, end, days, months, totalDays, width: totalDays * dayWidth, cal }
  }, [computed.start_date, computed.deadline, computed.tasks, project, dayWidth])

  const xOfDate = (iso: string) => daysBetween(timeline.start, parseDate(iso)) * dayWidth
  const widthOfRange = (start: string, finish: string) => Math.max(dayWidth, (daysBetween(parseDate(start), parseDate(finish)) + 1) * dayWidth)
  const todayIso = fmtDate(new Date())

  const visibleColumns = useMemo(() => ALL_COLUMNS.filter(c => c.id === 'row' || c.id === 'indicator' || visibleCols.includes(c.id) || (c.id === 'name')), [visibleCols])
  const sheetWidth = useMemo(() => visibleColumns.reduce((s, c) => s + c.width, 0), [visibleColumns])
  const gridTemplate = useMemo(() => visibleColumns.map(c => c.id === 'name' ? `minmax(160px, 1fr)` : `${c.width}px`).join(' '), [visibleColumns])

  const startEdit = (task: ComputedTask, col: string) => {
    if (col === 'mode') { toggleMode(task); return }
    if (col === 'finish' || col === 'cost' || col === 'work' || col === 'indicator' || col === 'row') return
    let value = ''
    if (col === 'name') value = task.name
    else if (col === 'duration') value = String(task.duration_days)
    else if (col === 'start') value = task.start
    else if (col === 'predecessors') value = predText(task, computed.tasks)
    else if (col === 'resources') value = task.assignments[0]?.resource_id || ''
    setEditing({ taskId: task.id, col, value })
  }

  const toggleMode = (task: ComputedTask) => {
    updateTask(task.id, t => {
      if (t.manual) { t.manual = false; delete t.start }
      else { t.manual = true; t.start = task.start }
    }, `${task.manual ? 'Auto schedule' : 'Manually schedule'} ${task.name}`)
  }

  const commitEdit = (move?: 'down' | 'right') => {
    if (!editing) return
    const { taskId, col, value } = editing
    const task = taskById.get(taskId)
    if (!task) { setEditing(null); return }
    let next = clone(project)
    let t = next.tasks.find(x => x.id === taskId)!
    let changed = true
    let label = `Edit ${col}`
    try {
      if (col === 'name') {
        const v = value.trim()
        if (!v) throw new Error('Task name cannot be blank.')
        t.name = v; label = `Rename task to “${v}”`
      } else if (col === 'duration') {
        const n = Math.round(Number(value))
        if (!Number.isFinite(n) || n < 0) throw new Error('Duration must be a whole number of working days (0 for a milestone).')
        if (task.milestone && n !== 0) throw new Error('Milestone duration is 0 days.')
        t.duration_days = n
        if (n > 0) {
          const hours = n * timeline.cal.hoursPerDay
          t.work_hours = hours
          if (t.assignments?.length) {
            const oldTotal = t.assignments.reduce((s, a) => s + Number(a.hours || 0), 0) || hours
            t.assignments = t.assignments.map(a => ({ ...a, hours: Math.round((Number(a.hours || 0) / oldTotal) * hours * 100) / 100 }))
          }
        }
        label = `Set ${task.name} duration to ${n} day(s)`
      } else if (col === 'start') {
        const d = value.trim()
        if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) throw new Error('Use a date in YYYY-MM-DD format.')
        parseDate(d)
        t.manual = true; t.start = d
        label = `Move ${task.name} start to ${d}`
      } else if (col === 'predecessors') {
        t.predecessors = parsePredText(value, computed.tasks, taskId)
        label = `Update predecessors for ${task.name}`
      } else if (col === 'resources') {
        const rid = value.trim()
        if (rid) {
          next = assignResourceToTask(next, taskId, rid)
          t = next.tasks.find(x => x.id === taskId)!
        } else {
          t.assignments = []; delete t.resource_ids; delete t.resource_id
        }
        label = rid ? `Assign ${next.resources.find(r => r.id === rid)?.name || rid} to ${task.name}` : `Unassign ${task.name}`
      } else {
        changed = false
      }
    } catch (e: any) {
      notify(e?.message || 'Could not apply edit', 'error')
      setEditing(null)
      return
    }
    setEditing(null)
    if (changed) {
      if (!commitProject(next, label)) return
    }
    if (move && activeCell) {
      const colOrder = visibleColumns.map(c => c.id).filter(id => ['name', 'duration', 'start', 'finish', 'predecessors', 'resources'].includes(id))
      const rowIdx = visibleTasks.findIndex(x => x.id === taskId)
      if (move === 'down') {
        const nt = visibleTasks[Math.min(visibleTasks.length - 1, rowIdx + 1)]
        if (nt) { setSelectedId(nt.id); setSelectedIds([nt.id]); setActiveCell({ taskId: nt.id, col }) }
      } else {
        const ci = colOrder.indexOf(col)
        const nc = colOrder[Math.min(colOrder.length - 1, ci + 1)]
        if (nc) setActiveCell({ taskId, col: nc })
      }
    }
  }

  const selectRow = (taskId: string, e?: React.MouseEvent) => {
    if (e && (e.metaKey || e.ctrlKey)) {
      setSelectedIds(prev => prev.includes(taskId) ? prev.filter(x => x !== taskId) : [...prev, taskId])
      setSelectedId(taskId)
    } else if (e && e.shiftKey && selectedId) {
      const a = visibleTasks.findIndex(t => t.id === selectedId)
      const b = visibleTasks.findIndex(t => t.id === taskId)
      const range = visibleTasks.slice(Math.min(a, b), Math.max(a, b) + 1).map(t => t.id)
      setSelectedIds(range); setSelectedId(taskId)
    } else {
      setSelectedIds([taskId]); setSelectedId(taskId)
    }
  }

  const onGridKeyDown = (e: React.KeyboardEvent) => {
    if (editing) return
    if (!activeCell) {
      if (selectedTask) setActiveCell({ taskId: selectedTask.id, col: 'name' })
      return
    }
    const rowIdx = visibleTasks.findIndex(t => t.id === activeCell.taskId)
    const colOrder = visibleColumns.map(c => c.id).filter(id => !['row', 'indicator'].includes(id))
    const colIdx = colOrder.indexOf(activeCell.col)
    if (e.key === 'ArrowDown') {
      e.preventDefault(); const nt = visibleTasks[Math.min(visibleTasks.length - 1, rowIdx + 1)]; if (nt) { setActiveCell({ taskId: nt.id, col: activeCell.col }); setSelectedId(nt.id); setSelectedIds([nt.id]) }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault(); const nt = visibleTasks[Math.max(0, rowIdx - 1)]; if (nt) { setActiveCell({ taskId: nt.id, col: activeCell.col }); setSelectedId(nt.id); setSelectedIds([nt.id]) }
    } else if (e.key === 'ArrowRight' || (e.key === 'Tab' && !e.shiftKey)) {
      e.preventDefault(); const nc = colOrder[Math.min(colOrder.length - 1, colIdx + 1)]; if (nc) setActiveCell({ taskId: activeCell.taskId, col: nc })
    } else if (e.key === 'ArrowLeft' || (e.key === 'Tab' && e.shiftKey)) {
      e.preventDefault(); const nc = colOrder[Math.max(0, colIdx - 1)]; if (nc) setActiveCell({ taskId: activeCell.taskId, col: nc })
    } else if (e.key === 'Enter' || e.key === 'F2') {
      e.preventDefault(); const t = taskById.get(activeCell.taskId); if (t) startEdit(t, activeCell.col)
    } else if (e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) {
      const t = taskById.get(activeCell.taskId)
      if (t && ['name', 'duration', 'start', 'predecessors', 'resources'].includes(activeCell.col)) {
        e.preventDefault()
        if (activeCell.col === 'resources') { startEdit(t, activeCell.col) }
        else { setEditing({ taskId: t.id, col: activeCell.col, value: e.key }) }
      }
    }
  }

  const onGridPaste = (e: React.ClipboardEvent) => {
    if (editing || !activeCell) return
    const text = e.clipboardData.getData('text/plain')
    if (!text) return
    e.preventDefault()
    const startRow = visibleTasks.findIndex(t => t.id === activeCell.taskId)
    if (startRow < 0) return
    const editableCols = visibleColumns.map(c => c.id).filter(id => ['name', 'duration', 'start', 'predecessors'].includes(id))
    const startCol = editableCols.indexOf(activeCell.col)
    if (startCol < 0) return
    const rows = text.replace(/\r/g, '').split('\n').filter((r, i, arr) => !(i === arr.length - 1 && r === ''))
    const next = clone(project)
    let applied = 0
    try {
      rows.forEach((line, ri) => {
        const target = visibleTasks[startRow + ri]
        if (!target) return
        const t = next.tasks.find(x => x.id === target.id)
        if (!t) return
        const cells = line.split('\t')
        cells.forEach((raw, ci) => {
          const col = editableCols[startCol + ci]
          if (!col) return
          const val = raw.trim()
          if (col === 'name' && val) { t.name = val; applied++ }
          else if (col === 'duration' && val !== '') { const n = Math.round(Number(val)); if (Number.isFinite(n) && n >= 0) { t.duration_days = n; t.work_hours = n > 0 ? n * timeline.cal.hoursPerDay : 0; applied++ } }
          else if (col === 'start' && /^\d{4}-\d{2}-\d{2}$/.test(val)) { t.manual = true; t.start = val; applied++ }
          else if (col === 'predecessors') { t.predecessors = parsePredText(val, computed.tasks, t.id); applied++ }
        })
      })
    } catch (err: any) { notify(err?.message || 'Paste failed', 'error'); return }
    if (!applied) return
    if (commitProject(next, `Paste ${applied} cell(s)`)) notify(`Pasted ${applied} value(s)`)
  }

  const addTask = () => {
    const next = clone(project)
    const id = uid('task')
    const idx = selectedId ? next.tasks.findIndex(t => t.id === selectedId) : next.tasks.length - 1
    const newTask: GanttTask = {
      id, name: `New task ${next.tasks.length + 1}`, duration_days: 1, work_hours: timeline.cal.hoursPerDay,
      predecessors: [], assignments: [], manual: false, notes: '',
    }
    next.tasks.splice(idx + 1, 0, newTask)
    if (commitProject(next, 'Add task')) {
      setSelectedId(id); setSelectedIds([id]); setActiveCell({ taskId: id, col: 'name' })
    }
  }

  const deleteTask = () => {
    if (!selectedId) return
    const next = clone(project)
    const ids = new Set(selectedIds.length ? selectedIds : [selectedId])
    next.tasks = next.tasks.filter(t => !ids.has(t.id)).map(t => ({
      ...t,
      predecessors: (t.predecessors || []).filter(p => !ids.has(typeof p === 'string' ? p : p.id)),
      parent_id: t.parent_id && ids.has(String(t.parent_id)) ? null : t.parent_id,
    }))
    if (commitProject(next, `Delete ${ids.size} task(s)`)) {
      const first = next.tasks[0]
      setSelectedId(first?.id || ''); setSelectedIds(first ? [first.id] : []); setActiveCell(null)
    }
  }

  const indentTask = () => {
    if (!selectedTask) return
    const idx = visibleTasks.findIndex(t => t.id === selectedTask.id)
    const prev = idx > 0 ? visibleTasks[idx - 1] : null
    if (!prev) { notify('Indent needs a task directly above to become the summary task.', 'error'); return }
    updateTask(selectedTask.id, t => { t.parent_id = prev.id }, `Indent ${selectedTask.name}`)
  }

  const outdentTask = () => {
    if (!selectedTask?.parent_id) return
    const parent = taskById.get(String(selectedTask.parent_id))
    updateTask(selectedTask.id, t => { t.parent_id = parent?.parent_id || null }, `Outdent ${selectedTask.name}`)
  }

  const linkSelected = () => {
    const ids = selectedIds.length > 1 ? selectedIds : selectedId ? [selectedId] : []
    if (ids.length < 2) { notify('Select two or more tasks (Cmd/Ctrl-click) to link them.', 'error'); return }
    const next = clone(project)
    for (let i = 1; i < ids.length; i++) {
      const t = next.tasks.find(x => x.id === ids[i])
      if (!t) continue
      const existing = (t.predecessors || []).filter(p => (typeof p === 'string' ? p : p.id) !== ids[i - 1])
      t.predecessors = [...existing, { id: ids[i - 1], type: 'FS', lag: 0 }]
    }
    if (commitProject(next, `Link ${ids.length} tasks`)) notify(`Linked ${ids.length} tasks (Finish-to-Start)`)
  }

  const unlinkSelected = () => {
    const ids = selectedIds.length ? selectedIds : selectedId ? [selectedId] : []
    if (!ids.length) return
    const next = clone(project)
    for (const t of next.tasks) {
      if (!ids.includes(t.id)) continue
      t.predecessors = []
    }
    if (commitProject(next, 'Unlink tasks')) notify('Removed predecessors from selected task(s)')
  }

  const moveSelectedBy = (delta: number) => {
    if (!selectedTask) return
    const cal = timeline.cal
    const newStart = fmtDate(shiftWorking(parseDate(selectedTask.start), delta, cal))
    const next = moveTask(project, selectedTask.id, newStart)
    commitProject(next, `Move ${selectedTask.name} ${delta > 0 ? 'later' : 'earlier'} by ${Math.abs(delta)} working day(s)`)
  }

  const toggleCritical = () => setCriticalOn(v => !v)

  const handleBarDragStart = (e: React.PointerEvent, task: ComputedTask) => {
    if (task.summary) return
    e.stopPropagation()
    selectRow(task.id)
    dragRef.current = { taskId: task.id, startX: e.clientX, moved: false }
    const target = e.currentTarget as HTMLElement
    target.setPointerCapture?.(e.pointerId)
  }
  const handleBarDragEnd = (e: React.PointerEvent) => {
    const drag = dragRef.current
    dragRef.current = null
    if (!drag) return
    const deltaPx = e.clientX - drag.startX
    const deltaDays = Math.round(deltaPx / dayWidth)
    if (deltaDays === 0) return
    const t = taskById.get(drag.taskId)
    if (!t) return
    const cal = timeline.cal
    const newStart = fmtDate(shiftWorking(parseDate(t.start), deltaDays, cal))
    const next = moveTask(project, t.id, newStart)
    commitProject(next, `Drag ${t.name} to ${newStart}`)
  }

  const assignResource = (taskId: string, resourceId: string) => {
    const t = taskById.get(taskId)
    if (!t) return
    if (!resourceId) {
      updateTask(taskId, x => { x.assignments = []; delete x.resource_ids; delete x.resource_id }, `Unassign ${t.name}`)
      return
    }
    const next = assignResourceToTask(project, taskId, resourceId)
    commitProject(next, `Assign ${resourceById.get(resourceId)?.name || resourceId} to ${t.name}`)
  }

  const updateResource = (rid: string, field: 'rate_per_hour' | 'available_hours_per_day' | 'max_units' | 'name' | 'role', value: any, label: string) => {
    const next = clone(project)
    const r = next.resources.find(x => x.id === rid)
    if (!r) return
    ;(r as any)[field] = value
    commitProject(next, label)
  }

  const addResource = () => {
    const next = clone(project)
    const id = uid('r')
    next.resources.push({ id, name: `New resource ${next.resources.length + 1}`, role: 'Team member', rate_per_hour: 25, max_units: 1, available_hours_per_day: 8 })
    commitProject(next, 'Add resource')
  }

  const removeResource = (rid: string) => {
    const next = clone(project)
    next.resources = next.resources.filter(r => r.id !== rid)
    next.tasks = next.tasks.map(t => ({
      ...t,
      assignments: (t.assignments || []).filter(a => a.resource_id !== rid),
      resource_ids: (t.resource_ids || []).filter(x => x !== rid),
      resource_id: t.resource_id === rid ? undefined : t.resource_id,
    }))
    commitProject(next, `Remove resource ${resourceById.get(rid)?.name || rid}`)
  }

  const setBudget = () => {
    const val = Number(budgetLimitDraft)
    if (!Number.isFinite(val) || val < 0) { notify('Enter a valid non-negative budget.', 'error'); return }
    const next = clone(project); next.budget = Math.round(val * 100) / 100
    if (commitProject(next, `Set budget limit to ${money(val)}`)) notify(`Budget limit set to ${money(val)}`)
  }

  const addCostItem = () => {
    const amt = Number(newCost.amount)
    if (!newCost.name.trim() || !Number.isFinite(amt) || amt <= 0) { notify('Enter an item name and positive amount.', 'error'); return }
    const next = clone(project)
    next.cost_items = [...(next.cost_items || []), { id: uid('cost'), name: newCost.name.trim(), category: 'Equipment', amount: Math.round(amt * 100) / 100, task_id: newCost.task_id }]
    if (commitProject(next, `Add cost item ${newCost.name}`)) {
      setNewCost({ name: '', amount: '', task_id: '' }); setCostItemOpen(false)
    }
  }

  const removeCostItem = (id: string) => {
    const next = clone(project)
    next.cost_items = (next.cost_items || []).filter(c => c.id !== id)
    commitProject(next, 'Remove cost item')
  }

  const applyAlternative = (alt: BudgetAlternative) => {
    const pending = budgetDialog?.pending
    setUndoStack(prev => [...prev.slice(-39), { label: pending?.label || `Apply budget alternative`, project: clone(project) }])
    setRedoStack([])
    setProject({ ...alt.project, budget: pending?.project.budget ?? project.budget, budget_override_accepted: false })
    setBudgetDialog(null)
    notify(`Applied affordable alternative: ${alt.label}. Forecast ${money(alt.cost)}, ${alt.over_budget ? `${money(alt.shortfall)} still over budget` : 'within budget'}.`)
  }

  const applyAnyway = () => {
    if (!budgetDialog?.pending) return
    const { project: next, label } = budgetDialog.pending
    setBudgetDialog(null)
    commitProject({ ...next, budget_override_accepted: true }, `${label} (explicit over-budget override)`, { override: true })
    notify('Over-budget edit applied explicitly. The overrun stays visible; Undo restores the previous plan.')
  }

  const acceptCurrentOverBudget = () => {
    if (!budgetDialog) return
    const label = 'Accept current over-budget plan'
    setBudgetDialog(null)
    commitProject({ ...project, budget_override_accepted: true }, label, { override: true })
    notify('Current over-budget plan accepted explicitly. The overrun stays visible and Undo restores the previous state.')
  }

  const openBudgetReview = () => {
    setBudgetDialog({ pending: null, baseComputed: computed, alternatives: budgetAlternatives(project, computed) })
  }

  const handleImportFile = async (file: File) => {
    setImportBusy(true); setImportNote('')
    try {
      const form = new FormData(); form.append('file', file)
      const res = await fetch('/api/holdmyhand/gantt/import', { method: 'POST', body: form })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data?.detail || `Import failed (${res.status})`)
      const imported = data.project as GanttProject
      const computedImport = data.computed as ComputedProject
      const note = imported.imported?.notes || `Imported ${file.name}. Original file preserved.`
      if (commitProject(imported, `Import ${file.name}`, { override: true })) {
        setImportNote(note)
        notify(`Imported ${file.name} (${computedImport.summary.task_count} tasks, ${computedImport.summary.resource_count} resources)`)
        const first = imported.tasks[0]; if (first) { setSelectedId(first.id); setSelectedIds([first.id]) }
        setView('gantt'); setMobilePane('sheet'); setRibbonCollapsed(false); setRibbonTab('task')
      }
    } catch (e: any) {
      notify(e?.message || 'Import failed', 'error')
    } finally { setImportBusy(false) }
  }

  const downloadBlob = (blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a'); a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1500)
  }

  const exportXml = async () => {
    setExportBusy('xml')
    try {
      const res = await fetch('/api/holdmyhand/gantt/export-xml', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project }) })
      if (!res.ok) throw new Error(`Export failed (${res.status})`)
      const blob = await res.blob()
      downloadBlob(blob, `${(project.name || 'atlas-project').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'atlas-project'}.xml`)
      onExport?.('xml'); notify('Project XML exported — importable in Microsoft Project')
    } catch (e: any) { notify(e?.message || 'XML export failed — check the server', 'error') } finally { setExportBusy('') }
  }

  const downloadPdf = async (kind: PrintKind) => {
    setExportBusy(kind)
    const label = kind === 'gantt' ? 'Gantt chart' : kind === 'resources' ? 'Resource list' : 'Cost plan'
    try {
      let res: Response | null = null
      try {
        res = await fetch(`/api/holdmyhand/gantt/export?kind=${kind}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project }) })
      } catch { res = null }
      if (!res) {
        // Offline / server unreachable: the browser print dialog can still save this exact
        // output as a PDF, and the export counts towards the lesson's three outputs.
        onExport?.(kind)
        setPrintPreview(kind)
        notify(`${label} offline — opening the print dialog; choose “Save as PDF” to keep a copy.`)
        window.setTimeout(() => { try { window.print() } catch { /* printing unavailable */ } }, 90)
        return
      }
      if (!res.ok) throw new Error(`PDF export failed (${res.status})`)
      const blob = await res.blob()
      downloadBlob(blob, `atlas-${kind}-${(project.name || 'project').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 30)}.pdf`)
      onExport?.(kind); notify(`${label} PDF downloaded`)
    } catch (e: any) { notify(e?.message || 'PDF export failed — try again', 'error') } finally { setExportBusy('') }
  }

  const saveProjectJson = () => {
    downloadBlob(new Blob([JSON.stringify(project, null, 2)], { type: 'application/json' }), `${(project.name || 'atlas-project').toLowerCase().replace(/[^a-z0-9]+/g, '-')}.atlas-project.json`)
    notify('Project JSON saved')
  }

  const toggleFullscreen = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await rootRef.current?.requestFullscreen?.()
    } catch { notify('Full screen is not available in this browser', 'error') }
  }

  const zoomToFit = () => {
    const chartW = (chartScrollRef.current?.clientWidth || 700) - 20
    setDayWidth(Math.max(4, Math.min(40, Math.floor(chartW / timeline.totalDays))))
  }
  const zoomToSelection = () => {
    if (!selectedTask || !chartScrollRef.current) return
    const left = xOfDate(selectedTask.start)
    chartScrollRef.current.scrollTo({ left: Math.max(0, left - 80), behavior: 'smooth' })
    if (view !== 'gantt') setView('gantt')
    if (embedded) setMobilePane('chart')
  }

  const syncScroll = (from: 'sheet' | 'chart') => (e: React.UIEvent<HTMLDivElement>) => {
    const top = (e.currentTarget as HTMLDivElement).scrollTop
    const other = from === 'sheet' ? chartScrollRef.current : sheetScrollRef.current
    if (other && Math.abs(other.scrollTop - top) > 1) other.scrollTop = top
  }

  const startSplitDrag = (e: React.PointerEvent) => {
    e.preventDefault()
    const container = (e.currentTarget as HTMLElement).parentElement
    if (!container) return
    const rect = container.getBoundingClientRect()
    const move = (ev: PointerEvent) => {
      const pct = Math.max(24, Math.min(76, ((ev.clientX - rect.left) / rect.width) * 100))
      setSplitPct(pct)
    }
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up) }
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up)
  }

  const activeTabForMobile: RibbonTab = mobileRibbonSelect

  // Ribbon commands.
  const RibbonButton = ({ icon: Icon, label, onClick, active, disabled, title }: { icon: React.ComponentType<any>; label: string; onClick: () => void; active?: boolean; disabled?: boolean; title?: string }) => (
    <button type="button" className={cls('gantt-cmd', active && 'active')} onClick={onClick} disabled={disabled} title={title || label} aria-pressed={active}>
      <Icon size={17} /><span>{label}</span>
    </button>
  )

  const renderRibbonGroups = () => {
    const tab = embedded ? activeTabForMobile : ribbonTab
    if (tab === 'file') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Project</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Plus} label="New blank" onClick={() => { const next: GanttProject = { id: uid('proj'), name: 'Untitled project', start_date: fmtDate(new Date()), deadline: '', budget: 0, calendar: { workdays: [0, 1, 2, 3, 4], hours_per_day: 8, holidays: [] }, resources: [], tasks: [], cost_items: [] }; if (commitProject(next, 'New blank project', { override: true })) { setSelectedId(''); setSelectedIds([]); setView('gantt'); setMobilePane('sheet') } }} />
          <RibbonButton icon={FolderOpen} label={importBusy ? 'Importing…' : 'Import MPP/XML'} onClick={() => fileInputRef.current?.click()} disabled={importBusy} />
          <RibbonButton icon={Save} label="Save JSON" onClick={saveProjectJson} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Export</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Download} label="Project XML" onClick={exportXml} disabled={exportBusy === 'xml'} />
          <RibbonButton icon={FileSpreadsheet} label="Gantt PDF" onClick={() => downloadPdf('gantt')} disabled={exportBusy === 'gantt'} />
          <RibbonButton icon={Users} label="Resource PDF" onClick={() => downloadPdf('resources')} disabled={exportBusy === 'resources'} />
          <RibbonButton icon={CircleDollarSign} label="Cost PDF" onClick={() => downloadPdf('cost')} disabled={exportBusy === 'cost'} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Print & return</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Printer} label="Print preview" onClick={() => setPrintPreview('gantt')} />
          {!embedded && <RibbonButton icon={ArrowLeft} label={backLabel} onClick={() => navigate(backHref)} />}
        </div></div>
      </>
    )
    if (tab === 'task') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Undo</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Undo2} label="Undo" onClick={undo} disabled={!undoStack.length} title={`Undo ${undoStack[undoStack.length - 1]?.label || ''}`} />
          <RibbonButton icon={Redo2} label="Redo" onClick={redo} disabled={!redoStack.length} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Tasks</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Plus} label="Add task" onClick={addTask} />
          <RibbonButton icon={Trash2} label="Delete" onClick={deleteTask} disabled={!selectedTask} />
          <RibbonButton icon={Info} label="Task information" onClick={() => setTaskInfoOpen(true)} disabled={!selectedTask} />
          <RibbonButton icon={Indent} label="Indent" onClick={indentTask} disabled={!selectedTask} />
          <RibbonButton icon={Indent} label="Outdent" onClick={outdentTask} disabled={!selectedTask?.parent_id} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Schedule</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Link2} label="Link tasks" onClick={linkSelected} disabled={selectedIds.length < 2} />
          <RibbonButton icon={Unlink} label="Unlink" onClick={unlinkSelected} disabled={!selectedTask} />
          <RibbonButton icon={selectedTask?.manual ? Settings2 : RefreshCw} label={selectedTask?.manual ? 'Manually scheduled' : 'Auto scheduled'} active={!!selectedTask?.manual} onClick={() => selectedTask && toggleMode(selectedTask)} disabled={!selectedTask} />
          <RibbonButton icon={ArrowLeft} label="Earlier" onClick={() => moveSelectedBy(-1)} disabled={!selectedTask} title="Move one working day earlier (Alt+←)" />
          <RibbonButton icon={ChevronRight} label="Later" onClick={() => moveSelectedBy(1)} disabled={!selectedTask} title="Move one working day later (Alt+→)" />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Critical path</span><div className="gantt-rgroup-body">
          <RibbonButton icon={ShieldAlert} label="Critical tasks" onClick={toggleCritical} active={criticalOn} />
        </div></div>
      </>
    )
    if (tab === 'resource') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Resources</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Users} label="Resource Sheet" onClick={() => setView('resources')} active={view === 'resources'} />
          <RibbonButton icon={Plus} label="Add resource" onClick={addResource} />
          <RibbonButton icon={ClipboardList} label="Assign resources" onClick={() => { setTaskInfoTab('resources'); setTaskInfoOpen(true) }} disabled={!selectedTask} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Analysis</span><div className="gantt-rgroup-body">
          <RibbonButton icon={AlertTriangle} label={`Overloads (${computed.resources.filter(r => r.overloaded).length})`} onClick={() => setView('resources')} active={false} />
          <RibbonButton icon={BarChart3} label="Resource report" onClick={() => { setView('reports'); setReportKey('resource') }} />
        </div></div>
      </>
    )
    if (tab === 'report') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Views</span><div className="gantt-rgroup-body">
          <RibbonButton icon={BarChart3} label="Dashboard" onClick={() => { setView('reports'); setReportKey('overview') }} active={view === 'reports' && reportKey === 'overview'} />
          <RibbonButton icon={CircleDollarSign} label="Cost report" onClick={() => { setView('reports'); setReportKey('cost') }} active={view === 'reports' && reportKey === 'cost'} />
          <RibbonButton icon={Users} label="Resource report" onClick={() => { setView('reports'); setReportKey('resource') }} active={view === 'reports' && reportKey === 'resource'} />
          <RibbonButton icon={ShieldAlert} label="Critical tasks" onClick={() => { setView('reports'); setReportKey('critical') }} active={view === 'reports' && reportKey === 'critical'} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Print</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Printer} label="Print preview" onClick={() => setPrintPreview('gantt')} />
          <RibbonButton icon={FileSpreadsheet} label="Gantt chart PDF" onClick={() => downloadPdf('gantt')} />
          <RibbonButton icon={Users} label="Resource list PDF" onClick={() => downloadPdf('resources')} />
          <RibbonButton icon={CircleDollarSign} label="Cost plan PDF" onClick={() => downloadPdf('cost')} />
        </div></div>
      </>
    )
    if (tab === 'project') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Budget</span><div className="gantt-rgroup-body">
          <RibbonButton icon={ShieldAlert} label="Stay under budget" onClick={openBudgetReview} active={budgetDialog !== null} />
          <div className="gantt-budget-field"><label htmlFor="gantt-budget-input">Budget limit</label><div className="gantt-money-input"><span>£</span><input id="gantt-budget-input" type="number" min={0} step={100} value={budgetLimitDraft} onChange={(e) => setBudgetLimitDraft(e.target.value)} onBlur={setBudget} onKeyDown={(e) => { if (e.key === 'Enter') { e.currentTarget.blur() } }} disabled={mode === 'exam'} title={mode === 'exam' ? 'Budget limit is fixed in Exam mode' : 'Edit the allocated budget limit'} /></div></div>
          <RibbonButton icon={Plus} label="Add cost item" onClick={() => setCostItemOpen(v => !v)} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Project</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Info} label="Project information" onClick={() => setProjectInfoOpen(true)} />
          <RibbonButton icon={RefreshCw} label="Recalculate" onClick={() => commitProject(clone(project), 'Recalculate schedule')} />
        </div></div>
      </>
    )
    if (tab === 'view') return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Views</span><div className="gantt-rgroup-body">
          <RibbonButton icon={GanttChartSquare} label="Gantt Chart" onClick={() => setView('gantt')} active={view === 'gantt'} />
          <RibbonButton icon={Users} label="Resource Sheet" onClick={() => setView('resources')} active={view === 'resources'} />
          <RibbonButton icon={BarChart3} label="Reports" onClick={() => setView('reports')} active={view === 'reports'} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Zoom</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Minus} label="Zoom out" onClick={() => setDayWidth(w => Math.max(4, w - 2))} />
          <RibbonButton icon={Plus} label="Zoom in" onClick={() => setDayWidth(w => Math.min(44, w + 2))} />
          <RibbonButton icon={Maximize2} label="Entire project" onClick={zoomToFit} />
          <RibbonButton icon={Filter} label="Zoom to selection" onClick={zoomToSelection} disabled={!selectedTask} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Timescale</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Calendar} label="Weeks / days" onClick={() => { setTimescale('weeks_days'); setDayWidth(w => Math.max(16, w)) }} active={timescale === 'weeks_days'} />
          <RibbonButton icon={Calendar} label="Months / weeks" onClick={() => { setTimescale('months_weeks'); setDayWidth(w => Math.min(14, w)) }} active={timescale === 'months_weeks'} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Window</span><div className="gantt-rgroup-body">
          <RibbonButton icon={ribbonCollapsed ? ChevronDown : ArrowUpToLine} label={ribbonCollapsed ? 'Expand ribbon' : 'Collapse ribbon'} onClick={() => setRibbonCollapsed(v => !v)} />
          <RibbonButton icon={fullscreen ? Minimize2 : Maximize2} label={fullscreen ? 'Exit full screen' : 'Full screen'} onClick={toggleFullscreen} />
        </div></div>
      </>
    )
    return (
      <>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Format</span><div className="gantt-rgroup-body">
          <RibbonButton icon={Rows3} label={rowHeight <= 25 ? 'Comfortable rows' : 'Compact rows'} onClick={() => setRowHeight(h => h <= 25 ? 32 : 25)} />
          <div className="gantt-font-field"><label htmlFor="gantt-font-size">Text size</label><input id="gantt-font-size" type="number" min={10} max={20} value={editorFont} onChange={(e) => setEditorFont(Math.max(10, Math.min(20, Number(e.target.value) || 12)))} /></div>
          <RibbonButton icon={Table2} label="Columns" onClick={() => setView('gantt')} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Bar styles</span><div className="gantt-rgroup-body">
          <RibbonButton icon={ShieldAlert} label="Critical path" onClick={toggleCritical} active={criticalOn} />
          <RibbonButton icon={Flag} label="Milestones" onClick={() => notify('Milestone diamonds are shown on the chart for 0-day tasks.')} />
        </div></div>
        <div className="gantt-rgroup"><span className="gantt-rgroup-label">Columns</span><div className="gantt-rgroup-body gantt-col-checks">
          {['mode', 'duration', 'start', 'finish', 'predecessors', 'resources', 'work', 'cost'].map(c => (
            <label key={c} className="gantt-col-check"><input type="checkbox" checked={visibleCols.includes(c)} onChange={(e) => setVisibleCols(prev => e.target.checked ? Array.from(new Set([...prev, c])) : prev.filter(x => x !== c))} /> {ALL_COLUMNS.find(x => x.id === c)?.label}</label>
          ))}
        </div></div>
      </>
    )
  }

  // ---------- Task sheet ----------
  const renderSheet = () => (
    <div className="gantt-sheet" style={{ width: sheetWidth, minWidth: sheetWidth }}>
      <div className="gantt-sheet-head" style={{ gridTemplateColumns: gridTemplate, height: 44 }}>
        {visibleColumns.map(c => <div key={c.id} className={cls('gantt-sheet-hcell', c.id === 'row' && 'rowhead')}>{c.label}</div>)}
      </div>
      <div className="gantt-sheet-body" ref={sheetScrollRef} onScroll={syncScroll('sheet')} tabIndex={0} onKeyDown={onGridKeyDown} onPaste={onGridPaste} aria-label="Task sheet — use arrow keys, Enter to edit, paste a range from a spreadsheet">
        {visibleTasks.map((t, rowIdx) => {
          const selected = selectedIds.includes(t.id)
          const hasKids = computed.tasks.some(x => x.parent_id === t.id)
          const isCollapsed = collapsed.has(t.id)
          const isCritical = criticalOn && computed.critical_path.includes(t.id)
          return (
            <div key={t.id} className={cls('gantt-row', selected && 'selected', t.summary && 'summary', isCritical && 'critical')} style={{ gridTemplateColumns: gridTemplate, height: rowHeight }} onClick={(e) => selectRow(t.id, e)}>
              {visibleColumns.map(c => {
                const isActive = activeCell?.taskId === t.id && activeCell?.col === c.id
                const isEditing = editing?.taskId === t.id && editing?.col === c.id
                if (c.id === 'row') return <div key={c.id} className={cls('gantt-cell rowhead', selected && 'selected')}>{rowIdx + 1}</div>
                if (c.id === 'indicator') return (
                  <div key={c.id} className="gantt-cell indicator" title={[t.summary && 'Summary task', t.milestone && 'Milestone', t.manual && 'Manually scheduled', t.notes && 'Has notes', t.assignments.length === 0 && !t.summary && !t.milestone && 'Unassigned'].filter(Boolean).join(' · ')}>
                    {t.manual ? <span className="gantt-ind manual" title="Manually scheduled">M</span> : null}
                    {t.notes ? <span className="gantt-ind note" title="Notes">▤</span> : null}
                    {t.assignments.length === 0 && !t.summary && !t.milestone ? <span className="gantt-ind warn" title="Unassigned">!</span> : null}
                  </div>
                )
                const style = { ['--indent' as any]: `${(t.outline_level || 0) * 14}px` }
                const cellClass = cls('gantt-cell', `col-${c.id}`, isActive && 'active-cell', selected && 'selected', isEditing && 'editing')
                const onCellClick = (e: React.MouseEvent) => { e.stopPropagation(); selectRow(t.id, e); setActiveCell({ taskId: t.id, col: c.id }) }
                const onCellDouble = (e: React.MouseEvent) => { e.stopPropagation(); selectRow(t.id); setActiveCell({ taskId: t.id, col: c.id }); startEdit(t, c.id) }
                let content: React.ReactNode = null
                if (c.id === 'mode') content = <span className="gantt-mode-cell" title={t.manual ? 'Manually scheduled' : 'Auto scheduled'}>{t.manual ? <Settings2 size={11} /> : <RefreshCw size={11} />}{t.manual ? 'Manual' : 'Auto'}</span>
                else if (c.id === 'name') content = (
                  <span className="gantt-name-cell" style={style}>
                    {hasKids ? <button type="button" className="gantt-outline-toggle" onClick={(e) => { e.stopPropagation(); setCollapsed(prev => { const n = new Set(prev); if (n.has(t.id)) n.delete(t.id); else n.add(t.id); return n }) }} aria-label={isCollapsed ? 'Expand summary' : 'Collapse summary'}>{isCollapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}</button> : <span className="gantt-outline-spacer" />}
                    <span className="gantt-name-text">{t.name}</span>
                  </span>
                )
                else if (c.id === 'duration') content = t.milestone ? '0 days' : `${t.duration_days} day${t.duration_days === 1 ? '' : 's'}`
                else if (c.id === 'start') content = humanDate(t.start, { day: 'numeric', month: 'short', year: '2-digit' })
                else if (c.id === 'finish') content = humanDate(t.finish, { day: 'numeric', month: 'short', year: '2-digit' })
                else if (c.id === 'predecessors') content = predText(t, computed.tasks)
                else if (c.id === 'resources') content = t.assignments.length ? t.assignments.map(a => resourceById.get(a.resource_id)?.name || a.resource_id).join(', ') : <span className="gantt-muted">Unassigned</span>
                else if (c.id === 'work') content = `${Math.round(t.work_hours * 10) / 10} h`
                else if (c.id === 'cost') content = money(t.cost)
                return (
                  <div key={c.id} className={cellClass} onClick={onCellClick} onDoubleClick={onCellDouble} role="gridcell" aria-selected={isActive} title={c.id === 'name' ? t.name : undefined}>
                    {isEditing && c.id !== 'resources' ? (
                      <input
                        className="gantt-cell-input" autoFocus value={editing!.value}
                        type={c.id === 'start' ? 'date' : c.id === 'duration' ? 'number' : 'text'}
                        onChange={(e) => setEditing({ ...editing!, value: e.target.value })}
                        onClick={(e) => e.stopPropagation()}
                        onBlur={() => commitEdit()}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') { e.preventDefault(); commitEdit('down') }
                          else if (e.key === 'Escape') { e.preventDefault(); setEditing(null) }
                          else if (e.key === 'Tab') { e.preventDefault(); commitEdit(e.shiftKey ? undefined : 'right') }
                        }}
                      />
                    ) : isEditing && c.id === 'resources' ? (
                      <select className="gantt-cell-select" autoFocus value={editing!.value} onChange={(e) => { const val = e.target.value; setEditing({ taskId: t.id, col: 'resources', value: val }); setTimeout(() => commitEdit(), 0) }} onBlur={() => setEditing(null)} onClick={(e) => e.stopPropagation()}>
                        <option value="">— Unassigned —</option>
                        {computed.resources.map(r => <option key={r.id} value={r.id}>{r.name} · {r.role} · {money(r.rate_per_hour)}/h</option>)}
                      </select>
                    ) : content}
                  </div>
                )
              })}
            </div>
          )
        })}
        {!visibleTasks.length && <div className="gantt-empty"><ListTree size={22} /><strong>{mode === 'watch' ? 'Blank Gantt chart' : 'No tasks yet'}</strong><span>{mode === 'watch' ? 'Press Next to set the working calendar and create the first task.' : <>Use <b>Add task</b> or import an MPP/XML project to begin.</>}</span></div>}
      </div>
    </div>
  )

  // ---------- Gantt chart ----------
  const renderChart = () => {
    const headerH = 46
    return (
      <div className="gantt-chart-wrap">
        <div className="gantt-chart-scroll" ref={chartScrollRef} onScroll={syncScroll('chart')}>
          <div className="gantt-chart" style={{ width: Math.max(timeline.width, 320) }}>
            <div className="gantt-timescale" style={{ width: timeline.width, height: headerH }}>
              <div className="gantt-ts-top">
                {timeline.months.map(m => <div key={m.key} className="gantt-ts-month" style={{ width: m.span * dayWidth }}>{m.label}</div>)}
              </div>
              <div className="gantt-ts-bottom">
                {timescale === 'weeks_days' ? timeline.days.map(d => (
                  <div key={d.iso} className={cls('gantt-ts-day', !d.working && 'nonworking', d.iso === todayIso && 'today')} style={{ width: dayWidth }}>
                    {dayWidth >= 14 ? d.dayLabel : ''}
                  </div>
                )) : timeline.days.filter((d, i) => i % 7 === 0).map((d, i) => (
                  <div key={d.iso} className="gantt-ts-week" style={{ width: 7 * dayWidth, left: i * 7 * dayWidth }}>{d.weekLabel}</div>
                ))}
              </div>
            </div>
            <div className="gantt-chart-body" style={{ height: visibleTasks.length * rowHeight }}>
              {/* shaded non-working days */}
              {timeline.days.map((d, i) => (!d.working ? <div key={d.iso} className="gantt-shade" style={{ left: i * dayWidth, width: dayWidth, height: visibleTasks.length * rowHeight }} /> : null))}
              {computed.deadline && <div className="gantt-deadline-line" style={{ left: xOfDate(computed.deadline) + dayWidth / 2, height: visibleTasks.length * rowHeight }}><span>Deadline {humanDate(computed.deadline, { day: 'numeric', month: 'short' })}</span></div>}
              {todayIso >= fmtDate(timeline.start) && todayIso <= fmtDate(timeline.end) && <div className="gantt-today-line" style={{ left: xOfDate(todayIso) + dayWidth / 2, height: visibleTasks.length * rowHeight }}><span>Today</span></div>}
              {/* row stripes */}
              {visibleTasks.map((t, i) => (
                <div key={t.id} className={cls('gantt-chart-row', selectedIds.includes(t.id) && 'selected', i % 2 === 1 && 'odd')} style={{ top: i * rowHeight, height: rowHeight }} onClick={() => selectRow(t.id)} />
              ))}
              {/* dependency arrows */}
              <svg className="gantt-arrows" width={timeline.width} height={visibleTasks.length * rowHeight} aria-hidden="true">
                <defs><marker id="gantt-arrowhead" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" /></marker></defs>
                {visibleTasks.flatMap((t, i) => (t.predecessors || []).map((p, pi) => {
                  const pred = taskById.get(p.id)
                  const predIdx = pred ? rowIndexById.get(pred.id) : undefined
                  if (!pred || predIdx === undefined) return null
                  const y1 = predIdx * rowHeight + rowHeight / 2
                  const y2 = i * rowHeight + rowHeight / 2
                  const isSummary = pred.summary
                  const predStart = xOfDate(pred.start); const predEnd = xOfDate(pred.finish) + (pred.milestone ? 0 : dayWidth)
                  const succStart = xOfDate(t.start); const succEnd = xOfDate(t.finish) + (t.milestone ? 0 : dayWidth)
                  let x1 = predEnd, x2 = succStart
                  if (p.type === 'SS') { x1 = predStart; x2 = succStart }
                  else if (p.type === 'FF') { x1 = predEnd; x2 = succEnd }
                  else if (p.type === 'SF') { x1 = predStart; x2 = succEnd }
                  const gap = 7
                  const dir = x2 >= x1 ? 1 : -1
                  const midX = x1 + gap * dir
                  const path = Math.abs(y2 - y1) < 1
                    ? `M ${x1} ${y1} L ${x2} ${y2}`
                    : `M ${x1} ${y1} L ${midX} ${y1} L ${midX} ${y2} L ${x2} ${y2}`
                  return <path key={`${t.id}-${p.id}-${pi}`} d={path} className={cls('gantt-arrow', criticalOn && (computed.critical_path.includes(t.id) || computed.critical_path.includes(pred.id)) && 'critical')} markerEnd="url(#gantt-arrowhead)" />
                }))}
              </svg>
              {/* bars */}
              {visibleTasks.map((t, i) => {
                const left = xOfDate(t.start)
                const width = widthOfRange(t.start, t.finish)
                const top = i * rowHeight
                const isCritical = criticalOn && computed.critical_path.includes(t.id)
                const selected = selectedIds.includes(t.id)
                if (t.summary) {
                  const bracketW = Math.max(dayWidth, width)
                  return (
                    <div key={t.id} className={cls('gantt-summary-bar', selected && 'selected')} style={{ left, top: top + rowHeight / 2 - 6, width: bracketW }} onClick={() => selectRow(t.id)} title={`${t.name} · summary · ${humanDate(t.start)} → ${humanDate(t.finish)}`}>
                      <span className="gantt-summary-line" />
                      <span className="gantt-summary-cap left" /><span className="gantt-summary-cap right" />
                      <span className="gantt-summary-label">{t.name}</span>
                    </div>
                  )
                }
                if (t.milestone) {
                  return (
                    <div key={t.id} className={cls('gantt-milestone', selected && 'selected', isCritical && 'critical')} style={{ left: left + dayWidth / 2 - 7, top: top + rowHeight / 2 - 7 }} onClick={() => selectRow(t.id)} title={`${t.name} · milestone · ${humanDate(t.start)}`} />
                  )
                }
                const resNames = t.assignments.map(a => resourceById.get(a.resource_id)?.name || a.resource_id).join(', ')
                const progress = Math.max(0, Math.min(100, Number((t as any).progress || 0)))
                return (
                  <div
                    key={t.id}
                    className={cls('gantt-task-bar', selected && 'selected', isCritical && 'critical')}
                    style={{ left, top: top + rowHeight / 2 - 7, width: Math.max(dayWidth - 2, width - 2) }}
                    onClick={(e) => { e.stopPropagation(); selectRow(t.id) }}
                    onDoubleClick={(e) => { e.stopPropagation(); selectRow(t.id); setTaskInfoTab('general'); setTaskInfoOpen(true) }}
                    onPointerDown={(e) => handleBarDragStart(e, t)}
                    onPointerUp={handleBarDragEnd}
                    title={`${t.name}\n${humanDate(t.start)} → ${humanDate(t.finish)} · ${t.duration_days} day(s)\n${resNames || 'Unassigned'} · ${money(t.cost)}`}
                    role="button" tabIndex={-1}
                  >
                    {progress > 0 && <span className="gantt-bar-progress" style={{ width: `${progress}%` }} />}
                    <span className="gantt-bar-label">{t.name}</span>
                    {resNames && <span className="gantt-bar-res">{resNames}</span>}
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      </div>
    )
  }

  // ---------- Resource Sheet ----------
  const renderResources = () => (
    <div className="gantt-view-scroll gantt-resource-view">
      <div className="gantt-view-head"><div><h3>Resource Sheet</h3><p>Named resources, hourly wages, availability and assignments. Editing a rate updates assigned task costs, forecast and reports together; dates only change if availability/hours change.</p></div><button className="btn btn-primary btn-sm" onClick={addResource}><Plus size={14} /> Add resource</button></div>
      <div className="gantt-table-wrap">
        <table className="gantt-grid-table">
          <thead><tr><th>Resource</th><th>Role</th><th>Max units</th><th>Std rate / hour</th><th>Available h/day</th><th>Assigned tasks</th><th>Hours</th><th>Cost</th><th>Overloads</th><th /></tr></thead>
          <tbody>
            {computed.resources.map(r => (
              <tr key={r.id} className={cls(r.overloaded && 'overloaded')}>
                <td><input className="gantt-inline-input" value={r.name} onChange={(e) => updateResource(r.id, 'name', e.target.value, `Rename ${r.name}`)} aria-label={`Name for ${r.name}`} /></td>
                <td><input className="gantt-inline-input" value={r.role} onChange={(e) => updateResource(r.id, 'role', e.target.value, `Role for ${r.name}`)} aria-label={`Role for ${r.name}`} /></td>
                <td><input className="gantt-inline-input num" type="number" min={0.1} max={10} step={0.1} value={r.max_units || 1} onChange={(e) => updateResource(r.id, 'max_units', Math.max(0.1, Number(e.target.value) || 1), `Max units for ${r.name}`)} aria-label={`Max units for ${r.name}`} /></td>
                <td><div className="gantt-rate-input"><span>£</span><input className="gantt-inline-input num" type="number" min={0} step={1} value={r.rate_per_hour} onChange={(e) => updateResource(r.id, 'rate_per_hour', Math.max(0, Number(e.target.value) || 0), `Rate for ${r.name}`)} aria-label={`Hourly rate for ${r.name}`} /><small>/h</small></div></td>
                <td><input className="gantt-inline-input num" type="number" min={1} max={24} step={0.5} value={r.available_hours_per_day || 8} onChange={(e) => updateResource(r.id, 'available_hours_per_day', Math.max(1, Math.min(24, Number(e.target.value) || 8)), `Availability for ${r.name}`)} aria-label={`Available hours per day for ${r.name}`} /></td>
                <td>{r.assigned_task_ids.length ? r.assigned_task_ids.map(id => { const t = taskById.get(id); return t ? <button key={id} type="button" className="gantt-link-chip" onClick={() => { setSelectedId(id); setSelectedIds([id]); setView('gantt') }}>{t.name}</button> : null }) : <span className="gantt-muted">Available</span>}</td>
                <td className="num">{Math.round(r.assigned_hours * 10) / 10} h</td>
                <td className="num">{money(r.cost)}</td>
                <td>{r.overloaded ? <span className="gantt-over-badge" title={r.overload_dates.map(d => `${d.date}: ${d.hours}h / ${d.capacity}h`).join('\n')}><AlertTriangle size={12} /> {r.overload_dates.length} day(s)</span> : <span className="gantt-ok-badge"><Check size={12} /> OK</span>}</td>
                <td><button type="button" className="gantt-icon-btn danger" title={`Remove ${r.name}`} onClick={() => removeResource(r.id)} disabled={r.assigned_hours > 0}><Trash2 size={14} /></button></td>
              </tr>
            ))}
            {!computed.resources.length && <tr><td colSpan={10} className="gantt-muted">No resources yet. Add a resource or import a project with resources.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="gantt-resource-chart">
        <h4>Resource utilisation & cost</h4>
        <div className="gantt-bars">
          {computed.resources.map(r => {
            const max = Math.max(1, ...computed.resources.map(x => x.cost))
            return <div className="gantt-bar-row" key={r.id}><span>{r.name}</span><div className="gantt-bar-track"><span className={cls(r.overloaded && 'over')} style={{ width: `${Math.max(2, (r.cost / max) * 100)}%` }} /></div><strong>{money(r.cost)} · {Math.round(r.assigned_hours)} h</strong></div>
          })}
        </div>
        <div className="gantt-view-foot">Total labour <strong>{money(computed.summary.labour_cost)}</strong> · Equipment <strong>{money(computed.summary.equipment_cost)}</strong> · Forecast <strong>{money(computed.summary.total_cost)}</strong> · Budget <strong>{money(computed.summary.budget)}</strong> {computed.summary.over_budget ? <span className="gantt-over-text">over by {money(-computed.summary.variance)}</span> : <span className="gantt-ok-text">{money(computed.summary.variance)} left</span>}</div>
      </div>
    </div>
  )

  // ---------- Reports & dashboard ----------
  const renderReports = () => {
    const s = computed.summary
    const maxCost = Math.max(1, s.total_cost)
    const labourPct = (s.labour_cost / maxCost) * 100
    const equipPct = (s.equipment_cost / maxCost) * 100
    return (
      <div className="gantt-view-scroll gantt-reports-view">
        <div className="gantt-view-head"><div><h3>Reports & dashboard</h3><p>All figures derive from the live schedule, assignments and wages. Switch reports below; print outputs remain separate Gantt chart, resource list and cost plan documents.</p></div><div className="gantt-report-tabs">{([['overview', 'Overview'], ['cost', 'Cost report'], ['resource', 'Resource report'], ['critical', 'Critical tasks']] as const).map(([k, label]) => <button key={k} type="button" className={cls('chip', reportKey === k && 'active')} onClick={() => setReportKey(k)}>{label}</button>)}</div></div>
        <div className="gantt-dash-cards">
          <div className={cls('gantt-dash-card', s.over_budget && 'bad')}><span className="eyebrow">Forecast vs budget</span><strong>{money(s.total_cost)}</strong><small>Budget {money(s.budget)} · {s.over_budget ? `${money(-s.variance)} over` : `${money(s.variance)} left`}</small></div>
          <div className={cls('gantt-dash-card', s.late_working_days > 0 && 'bad')}><span className="eyebrow">Finish vs deadline</span><strong>{humanDate(s.finish_date, { day: 'numeric', month: 'short', year: 'numeric' })}</strong><small>{s.deadline ? (s.late_working_days > 0 ? `${s.late_working_days} working day(s) after ${humanDate(s.deadline, { day: 'numeric', month: 'short' })}` : `On or before ${humanDate(s.deadline, { day: 'numeric', month: 'short' })}`) : 'No deadline set'}</small></div>
          <div className="gantt-dash-card"><span className="eyebrow">Tasks & resources</span><strong>{s.task_count} tasks · {s.resource_count} resources</strong><small>{s.overloaded_resources.length ? `${s.overloaded_resources.length} resource(s) overloaded` : 'No resource overloads'}</small></div>
          <div className="gantt-dash-card"><span className="eyebrow">Cost split</span><strong>{money(s.labour_cost)} labour</strong><small>{money(s.equipment_cost)} equipment · {money(s.task_fixed_cost)} fixed</small></div>
        </div>
        {reportKey === 'overview' && (
          <div className="gantt-report-grid">
            <div className="gantt-report-card"><h4>Cost composition</h4><div className="gantt-stack-bar"><span className="labour" style={{ width: `${labourPct}%` }} title={`Labour ${money(s.labour_cost)}`} /><span className="equipment" style={{ width: `${equipPct}%` }} title={`Equipment ${money(s.equipment_cost)}`} /></div><div className="gantt-legend"><span><i className="labour" /> Labour {money(s.labour_cost)}</span><span><i className="equipment" /> Equipment {money(s.equipment_cost)}</span></div></div>
            <div className="gantt-report-card"><h4>Schedule health</h4><ul className="gantt-report-list">{computed.warnings.length ? computed.warnings.map((w, i) => <li key={i} className="warn"><AlertTriangle size={13} /> {w}</li>) : <li className="ok"><Check size={13} /> No schedule, cost or resource warnings.</li>}<li><Clock size={13} /> Critical path: {computed.critical_path.map(id => taskById.get(id)?.name || id).join(' → ') || '—'}</li></ul></div>
            <div className="gantt-report-card wide"><h4>Cost by task (top 8)</h4><div className="gantt-bars">{computed.tasks.filter(t => !t.summary).sort((a, b) => b.cost - a.cost).slice(0, 8).map(t => <div className="gantt-bar-row" key={t.id}><span>{t.name}</span><div className="gantt-bar-track"><span style={{ width: `${Math.max(2, (t.cost / Math.max(1, ...computed.tasks.map(x => x.cost))) * 100)}%` }} /></div><strong>{money(t.cost)}</strong></div>)}</div></div>
          </div>
        )}
        {reportKey === 'cost' && (
          <div className="gantt-report-card"><h4>Cost report</h4>
            <div className="gantt-table-wrap"><table className="gantt-grid-table"><thead><tr><th>Line</th><th>Basis</th><th className="num">Hours</th><th className="num">Rate</th><th className="num">Amount</th></tr></thead><tbody>
              {computed.resources.filter(r => r.assigned_hours > 0).map(r => <tr key={r.id}><td>{r.name} — {r.role}</td><td>Assigned tasks: {r.assigned_task_ids.join(', ') || '—'}</td><td className="num">{Math.round(r.assigned_hours * 10) / 10}</td><td className="num">{money(r.rate_per_hour)}/h</td><td className="num">{money(r.cost)}</td></tr>)}
              {computed.cost_items.map(c => <tr key={c.id}><td>{c.name}</td><td>{c.category}{c.task_id ? ` · task ${c.task_id}` : ''}</td><td className="num">—</td><td className="num">—</td><td className="num">{money(c.amount)}</td></tr>)}
            </tbody><tfoot><tr><td colSpan={4}>Labour subtotal</td><td className="num">{money(s.labour_cost)}</td></tr><tr><td colSpan={4}>Equipment subtotal</td><td className="num">{money(s.equipment_cost)}</td></tr><tr className="total"><td colSpan={4}>Forecast total</td><td className="num">{money(s.total_cost)}</td></tr><tr><td colSpan={4}>Allocated budget</td><td className="num">{money(s.budget)}</td></tr><tr className={cls(s.over_budget && 'over')}><td colSpan={4}>Variance (budget − forecast)</td><td className="num">{money(s.variance)}</td></tr></tfoot></table></div>
            <div className="gantt-report-actions"><button className="btn btn-secondary btn-sm" onClick={() => downloadPdf('cost')}><Download size={14} /> Download cost plan PDF</button><button className="btn btn-secondary btn-sm" onClick={() => setPrintPreview('cost')}><Printer size={14} /> Print preview</button></div>
          </div>
        )}
        {reportKey === 'resource' && (
          <div className="gantt-report-card"><h4>Resource report</h4><div className="gantt-bars">{computed.resources.map(r => { const max = Math.max(1, ...computed.resources.map(x => x.cost)); return <div className="gantt-bar-row" key={r.id}><span>{r.name}</span><div className="gantt-bar-track"><span className={cls(r.overloaded && 'over')} style={{ width: `${Math.max(2, (r.cost / max) * 100)}%` }} /></div><strong>{money(r.cost)} · {Math.round(r.assigned_hours)}h {r.overloaded ? '· overloaded' : ''}</strong></div> })}</div><div className="gantt-report-actions"><button className="btn btn-secondary btn-sm" onClick={() => downloadPdf('resources')}><Download size={14} /> Download resource list PDF</button><button className="btn btn-secondary btn-sm" onClick={() => setPrintPreview('resources')}><Printer size={14} /> Print preview</button></div></div>
        )}
        {reportKey === 'critical' && (
          <div className="gantt-report-card"><h4>Critical tasks & dependencies</h4><div className="gantt-table-wrap"><table className="gantt-grid-table"><thead><tr><th>Task</th><th>Start</th><th>Finish</th><th>Duration</th><th>Predecessors</th><th>Resources</th><th className="num">Cost</th></tr></thead><tbody>
            {computed.tasks.filter(t => computed.critical_path.includes(t.id)).map(t => <tr key={t.id}><td>{t.name}</td><td>{humanDate(t.start)}</td><td>{humanDate(t.finish)}</td><td>{t.duration_days} days</td><td>{predText(t, computed.tasks) || '—'}</td><td>{t.assignments.map(a => resourceById.get(a.resource_id)?.name || a.resource_id).join(', ') || '—'}</td><td className="num">{money(t.cost)}</td></tr>)}
          </tbody></table></div><p className="gantt-report-note">Critical tasks have zero total float on the current dependency graph. Changing dependencies, calendars or manual starts can move the critical path.</p></div>
        )}
      </div>
    )
  }

  // ---------- Print preview ----------
  const renderPrintDoc = (kind: PrintKind) => {
    const s = computed.summary
    if (kind === 'gantt') {
      const tasks = computed.tasks
      return (
        <div className="gantt-print-doc landscape">
          <header><div><strong>Atlas Gantt Studio</strong><span>{computed.name}</span></div><div className="gantt-print-meta">Start {humanDate(computed.start_date)} · Finish {humanDate(s.finish_date)} · Deadline {s.deadline ? humanDate(s.deadline) : '—'} · Budget {money(s.budget)} · Forecast {money(s.total_cost)}</div></header>
          <div className="gantt-print-chart">
            <div className="gantt-print-chart-labels">{tasks.map((t, i) => <div key={t.id} className={cls(t.summary && 'summary')} style={{ top: i * 18 }}>{i + 1}. {t.name}</div>)}</div>
            <div className="gantt-print-chart-grid">
              {tasks.map((t, i) => {
                const left = (daysBetween(timeline.start, parseDate(t.start)) / timeline.totalDays) * 100
                const width = ((daysBetween(parseDate(t.start), parseDate(t.finish)) + 1) / timeline.totalDays) * 100
                const critical = computed.critical_path.includes(t.id)
                return t.summary ? <div key={t.id} className="gantt-print-summary" style={{ top: i * 18 + 7, left: `${left}%`, width: `${width}%` }} /> : t.milestone ? <div key={t.id} className="gantt-print-milestone" style={{ top: i * 18 + 5, left: `${left}%` }} /> : <div key={t.id} className={cls('gantt-print-bar', critical && 'critical')} style={{ top: i * 18 + 4, left: `${left}%`, width: `${Math.max(0.8, width)}%` }} title={`${t.name}: ${money(t.cost)}`} />
              })}
              {computed.deadline && <div className="gantt-print-deadline" style={{ left: `${(daysBetween(timeline.start, parseDate(computed.deadline)) / timeline.totalDays) * 100}%` }} />}
            </div>
          </div>
          <footer>Separate deliverable: Gantt chart · {computed.tasks.filter(t => !t.summary).length} tasks · {s.resource_count} resources · Critical path: {computed.critical_path.map(id => taskById.get(id)?.name || id).join(' → ')}</footer>
        </div>
      )
    }
    if (kind === 'resources') {
      return (
        <div className="gantt-print-doc">
          <header><div><strong>Atlas Gantt Studio</strong><span>{computed.name} — Resource list</span></div><div className="gantt-print-meta">Separate deliverable (b) · Labour {money(s.labour_cost)} · {computed.resources.length} resources</div></header>
          <table className="gantt-print-table"><thead><tr><th>Resource</th><th>Role</th><th>Rate/h</th><th>Max units</th><th>Assigned tasks</th><th>Hours</th><th>Cost</th><th>Overloads</th></tr></thead><tbody>
            {computed.resources.map(r => <tr key={r.id}><td>{r.name}</td><td>{r.role}</td><td>{money(r.rate_per_hour)}</td><td>{r.max_units || 1}</td><td>{r.assigned_task_ids.map(id => taskById.get(id)?.name || id).join('; ') || 'Available'}</td><td>{Math.round(r.assigned_hours * 10) / 10} h</td><td>{money(r.cost)}</td><td>{r.overload_dates.length ? `${r.overload_dates.length} day(s)` : 'None'}</td></tr>)}
          </tbody><tfoot><tr><td colSpan={6}>Total labour</td><td>{money(s.labour_cost)}</td><td /></tr></tfoot></table>
          <footer>Resource list — reconciled with the Gantt chart and cost plan. Overloads are calculated from assigned hours ÷ task working days against available hours per day.</footer>
        </div>
      )
    }
    return (
      <div className="gantt-print-doc">
        <header><div><strong>Atlas Gantt Studio</strong><span>{computed.name} — Cost plan</span></div><div className="gantt-print-meta">Separate deliverable (c) · Budget {money(s.budget)} · Forecast {money(s.total_cost)} · Variance {money(s.variance)}</div></header>
        <table className="gantt-print-table"><thead><tr><th>Cost line</th><th>Basis</th><th>Amount</th></tr></thead><tbody>
          {computed.resources.filter(r => r.assigned_hours > 0).map(r => <tr key={r.id}><td>{r.name} — {r.role}</td><td>{Math.round(r.assigned_hours * 10) / 10} h × {money(r.rate_per_hour)}/h</td><td>{money(r.cost)}</td></tr>)}
          {computed.cost_items.map(c => <tr key={c.id}><td>{c.name}</td><td>{c.category}{c.task_id ? ` · task ${c.task_id}` : ''}</td><td>{money(c.amount)}</td></tr>)}
        </tbody><tfoot>
          <tr><td colSpan={2}>Labour subtotal</td><td>{money(s.labour_cost)}</td></tr>
          <tr><td colSpan={2}>Equipment subtotal</td><td>{money(s.equipment_cost)}</td></tr>
          <tr className="total"><td colSpan={2}>Forecast total</td><td>{money(s.total_cost)}</td></tr>
          <tr><td colSpan={2}>Allocated budget</td><td>{money(s.budget)}</td></tr>
          <tr className={cls(s.over_budget && 'over')}><td colSpan={2}>Variance (budget − forecast)</td><td>{money(s.variance)}</td></tr>
        </tfoot></table>
        {s.over_budget && <p className="gantt-print-warning">Forecast exceeds the allocated budget by {money(-s.variance)}. This overrun is visible and requires resolution or explicit approval.</p>}
        <footer>Cost plan — separate deliverable (c). Labour uses hours × hourly rates; equipment is listed once separately from labour.</footer>
      </div>
    )
  }

  // ---------- Status bar ----------
  const s = computed.summary
  const budgetPct = s.budget > 0 ? Math.min(100, (s.total_cost / s.budget) * 100) : 0
  const canEdit = true

  return (
    <div ref={rootRef} className={cls('gantt-app', embedded && 'embedded', !embedded && 'gantt-standalone', `mode-${mode}`, fullscreen && 'is-fullscreen')} style={{ ['--gantt-row' as any]: `${rowHeight}px`, ['--gantt-font' as any]: `${editorFont}px` }}>
      <input ref={fileInputRef} type="file" accept=".mpp,.xml,application/xml,text/xml" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) handleImportFile(f); e.target.value = '' }} />
      {/* Title bar */}
      <div className="gantt-titlebar">
        <div className="gantt-title-left">
          {!embedded ? <button type="button" className="gantt-back-btn" onClick={() => navigate(backHref)} title={backLabel}><ArrowLeft size={14} /> Atlas</button> : <span className="gantt-atlas-mark"><img src="/atlas-icon-v2.png" alt="" width={18} height={18} /> Atlas</span>}
          <span className="gantt-quick-sep" />
          <button type="button" className="gantt-quick-btn" onClick={undo} disabled={!undoStack.length} title="Undo (Ctrl/⌘+Z)"><Undo2 size={14} /></button>
          <button type="button" className="gantt-quick-btn" onClick={redo} disabled={!redoStack.length} title="Redo (Ctrl/⌘+Y)"><Redo2 size={14} /></button>
          <button type="button" className="gantt-quick-btn" onClick={saveProjectJson} title="Save project JSON"><Save size={14} /></button>
          <button type="button" className="gantt-quick-btn" onClick={() => fileInputRef.current?.click()} title="Import MPP or Project XML"><FolderOpen size={14} /></button>
          <span className="gantt-quick-sep" />
          <strong className="gantt-project-name" title={computed.name}>{computed.name}</strong>
          {mode === 'exam' && <span className="gantt-mode-badge exam">Exam mode</span>}
          {mode === 'watch' && <span className="gantt-mode-badge watch">Watch</span>}
          {mode === 'practice' && <span className="gantt-mode-badge practice">Guided practice</span>}
          {project.budget_override_accepted && <span className="gantt-mode-badge override" title="An over-budget edit was explicitly accepted">Over-budget override</span>}
        </div>
        <div className="gantt-title-right">
          <span className="gantt-saved-indicator" title="Changes are saved to this HoldMyHand attempt automatically"><Check size={12} /> Saved</span>
          <button type="button" className="gantt-quick-btn light" onClick={toggleFullscreen} title={fullscreen ? 'Exit full screen' : 'Full screen'}>{fullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}</button>
        </div>
      </div>

      {/* Ribbon tabs */}
      <div className="gantt-ribbon-tabs">
        {RIBBON_TABS.map(t => (
          <button key={t.id} type="button" className={cls('gantt-rtab', ribbonTab === t.id && 'active')} onClick={() => { setRibbonTab(t.id); if (ribbonCollapsed) setRibbonCollapsed(false) }}>{t.label}</button>
        ))}
        <select className="gantt-ribbon-select" value={activeTabForMobile} onChange={(e) => setMobileRibbonSelect(e.target.value as RibbonTab)} aria-label="Gantt ribbon tab">
          {RIBBON_TABS.map(t => <option key={t.id} value={t.id}>{t.label}</option>)}
        </select>
        <span className="gantt-ribbon-spacer" />
        <button type="button" className="gantt-ribbon-collapse" onClick={() => setRibbonCollapsed(v => !v)} title={ribbonCollapsed ? 'Expand ribbon' : 'Collapse ribbon'}>{ribbonCollapsed ? <ChevronDown size={14} /> : <ArrowUpToLine size={14} />}</button>
      </div>

      {/* Ribbon */}
      {!ribbonCollapsed && <div className="gantt-ribbon" role="toolbar" aria-label="Gantt ribbon commands">{renderRibbonGroups()}</div>}

      {/* Watch mode bar — Next is primary, Play optional */}
      {mode === 'watch' && watchSteps?.length ? (
        <div className="gantt-watch-bar">
          <div className="gantt-watch-controls">
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setWatchIdx(0); setWatchPlaying(false); setWatchReplayKey(k => k + 1); setWatchWhy(false) }}><RotateCcw size={13} /> Replay</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setWatchPlaying(false); setWatchIdx(i => Math.max(0, i - 1)) }} disabled={watchIdx <= 0} aria-label="Previous step"><ChevronLeft size={14} /></button>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => { setWatchPlaying(false); setWatchIdx(i => Math.min(watchSteps.length - 1, i + 1)) }} disabled={watchIdx >= watchSteps.length - 1}>Next <ChevronRight size={14} /></button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setWatchPlaying(p => !p)}>{watchPlaying ? <Pause size={14} /> : <Play size={14} />} {watchPlaying ? 'Pause' : 'Play'}</button>
            <span className="gantt-watch-count">Step {Math.min(watchIdx + 1, watchSteps.length)} of {watchSteps.length} · {watchSteps[watchIdx]?.title}</span>
            <button type="button" className={cls('btn btn-secondary btn-sm', watchWhy && 'active')} onClick={() => setWatchWhy(v => !v)} aria-expanded={watchWhy}>Why? <ChevronDown size={13} /></button>
          </div>
          {watchIdx === 1 && taskById.has('t3') && (
            <div className="gantt-watch-calc">
              <strong>Example calculation (Task t3 · Install and configure server):</strong> 10 complex points × 8 h = 80 h → 10 working days → £2,800 labour at £35/h.
            </div>
          )}
          {watchWhy && <div className="gantt-watch-explain">
            <strong>{watchSteps[watchIdx]?.title}</strong>
            <p>{watchSteps[watchIdx]?.depth?.[(prefs?.holdmyhand?.explanation_depth || 'standard') as keyof Record<string, string>] || watchSteps[watchIdx]?.why || watchSteps[watchIdx]?.goal}</p>
            {watchSteps[watchIdx]?.prediction && <details className="gantt-watch-predict"><summary>Predict first: {watchSteps[watchIdx].prediction!.prompt}</summary><p><strong>{watchSteps[watchIdx].prediction!.answer}</strong> — {watchSteps[watchIdx].prediction!.explanation}</p></details>}
          </div>}
        </div>
      ) : null}

      {/* Inline editors for cost item / import note */}
      {importNote && <div className="gantt-import-note"><Info size={14} /> {importNote} <button type="button" className="gantt-link-btn" onClick={() => setImportNote('')}>Dismiss</button></div>}
      {costItemOpen && (
        <div className="gantt-inline-form">
          <strong>Add equipment / other cost item</strong>
          <input className="input input-sm" placeholder="Item name (e.g. Spare router)" value={newCost.name} onChange={(e) => setNewCost({ ...newCost, name: e.target.value })} aria-label="Cost item name" />
          <input className="input input-sm" type="number" min={0} step={0.01} placeholder="Amount £" value={newCost.amount} onChange={(e) => setNewCost({ ...newCost, amount: e.target.value })} aria-label="Cost item amount" />
          <select className="input input-sm" value={newCost.task_id} onChange={(e) => setNewCost({ ...newCost, task_id: e.target.value })} aria-label="Link cost item to task"><option value="">No task link</option>{computed.tasks.filter(t => !t.summary).map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
          <button className="btn btn-primary btn-sm" onClick={addCostItem}><Plus size={13} /> Add cost item</button>
          <button className="btn btn-secondary btn-sm" onClick={() => setCostItemOpen(false)}>Cancel</button>
        </div>
      )}

      {/* Mobile view switch for embedded / small screens */}
      <div className="gantt-mobile-tabs" role="tablist" aria-label="Gantt mobile panes">
        {view === 'gantt' ? ([['sheet', 'Sheet'], ['chart', 'Chart'], ['details', 'Details']] as const).map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={mobilePane === id} className={cls(mobilePane === id && 'active')} onClick={() => setMobilePane(id)}>{label}</button>) : <span className="gantt-mobile-view-label">{view === 'resources' ? 'Resource Sheet' : 'Reports & dashboard'}</span>}
      </div>

      {/* Main view */}
      <div className={cls('gantt-main', view !== 'gantt' && 'non-gantt')}>
        {view === 'gantt' && (
          <div className={cls('gantt-split', `mobile-${mobilePane}`)} style={{ gridTemplateColumns: `${splitPct}% 6px minmax(0, 1fr)` }}>
            <div className={cls('gantt-pane gantt-sheet-pane', mobilePane === 'chart' && 'mobile-hide')}>
              {renderSheet()}
            </div>
            <div className="gantt-splitter" role="separator" aria-orientation="vertical" aria-label="Drag to adjust split between task sheet and timeline" onPointerDown={startSplitDrag} title="Drag to resize task sheet and chart"><span /></div>
            <div className={cls('gantt-pane gantt-chart-pane', mobilePane === 'sheet' && 'mobile-hide')}>
              {renderChart()}
            </div>
            <aside className={cls('gantt-details-pane', mobilePane !== 'details' && 'desktop-hidden')}>
              {renderDetails()}
            </aside>
          </div>
        )}
        {view === 'resources' && renderResources()}
        {view === 'reports' && renderReports()}
      </div>

      {/* Status bar */}
      <div className="gantt-statusbar">
        <div className="gantt-status-left">
          {selectedTask ? <span><strong>{selectedTask.name}</strong> · {humanDate(selectedTask.start, { day: 'numeric', month: 'short' })} → {humanDate(selectedTask.finish, { day: 'numeric', month: 'short' })} · {selectedTask.duration_days} days · {money(selectedTask.cost)}</span> : <span>Select a task to inspect it.</span>}
          {importNote && <span className="gantt-status-note" title={importNote}><Info size={12} /> Imported</span>}
        </div>
        <div className="gantt-status-right">
          <button type="button" className={cls('gantt-status-budget', s.over_budget && 'over')} onClick={openBudgetReview} title="Open Stay under budget review"><CircleDollarSign size={13} /><span>Forecast <strong>{money(s.total_cost)}</strong> / Budget <strong>{money(s.budget)}</strong></span><span className="gantt-status-pill">{s.over_budget ? `${money(-s.variance)} over` : `${money(s.variance)} left`}</span></button>
          <span className={cls('gantt-status-deadline', s.late_working_days > 0 && 'late')}><Calendar size={13} /> Finish {humanDate(s.finish_date, { day: 'numeric', month: 'short' })} {s.deadline ? `· Deadline ${humanDate(s.deadline, { day: 'numeric', month: 'short' })}` : ''} {s.late_working_days > 0 ? `· ${s.late_working_days}d late` : s.deadline ? '· On time' : ''}</span>
          {s.overloaded_resources.length > 0 && <button type="button" className="gantt-status-overload" onClick={() => setView('resources')} title="Open Resource Sheet"><AlertTriangle size={13} /> {s.overloaded_resources.length} overload{s.overloaded_resources.length === 1 ? '' : 's'}</button>}
          <div className="gantt-view-switch" role="group" aria-label="Gantt view">
            <button type="button" className={cls(view === 'gantt' && 'active')} onClick={() => setView('gantt')}>Gantt</button>
            <button type="button" className={cls(view === 'resources' && 'active')} onClick={() => setView('resources')}>Resources</button>
            <button type="button" className={cls(view === 'reports' && 'active')} onClick={() => setView('reports')}>Reports</button>
          </div>
          <span className="gantt-status-zoom" title="Timeline zoom">{dayWidth}px/day</span>
        </div>
      </div>

      {/* Task Information dialog */}
      {taskInfoOpen && selectedTask && (
        <div className="gantt-dialog-backdrop" role="dialog" aria-modal="true" aria-label="Task Information" onClick={() => setTaskInfoOpen(false)}>
          <div className="gantt-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="gantt-dialog-head"><strong><Info size={15} /> Task Information</strong><button type="button" className="gantt-icon-btn" onClick={() => setTaskInfoOpen(false)} aria-label="Close task information"><X size={15} /></button></div>
            <div className="gantt-dialog-tabs">{(['general', 'predecessors', 'resources', 'notes'] as const).map(t => <button key={t} type="button" className={cls(taskInfoTab === t && 'active')} onClick={() => setTaskInfoTab(t)}>{t === 'general' ? 'General' : t === 'predecessors' ? 'Predecessors' : t === 'resources' ? 'Resources' : 'Notes'}</button>)}</div>
            <div className="gantt-dialog-body">
              {taskInfoTab === 'general' && (
                <div className="gantt-form-grid">
                  <label><span>Task name</span><input className="input input-sm" defaultValue={selectedTask.name} onBlur={(e) => { if (e.target.value.trim() && e.target.value.trim() !== selectedTask.name) updateTask(selectedTask.id, t => { t.name = e.target.value.trim() }, 'Rename task') }} /></label>
                  <label><span>Scheduling mode</span><select className="input input-sm" value={selectedTask.manual ? 'manual' : 'auto'} onChange={(e) => toggleMode(selectedTask)}><option value="auto">Auto scheduled</option><option value="manual">Manually scheduled</option></select></label>
                  <label><span>Duration (working days)</span><input className="input input-sm" type="number" min={selectedTask.milestone ? 0 : 1} defaultValue={selectedTask.duration_days} disabled={selectedTask.milestone || selectedTask.summary} onBlur={(e) => { const n = Math.max(selectedTask.milestone ? 0 : 1, Number(e.target.value) || 1); if (n !== selectedTask.duration_days) updateTask(selectedTask.id, t => { t.duration_days = n; t.work_hours = n * timeline.cal.hoursPerDay }, 'Change duration') }} /></label>
                  <label><span>Start date</span><input className="input input-sm" type="date" value={selectedTask.start} onChange={(e) => updateTask(selectedTask.id, t => { t.manual = true; t.start = e.target.value }, 'Change start date')} /></label>
                  <label><span>Finish (calculated)</span><input className="input input-sm" value={selectedTask.finish} readOnly /></label>
                  <label><span>Milestone</span><input type="checkbox" checked={!!selectedTask.milestone} onChange={(e) => updateTask(selectedTask.id, t => { t.milestone = e.target.checked; if (e.target.checked) t.duration_days = 0 }, 'Toggle milestone')} /></label>
                  <label><span>Progress %</span><input className="input input-sm" type="number" min={0} max={100} defaultValue={Number((selectedTask as any).progress || 0)} onBlur={(e) => updateTask(selectedTask.id, t => { (t as any).progress = Math.max(0, Math.min(100, Number(e.target.value) || 0)) }, 'Update progress')} /></label>
                  <label><span>Parent summary</span><select className="input input-sm" value={selectedTask.parent_id || ''} onChange={(e) => updateTask(selectedTask.id, t => { t.parent_id = e.target.value || null }, 'Change outline parent')}><option value="">Top level</option>{computed.tasks.filter(t => t.id !== selectedTask.id && t.summary).map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
                </div>
              )}
              {taskInfoTab === 'predecessors' && (
                <div className="gantt-stack">
                  <label><span>Predecessors (row number or task id, optional type FS/SS/FF/SF and lag)</span><textarea className="input input-sm" rows={3} defaultValue={predText(selectedTask, computed.tasks)} onBlur={(e) => { if (e.target.value !== predText(selectedTask, computed.tasks)) updateTask(selectedTask.id, t => { t.predecessors = parsePredText(e.target.value, computed.tasks, t.id) }, 'Update predecessors') }} /></label>
                  <div className="gantt-table-wrap"><table className="gantt-grid-table"><thead><tr><th>Predecessor</th><th>Type</th><th>Lag</th><th /></tr></thead><tbody>
                    {selectedTask.predecessors.map((p, i) => { const pt = taskById.get(p.id); return <tr key={`${p.id}-${i}`}><td>{pt?.name || p.id}</td><td>{p.type}</td><td>{p.lag} day(s)</td><td><button type="button" className="gantt-icon-btn danger" onClick={() => updateTask(selectedTask.id, t => { t.predecessors = (t.predecessors || []).filter(x => (typeof x === 'string' ? x : x.id) !== p.id) }, 'Remove predecessor')}><X size={13} /></button></td></tr> })}
                    {!selectedTask.predecessors.length && <tr><td colSpan={4} className="gantt-muted">No predecessors. Link tasks on the Task ribbon or paste a row reference.</td></tr>}
                  </tbody></table></div>
                </div>
              )}
              {taskInfoTab === 'resources' && (
                <div className="gantt-stack">
                  <label><span>Assigned resource</span><select className="input input-sm" value={selectedTask.assignments[0]?.resource_id || ''} onChange={(e) => assignResource(selectedTask.id, e.target.value)}><option value="">— Unassigned —</option>{computed.resources.map(r => <option key={r.id} value={r.id}>{r.name} · {r.role} · {money(r.rate_per_hour)}/h{r.overloaded ? ' · overloaded' : ''}</option>)}</select></label>
                  {selectedTask.assignments[0] && <div className="gantt-assign-card"><strong>{resourceById.get(selectedTask.assignments[0].resource_id)?.name}</strong><span>{selectedTask.assignments[0].hours} hours × {money(selectedTask.assignments[0].rate_per_hour)}/h = <b>{money(selectedTask.assignments[0].cost)}</b></span><small>Duration {selectedTask.duration_days} working day(s) → {humanDate(selectedTask.start)} to {humanDate(selectedTask.finish)}. Changing the resource uses that role's function-point hours where defined.</small></div>}
                  <div className="gantt-assign-hint"><Info size={13} /> If a resource is overloaded, open the Resource Sheet to see overload dates or use Stay under budget to compare affordable reassignments.</div>
                </div>
              )}
              {taskInfoTab === 'notes' && (
                <label className="gantt-stack"><span>Notes & calculation assumptions</span><textarea className="input" rows={7} defaultValue={selectedTask.notes} onBlur={(e) => updateTask(selectedTask.id, t => { t.notes = e.target.value }, 'Update notes')} /></label>
              )}
            </div>
            <div className="gantt-dialog-foot"><button type="button" className="btn btn-secondary btn-sm" onClick={() => setTaskInfoOpen(false)}>Close</button></div>
          </div>
        </div>
      )}

      {/* Project Information dialog */}
      {projectInfoOpen && (
        <div className="gantt-dialog-backdrop" role="dialog" aria-modal="true" aria-label="Project Information" onClick={() => setProjectInfoOpen(false)}>
          <div className="gantt-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="gantt-dialog-head"><strong><Info size={15} /> Project Information</strong><button type="button" className="gantt-icon-btn" onClick={() => setProjectInfoOpen(false)}><X size={15} /></button></div>
            <div className="gantt-dialog-body gantt-form-grid">
              <label><span>Project name</span><input className="input input-sm" defaultValue={project.name} onBlur={(e) => { if (e.target.value.trim() && e.target.value.trim() !== project.name) { const next = clone(project); next.name = e.target.value.trim(); commitProject(next, 'Rename project') } }} /></label>
              <label><span>Start date</span><input className="input input-sm" type="date" value={project.start_date} onChange={(e) => { if (e.target.value) { const next = clone(project); next.start_date = e.target.value; commitProject(next, 'Change project start date') } }} /></label>
              <label><span>Deadline</span><input className="input input-sm" type="date" value={project.deadline || ''} onChange={(e) => { const next = clone(project); next.deadline = e.target.value; commitProject(next, 'Change deadline') }} /></label>
              <label><span>Budget limit (£)</span><input className="input input-sm" type="number" min={0} step={100} value={budgetLimitDraft} disabled={mode === 'exam'} onChange={(e) => setBudgetLimitDraft(e.target.value)} onBlur={setBudget} /></label>
              <label><span>Hours per working day</span><input className="input input-sm" type="number" min={1} max={24} value={computed.calendar.hours_per_day} onChange={(e) => { const v = Math.max(1, Math.min(24, Number(e.target.value) || 8)); const next = clone(project); next.calendar = { ...(next.calendar || { workdays: [0, 1, 2, 3, 4], hours_per_day: 8 }), hours_per_day: v }; commitProject(next, 'Change working hours per day') }} /></label>
              <div className="gantt-form-static"><span>Working calendar</span><strong>Mon–Fri · {computed.calendar.hours_per_day} hours/day</strong><small>Weekends and holidays add no labour hours.</small></div>
            </div>
            <div className="gantt-dialog-foot"><button type="button" className="btn btn-secondary btn-sm" onClick={() => setProjectInfoOpen(false)}>Close</button></div>
          </div>
        </div>
      )}

      {/* Budget guard / Stay under budget dialog */}
      {budgetDialog && (
        <div className="gantt-dialog-backdrop" role="dialog" aria-modal="true" aria-label="Stay under budget" onClick={() => setBudgetDialog(null)}>
          <div className="gantt-dialog gantt-budget-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="gantt-dialog-head"><strong><ShieldAlert size={15} /> Stay under budget</strong><button type="button" className="gantt-icon-btn" onClick={() => setBudgetDialog(null)} aria-label="Close budget review"><X size={15} /></button></div>
            <div className="gantt-dialog-body">
              {budgetDialog.pending ? (
                <p className="gantt-budget-lead">The edit <strong>“{budgetDialog.pending.label}”</strong> would put the forecast over the allocated budget. The current plan has <strong>not</strong> been changed yet. Review the consequences, cancel, apply an affordable alternative, or explicitly override.</p>
              ) : (
                <p className="gantt-budget-lead">Review the forecast against the actual budget limit. Alternatives show the effect on cost, hours and finish date. Accepted changes can be undone with Ctrl/⌘+Z.</p>
              )}
              <div className="gantt-budget-compare">
                <div><span className="eyebrow">Current plan</span><strong>{money((budgetDialog.pending ? budgetDialog.baseComputed : computed).summary.total_cost)}</strong><small>Finish {humanDate((budgetDialog.pending ? budgetDialog.baseComputed : computed).summary.finish_date)} · {(budgetDialog.pending ? budgetDialog.baseComputed : computed).summary.over_budget ? `${money(-(budgetDialog.pending ? budgetDialog.baseComputed : computed).summary.variance)} over` : `${money((budgetDialog.pending ? budgetDialog.baseComputed : computed).summary.variance)} left`}</small></div>
                {budgetDialog.pending && <div className="worse"><span className="eyebrow">Proposed edit (not applied)</span><strong>{money(budgetDialog.pending.computed.summary.total_cost)}</strong><small>Finish {humanDate(budgetDialog.pending.computed.summary.finish_date)} · {money(-budgetDialog.pending.computed.summary.variance)} over · Δ {money(budgetDialog.pending.computed.summary.total_cost - budgetDialog.baseComputed.summary.total_cost)}</small></div>}
                <div><span className="eyebrow">Budget limit</span><strong>{money(budgetDialog.pending ? (budgetDialog.pending.project.budget ?? computed.budget) : computed.budget)}</strong><small>Actual limit is retained; an overrun stays visible.</small></div>
              </div>
              <div className="gantt-budget-options">
                <h4>Affordable alternatives {budgetDialog.pending ? `for “${budgetDialog.pending.label}”` : 'for the current plan'}</h4>
                {mode === 'exam' ? (
                  <p className="gantt-budget-none">Suggested alternatives are withheld in Exam mode until manual submission. Cancel and adjust your own plan, or explicitly apply the edit if it belongs in your answer. Ordinary costs and reports remain available.</p>
                ) : budgetDialog.alternatives.length ? budgetDialog.alternatives.map(alt => (
                  <div key={alt.id} className={cls('gantt-budget-option', alt.fits_budget ? 'fits' : 'short')}>
                    <div className="gantt-budget-option-main"><strong>{alt.label}</strong><span>Forecast <b>{money(alt.cost)}</b> · change <b>{alt.delta_cost >= 0 ? '+' : '−'}{money(Math.abs(alt.delta_cost))}</b> · hours <b>{alt.delta_hours >= 0 ? '+' : ''}{alt.delta_hours}h</b> · finish <b>{humanDate(alt.finish_date, { day: 'numeric', month: 'short' })}</b>{alt.late_working_days > 0 ? ` · ${alt.late_working_days}d late` : alt.finish_date !== computed.summary.finish_date ? ' · finish changes' : ' · finish unchanged'}</span>{!alt.fits_budget && <em>Still {money(alt.shortfall)} over budget after this option.</em>}{alt.fits_budget && <em className="ok">Brings the forecast within budget.</em>}</div>
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => applyAlternative(alt)}>Apply alternative</button>
                  </div>
                )) : <p className="gantt-budget-none">No single reassignment or equipment change brings this plan within budget. The remaining shortfall is {money(Math.max(0, (budgetDialog.pending?.computed || computed).summary.total_cost - (budgetDialog.pending?.project.budget ?? computed.budget)))}. Change scope, budget or assignments explicitly, then recalculate.</p>}
              </div>
              <div className="gantt-dialog-note"><Info size={13} /> In Exam mode, suggested alternatives are withheld until submission. Reports and ordinary costs remain available. Any accepted overrun stays flagged in the status bar.</div>
            </div>
            <div className="gantt-dialog-foot">
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setBudgetDialog(null)}>Cancel</button>
              {budgetDialog.pending && <button type="button" className="btn btn-danger-soft btn-sm" onClick={applyAnyway}><AlertTriangle size={14} /> Apply anyway (explicit override)</button>}
              {!budgetDialog.pending && computed.summary.over_budget && <button type="button" className="btn btn-danger-soft btn-sm" onClick={acceptCurrentOverBudget}><AlertTriangle size={14} /> Accept current over-budget plan</button>}
            </div>
          </div>
        </div>
      )}

      {/* Print preview */}
      {printPreview && (
        <div className="gantt-print-overlay" role="dialog" aria-modal="true" aria-label="Print preview">
          <div className="gantt-print-toolbar">
            <div><strong><Printer size={15} /> Print preview</strong><select value={printPreview} onChange={(e) => setPrintPreview(e.target.value as PrintKind)} aria-label="Print document"><option value="gantt">Gantt chart</option><option value="resources">Resource list</option><option value="cost">Cost plan</option></select></div>
            <div><button type="button" className="btn btn-secondary btn-sm" onClick={() => downloadPdf(printPreview)} disabled={!!exportBusy}><Download size={14} /> Download PDF</button><button type="button" className="btn btn-primary btn-sm" onClick={() => { onExport?.(printPreview); window.print() }}><Printer size={14} /> Print</button><button type="button" className="btn btn-secondary btn-sm" onClick={() => setPrintPreview(null)}><X size={14} /> Close</button></div>
          </div>
          <div className="gantt-print-canvas">{renderPrintDoc(printPreview)}</div>
        </div>
      )}
    </div>
  )

  function renderDetails() {
    if (!selectedTask) return <div className="gantt-details-empty"><Info size={18} /><strong>Select a task</strong><span>Its dates, cost, dependencies and resource assignments appear here.</span></div>
    const t = selectedTask
    return (
      <div className="gantt-details">
        <div className="gantt-details-head"><div><span className="eyebrow">Selected task</span><strong>{t.name}</strong><small>{t.summary ? 'Summary task' : t.milestone ? 'Milestone' : `${t.duration_days} working day(s) · ${t.manual ? 'Manual' : 'Auto'} schedule`}</small></div><button type="button" className="btn btn-secondary btn-sm" onClick={() => { setTaskInfoTab('general'); setTaskInfoOpen(true) }}><Info size={13} /> Edit</button></div>
        <div className="gantt-details-grid">
          <div><span>Start</span><strong>{humanDate(t.start)}</strong></div><div><span>Finish</span><strong>{humanDate(t.finish)}</strong></div>
          <div><span>Work</span><strong>{Math.round(t.work_hours * 10) / 10} h</strong></div><div><span>Cost</span><strong>{money(t.cost)}</strong></div>
          <div><span>Predecessors</span><strong>{predText(t, computed.tasks) || 'None'}</strong></div><div><span>Critical</span><strong>{computed.critical_path.includes(t.id) ? 'Yes — zero float' : 'No'}</strong></div>
        </div>
        <div className="gantt-details-section"><h5>Resources</h5>{t.assignments.length ? t.assignments.map(a => { const r = resourceById.get(a.resource_id); return <div key={a.resource_id} className="gantt-details-res"><strong>{r?.name || a.resource_id}</strong><span>{r?.role} · {a.hours}h × {money(a.rate_per_hour)}/h = {money(a.cost)}</span>{r?.overloaded ? <em><AlertTriangle size={12} /> overallocated on {r.overload_dates.length} day(s)</em> : null}</div> }) : <p className="gantt-muted">Unassigned. Open Task Information → Resources to assign someone.</p>}</div>
        {t.notes && <div className="gantt-details-section"><h5>Notes & assumptions</h5><p>{t.notes}</p></div>}
        <div className="gantt-details-section"><h5>Quick actions</h5><div className="gantt-details-actions"><button type="button" className="btn btn-secondary btn-sm" onClick={() => moveSelectedBy(-1)}><ArrowLeft size={13} /> 1 day earlier</button><button type="button" className="btn btn-secondary btn-sm" onClick={() => moveSelectedBy(1)}>1 day later <ChevronRight size={13} /></button><button type="button" className="btn btn-secondary btn-sm" onClick={zoomToSelection}><Filter size={13} /> Zoom to task</button></div></div>
      </div>
    )
  }
}
