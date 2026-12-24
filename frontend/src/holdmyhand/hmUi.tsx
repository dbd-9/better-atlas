import React, { useMemo } from 'react'
import { EditorView } from '@codemirror/view'
import { ChevronDown, ChevronLeft, ChevronRight, FileText, Pause, Play, RotateCcw } from 'lucide-react'
import { cls } from '../utils'
import type { HmActivity, HmAnnotation, HmDepth, HmLesson, HmStep } from './types'

// ---------------------------------------------------------------------------
// Device-local UI preferences (no backend schema dependency)
// ---------------------------------------------------------------------------
export interface HmUiPrefs {
  autoFollow: boolean
  codeFontSize: number
  syntaxColours: boolean
}

const HM_UI_PREFS_KEY = 'atlas:hm-ui-prefs:v1'
export const DEFAULT_HM_UI_PREFS: HmUiPrefs = {
  autoFollow: true,
  codeFontSize: 14,
  syntaxColours: true,
}

export function loadHmUiPrefs(): HmUiPrefs {
  try {
    const raw = localStorage.getItem(HM_UI_PREFS_KEY)
    if (!raw) return DEFAULT_HM_UI_PREFS
    const parsed = JSON.parse(raw)
    return {
      autoFollow: parsed.autoFollow !== false,
      codeFontSize: Math.max(12, Math.min(22, Number(parsed.codeFontSize) || 14)),
      syntaxColours: parsed.syntaxColours !== false,
    }
  } catch {
    return DEFAULT_HM_UI_PREFS
  }
}

export function saveHmUiPrefs(patch: Partial<HmUiPrefs>): HmUiPrefs {
  const next = { ...loadHmUiPrefs(), ...patch }
  try {
    localStorage.setItem(HM_UI_PREFS_KEY, JSON.stringify(next))
    window.dispatchEvent(new CustomEvent('atlas:hm-ui-prefs', { detail: next }))
  } catch {}
  return next
}

export function useHmUiPrefs(): [HmUiPrefs, (patch: Partial<HmUiPrefs>) => void] {
  const [prefs, setPrefs] = React.useState<HmUiPrefs>(loadHmUiPrefs)
  React.useEffect(() => {
    const onChange = (e: Event) => {
      const detail = (e as CustomEvent<HmUiPrefs>).detail
      if (detail) setPrefs(detail)
      else setPrefs(loadHmUiPrefs())
    }
    window.addEventListener('atlas:hm-ui-prefs', onChange)
    return () => window.removeEventListener('atlas:hm-ui-prefs', onChange)
  }, [])
  const update = React.useCallback((patch: Partial<HmUiPrefs>) => {
    setPrefs(saveHmUiPrefs(patch))
  }, [])
  return [prefs, update]
}

// ---------------------------------------------------------------------------
// Extended compatible contract types (DeepSeek owns types.ts)
// ---------------------------------------------------------------------------
export interface HmStepFrame {
  node_ids?: string[]
  edge_ids?: string[]
  active_ids?: string[]
  python_lines?: [number, number]
  pseudocode_lines?: [number, number]
  python_until?: number
  pseudocode_until?: number
  variables?: Record<string, any>
  outputs?: string[]
  focus_label?: string
  tool_state?: Record<string, any>
}

export type HmStepExt = HmStep & {
  requirement_ids?: string[]
  pause_for?: 'prediction' | 'input' | 'retry' | 'output'
  frame?: HmStepFrame
}

export type HmAnnotationExt = HmAnnotation & {
  rects?: { x: number; y: number; w: number; h: number }[]
  anchor?: { quote: string; prefix?: string; suffix?: string }
  shared_activity_ids?: string[]
}

// ---------------------------------------------------------------------------
// Text helpers: strip raw Markdown delimiters & humanise internal IDs
// ---------------------------------------------------------------------------
export function cleanInlineText(text?: string | null): string {
  if (!text) return ''
  return String(text)
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^\s*#{1,4}\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()
}

