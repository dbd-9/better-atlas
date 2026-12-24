import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, ChevronLeft, ChevronRight, Code2, Play, Redo2, Sparkles, Undo2 } from 'lucide-react'
import { cls } from '../utils'
import { usePreferences } from '../preferences'
import { undoRedoAction } from '../platform'
import { firstDivergence, runTraceScript, simulatePseudocodeTrace, traceFlowchart, type TraceEvent } from './flowTrace'
import { explainRange } from './pseudoTeach'
import {
  cleanInlineText,
  HighlightedPseudocode,
  humanizeId,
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
  onSelectNode?: (nodeId: string | null) => void
  highlightNodeId?: string | null
  onStepChange?: (stepIdx: number, step?: HmStepExt | null) => void
}

const NODE_KEYWORDS: Record<string, RegExp> = {
  start: /\bstart\b/i, first: /first\s*name|firstname/i, last: /last\s*name|lastname/i, count: /input\s+numchars|repeat|until/i,
  num_dec: /whole|integer|try|valueerror|isnumber/i, num_err: /whole number|error.*number/i,
  range_dec: /numchars\s*[<>]=?|between|from\s+\d+\s+to\s+\d+/i, range_err: /enter.*number|range/i,
  generate: /generate|random/i, show: /output\s+target|display/i, start_timer: /starttime|start_time|current_time|start timer/i,
  attempt: /input\s+(attempt|typed|entry)/i, stop_timer: /stoptime|stop_time|endtime|elapsed/i, init: /correct\s*=\s*0|position\s*=\s*1/i,
  loop_dec: /while\s+position|for\s+position|position\s*<=/i, match_dec: /attempt\s*\[|target\s*\[/i, inc_correct: /correct\s*=\s*correct\s*\+/i,
  inc_pos: /position\s*=\s*position\s*\+|position\s*\+\+/i, out: /output\s+firstname|output.*elapsed|output.*correct|output\s+fullname/i, end: /\bend\b/i,
}

function guessNodeForLine(line: string): string | null {
  for (const [node, re] of Object.entries(NODE_KEYWORDS)) if (re.test(line)) return node
  return null
}

function formatTraceLabel(raw?: string): string {
  if (!raw) return ''
  if (raw === 'skip_match') return 'Characters differ — keep matches unchanged'
  return raw
}

export default function HmPseudocode({
  lesson, activity, mode, value, onChange, onSelectNode, highlightNodeId, onStepChange,
}: Props) {
  const { prefs, device } = usePreferences()
  const [uiPrefs] = useHmUiPrefs()
  const workedLines: { id: string; indent: number; text: string; node: string }[] = activity.worked?.pseudocode || []
  const workedFlow = activity.worked?.flowchart || { nodes: [], edges: [] }
  const stepsExt = (activity.steps || []) as HmStepExt[]
  const hasStepFrames = stepsExt.some(st => Array.isArray((st.frame as any)?.pseudocode_lines))
  const stepBounds = (idx: number): [number, number] => {
    const st = stepsExt[Math.max(0, Math.min(stepsExt.length - 1, idx))]
    const r = (st?.frame as any)?.pseudocode_lines
    if (Array.isArray(r) && r.length === 2) return [Math.max(1, Number(r[0])), Math.min(Math.max(1, workedLines.length), Number(r[1]))]
    return [1, Math.max(1, workedLines.length)]
  }
  const lineForStep = (idx: number) => Math.max(0, Math.min(Math.max(0, workedLines.length - 1), stepBounds(idx)[1] - 1))
  const isTypingPseudo = lesson.facts.min_chars !== undefined && lesson.facts.max_chars !== undefined && Number.isFinite(Number(lesson.facts.min_chars)) && Number.isFinite(Number(lesson.facts.max_chars))
  const min = isTypingPseudo ? Number(lesson.facts.min_chars) : 5
  const max = isTypingPseudo ? Number(lesson.facts.max_chars) : 15
  const traceScript = activity.worked?.trace_script
  const demoCase = activity.worked?.demo_case
  const [demoStep, setDemoStep] = useState(0)
  const demoTrace = useMemo(() => traceScript ? runTraceScript(traceScript, { values: Array.isArray(demoCase?.inputs) ? demoCase.inputs : [] }) : null, [traceScript, demoCase])
  useEffect(() => { setDemoStep(0) }, [activity.id, lesson.id])
  const isWatch = mode === 'watch'
  const examLocked = mode === 'exam'
  const depth = (prefs?.holdmyhand?.explanation_depth || 'standard') as HmDepth
  const reduceMotion = device.reduced_motion

  const [revealIdx, setRevealIdx] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState<number>(prefs?.holdmyhand?.demo_speed || 1)
  const [watchWhy, setWatchWhy] = useState(false)
  const [selectedLine, setSelectedLine] = useState<string | null>(null)
  const [cursorLine, setCursorLine] = useState(0)
  const [traceOpen, setTraceOpen] = useState(false)
  const [traceInput, setTraceInput] = useState({ countRaw: String(min - 1), count2Raw: String(min), attempt: 'ABXDY', target: 'ABCDE' })
  const [options, setOptions] = useState({ strictLower: false, strictUpper: false, reversedTime: false, resetOnMismatch: false })
  const [traceStep, setTraceStep] = useState(0)
  const [traceSide, setTraceSide] = useState<'pseudo' | 'flow' | 'compare'>('compare')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const backdropRef = useRef<HTMLPreElement>(null)
  const gutterRef = useRef<HTMLDivElement>(null)

  const learnerText: string = typeof value === 'string' ? value : String(value?.pseudocode || '')
  const learnerLines: string[] = learnerText.split('\n')

  useEffect(() => {
    setRevealIdx(stepsExt.length && Array.isArray((stepsExt[0]?.frame as any)?.pseudocode_lines) ? lineForStep(0) : 0)
    setPlaying(false); setWatchWhy(false); setSelectedLine(null); setTraceStep(0); setTraceOpen(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activity.id, lesson.id])


  const activeWorkedLine = useMemo(() => {
    if (isWatch) return workedLines[Math.min(revealIdx, workedLines.length - 1)]
    if (highlightNodeId) return workedLines.find(l => l.node === highlightNodeId) || null
    return null
  }, [isWatch, revealIdx, workedLines, highlightNodeId])

  const activeStepIdx = useMemo(() => {
    if (!stepsExt.length) return 0
    const lineNum = revealIdx + 1
    const explicit = stepsExt.findIndex(s => {
      const range = s.frame?.pseudocode_lines
      if (!range) return false
      return lineNum >= range[0] && lineNum <= range[1]
    })
    if (explicit >= 0) return explicit
    const node = activeWorkedLine?.node || ''
    if (/start|first|last|count/.test(node)) return 0
    const match = stepsExt.findIndex(s => {
      if (/number|error_number/.test(node) && /whole|number|type|valid/i.test(s.title)) return true
      if (/range/.test(node) && /range|limit|bound/i.test(s.title)) return true
      if (/generate|show/.test(node) && /generat|target|random/i.test(s.title)) return true
      if (/timer|elapsed/.test(node) && /time|elapsed|clock/i.test(s.title)) return true
      if (/loop|compare|inc|init/.test(node) && /loop|compar|match|position/i.test(s.title)) return true
      if (/output|end/.test(node) && /output|result|end/i.test(s.title)) return true
      return false
    })
    return match >= 0 ? match : 0
  }, [revealIdx, activeWorkedLine?.node, stepsExt])

  const watchStep = stepsExt[activeStepIdx] || stepsExt[0]

  useEffect(() => {
    if (!isWatch || !playing) return
    if (hasStepFrames && stepsExt.length) {
      if (activeStepIdx >= stepsExt.length - 1) { setPlaying(false); return }
      const delay = Math.max(600, (prefs?.holdmyhand?.manual_stepping ? 2200 : 2600) / watchSpeed)
      const t = window.setTimeout(() => setRevealIdx(lineForStep(activeStepIdx + 1)), delay)
      return () => window.clearTimeout(t)
    }
    if (revealIdx >= workedLines.length - 1) { setPlaying(false); return }
    const delay = Math.max(220, (prefs?.holdmyhand?.manual_stepping ? 1500 : 880) / watchSpeed)
    const t = window.setTimeout(() => setRevealIdx(i => Math.min(workedLines.length - 1, i + 1)), delay)
    return () => window.clearTimeout(t)
  }, [isWatch, playing, revealIdx, activeStepIdx, hasStepFrames, stepsExt.length, workedLines.length, watchSpeed, prefs?.holdmyhand?.manual_stepping])

  useEffect(() => {
    if (isWatch) onStepChange?.(activeStepIdx, watchStep)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isWatch, activeStepIdx, watchStep?.id])

  const nodeToLine = useMemo(() => {
    const map: Record<string, typeof workedLines[number]> = {}
    for (const l of workedLines) if (!map[l.node]) map[l.node] = l
    return map
  }, [workedLines])

  // Trace both models with the same inputs / optional bugs.
  const pseudoTrace = useMemo(() => simulatePseudocodeTrace({
    min, max, countRaw: traceInput.countRaw, count2Raw: traceInput.count2Raw, attempt: traceInput.attempt, target: traceInput.target,
    strictLower: options.strictLower, strictUpper: options.strictUpper, reversedTime: options.reversedTime, resetOnMismatch: options.resetOnMismatch,
  }), [min, max, traceInput, options])
  const flowTrace = useMemo(() => traceFlowchart(workedFlow, { countRaw: traceInput.countRaw, count2Raw: traceInput.count2Raw, attempt: traceInput.attempt, target: traceInput.target }), [workedFlow, traceInput])

  // Filter out internal skip_match markers when comparing so beginners don't see false engine noise.
  const rawDivergence = useMemo(() => firstDivergence(flowTrace.semantic, pseudoTrace.semantic), [flowTrace.semantic, pseudoTrace.semantic])
  const isNoisySkipMatch = Boolean(rawDivergence && (String(rawDivergence.a || '').includes('skip_match') || String(rawDivergence.b || '').includes('skip_match')))
  const divergence = isNoisySkipMatch ? null : rawDivergence

  const maxTrace = Math.max(pseudoTrace.events.length, flowTrace.events.length)
  const pseudoEvent: TraceEvent | undefined = pseudoTrace.events[Math.min(traceStep, pseudoTrace.events.length - 1)]
  const flowEvent: TraceEvent | undefined = flowTrace.events[Math.min(traceStep, flowTrace.events.length - 1)]

  useEffect(() => { setTraceStep(0) }, [traceInput, options])

  const [undoStack, setUndoStack] = useState<string[]>([])
  const [redoStack, setRedoStack] = useState<string[]>([])
  const lastUndoPushRef = useRef(0)
  useEffect(() => { setUndoStack([]); setRedoStack([]); lastUndoPushRef.current = 0 }, [activity.id, lesson.id])
  const updateText = (text: string, forceHistory = false) => {
    if (isWatch || text === learnerText) return
    const now = Date.now()
    if (forceHistory || now - lastUndoPushRef.current > 650) {
      lastUndoPushRef.current = now
      setUndoStack(prev => [...prev.slice(-99), learnerText])
      setRedoStack([])
    }
    onChange({ pseudocode: text })
  }
  const undoPseudo = () => {
    if (isWatch || !undoStack.length) return
    const previous = undoStack[undoStack.length - 1]
    setUndoStack(undoStack.slice(0, -1))
    setRedoStack(prev => [...prev.slice(-99), learnerText])
    lastUndoPushRef.current = 0
    onChange({ pseudocode: previous })
  }
  const redoPseudo = () => {
    if (isWatch || !redoStack.length) return
    const next = redoStack[redoStack.length - 1]
    setRedoStack(redoStack.slice(0, -1))
    setUndoStack(prev => [...prev.slice(-99), learnerText])
    lastUndoPushRef.current = 0
    onChange({ pseudocode: next })
  }
  useEffect(() => {
    if (isWatch) return
    const isTypingTarget = (target: EventTarget | null) => {
      const el = target as HTMLElement | null
      if (!el) return false
      const tag = el.tagName
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || isTypingTarget(e.target)) return
      const el = e.target as HTMLElement | null
      if (el?.closest('[role="dialog"], .hm-surface, .hm-modal')) return
      const action = undoRedoAction(e)
      if (!action) return
      e.preventDefault(); e.stopPropagation()
      if (action === 'undo') undoPseudo(); else redoPseudo()
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [isWatch, undoStack, redoStack, learnerText])
  const insertAtCursor = (snippet: string, selectBack = 0) => {
    if (isWatch) return
    const ta = textareaRef.current
    if (!ta) { updateText(learnerText + snippet, true); return }
    const start = ta.selectionStart ?? learnerText.length; const end = ta.selectionEnd ?? learnerText.length
    const next = learnerText.slice(0, start) + snippet + learnerText.slice(end)
    updateText(next, true)
    const pos = start + snippet.length - selectBack
    window.setTimeout(() => { ta.focus(); ta.setSelectionRange(pos, pos); onCursor() }, 0)
  }
  const onCursor = () => {
    const ta = textareaRef.current; if (!ta) return
    const pos = ta.selectionStart ?? 0
    const lineIdx = learnerText.slice(0, pos).split('\n').length - 1
    setCursorLine(lineIdx)
    const line = learnerLines[lineIdx] || ''
    onSelectNode?.(guessNodeForLine(line))
  }
  const syncScroll = () => {
    const ta = textareaRef.current
    if (!ta) return
    if (backdropRef.current) {
      backdropRef.current.scrollTop = ta.scrollTop
      backdropRef.current.scrollLeft = ta.scrollLeft
    }
    if (gutterRef.current) {
      gutterRef.current.scrollTop = ta.scrollTop
    }
  }
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    const historyAction = undoRedoAction(e)
    if (historyAction) {
      e.preventDefault(); e.stopPropagation()
      if (historyAction === 'undo') undoPseudo(); else redoPseudo()
      return
    }
    if (e.key === 'Tab') {
      e.preventDefault()
      const ta = e.currentTarget
      const start = ta.selectionStart; const end = ta.selectionEnd
      const before = learnerText.slice(0, start); const after = learnerText.slice(end)
      const lineStart = before.lastIndexOf('\n') + 1
      if (e.shiftKey) {
        const segment = learnerText.slice(lineStart, end)
        const changed = segment.replace(/^( {2}|\t)/, '')
        const removed = segment.length - changed.length
        updateText(learnerText.slice(0, lineStart) + changed + after, true)
        window.setTimeout(() => { ta.focus(); ta.setSelectionRange(Math.max(lineStart, start - removed), Math.max(lineStart, end - removed)) }, 0)
      } else {
        updateText(before + '  ' + after, true)
        window.setTimeout(() => { ta.focus(); ta.setSelectionRange(start + 2, start + 2) }, 0)
      }
    }
  }

  const cursorSyncedLine = highlightNodeId ? nodeToLine[highlightNodeId] : null
  const selectedWorked = selectedLine ? workedLines.find(l => l.id === selectedLine) : null
  const codeFontSize = uiPrefs.codeFontSize || 14

  return (
    <div className="hm-pseudo-tool">
      {isWatch && activeWorkedLine && (() => {
        const stepMode = hasStepFrames && stepsExt.length > 0
        const idx = stepMode ? activeStepIdx : revealIdx
        const total = stepMode ? stepsExt.length : workedLines.length
        const [a, b] = stepMode ? stepBounds(idx) : [revealIdx + 1, revealIdx + 1]
        const st = stepMode ? stepsExt[idx] : watchStep
        const titleText = st?.title || humanizeId(activeWorkedLine.node) || 'Pseudocode block'
        const cueText = stepMode ? `Lines ${a}–${b} · ${humanizeId(workedLines[a - 1]?.node || activeWorkedLine.node)}` : activeWorkedLine.text
        const go = (next: number) => {
          setPlaying(false)
          if (stepMode) setRevealIdx(lineForStep(Math.max(0, Math.min(stepsExt.length - 1, next))))
          else setRevealIdx(Math.max(0, Math.min(workedLines.length - 1, next)))
        }
        return (
          <WatchStepBar
            index={idx}
            total={total}
            title={titleText}
            cue={cueText}
            playing={playing}
            speed={watchSpeed}
            onSpeed={setWatchSpeed}
            onReplay={() => go(0)}
            onBack={() => go(idx - 1)}
            onNext={() => go(idx + 1)}
            onTogglePlay={() => setPlaying(p => !p)}
            whyOpen={watchWhy}
            onToggleWhy={() => setWatchWhy(v => !v)}
            whyContent={
              <>
                <p>{cleanInlineText(st?.why || st?.goal || '')}</p>
                <p className="card-sub">Matches flowchart step: <strong>{humanizeId(activeWorkedLine.node)}</strong>.</p>
              </>
            }
          />
        )
      })()}

      <div className={cls('hm-pseudo-layout', isWatch && 'watch-layout')}>
        <div className="hm-pseudo-editor-card">
          <div className="hm-pseudo-head">
            <strong><Code2 size={14} /> {isWatch ? 'Pseudocode walkthrough' : 'Your pseudocode'}</strong>
            {!isWatch && (
              <div className="hm-pseudo-actions">
                <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={undoPseudo} disabled={!undoStack.length} title="Undo (⌘Z / Ctrl+Z)" aria-label="Undo"><Undo2 size={13} /></button>
                <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={redoPseudo} disabled={!redoStack.length} title="Redo (⇧⌘Z / Ctrl+Shift+Z / Ctrl+Y)" aria-label="Redo"><Redo2 size={13} /></button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('INPUT ')}>INPUT</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('OUTPUT ')}>OUTPUT</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('SET ')}>SET</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('IF  THEN\n  \nENDIF', 7)}>IF</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('WHILE  DO\n  \nENDWHILE', 11)}>WHILE</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertAtCursor('REPEAT\n  \nUNTIL ')}>REPEAT</button>
              </div>
            )}
          </div>
          {isWatch ? (
            <div className="hm-pseudo-lines" role="list" aria-label="Worked pseudocode lines" style={{ fontSize: `${codeFontSize}px` }}>
              {workedLines.slice(0, revealIdx + 1).map((l, i) => {
                const lineNo = i + 1
                const [arFrom, arTo] = isWatch && hasStepFrames && stepsExt.length ? stepBounds(activeStepIdx) : [revealIdx + 1, revealIdx + 1]
                const active = isWatch ? (lineNo >= arFrom && lineNo <= arTo) : i === revealIdx
                const activeEdge = isWatch ? i === revealIdx : false
                const synced = l.node === highlightNodeId || l.id === selectedLine
                return (
                  <button
                    type="button" role="listitem" key={l.id}
                    className={cls('hm-pseudo-line', active && 'active', activeEdge && 'active-edge', synced && 'synced')}
                    style={{ paddingLeft: 42 + l.indent * 20 }}
                    onClick={() => { setSelectedLine(l.id); onSelectNode?.(l.node) }}
                  >
                    <span className="hm-pseudo-lineno">{i + 1}</span>
                    <code><HighlightedPseudocode text={l.text} enabled={uiPrefs.syntaxColours} /></code>
                    <span className="hm-pseudo-node-tag">{humanizeId(l.node)}</span>
                  </button>
                )
              })}
              {revealIdx < workedLines.length - 1 && <div className="hm-pseudo-more">Press Next to reveal the next line…</div>}
            </div>
          ) : (
            <div className="hm-pseudo-textarea-wrap" style={{ ['--hm-code-fs' as any]: `${codeFontSize}px` }}>
              <div className="hm-pseudo-gutter" ref={gutterRef} aria-hidden="true">
                {learnerLines.map((_, i) => <span key={i} className={cls(cursorLine === i && 'active')}>{i + 1}</span>)}
              </div>
              <div className="hm-pseudo-editor-stack">
                <pre ref={backdropRef} className="hm-pseudo-backdrop" aria-hidden="true">
                  {learnerLines.map((ln, i) => (
                    <div key={i} className="hm-pseudo-backdrop-line">
                      <HighlightedPseudocode text={ln} enabled={uiPrefs.syntaxColours} />
                    </div>
                  ))}
                </pre>
                <textarea
                  ref={textareaRef}
                  className={cls('hm-pseudo-textarea', uiPrefs.syntaxColours && 'with-highlight')}
                  value={learnerText}
                  spellCheck={false}
                  placeholder="Write pseudocode using INPUT, OUTPUT, SET, IF … THEN … ENDIF, WHILE … ENDWHILE, REPEAT … UNTIL."
                  onChange={(e) => updateText(e.target.value)}
                  onKeyDown={handleKeyDown}
                  onScroll={syncScroll}
                  onClick={onCursor}
                  onKeyUp={onCursor}
                  aria-label="Pseudocode editor"
                />
              </div>
            </div>
          )}
          {selectedWorked && isWatch && (
            <div className="hm-pseudo-inspector">
              <strong>Line {workedLines.findIndex(l => l.id === selectedWorked.id) + 1} matches “{humanizeId(selectedWorked.node)}”.</strong>
              <span>{workedLines.filter(l => l.node === selectedWorked.node).length > 1 ? 'This step spans a block of lines.' : 'One line for one flowchart shape.'}</span>
            </div>
          )}
        </div>

        {isWatch && activeWorkedLine && (() => {
          const stepMode = hasStepFrames && stepsExt.length > 0
          const [fromLine, toLine] = stepMode ? stepBounds(activeStepIdx) : [1, Math.max(1, revealIdx + 1)]
          const notes = explainRange(workedLines, fromLine, toLine)
          const snippetLines = workedLines.slice(fromLine - 1, toLine)
          const facts: any = lesson.facts || {}
          const example = (Array.isArray(facts.worked_examples) && facts.worked_examples[0]) || (Array.isArray(facts.booklet?.examples) && facts.booklet.examples[0]) || null
          const flowNode = activeWorkedLine.node || (Array.isArray(watchStep?.frame?.active_ids) ? String(watchStep?.frame?.active_ids[0] || '') : '')
          const pred = watchStep?.prediction
          const why = cleanInlineText(watchStep?.why || '')
          const goal = cleanInlineText(watchStep?.goal || '')
          return (
            <aside className="hm-teach-panel" aria-label="Explanation">
              <div className="hm-teach-head">
                <span className="hm-teach-eyebrow">Explanation</span>
                <h3>{watchStep?.title || humanizeId(flowNode) || 'Pseudocode block'}</h3>
                <p className="hm-teach-progress">Step {Math.min(Math.max(1, stepsExt.length), activeStepIdx + 1)} of {stepsExt.length || 1} · Lines {fromLine}–{toLine}</p>
              </div>
              <section className="hm-teach-block">
                <span className="hm-teach-label">What this part does</span>
                <p>{goal || humanizeId(flowNode)}</p>
                {why && why !== goal && <p className="hm-teach-why">{why}</p>}
              </section>
              <section className="hm-teach-block">
                <span className="hm-teach-label">The code</span>
                <pre className="hm-teach-snippet" aria-label="Pseudocode for this step">
                  {snippetLines.map((l, i) => (
                    <span key={l.id || i} className="hm-teach-snippet-line">
                      <em>{fromLine + i}</em>
                      <code style={{ paddingLeft: (l.indent || 0) * 12 }}><HighlightedPseudocode text={l.text} enabled={uiPrefs.syntaxColours} /></code>
                    </span>
                  ))}
                </pre>
              </section>
              <section className="hm-teach-block">
                <span className="hm-teach-label">Line by line</span>
                <ol className="hm-teach-notes">
                  {notes.map(n => (
                    <li key={n.line}><code>{n.code.trim() || ' '}</code><p>{n.meaning}</p></li>
                  ))}
                </ol>
              </section>
              {pred?.prompt && (
                <section className="hm-teach-block">
                  <span className="hm-teach-label">Your turn</span>
                  <details className="hm-teach-predict">
                    <summary>{cleanInlineText(pred.prompt)}</summary>
                    <p><strong>{cleanInlineText(pred.answer)}</strong></p>
                    {pred.explanation && <p className="hm-teach-why">{cleanInlineText(pred.explanation)}</p>}
                  </details>
                </section>
              )}
              {example && (
                <section className="hm-teach-block">
                  <span className="hm-teach-label">Worked example</span>
                  {(example.input || example.prompt) && <p><strong>{cleanInlineText(example.input || example.prompt)}</strong></p>}
                  {example.working && <p className="hm-teach-why">{cleanInlineText(example.working)}</p>}
                  {(example.result || example.answer) && <p className="hm-teach-result">{cleanInlineText(example.result || example.answer)}</p>}
                </section>
              )}
              <div className="hm-teach-flowlink">
                <Sparkles size={12} /> Flowchart step: <strong>{humanizeId(flowNode) || watchStep?.title || '—'}</strong>
              </div>
            </aside>
          )
        })()}

        {!examLocked && !isWatch && (
          <div className="hm-pseudo-sync">
            <div className="hm-sync-card">
              <span className="hm-card-label"><Sparkles size={12} /> Flowchart link</span>
              {highlightNodeId ? (
                <>
                  <strong>{humanizeId(highlightNodeId)}</strong>
                  <p>{nodeToLine[highlightNodeId] ? `Matching instruction: “${nodeToLine[highlightNodeId].text}”` : 'No worked instruction matches that shape yet.'}</p>
                </>
              ) : cursorSyncedLine ? (
                <>
                  <strong>Line {workedLines.findIndex(l => l.id === cursorSyncedLine.id) + 1}</strong>
                  <p>Matches flowchart step “{humanizeId(cursorSyncedLine.node)}”.</p>
                </>
              ) : (
                <p>Click any line to see which flowchart step it matches.</p>
              )}
            </div>
            {!isWatch && (
              <div className="hm-sync-card">
                <span className="hm-card-label">Indentation tip</span>
                <p>Use <kbd>Tab</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd> to indent lines inside IF branches and loops.</p>
              </div>
            )}
          </div>
        )}
      </div>

      {!examLocked && isTypingPseudo && (
        <div className="hm-trace-lab">
          <button type="button" className="hm-trace-lab-toggle" onClick={() => setTraceOpen(o => !o)} aria-expanded={traceOpen}>
            <Play size={13} /> Example trace lab — test a bug in both views
            <span className="card-sub">{divergence ? 'Views disagree' : 'Views agree'}</span>
          </button>
          {traceOpen && (
            <div className="hm-trace-lab-body">
              <div className="hm-trace-form">
                <label><span>Count first</span><input className="input input-sm" value={traceInput.countRaw} onChange={(e) => setTraceInput({ ...traceInput, countRaw: e.target.value })} /></label>
                <label><span>Retry count</span><input className="input input-sm" value={traceInput.count2Raw} onChange={(e) => setTraceInput({ ...traceInput, count2Raw: e.target.value })} /></label>
                <label><span>Attempt</span><input className="input input-sm" value={traceInput.attempt} onChange={(e) => setTraceInput({ ...traceInput, attempt: e.target.value })} /></label>
                <label><span>Fixed target (demo)</span><input className="input input-sm" value={traceInput.target} onChange={(e) => setTraceInput({ ...traceInput, target: e.target.value })} /></label>
              </div>
              <div className="hm-trace-options">
                <label className="set-check"><input type="checkbox" checked={options.strictLower} onChange={(e) => setOptions({ ...options, strictLower: e.target.checked })} /> Strict lower bound (&lt; {min}, rejects {min})</label>
                <label className="set-check"><input type="checkbox" checked={options.strictUpper} onChange={(e) => setOptions({ ...options, strictUpper: e.target.checked })} /> Strict upper bound (&gt; {max}, rejects {max})</label>
                <label className="set-check"><input type="checkbox" checked={options.reversedTime} onChange={(e) => setOptions({ ...options, reversedTime: e.target.checked })} /> Reverse timer (start − stop)</label>
                <label className="set-check"><input type="checkbox" checked={options.resetOnMismatch} onChange={(e) => setOptions({ ...options, resetOnMismatch: e.target.checked })} /> Reset counter on mismatch</label>
                <button type="button" className="chip" onClick={() => setOptions({ strictLower: false, strictUpper: false, reversedTime: false, resetOnMismatch: false })}>Reset to correct logic</button>
              </div>
              <div className="hm-trace-compare-head">
                <div className="hm-trace-view-tabs" role="group" aria-label="Trace view">
                  <button type="button" className={cls('chip', traceSide === 'compare' && 'active')} onClick={() => setTraceSide('compare')}>Compare both</button>
                  <button type="button" className={cls('chip', traceSide === 'flow' && 'active')} onClick={() => setTraceSide('flow')}>Flowchart trace</button>
                  <button type="button" className={cls('chip', traceSide === 'pseudo' && 'active')} onClick={() => setTraceSide('pseudo')}>Pseudocode trace</button>
                </div>
                <div className="hm-trace-controls">
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTraceStep(i => Math.max(0, i - 1))} disabled={traceStep <= 0}><ChevronLeft size={13} /> Back</button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTraceStep(i => Math.min(maxTrace - 1, i + 1))} disabled={traceStep >= maxTrace - 1}>Next <ChevronRight size={13} /></button>
                  <span className="card-sub">Step {Math.min(traceStep + 1, maxTrace)} of {maxTrace}</span>
                </div>
              </div>
              {divergence ? (
                <div className="hm-callout warn"><AlertTriangle size={14} /><div><strong>First difference at step {divergence.index + 1}:</strong> flowchart did “{formatTraceLabel(divergence.a) || 'nothing'}” while pseudocode did “{formatTraceLabel(divergence.b) || 'nothing'}”.</div></div>
              ) : (
                <div className="hm-callout tip"><strong>Both views agree</strong> on this demo input (target {traceInput.target}). Outputs: {pseudoTrace.outputs.join(' · ') || '—'}.</div>
              )}
              {(traceSide === 'compare' || traceSide === 'flow') && (
                <div className="hm-trace-column">
                  <h5>Flowchart trace {flowTrace.error ? '· stopped' : ''}</h5>
                  {flowEvent ? <div className="hm-trace-step"><strong>{formatTraceLabel(flowEvent.label)}</strong><p>{formatTraceLabel(flowEvent.note)}</p></div> : <p className="card-sub">No flowchart step at this position.</p>}
                  {flowTrace.error && <div className="hm-callout warn">{flowTrace.error}</div>}
                  <div className="hm-trace-history">{flowTrace.events.slice(0, traceStep + 1).slice(-5).map((ev, i) => <div key={i} className="hm-trace-line">{formatTraceLabel(ev.note)}</div>)}</div>
                </div>
              )}
              {(traceSide === 'compare' || traceSide === 'pseudo') && (
                <div className="hm-trace-column">
                  <h5>Pseudocode trace {pseudoTrace.error ? '· stopped' : ''}</h5>
                  {pseudoEvent ? <div className="hm-trace-step"><strong><HighlightedPseudocode text={pseudoEvent.line || ''} enabled={uiPrefs.syntaxColours} /></strong><p>{formatTraceLabel(pseudoEvent.note)}</p></div> : <p className="card-sub">No pseudocode step at this position.</p>}
                  {pseudoTrace.error && <div className="hm-callout warn">{pseudoTrace.error}</div>}
                  <div className="hm-trace-vars">{['numChars', 'target', 'attempt', 'elapsed', 'position', 'correct'].filter(k => (pseudoTrace.variables as any)[k] !== undefined).map(k => <span key={k} className="hm-var-chip"><em>{k}</em> = <b>{String((pseudoTrace.variables as any)[k])}</b></span>)}</div>
                  <div className="hm-trace-history">{pseudoTrace.events.slice(0, traceStep + 1).slice(-5).map((ev, i) => <div key={i} className="hm-trace-line">{formatTraceLabel(ev.note)}</div>)}</div>
                </div>
              )}
              {!reduceMotion && divergence && <p className="card-sub">Toggle an option above to see how a common exam mistake changes the output.</p>}
            </div>
          )}
        </div>
      )}

      {!examLocked && !isTypingPseudo && demoTrace && (
        <div className="hm-trace-lab hm-demo-trace">
          <button type="button" className="hm-trace-lab-toggle" onClick={() => setTraceOpen(o => !o)} aria-expanded={traceOpen}>
            <Play size={13} /> Reviewed demonstration trace — fixed example data
            <span className="card-sub">{demoTrace.halted ? 'Complete' : 'Waiting for input'}</span>
          </button>
          {traceOpen && (
            <div className="hm-trace-lab-body">
              <p className="card-sub">{cleanInlineText(demoCase?.note || 'Fixed labelled demonstration data — not a run of your own edits.')}</p>
              <div className="hm-trace-controls">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setDemoStep(i => Math.max(0, i - 1))} disabled={demoStep <= 0}><ChevronLeft size={13} /> Back</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setDemoStep(i => Math.min(demoTrace.events.length - 1, i + 1))} disabled={demoStep >= demoTrace.events.length - 1}>Next <ChevronRight size={13} /></button>
                <span className="card-sub">Step {Math.min(demoStep + 1, Math.max(1, demoTrace.events.length))} of {demoTrace.events.length}</span>
              </div>
              {demoTrace.events.length > 0 && (() => {
                const ev = demoTrace.events[Math.min(demoStep, demoTrace.events.length - 1)]
                return (
                  <div className="hm-trace-column">
                    <div className="hm-trace-step"><strong>{formatTraceLabel(ev.label)}</strong><p>{formatTraceLabel(ev.note)}</p></div>
                    <div className="hm-trace-history">{demoTrace.events.slice(0, demoStep + 1).slice(-5).map((x, i) => <div key={i} className="hm-trace-line">{formatTraceLabel(x.note)}</div>)}</div>
                  </div>
                )
              })()}
              {demoTrace.outputs.length > 0 && (
                <div className="hm-callout tip"><strong>Expected outputs for this example:</strong> {demoTrace.outputs.join(' · ')}</div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
