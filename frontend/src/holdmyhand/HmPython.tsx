import React, { useEffect, useMemo, useRef, useState } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { python } from '@codemirror/lang-python'
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view'
import { RangeSetBuilder } from '@codemirror/state'
import { CheckCircle2, ChevronLeft, ChevronRight, Code2, CornerUpLeft, Lightbulb, Loader2, Play, RotateCcw, Send, Square, Terminal, WifiOff, XCircle } from 'lucide-react'
import { post } from '../api'
import { useTheme } from '../theme'
import { usePreferences } from '../preferences'
import { useToast } from '../components/toast'
import { cls } from '../utils'
import { runPythonOffline, runPythonTestsOffline } from './pyodideRunner'
import {
  buildPythonEditorTheme,
  cleanInlineText,
  useHmUiPrefs,
  WatchStepBar,
  type HmStepExt,
} from './hmUi'
import type { HmActivity, HmDepth, HmLesson, HmMode } from './types'

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  value: any
  onChange: (value: any) => void
  state: Record<string, any>
  onAddRunEvidence: (run: any) => void
  onCheck?: (overrideAnswer?: any) => void
  offline?: boolean
  onStepChange?: (stepIdx: number, step?: HmStepExt | null) => void
  stepIndex?: number
  onOpenHelp?: (e: React.MouseEvent) => void
}

interface PyBlock {
  startLine: number // 1-based inclusive
  endLine: number   // 1-based inclusive
  stepIdx: number
  title: string
  cue: string
  pauseFor?: 'prediction' | 'input' | 'retry' | 'output'
  variables?: Record<string, any>
  outputs?: string[]
}

// Optional dynamic loader for DeepSeek's interactiveRunner.ts (matches its exact contract)
type InteractiveEv =
  | { type: 'output'; text: string }
  | { type: 'input_request'; prompt: string }
  | { type: 'completed'; exit_code: number; elapsed_ms: number; observed: true }
  | { type: 'error'; code: string; message: string }
  | { type: 'unavailable'; reason: string }

const interactiveModules = import.meta.glob<{
  startInteractiveRun?: (
    code: string,
    onEvent: (ev: InteractiveEv) => void,
    options?: { owner?: string },
  ) => Promise<{ runId: string | null; done: boolean; sendInput: (text: string) => Promise<void>; stop: () => Promise<void> }>
}>('./interactiveRunner.ts')

function buildLineHighlightExt(focusStart: number, focusEnd: number) {
  const focusDeco = Decoration.line({ class: 'cm-hm-focus-line' })
  return ViewPlugin.fromClass(
    class {
      decorations: DecorationSet
      constructor(view: EditorView) {
        this.decorations = this.build(view)
      }
      update(update: ViewUpdate) {
        if (update.docChanged || update.viewportChanged) this.decorations = this.build(update.view)
      }
      build(view: EditorView) {
        const builder = new RangeSetBuilder<Decoration>()
        if (focusStart <= 0 || focusEnd < focusStart) return builder.finish()
        for (let ln = focusStart; ln <= Math.min(focusEnd, view.state.doc.lines); ln++) {
          const line = view.state.doc.line(ln)
          builder.add(line.from, line.from, focusDeco)
        }
        return builder.finish()
      }
    },
    { decorations: v => v.decorations },
  )
}