const NODE_DISPLAY_NAMES: Record<string, string> = {
  start: 'Start',
  end: 'End',
  first: 'First name input',
  last: 'Last name input',
  count: 'Character count input',
  num_dec: 'Whole-number check',
  num_err: 'Whole-number error',
  range_dec: 'Range check (5–15)',
  range_err: 'Range error',
  generate: 'Generate target characters',
  show: 'Show target to user',
  start_timer: 'Start timer',
  attempt: 'Typing attempt input',
  stop_timer: 'Stop timer & elapsed time',
  elapsed: 'Elapsed time calculation',
  init: 'Reset matches & position',
  loop_dec: 'Loop condition (more characters?)',
  match_dec: 'Compare characters at position',
  inc_correct: 'Add 1 to matches',
  inc_pos: 'Move to next position',
  out: 'Display final results',
  p_start: 'Start',
  p_first: 'Input first name',
  p_last: 'Input last name',
  p_input_count_2: 'Input character count',
  p_check_number: 'Check whole number',
  p_error_number: 'Whole-number error message',
  p_check_range: 'Check range',
  p_error_range: 'Range error message',
  p_generate: 'Generate random target',
  p_show_target: 'Display target',
  p_start_timer: 'Start clock',
  p_input_attempt: 'Input typing attempt',
  p_stop_timer: 'Stop clock',
  p_elapsed: 'Calculate elapsed time',
  p_init: 'Set matches to 0',
  p_init_pos: 'Set position to 1',
  p_loop: 'Loop condition',
  p_compare: 'Compare position characters',
  p_inc_correct: 'Add 1 to matches',
  p_compare_end: 'Keep matches unchanged',
  p_inc_pos: 'Next position',
  p_output_name: 'Display full name',
  p_output_time: 'Display elapsed time',
  p_output_correct: 'Display match count',
  p_end: 'End',
  skip_match: 'Keep matches unchanged',
}

export function humanizeId(id?: string | null): string {
  if (!id) return ''
  const key = String(id).trim()
  if (NODE_DISPLAY_NAMES[key]) return NODE_DISPLAY_NAMES[key]
  return key
    .replace(/^(p_|u[34]-|n_|e_)/, '')
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase())
}

// ---------------------------------------------------------------------------
// Shared Paper requirement resolution (supports DeepSeek requirement_ids
// and falls back intelligently for legacy packs including U4 p.6-7 -> p.8-9)
// ---------------------------------------------------------------------------
export function getStepPageLabel(step?: HmStepExt | null, ann?: HmAnnotationExt | null): string {
  if (ann?.page) return `p. ${ann.page}`
  const raw = String(step?.evidence?.page ?? '').trim()
  if (!raw) return ''
  // Fix legacy typo "5–15 inclusive (Information page 7)" -> "p. 7"
  const pageMatch = raw.match(/page\s*(\d+(?:\s*[–-]\s*\d+)?)/i)
  if (pageMatch) return `p. ${pageMatch[1]}`
  if (/^\d+(?:\s*[–-]\s*\d+)?$/.test(raw)) return `p. ${raw}`
  return raw
}

export function resolveActivityAnnotations(
  lesson: HmLesson,
  activity: HmActivity,
  step?: HmStepExt | null,
): HmAnnotationExt[] {
  const teacher = (lesson.annotations || []).filter((a) => a.layer !== 'learner') as HmAnnotationExt[]
  const reqIds = new Set<string>()
  if (step?.requirement_ids?.length) for (const rid of step.requirement_ids) reqIds.add(rid)
  for (const s of (activity.steps || []) as HmStepExt[]) {
    for (const rid of s.requirement_ids || []) reqIds.add(rid)
  }
  const isForActivity = (a: HmAnnotationExt) =>
    a.activity_id === activity.id || ((a as any).activity_ids || []).includes(activity.id)

  // If DeepSeek populated requirement_ids, use the shared requirement links.
  if (reqIds.size > 0) {
    const matched = teacher.filter((a) => (a.requirement_ids || []).some((rid) => reqIds.has(rid)) && (isForActivity(a) || (a.requirement_ids || []).some((rid) => reqIds.has(rid))))
    const direct = teacher.filter((a) => isForActivity(a) && !matched.includes(a))
    const seen = new Set<string>()
    return [...matched, ...direct].filter((a) => {
      if (seen.has(a.id)) return false
      seen.add(a.id)
      return true
    }).sort((a, b) => a.page - b.page)
  }

  // Legacy fallback for Unit 4: Programming / Pseudocode / Test Plan / Evaluation need brief (p.6) + limits (p.7)
  const byShared = teacher.filter(isForActivity)
  if (lesson.unit_id === 'unit4' && activity.tool !== 'flowchart') {
    const hasLimits = byShared.some((a) => a.page === 7)
    const hasBrief = byShared.some((a) => a.page === 6)
    const extra: HmAnnotationExt[] = []
    if (['python', 'pseudocode', 'testplan', 'evaluation'].includes(activity.tool)) {
      if (!hasBrief) extra.push(...teacher.filter((a) => a.page === 6))
      if (!hasLimits) extra.push(...teacher.filter((a) => a.page === 7))
    }
    const seen = new Set<string>()
    return [...extra, ...byShared].filter((a) => {
      if (seen.has(a.id)) return false
      seen.add(a.id)
      return true
    }).sort((a, b) => a.page - b.page)
  }
  return byShared
}