function buildPythonWatchBlocks(lines: string[], steps: HmStepExt[]): PyBlock[] {
  if (!lines.length) return []
  // Prefer DeepSeek's explicit step frames when supplied.
  const hasExplicit = steps.some(s => s.frame?.python_until || s.frame?.python_lines)
  if (hasExplicit) {
    let prevEnd = 0
    return steps.map((s, idx) => {
      const f = s.frame || {}
      const start = f.python_lines?.[0] ?? Math.min(lines.length, prevEnd + 1)
      const end = Math.min(lines.length, f.python_until ?? f.python_lines?.[1] ?? lines.length)
      prevEnd = end
      return {
        startLine: start,
        endLine: Math.max(start, end),
        stepIdx: idx,
        title: s.title,
        cue: cleanInlineText(f.focus_label || s.demonstration?.summary || s.goal || s.why),
        pauseFor: s.pause_for,
        variables: f.variables,
        outputs: f.outputs,
      }
    })
  }

  // Fallback: split by logical top-level Python blocks (imports/constants, def ..., main()).
  const starts: number[] = [1]
  for (let i = 1; i < lines.length; i++) {
    const raw = lines[i]
    const trimmed = raw.trim()
    const isTopLevel = raw.length > 0 && raw[0] !== ' ' && raw[0] !== '\t'
    if (isTopLevel && (/^(def |class |if __name__|# ---)/.test(trimmed))) {
      starts.push(i + 1)
    } else if (i === 1 ? false : isTopLevel && trimmed.startsWith('import ') === false && trimmed.startsWith('from ') === false && /^#/.test(trimmed) && !/^#/.test(lines[i - 1].trim())) {
      starts.push(i + 1)
    }
  }
  // Ensure blocks stay beginner-sized (merge tiny 1–2 line blocks, keep meaningful sections).
  const blocks: PyBlock[] = []
  for (let b = 0; b < starts.length; b++) {
    const sLine = starts[b]
    const eLine = b + 1 < starts.length ? starts[b + 1] - 1 : lines.length
    if (eLine < sLine) continue
    const snippet = lines.slice(sLine - 1, eLine).join(' ').toLowerCase()
    let stepIdx = Math.min(steps.length - 1, Math.floor((b / Math.max(1, starts.length)) * steps.length))
    const hit = steps.findIndex(st => {
      if (/import|min_chars|max_chars/.test(snippet) && /setup|constant|import|range|bound/i.test(st.title)) return true
      if (/get_valid|whole|isdigit|valueerror/.test(snippet) && /valid|number|range|count/i.test(st.title)) return true
      if (/generate|random|choice/.test(snippet) && /generat|target|random/i.test(st.title)) return true
      if (/count_correct|compare|match/.test(snippet) && /compar|match|accura|loop/i.test(st.title)) return true
      if (/perf_counter|elapsed|timer/.test(snippet) && /time|timer|elapsed/i.test(st.title)) return true
      if (/def main|print/.test(snippet) && /output|result|main|run/i.test(st.title)) return true
      return false
    })
    if (hit >= 0) stepIdx = hit
    const step = steps[stepIdx] || steps[0]
    const firstNonEmpty = lines.slice(sLine - 1, eLine).find(l => l.trim().length > 0)?.trim() || ''
    const isImportsSetup = b === 0 && /^(import |from )/.test(firstNonEmpty)
    const title = isImportsSetup
      ? 'Set up imports and limits'
      : firstNonEmpty.startsWith('def ')
        ? `Function: ${firstNonEmpty.slice(4, firstNonEmpty.indexOf('(') > 0 ? firstNonEmpty.indexOf('(') : undefined)}`
        : firstNonEmpty.startsWith('if __name__')
          ? 'Run the program'
          : step?.title || `Lines ${sLine}–${eLine}`
    const cue = isImportsSetup
      ? 'Import built-in modules and define the shared min/max character limits once at the top.'
      : cleanInlineText(step?.demonstration?.summary || step?.goal || `Read lines ${sLine}–${eLine} before moving on.`)
    blocks.push({
      startLine: sLine,
      endLine: eLine,
      stepIdx,
      title,
      cue,
      pauseFor: /input\(/.test(snippet) ? 'input' : /while/.test(snippet) ? 'retry' : /print\(/.test(snippet) ? 'output' : undefined,
    })
  }
  return blocks
}

export default function HmPython({
  lesson, activity, mode, value, onChange, state, onAddRunEvidence, onCheck, offline, onStepChange, stepIndex, onOpenHelp,
}: Props) {
  const { resolved } = useTheme()
  const { prefs } = usePreferences()
  const [uiPrefs] = useHmUiPrefs()
  const { toast } = useToast()
  const py = activity.worked?.python || {}
  const isWatch = mode === 'watch'
  const starter = py.starter || ''
  const workedCode = String(py.code || '')
  const workedLines: string[] = useMemo(() => workedCode.split('\n'), [workedCode])
  const stepsExt = (activity.steps || []) as HmStepExt[]
  const blocks = useMemo(() => buildPythonWatchBlocks(workedLines, stepsExt), [workedLines, stepsExt])

  const answer = typeof value === 'object' && value ? value : {}
  const [code, setCode] = useState<string>(() => isWatch ? workedCode : (answer.code || starter))
  const typingMin = Number.isFinite(Number(lesson.facts.min_chars)) ? Number(lesson.facts.min_chars) : null
  const [stdin, setStdin] = useState(() => typingMin !== null ? `Ada\nLovelace\n${typingMin}\n${'A'.repeat(typingMin)}\n` : '')
  const [running, setRunning] = useState(false)
  const [checking, setChecking] = useState(false)
  const [result, setResult] = useState<{ stdout: string; stderr: string; elapsed?: number; timed_out?: boolean; error?: string; source?: string } | null>(null)
  const [testResults, setTestResults] = useState<any[]>(() => answer.offlineTestResults || [])
  const [runtimeNote, setRuntimeNote] = useState('')

  // Guided coding guide: one active step tells the learner what to write and where to look.
  const [guideIdx, setGuideIdx] = useState(0)
  useEffect(() => { setGuideIdx(0) }, [activity.id, lesson.id, mode])
  useEffect(() => {
    if (mode === 'guided' && typeof stepIndex === 'number' && stepsExt.length) {
      setGuideIdx(Math.max(0, Math.min(stepsExt.length - 1, stepIndex)))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepIndex, mode, activity.id, lesson.id])
  const guideStep = stepsExt[Math.min(guideIdx, Math.max(0, stepsExt.length - 1))] as HmStepExt | undefined
  useEffect(() => {
    if (mode === 'guided' && guideStep) onStepChange?.(guideIdx, guideStep)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, guideIdx, guideStep?.id])
  const guideLines = guideStep?.frame?.python_lines
  const guidePage = guideStep?.evidence?.page
  const guideQuote = cleanInlineText(guideStep?.evidence?.quote || '')
  const guidePause = guideStep?.pause_for === 'prediction' ? 'Predict before revealing'
    : guideStep?.pause_for === 'input' ? 'Check input'
      : guideStep?.pause_for === 'retry' ? 'Retry loop'
        : guideStep?.pause_for === 'output' ? 'Check output' : ''

  // Watch state
  const [blockIdx, setBlockIdx] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState<number>(prefs?.holdmyhand?.demo_speed || 1)
  const [watchWhy, setWatchWhy] = useState(false)
  const [manualScrolled, setManualScrolled] = useState(false)
  const watchViewRef = useRef<EditorView | null>(null)
  const programmaticScrollRef = useRef(false)

  // Interactive console state (activates automatically once DeepSeek adds interactiveRunner.ts)
  const hasInteractiveRunner = Boolean(interactiveModules['./interactiveRunner.ts'])
  const [runMode, setRunMode] = useState<'batch' | 'interactive'>('batch')
  const [iRunning, setIRunning] = useState(false)
  const [iLines, setILines] = useState<{ kind: 'out' | 'err' | 'in' | 'sys'; text: string }[]>([])
  const [iWaiting, setIWaiting] = useState(false)
  const [iInput, setIInput] = useState('')
  const iHandleRef = useRef<{ sendInput: (text: string) => Promise<void>; stop: () => Promise<void> } | null>(null)
  const iMetaRef = useRef<{ stdout: string[]; inputs: string[]; prompts: number }>({ stdout: [], inputs: [], prompts: 0 })

  const lastEvidenceRef = useRef<string>('')
  const depth = (prefs?.holdmyhand?.explanation_depth || 'standard') as HmDepth
  const editorTheme = useMemo(() => buildPythonEditorTheme(uiPrefs.codeFontSize), [uiPrefs.codeFontSize])

  const activeBlock = blocks[Math.min(blockIdx, Math.max(0, blocks.length - 1))]
  const watchStep = activeBlock ? (stepsExt[activeBlock.stepIdx] || stepsExt[0]) : stepsExt[0]
  const visibleWorkedCode = useMemo(() => {
    if (!activeBlock) return workedCode
    return workedLines.slice(0, activeBlock.endLine).join('\n')
  }, [activeBlock, workedCode, workedLines])

  const watchExtensions = useMemo(() => {
    const exts: any[] = [editorTheme]
    if (uiPrefs.syntaxColours) exts.push(python())
    if (activeBlock) exts.push(buildLineHighlightExt(activeBlock.startLine, activeBlock.endLine))
    return exts
  }, [editorTheme, uiPrefs.syntaxColours, activeBlock])

  const editExtensions = useMemo(() => {
    const exts: any[] = [editorTheme]
    if (uiPrefs.syntaxColours) exts.push(python())
    return exts
  }, [editorTheme, uiPrefs.syntaxColours])

  useEffect(() => {
    if (isWatch) { setBlockIdx(0); setPlaying(false); setWatchWhy(false); setManualScrolled(false) }
    else {
      const next = typeof value === 'object' && value ? value.code : ''
      if (typeof next === 'string') setCode(next || starter)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activity.id, lesson.id, mode])

  useEffect(() => {
    if (isWatch && activeBlock) onStepChange?.(activeBlock.stepIdx, watchStep)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isWatch, activeBlock?.stepIdx, watchStep?.id])

  useEffect(() => {
    if (!isWatch || !playing) return
    if (blockIdx >= blocks.length - 1) { setPlaying(false); return }
    const t = window.setTimeout(() => setBlockIdx(i => Math.min(blocks.length - 1, i + 1)), Math.max(300, 1500 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, blockIdx, blocks.length, watchSpeed])

  // Auto-scroll active block into view unless the learner scrolled manually.
  useEffect(() => {
    if (!isWatch || !uiPrefs.autoFollow || manualScrolled || !activeBlock || !watchViewRef.current) return
    const view = watchViewRef.current
    const targetLn = Math.min(activeBlock.startLine, view.state.doc.lines)
    if (targetLn < 1) return
    const pos = view.state.doc.line(targetLn).from
    programmaticScrollRef.current = true
    view.dispatch({ effects: EditorView.scrollIntoView(pos, { y: 'center' }) })
    window.setTimeout(() => { programmaticScrollRef.current = false }, 220)
  }, [isWatch, blockIdx, activeBlock, uiPrefs.autoFollow, manualScrolled])

  const recenterWatch = () => {
    setManualScrolled(false)
    if (!activeBlock || !watchViewRef.current) return
    const view = watchViewRef.current
    const pos = view.state.doc.line(Math.min(activeBlock.startLine, view.state.doc.lines)).from
    programmaticScrollRef.current = true
    view.dispatch({ effects: EditorView.scrollIntoView(pos, { y: 'center' }) })
    window.setTimeout(() => { programmaticScrollRef.current = false }, 220)
  }

  const updateCode = (next: string) => {
    setCode(next)
    onChange({ ...answer, code: next })
  }

  const recordEvidence = (run: any) => {
    const key = `${run.source}:${run.stdin}:${run.stdout}:${run.stderr}`
    if (lastEvidenceRef.current === key) return
    lastEvidenceRef.current = key
    onAddRunEvidence(run)
  }

  const runCode = async () => {
    if (!code.trim()) { toast('Write some code first.', 'error'); return }
    setRunning(true); setRuntimeNote(''); setResult(null)
    let res: any
    if (offline) {
      setRuntimeNote('Starting offline Python (Pyodide)…')
      const r = await runPythonOffline(code, stdin, 6000)
      res = {
        stdout: r.stdout, stderr: r.stderr, elapsed: r.elapsed, timed_out: r.timed_out,
        error: r.unavailable ? `Offline Python unavailable: ${r.error}` : r.error, source: 'offline_pyodide', ok: r.ok,
      }
      if (r.unavailable) setRuntimeNote('Offline Python is not available in this browser. The draft is preserved.')
      else setRuntimeNote('Executed locally with Pyodide WebAssembly.')
    } else {
      try {
        const r = await post('/holdmyhand/python/run', { code, stdin })
        res = { stdout: r.stdout || '', stderr: r.stderr || '', elapsed: r.elapsed, timed_out: r.timed_out, error: r.timed_out ? 'Execution stopped after timeout.' : '', source: 'server', ok: true }
        setRuntimeNote('Executed in the isolated local server sandbox.')
      } catch {
        setRuntimeNote('Server unavailable — running locally with offline Python (Pyodide)…')
        const r = await runPythonOffline(code, stdin, 6000)
        res = { stdout: r.stdout, stderr: r.stderr, elapsed: r.elapsed, timed_out: r.timed_out, error: r.unavailable ? `Offline Python unavailable: ${r.error}` : r.error, source: 'offline_pyodide', ok: r.ok }
      }
    }
    setResult(res)
    if (res.ok && !res.timed_out) {
      recordEvidence({
        id: `run-${Date.now()}`, at: new Date().toISOString(), source: res.source,
        stdin, stdout: res.stdout, stderr: res.stderr, elapsed: res.elapsed,
        exit_code: res.error ? 1 : 0, error: res.error || '', activity_id: activity.id, lesson_id: lesson.id,
      })
    }
    setRunning(false)
  }

  const startInteractive = async () => {
    const loader = interactiveModules['./interactiveRunner.ts']
    if (!loader) {
      setILines([{ kind: 'sys', text: 'Interactive prompt-by-prompt Python is waiting for the offline interactive runner module. Use Batch input below for now.' }])
      return
    }
    setILines([]); setIWaiting(false); setIRunning(true)
    iMetaRef.current = { stdout: [], inputs: [], prompts: 0 }
    const mod = await loader()
    if (!mod?.startInteractiveRun) {
      setIRunning(false)
      setILines([{ kind: 'sys', text: 'Interactive runner is not exported yet. Use Batch input below.' }])
      return
    }
    const handle = await mod.startInteractiveRun(code, (ev) => {
      if (ev.type === 'output') {
        iMetaRef.current.stdout.push(ev.text)
        setILines(prev => [...prev, { kind: 'out', text: ev.text }])
      } else if (ev.type === 'input_request') {
        iMetaRef.current.prompts += 1
        if (ev.prompt) {
          iMetaRef.current.stdout.push(ev.prompt)
          setILines(prev => [...prev, { kind: 'out', text: ev.prompt }])
        }
        setIWaiting(true)
      } else if (ev.type === 'error') {
        setILines(prev => [...prev, { kind: 'err', text: ev.message || 'Interactive run error.' }])
        setIWaiting(false); setIRunning(false)
      } else if (ev.type === 'unavailable') {
        setILines(prev => [...prev, { kind: 'sys', text: ev.reason || 'Interactive execution unavailable on this server.' }])
        setIWaiting(false); setIRunning(false)
      } else if (ev.type === 'completed') {
        setIWaiting(false); setIRunning(false)
        setILines(prev => [...prev, { kind: 'sys', text: `Finished (exit ${ev.exit_code}, ${(ev.elapsed_ms / 1000).toFixed(2)}s observed).` }])
        recordEvidence({
          id: `run-int-${Date.now()}`,
          at: new Date().toISOString(),
          source: 'interactive',
          observed: true,
          stdin: iMetaRef.current.inputs.join('\n'),
          inputs_supplied: iMetaRef.current.inputs,
          input_requests: iMetaRef.current.prompts,
          stdout: iMetaRef.current.stdout.join(''),
          stderr: '',
          elapsed_ms: ev.elapsed_ms,
          elapsed: Number((ev.elapsed_ms / 1000).toFixed(2)),
          exit_code: ev.exit_code,
          error: '',
          activity_id: activity.id,
          lesson_id: lesson.id,
        })
      }
    }, { owner: `${lesson.id}:${activity.id}` })
    iHandleRef.current = handle
  }

  const sendInteractiveInput = async () => {
    if (!iHandleRef.current || !iWaiting) return
    const val = iInput
    iMetaRef.current.inputs.push(val)
    setILines(prev => [...prev, { kind: 'in', text: `> ${val}` }])
    setIInput('')
    setIWaiting(false)
    try {
      await iHandleRef.current.sendInput(val)
    } catch (e: any) {
      setILines(prev => [...prev, { kind: 'err', text: e?.message || 'Could not send input.' }])
    }
  }

  const stopInteractive = () => {
    const h = iHandleRef.current
    iHandleRef.current = null
    setIWaiting(false); setIRunning(false)
    if (h) h.stop().catch(() => {})
  }

  const checkCode = async () => {
    if (!code.trim()) { toast('Write some code first.', 'error'); return }
    setChecking(true); setTestResults([])
    try {
      if (offline && py.tests?.length) {
        setRuntimeNote('Running deterministic tests locally with offline Python (Pyodide)…')
        const results = await runPythonTestsOffline(py.tests, code, 8000)
        setTestResults(results)
        const nextAnswer = { ...answer, code, offlineTestResults: results }
        onChange(nextAnswer)
        onCheck?.(nextAnswer)
      } else {
        onCheck?.({ ...answer, code })
      }
    } finally { setChecking(false) }
  }

  const resetStarter = () => {
    if (!starter) return
    if (code !== starter && !window.confirm('Replace your code with the starter template? Your current draft will be replaced.')) return
    updateCode(starter); setResult(null); setTestResults([])
  }

  if (isWatch) {
    const hasState = activeBlock && ((activeBlock.variables && Object.keys(activeBlock.variables).length > 0) || (activeBlock.outputs && activeBlock.outputs.length > 0))
    return (
      <div className="hm-python-tool">
        {activeBlock && (
          <WatchStepBar
            index={blockIdx}
            total={blocks.length}
            title={activeBlock.title}
            cue={activeBlock.cue}
            pauseFor={activeBlock.pauseFor}
            playing={playing}
            speed={watchSpeed}
            onSpeed={setWatchSpeed}
            onReplay={() => { setBlockIdx(0); setPlaying(false); setManualScrolled(false) }}
            onBack={() => { setPlaying(false); setBlockIdx(i => Math.max(0, i - 1)) }}
            onNext={() => { setPlaying(false); setBlockIdx(i => Math.min(blocks.length - 1, i + 1)) }}
            onTogglePlay={() => setPlaying(p => !p)}
            whyOpen={watchWhy}
            onToggleWhy={() => setWatchWhy(v => !v)}
            extra={hasState ? (
              <div className="hm-state-strip">
                {Object.entries(activeBlock.variables || {}).map(([k, v]) => (
                  <span key={k} className="hm-var-chip"><em>{k}</em> = <b>{String(v)}</b></span>
                ))}
                {(activeBlock.outputs || []).map((out, oi) => (
                  <span key={oi} className="hm-out-chip">{out}</span>
                ))}
              </div>
            ) : undefined}
            whyContent={
              <>
                <p>{cleanInlineText(watchStep?.depth?.[depth] || watchStep?.why)}</p>
                {watchStep?.prediction && (
                  <details className="hm-predict">
                    <summary>Predict first: {cleanInlineText(watchStep.prediction.prompt)}</summary>
                    <p><strong>{cleanInlineText(watchStep.prediction.answer)}</strong> — {cleanInlineText(watchStep.prediction.explanation)}</p>
                  </details>
                )}
              </>
            }
          />
        )}
        <div className="hm-code-view" aria-label="Worked Python solution (progressive reveal)">
          <div className="hm-code-head">
            <strong><Code2 size={14} /> Python 3 walkthrough</strong>
            <div className="hm-code-head-actions">
              {manualScrolled && (
                <button type="button" className="hm-camera-return" onClick={recenterWatch}><CornerUpLeft size={12} /> Re-centre</button>
              )}
              <span className="badge outline">Lines {activeBlock?.startLine || 1}–{activeBlock?.endLine || workedLines.length} of {workedLines.length}</span>
            </div>
          </div>
          <div
            className="hm-codemirror-wrap"
            onScroll={() => {
              if (!programmaticScrollRef.current && !manualScrolled) setManualScrolled(true)
            }}
          >
            <CodeMirror
              value={visibleWorkedCode}
              height="400px"
              theme={resolved === 'dark' ? 'dark' : 'light'}
              extensions={watchExtensions}
              editable={false}
              readOnly
              basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: false, autocompletion: false }}
              onCreateEditor={(view) => { watchViewRef.current = view }}
              aria-label="Worked Python code viewer"
            />
          </div>
          {activeBlock && activeBlock.endLine < workedLines.length && (
            <div className="hm-code-more">Press Next to reveal the next logical block ({workedLines.length - activeBlock.endLine} lines left).</div>
          )}
        </div>
        {(py.assumptions?.length > 0 || py.illustrative_run) && (
          <details className="hm-code-assumptions">
            <summary>Example notes & assumptions</summary>
            <ul>{(py.assumptions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}</ul>
            {py.illustrative_run && (
              <p className="card-sub">Example trace (fixed demo data — not your run evidence): target {py.illustrative_run.target}, attempt {py.illustrative_run.attempt} → {py.illustrative_run.correct} correct in {py.illustrative_run.elapsed}s.</p>
            )}
          </details>
        )}
      </div>
    )
  }

  return (
    <div className="hm-python-tool">
      {mode === 'guided' && guideStep && (
        <section className="hm-code-guide" aria-label="Guided coding step">
          <div className="hm-code-guide-top">
            <div className="hm-code-guide-title-row">
              <span className="hm-code-guide-eyebrow">Where to look while coding</span>
              <strong className="hm-code-guide-title">{guideStep.title}</strong>
              <span className="hm-code-guide-count">Step {Math.min(guideIdx + 1, stepsExt.length)} of {stepsExt.length}</span>
              {guidePause && <span className={cls('hm-pause-pill', guideStep.pause_for)}>{guidePause}</span>}
            </div>
            <div className="hm-code-guide-nav">
              {onOpenHelp && <button type="button" className="btn btn-secondary btn-sm" onClick={onOpenHelp}><Lightbulb size={13} /> Hint</button>}
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setGuideIdx(i => Math.max(0, i - 1))} disabled={guideIdx <= 0}><ChevronLeft size={13} /> Back</button>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => setGuideIdx(i => Math.min(stepsExt.length - 1, i + 1))} disabled={guideIdx >= stepsExt.length - 1}>Next <ChevronRight size={13} /></button>
            </div>
          </div>
          <p className="hm-code-guide-goal">{cleanInlineText(guideStep.goal)}</p>
          <div className="hm-code-guide-where">
            {guideLines && (
              <span className="hm-guide-chip">
                <strong>Look at:</strong> worked lines {guideLines[0]}–{guideLines[1]} of {workedLines.length}
              </span>
            )}
            {guidePage && guideQuote && (
              <span className="hm-guide-chip paper">
                <strong>Paper p. {guidePage}:</strong> {guideQuote.length > 92 ? guideQuote.slice(0, 91) + '…' : guideQuote}
              </span>
            )}
          </div>
          {guideLines && (
            <details className="hm-code-guide-ref">
              <summary>Show the worked lines for this step</summary>
              <pre aria-label="Worked Python lines for this step">
                {workedLines.slice(Math.max(0, guideLines[0] - 1), Math.min(workedLines.length, guideLines[1])).map((ln, i) => (
                  <div key={i} className="hm-guide-ref-line"><span className="hm-guide-ref-ln">{guideLines[0] + i}</span><code>{ln || ' '}</code></div>
                ))}
              </pre>
              {guideStep.why && <p className="hm-code-guide-why">{cleanInlineText(guideStep.why)}</p>}
              {guideStep.prediction?.prompt && (
                <details className="hm-predict">
                  <summary>Predict first: {cleanInlineText(guideStep.prediction.prompt)}</summary>
                  <p><strong>{cleanInlineText(guideStep.prediction.answer)}</strong> — {cleanInlineText(guideStep.prediction.explanation)}</p>
                </details>
              )}
            </details>
          )}
        </section>
      )}
      <div className="hm-code-head">
        <strong><Code2 size={14} /> Python 3 program</strong>
        <div className="hm-code-head-actions">
          {offline ? <span className="badge orange"><WifiOff size={11} /> Offline Python (Pyodide)</span> : <span className="badge outline">Local server sandbox</span>}
          {hasInteractiveRunner && (
            <div className="hm-run-mode-tabs" role="tablist" aria-label="Run mode">
              <button type="button" role="tab" aria-selected={runMode === 'batch'} className={cls('chip', runMode === 'batch' && 'active')} onClick={() => setRunMode('batch')}>Batch input</button>
              <button type="button" role="tab" aria-selected={runMode === 'interactive'} className={cls('chip', runMode === 'interactive' && 'active')} onClick={() => setRunMode('interactive')}>Interactive</button>
            </div>
          )}
          <button type="button" className="btn btn-secondary btn-sm" onClick={resetStarter}><RotateCcw size={13} /> Reset to starter</button>
        </div>
      </div>
      <div className="hm-codemirror-wrap">
        <CodeMirror
          value={code}
          height="360px"
          theme={resolved === 'dark' ? 'dark' : 'light'}
          extensions={editExtensions}
          onChange={(v) => updateCode(v)}
          basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: true, autocompletion: false }}
          aria-label="Python code editor"
        />
      </div>

      {runMode === 'interactive' && hasInteractiveRunner ? (
        <div className="hm-interactive-console">
          <div className="hm-python-actions">
            {!iRunning ? (
              <button type="button" className="btn btn-primary btn-sm" onClick={startInteractive}><Play size={14} /> Run interactively</button>
            ) : (
              <button type="button" className="btn btn-secondary btn-sm" onClick={stopInteractive}><Square size={13} /> Stop</button>
            )}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { stopInteractive(); setILines([]) }}><RotateCcw size={13} /> Restart</button>
            {mode !== 'exam' && <button type="button" className="btn btn-secondary btn-sm" onClick={checkCode} disabled={running || checking}><CheckCircle2 size={14} /> Check my code</button>}
          </div>
          <div className="hm-console-screen" aria-live="polite">
            {iLines.length === 0 && <span className="card-sub">Press Run interactively to answer each input() prompt one at a time.</span>}
            {iLines.map((ln, idx) => <div key={idx} className={cls('hm-console-line', ln.kind)}>{ln.text}</div>)}
          </div>
          {iWaiting && (
            <form className="hm-console-input-row" onSubmit={(e) => { e.preventDefault(); sendInteractiveInput() }}>
              <input className="input input-sm" value={iInput} onChange={(e) => setIInput(e.target.value)} autoFocus placeholder="Type your reply and press Enter…" aria-label="Interactive program input" />
              <button type="submit" className="btn btn-primary btn-sm"><Send size={13} /> Send</button>
            </form>
          )}
        </div>
      ) : (
        <div className="hm-python-io">
          <label className="hm-stdin-label">
            <span>Batch input (one value per line, sent in order — not live prompt-by-prompt)</span>
            <textarea className="input" rows={4} value={stdin} onChange={(e) => setStdin(e.target.value)} spellCheck={false} aria-label="Program standard input" placeholder={typingMin !== null ? '' : 'Enter one input value per line, following the scenario brief'} />
          </label>
          <div className="hm-python-actions">
            <button type="button" className="btn btn-primary btn-sm" onClick={runCode} disabled={running || checking}>{running ? <Loader2 size={14} className="spin" /> : <Play size={14} />} Run code</button>
            {mode !== 'exam' && <button type="button" className="btn btn-secondary btn-sm" onClick={checkCode} disabled={running || checking}>{checking ? <Loader2 size={14} className="spin" /> : <CheckCircle2 size={14} />} Check my code</button>}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setResult(null); setRuntimeNote('') }}><RotateCcw size={13} /> Clear output</button>
          </div>
        </div>
      )}

      {runtimeNote && <div className="hm-runtime-note"><Terminal size={13} /> {runtimeNote}</div>}
      {result && (
        <div className="hm-run-output">
          <div className="hm-run-output-head">
            <strong><Terminal size={14} /> Observed output {result.source === 'offline_pyodide' ? '(offline Pyodide)' : '(local server)'}</strong>
            <span className="card-sub">
              {result.elapsed !== undefined ? `Batch run time: ${result.elapsed}s` : ''}
              {result.timed_out ? ' · stopped at timeout' : ''}
            </span>
          </div>
          {result.stdout && <pre className="hm-stdout">{result.stdout}</pre>}
          {result.stderr && <pre className="hm-stderr">{result.stderr}</pre>}
          {result.error && <div className="hm-callout warn"><XCircle size={14} /><div><strong>Run issue:</strong> {result.error}</div></div>}
          {!result.stdout && !result.stderr && !result.error && <p className="card-sub">The program produced no output. Check whether it reached main().</p>}
          <p className="card-sub">Saved to your testing evidence. Batch runs supply all inputs at once, so program-measured typing times will look instant.</p>
        </div>
      )}
      {testResults.length > 0 && (
        <div className="hm-offline-tests">
          <strong>Batch tests (fixed demo patches)</strong>
          {testResults.map((tr, i) => <div key={i} className={cls('hm-offline-test', tr.passed ? 'pass' : 'fail')}>{tr.passed ? <CheckCircle2 size={14} /> : <XCircle size={14} />}<div><strong>{tr.name}</strong>{!tr.passed && <span>{(tr.problems || []).join(' ')}</span>}</div></div>)}
          <p className="card-sub">Automated checks patch random/time values so logic is verified deterministically. They are separate from real interactive runs.</p>
        </div>
      )}
      <details className="hm-python-capabilities">
        <summary>What works offline?</summary>
        <ul>
          <li>Standard library modules used here: <code>random</code>, <code>string</code>, <code>time</code>, <code>input</code>, output and error traces.</li>
          <li>Runs locally with Pyodide WebAssembly after the lesson pack downloads.</li>
          <li>Not available offline: third-party packages, network access, or files outside the sandbox.</li>
        </ul>
      </details>
      <div className="hm-evidence-count">Saved real runs for this attempt: <strong>{(state.run_evidence || []).length}</strong></div>
    </div>
  )
}