export function resolveStepAnnotation(
  lesson: HmLesson,
  activity: HmActivity,
  step?: HmStepExt | null,
): HmAnnotationExt | null {
  const teacher = (lesson.annotations || []).filter((a) => a.layer !== 'learner') as HmAnnotationExt[]
  const isForActivity = (a: HmAnnotationExt) =>
    a.activity_id === activity.id || ((a as any).activity_ids || []).includes(activity.id)
  const stepReqIds = new Set<string>(step?.requirement_ids || [])
  if (stepReqIds.size > 0) {
    const exact = teacher.filter((a) => (a.requirement_ids || []).some((rid) => stepReqIds.has(rid)))
    if (exact.length) {
      // Prefer a phrase shared with this activity; then the first exact requirement match.
      return exact.find(isForActivity) || exact[0]
    }
  }
  const list = resolveActivityAnnotations(lesson, activity, step)
  if (step?.requirement_ids?.length) {
    const hit = list.find((a) => (a.requirement_ids || []).some((rid) => step.requirement_ids!.includes(rid)))
    if (hit) return hit
  }
  const pageText = String(step?.evidence?.page ?? '')
  const pageNum = (() => {
    const m = pageText.match(/page\s*(\d+)/i) || pageText.match(/^(\d+)/)
    return m ? Number(m[1]) : 0
  })()
  if (pageNum) {
    const onPage = list.find((a) => a.page === pageNum)
    if (onPage) return onPage
  }
  return list[0] || null
}

// ---------------------------------------------------------------------------
// Inline amber Paper cue strip (visible even when Paper is closed)
// ---------------------------------------------------------------------------
export function PaperCueStrip({
  pageLabel,
  quote,
  label,
  onOpenPaper,
}: {
  pageLabel?: string
  quote?: string
  label?: string
  onOpenPaper: () => void
}) {
  if (!pageLabel && !quote) return null
  const shortQuote = cleanInlineText(quote || label || '')
  return (
    <button type="button" className="hm-paper-cue" onClick={onOpenPaper} title="Open this exact requirement on the paper">
      <FileText size={13} className="hm-paper-cue-icon" />
      {pageLabel && <span className="hm-paper-cue-page">Paper, {pageLabel}</span>}
      {shortQuote && <span className="hm-paper-cue-quote">{shortQuote.length > 108 ? shortQuote.slice(0, 107) + '…' : shortQuote}</span>}
      <span className="hm-paper-cue-open">View</span>
    </button>
  )
}

// ---------------------------------------------------------------------------
// Shared CodeMirror theme for Python (Watch & Guided identical!)
// ---------------------------------------------------------------------------
export function buildPythonEditorTheme(fontSize = 14) {
  return EditorView.theme({
    '&': {
      fontSize: `${fontSize}px`,
      backgroundColor: 'var(--surface)',
    },
    '.cm-content': {
      fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
      lineHeight: '1.55',
      padding: '10px 0',
    },
    '.cm-line': {
      paddingLeft: '12px',
      paddingRight: '14px',
    },
    '.cm-gutters': {
      backgroundColor: 'var(--surface-2)',
      color: 'var(--text-3)',
      border: 'none',
      borderRight: '1px solid var(--border)',
      minWidth: '40px',
    },
    '.cm-lineNumbers .cm-gutterElement': {
      padding: '0 8px 0 6px',
      fontSize: '0.88em',
    },
    '.cm-activeLine': {
      backgroundColor: 'color-mix(in srgb, var(--accent) 8%, transparent)',
    },
    '.cm-activeLineGutter': {
      backgroundColor: 'color-mix(in srgb, var(--accent) 12%, transparent)',
      color: 'var(--accent-text, var(--accent))',
    },
    '.cm-scroller': { overflow: 'auto' },
    '.cm-hm-focus-line': {
      backgroundColor: 'color-mix(in srgb, #2563eb 13%, transparent)',
      boxShadow: 'inset 3px 0 0 #2563eb',
    },
    '.cm-hm-dim-line': {
      opacity: '0.35',
    },
  })
}

// ---------------------------------------------------------------------------
// Pseudocode syntax highlighter (Watch, Guided editor backdrop, Worked)
// ---------------------------------------------------------------------------
const PSEUDO_KEYWORDS = new Set([
  'START', 'END', 'BEGIN', 'STOP', 'INPUT', 'OUTPUT', 'PRINT', 'DISPLAY', 'READ', 'WRITE',
  'SET', 'LET', 'IF', 'THEN', 'ELSE', 'ELIF', 'ELSEIF', 'ENDIF', 'END IF',
  'WHILE', 'DO', 'ENDWHILE', 'END WHILE', 'REPEAT', 'UNTIL',
  'FOR', 'TO', 'STEP', 'NEXT', 'ENDFOR', 'END FOR', 'EACH', 'IN',
  'FUNCTION', 'ENDFUNCTION', 'PROCEDURE', 'ENDPROCEDURE', 'RETURN', 'CALL',
  'AND', 'OR', 'NOT', 'TRUE', 'FALSE', 'TRY', 'EXCEPT', 'CATCH', 'ENDTRY',
  'IS', 'MOD', 'DIV', 'INTEGER', 'REAL', 'STRING', 'BOOLEAN',
])

const PSEUDO_TOKEN_RE = /(\/\/.*|#.*|"[^"\n]*"|'[^'\n]*'|\b\d+(?:\.\d+)?\b|<=|>=|<>|!=|==|←|<-|[=<>+\-*/%():,[\]]|\b[A-Za-z_][A-Za-z0-9_]*\b)/g

export type PseudoToken = { type: 'kw' | 'str' | 'num' | 'op' | 'comment' | 'fn' | 'id' | 'plain'; text: string }

export function tokenizePseudocodeLine(line: string): PseudoToken[] {
  if (!line) return [{ type: 'plain', text: ' ' }]
  const tokens: PseudoToken[] = []
  let last = 0
  PSEUDO_TOKEN_RE.lastIndex = 0
  let m: RegExpExecArray | null
  while ((m = PSEUDO_TOKEN_RE.exec(line)) !== null) {
    if (m.index > last) tokens.push({ type: 'plain', text: line.slice(last, m.index) })
    const raw = m[0]
    if (raw.startsWith('//') || raw.startsWith('#')) {
      tokens.push({ type: 'comment', text: raw })
    } else if (raw.startsWith('"') || raw.startsWith("'")) {
      tokens.push({ type: 'str', text: raw })
    } else if (/^\d/.test(raw)) {
      tokens.push({ type: 'num', text: raw })
    } else if (/^(<=|>=|<>|!=|==|←|<-|[=<>+\-*/%():,[\]])$/.test(raw)) {
      tokens.push({ type: 'op', text: raw })
    } else if (PSEUDO_KEYWORDS.has(raw.toUpperCase())) {
      tokens.push({ type: 'kw', text: raw })
    } else if (/^[A-Z0-9_]{4,}$/.test(raw) && line[m.index + raw.length] === '(') {
      tokens.push({ type: 'fn', text: raw })
    } else if (line[m.index + raw.length] === '(') {
      tokens.push({ type: 'fn', text: raw })
    } else {
      tokens.push({ type: 'id', text: raw })
    }
    last = m.index + raw.length
  }
  if (last < line.length) tokens.push({ type: 'plain', text: line.slice(last) })
  return tokens
}

export function HighlightedPseudocode({ text, enabled = true }: { text: string; enabled?: boolean }) {
  const tokens = useMemo(() => (enabled ? tokenizePseudocodeLine(text) : null), [text, enabled])
  if (!enabled || !tokens) return <>{text || ' '}</>
  return (
    <>
      {tokens.map((tok, i) =>
        tok.type === 'plain' ? (
          <React.Fragment key={i}>{tok.text}</React.Fragment>
        ) : (
          <span key={i} className={`hm-tok-${tok.type}`}>{tok.text}</span>
        ),
      )}
    </>
  )
}

// ---------------------------------------------------------------------------
// Minimal Watch Step Bar — Next is primary, Play is optional & adjustable
// ---------------------------------------------------------------------------
export const PLAY_SPEEDS = [
  { value: 0.5, label: 'Slow' },
  { value: 1, label: 'Normal' },
  { value: 1.5, label: 'Fast' },
]

export function WatchStepBar({
  index,
  total,
  title,
  cue,
  pauseFor,
  playing,
  speed,
  onSpeed,
  onBack,
  onNext,
  onReplay,
  onTogglePlay,
  whyOpen,
  onToggleWhy,
  whyContent,
  extra,
  disableNext,
  nextLabel = 'Next',
  className,
}: {
  index: number
  total: number
  title: string
  cue?: string
  pauseFor?: 'prediction' | 'input' | 'retry' | 'output'
  playing: boolean
  speed: number
  onSpeed?: (v: number) => void
  onBack: () => void
  onNext: () => void
  onReplay: () => void
  onTogglePlay: () => void
  whyOpen?: boolean
  onToggleWhy?: () => void
  whyContent?: React.ReactNode
  extra?: React.ReactNode
  disableNext?: boolean
  nextLabel?: string
  className?: string
}) {
  const pauseLabel = pauseFor === 'prediction'
    ? 'Predict before revealing'
    : pauseFor === 'input'
      ? 'Waiting for input'
      : pauseFor === 'retry'
        ? 'Retry loop'
        : pauseFor === 'output'
          ? 'Check output'
          : ''
  const pct = total > 0 ? ((Math.min(index + 1, total)) / total) * 100 : 0

  return (
    <div className={cls('hm-watch-bar hm-watch-minimal', className)}>
      <div className="hm-watch-top-row">
        <div className="hm-watch-title-block">
          <div className="hm-watch-headline">
            <span className="hm-watch-step-title">{title}</span>
            <span className="hm-watch-count">Step {Math.min(index + 1, total)} of {total}</span>
            {pauseLabel && <span className={cls('hm-pause-pill', pauseFor)}>{pauseLabel}</span>}
          </div>
          {cue && <p className="hm-watch-cue">{cleanInlineText(cue)}</p>}
        </div>
        <div className="hm-watch-controls">
          <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={onReplay} title="Replay from the start" aria-label="Replay">
            <RotateCcw size={13} />
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onBack} disabled={index <= 0} aria-label="Back">
            <ChevronLeft size={14} /> <span className="hm-btn-text">Back</span>
          </button>
          <button type="button" className="btn btn-primary btn-sm hm-next-primary" onClick={onNext} disabled={disableNext ?? index >= total - 1}>
            {nextLabel} <ChevronRight size={14} />
          </button>
          <button type="button" className={cls('btn btn-secondary btn-sm', playing && 'hm-playing')} onClick={onTogglePlay} aria-pressed={playing}>
            {playing ? <Pause size={13} /> : <Play size={13} />} <span className="hm-btn-text">{playing ? 'Pause' : 'Play'}</span>
          </button>
          {onSpeed && (
            <select
              className="input input-sm hm-speed-select"
              value={speed}
              onChange={(e) => onSpeed(Number(e.target.value))}
              aria-label="Playback speed"
            >
              {PLAY_SPEEDS.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          )}
          {onToggleWhy && (
            <button type="button" className={cls('hm-why-btn', whyOpen && 'active')} onClick={onToggleWhy} aria-expanded={whyOpen}>
              Why? <ChevronDown size={13} />
            </button>
          )}
        </div>
      </div>
      <div className="hm-watch-progress"><span style={{ width: `${pct}%` }} /></div>
      {extra}
      {whyOpen && whyContent && <div className="hm-watch-explain">{whyContent}</div>}
    </div>
  )
}
