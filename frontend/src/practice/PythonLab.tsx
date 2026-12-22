import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import CodeMirror from '@uiw/react-codemirror'
import { python } from '@codemirror/lang-python'
import { EditorView, keymap } from '@codemirror/view'
import { redo, undo } from '@codemirror/commands'
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language'
import { tags as t } from '@lezer/highlight'
import {
  AlertCircle, CheckCircle2, ChevronDown, ChevronRight, ChevronUp, Code2, History, Loader2, Play, RotateCcw, ShieldCheck,
  Sparkles, Target, Terminal, Timer, Undo2, X, XCircle,
} from 'lucide-react'
import { get, post } from '../api'
import { shortcutLabel } from '../platform'
import { useTheme } from '../theme'
import { useToast } from '../components/toast'
import ScenarioBrief from '../components/ScenarioBrief'
import { CheckStatusIcon, ErrorState, ScoreRing, Spinner } from '../components/ui'
import { cls, formatWhen } from '../utils'
import type { GradeFeedback } from '../types'

function makeEditorTheme(dark: boolean) {
  const theme = EditorView.theme(
    {
      '&': {
        backgroundColor: dark ? '#101015' : '#fbfbfd',
        color: dark ? '#f2f2f7' : '#1d1d1f',
        fontSize: '13.5px',
      },
      '.cm-content': { fontFamily: '"SF Mono", ui-monospace, "JetBrains Mono", Menlo, monospace', padding: '14px 0', caretColor: dark ? '#6cb6ff' : '#0071e3' },
      '.cm-line': { padding: '0 14px' },
      '.cm-gutters': { backgroundColor: dark ? '#101015' : '#fbfbfd', color: dark ? '#5b5b66' : '#a1a1aa', border: 'none', paddingRight: '4px' },
      '.cm-activeLine': { backgroundColor: dark ? 'rgba(255,255,255,.045)' : 'rgba(0,113,227,.045)' },
      '.cm-activeLineGutter': { backgroundColor: 'transparent', color: dark ? '#a7a7b0' : '#5f6067' },
      '.cm-selectionBackground, &.cm-focused .cm-selectionBackground, ::selection': { backgroundColor: dark ? 'rgba(41,151,255,.3)' : 'rgba(0,113,227,.18)' },
      '.cm-cursor': { borderLeftColor: dark ? '#6cb6ff' : '#0071e3' },
      '.cm-tooltip': { backgroundColor: dark ? '#202026' : '#fff', border: `1px solid ${dark ? 'rgba(255,255,255,.12)' : 'rgba(0,0,0,.1)'}`, borderRadius: '10px', color: dark ? '#f5f5f7' : '#1d1d1f', overflow: 'hidden' },
      '.cm-tooltip-autocomplete ul li[aria-selected]': { backgroundColor: 'var(--accent-soft)', color: 'var(--accent-text)' },
      '.cm-matchingBracket': { backgroundColor: dark ? 'rgba(64,196,99,.2)' : 'rgba(36,138,61,.14)', outline: 'none' },
      '.cm-scroller': { overflow: 'auto' },
    },
    { dark },
  )
  const highlight = HighlightStyle.define([
    { tag: t.keyword, color: dark ? '#ff8fb3' : '#c2185b', fontWeight: '600' },
    { tag: [t.name, t.deleted, t.character, t.propertyName, t.macroName], color: dark ? '#e5e5ea' : '#1d1d1f' },
    { tag: [t.function(t.variableName), t.labelName], color: dark ? '#7cc4ff' : '#0064c8' },
    { tag: [t.string, t.inserted], color: dark ? '#ffb86c' : '#b45309' },
    { tag: [t.number, t.bool, t.null], color: dark ? '#d2a8ff' : '#7c3aed' },
    { tag: [t.operator, t.punctuation], color: dark ? '#a1a1aa' : '#6b7280' },
    { tag: [t.comment, t.meta], color: dark ? '#6f7a8a' : '#8b93a1', fontStyle: 'italic' },
    { tag: [t.className, t.typeName], color: dark ? '#6ee7b7' : '#047857' },
    { tag: t.heading, color: dark ? '#6cb6ff' : '#0064c8', fontWeight: '700' },
  ])
  return [theme, syntaxHighlighting(highlight)]
}

// Accept the usual undo/redo chords on every keyboard layout and OS (Cmd/Ctrl+Z, Shift+Z, Y).
const undoRedoKeys = keymap.of([
  { key: 'Mod-z', run: undo, preventDefault: true },
  { key: 'Ctrl-z', run: undo, preventDefault: true },
  { key: 'Mod-Shift-z', run: redo, preventDefault: true },
  { key: 'Ctrl-Shift-z', run: redo, preventDefault: true },
  { key: 'Mod-y', run: redo, preventDefault: true },
  { key: 'Ctrl-y', run: redo, preventDefault: true },
])

export default function PythonLab() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { resolved } = useTheme()
  const { toast } = useToast()
  const [scenarios, setScenarios] = useState<any[] | null>(null)
  const [latest, setLatest] = useState<Record<string, any>>({})
  const [activeId, setActiveId] = useState(searchParams.get('scenario') || 'py-bands')
  const [code, setCode] = useState('')
  const [clearedCode, setClearedCode] = useState<string | null>(null)
  const [stdin, setStdin] = useState('')
  const [running, setRunning] = useState(false)
  const [checking, setChecking] = useState(false)
  const [runResult, setRunResult] = useState<any | null>(null)
  const [feedback, setFeedback] = useState<GradeFeedback | null>(null)
  const [attempts, setAttempts] = useState<any[]>([])
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)
  const [briefOpen, setBriefOpen] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [codeRunEnabled, setCodeRunEnabled] = useState(true)
  const consoleRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    get('/practice/python/scenarios')
      .then((d) => {
        setScenarios(d.scenarios)
        setLatest(d.latest || {})
        setCodeRunEnabled(d.code_run_enabled !== false)
        if (!d.scenarios.find((s: any) => s.id === activeId) && d.scenarios[0]) setActiveId(d.scenarios[0].id)
      })
      .catch((e) => setError(e.message))
  }, [])

  const scenario = useMemo(() => scenarios?.find((s) => s.id === activeId) || null, [scenarios, activeId])
  const visibleScenarios = useMemo(() => {
    const all = scenarios || []
    const list = [...all.filter((s) => !s.generated), ...all.filter((s) => s.generated).slice(-3)]
    if (scenario && !list.some((s) => s.id === scenario.id)) list.push(scenario)
    return list
  }, [scenarios, scenario])

  useEffect(() => {
    if (!scenario) return
    setLoaded(false)
    setFeedback(null)
    setRunResult(null)
    let draft: string | null = null
    try { draft = localStorage.getItem(`atlas:python:${scenario.id}`) } catch {}
    let backup: string | null = null
    try { backup = localStorage.getItem(`atlas:python:${scenario.id}:reset`) } catch {}
    setClearedCode(backup)
    setCode(draft ?? scenario.starter ?? '')
    get(`/attempts?tool=python&scenario_id=${encodeURIComponent(scenario.id)}&limit=8`).then((d) => {
      setAttempts(d.attempts || [])
      if (d.attempts?.length) setLatest((prev) => ({ ...prev, [scenario.id]: { score: d.attempts[0].score, created_at: d.attempts[0].created_at } }))
    }).catch(() => {})
    window.setTimeout(() => setLoaded(true), 0)
  }, [scenario?.id])

  useEffect(() => {
    if (!scenario || !loaded) return
    try { localStorage.setItem(`atlas:python:${scenario.id}`, code) } catch {}
  }, [code, scenario?.id, loaded])

  const extensions = useMemo(() => [python(), undoRedoKeys, ...makeEditorTheme(resolved === 'dark')], [resolved])

  const selectScenario = (id: string) => {
    const next = new URLSearchParams(searchParams)
    next.set('scenario', id)
    setSearchParams(next, { replace: true })
    setActiveId(id)
  }

  const generateNew = async () => {
    setGenerating(true)
    try {
      const res = await post('/practice/generate', { tool: 'python' })
      const d = await get('/practice/python/scenarios')
      setScenarios(d.scenarios); setLatest(d.latest || {})
      selectScenario(res.scenario.id)
      setBriefOpen(false)
      toast(`New scenario generated: ${res.scenario.title}`)
    } catch (e: any) {
      toast(e.message || 'Could not generate a scenario', 'error')
    } finally {
      setGenerating(false)
    }
  }

  const resetCode = () => {
    if (!scenario) return
    const starter = scenario.starter ?? ''
    if (code !== starter) {
      setClearedCode(code)
      try { localStorage.setItem(`atlas:python:${scenario.id}:reset`, code) } catch {}
    }
    setCode(starter)
    setFeedback(null)
    setRunResult(null)
    try { localStorage.removeItem(`atlas:python:${scenario.id}`) } catch {}
    toast(code !== starter ? 'Starter code restored — Restore previous code brings your work back' : 'Starter code restored')
  }

  const restoreClearedCode = () => {
    if (!scenario || clearedCode === null) return
    setCode(clearedCode)
    setClearedCode(null)
    setFeedback(null)
    setRunResult(null)
    try { localStorage.removeItem(`atlas:python:${scenario.id}:reset`) } catch {}
    toast('Previous code restored')
  }

  const dismissClearedCode = () => {
    if (!scenario) return
    setClearedCode(null)
    try { localStorage.removeItem(`atlas:python:${scenario.id}:reset`) } catch {}
  }

  const run = useCallback(async () => {
    if (!scenario || running) return
    setRunning(true)
    try {
      const r = await post('/practice/python/run', { code, stdin })
      setRunResult(r)
      window.setTimeout(() => consoleRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 60)
    } catch (e: any) {
      toast(e.message || 'Could not run code', 'error')
    } finally {
      setRunning(false)
    }
  }, [scenario, running, code, stdin, toast])

  const check = useCallback(async () => {
    if (!scenario || checking) return
    setChecking(true)
    try {
      const res = await post('/practice/python/check', { scenario_id: scenario.id, code })
      setFeedback(res)
      setLatest((prev) => ({ ...prev, [scenario.id]: { score: res.score, created_at: new Date().toISOString() } }))
      const hist = await get(`/attempts?tool=python&scenario_id=${encodeURIComponent(scenario.id)}&limit=8`)
      setAttempts(hist.attempts || [])
      toast(`Checked: ${res.score}/10 — ${res.band}`)
      window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'python' } }))
      if (res.plan_completed?.length) toast(`Plan task ticked: ${res.plan_completed[0].title}`)
    } catch (e: any) {
      toast(e.message || 'Could not check code', 'error')
    } finally {
      setChecking(false)
    }
  }, [scenario, checking, code, toast])

  const loadAttempt = (a: any) => {
    setCode(a.payload?.code || '')
    setFeedback(a.feedback)
    toast(`Loaded attempt from ${formatWhen(a.created_at)}`)
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
        e.preventDefault()
        check()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [check])

  if (error && !scenarios) return <div className="card"><ErrorState message={error} /></div>
  if (!scenarios) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Starting Python lab…</p></div></div>
  if (!scenario) return <div className="card empty-state"><h3>No Python scenarios</h3></div>

  const consoleLines = runResult ? (runResult.stdout || '') + (runResult.stderr ? `${runResult.stdout ? '\n' : ''}${runResult.stderr}` : '') : ''

  return (
    <div className="lab-shell python-lab">
      <div className="lab-top card">
        <div className="lab-top-bar">
          <div className="lab-scenario-switch">
            {visibleScenarios.map((s) => (
              <button key={s.id} className={cls('scenario-chip', s.id === scenario.id && 'active', s.generated && 'generated')} onClick={() => selectScenario(s.id)}>
                <span className="scenario-chip-icon green">{s.generated ? <Sparkles /> : <Code2 />}</span>
                <span><strong>{s.title}</strong><small>{s.level} · {s.minutes} min</small></span>
                {latest[s.id] && <span className={cls('scenario-score', latest[s.id].score >= 8 ? 'good' : latest[s.id].score >= 5 ? 'mid' : 'low')}>{latest[s.id].score}/10</span>}
              </button>
            ))}
          </div>
          <button className="btn btn-secondary btn-sm generate-btn" onClick={generateNew} disabled={generating} title="Create a fresh Python scenario from the Unit 4 past-paper bank">
            {generating ? <Loader2 className="spin" /> : <Sparkles />} New scenario
          </button>
        </div>
        {!codeRunEnabled && (
          <div className="py-run-disabled" role="status">
            <AlertCircle size={15} />
            <span>Run and Check are switched off because Atlas is reachable from other devices on this network. Set <code>ATLAS_ALLOW_CODE_RUN=1</code> if every device on it is yours.</span>
          </div>
        )}
        <div className="py-brief-compact">
          <div style={{ flex: 1, minWidth: 220 }}>
            <h3>{scenario.description}</h3>
            <div className="lab-band-row" style={{ marginTop: 6 }}>
              {scenario.concepts?.map((c: string) => <span className="chip" key={c}>{c}</span>)}
              <span className="chip"><Target size={13} /> {scenario.requirements?.length || 0} checks</span>
            </div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => setBriefOpen((v) => !v)} aria-expanded={briefOpen}>
            {briefOpen ? <ChevronUp /> : <ChevronDown />} {briefOpen ? 'Hide brief & key facts' : 'Show brief & key facts'}
          </button>
        </div>
        {briefOpen && (
          scenario.exam ? <ScenarioBrief exam={scenario.exam} /> : (
            <div className="py-brief-grid">
              <div className="py-brief-main">
                <div className="eyebrow">Scenario brief</div>
                <p className="py-brief-text">{scenario.brief}</p>
              </div>
              <div className="py-requirements">
                <div className="eyebrow">Requirements</div>
                <ul className="plain-checklist">
                  {scenario.requirements?.map((r: string, i: number) => <li key={i}><span className="checklist-dot" /> {r}</li>)}
                </ul>
              </div>
            </div>
          )
        )}
      </div>

      <div className="python-grid">
        <div className="card ide-card" onKeyDown={(e) => { if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') { e.preventDefault(); check() } }}>
          <div className="ide-topbar">
            <div className="ide-tab"><span className="dot" style={{ background: '#5ee07f' }} /> solution.py</div>
            <div className="ide-actions">
              <span className="ide-hint">{shortcutLabel('↵')} check</span>
              {clearedCode !== null && (
                <span className="restore-clear-group">
                  <button type="button" className="btn btn-secondary btn-sm restore-cleared-btn" onClick={restoreClearedCode} title="Bring back your code from before the reset">
                    <Undo2 /> Restore previous code
                  </button>
                  <button type="button" className="icon-btn" onClick={dismissClearedCode} title="Dismiss restore" aria-label="Dismiss restore"><X /></button>
                </span>
              )}
              <button className="btn btn-ghost btn-sm" onClick={resetCode}><RotateCcw /> Reset starter</button>
              <button className="btn btn-secondary btn-sm" onClick={run} disabled={running || !codeRunEnabled}>{running ? <Loader2 className="spin" /> : <Play />} Run</button>
              <button className="btn btn-primary btn-sm" onClick={check} disabled={checking || !codeRunEnabled}>{checking ? <Loader2 className="spin" /> : <ShieldCheck />} Check my work</button>
            </div>
          </div>
          <div className="ide-editor">
            <CodeMirror
              value={code}
              height="420px"
              theme="none"
              extensions={extensions}
              onChange={(v) => setCode(v)}
              basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: true, highlightActiveLineGutter: true, autocompletion: true, bracketMatching: true, closeBrackets: true, indentOnInput: true, tabSize: 4 }}
              placeholder="# Write your Python solution here…"
            />
          </div>
          <div className="ide-console" ref={consoleRef}>
            <div className="console-head">
              <div className="console-title"><Terminal /> Console</div>
              {runResult && (
                <span className={cls('badge', runResult.exit_code === 0 && !runResult.timed_out ? 'green' : 'red')}>
                  {runResult.timed_out ? 'Timed out' : runResult.exit_code === 0 ? `Exit 0 · ${runResult.elapsed}s` : `Exit ${runResult.exit_code}`}
                </span>
              )}
            </div>
            <div className="console-grid">
              <div className={cls('console-output', runResult?.exit_code !== 0 && consoleLines && 'error')}>
                {runResult ? (consoleLines || <span className="console-placeholder">Program produced no output.</span>) : <span className="console-placeholder">Press <strong>Run</strong> to execute solution.py. Use the stdin box for inputs (one per line).</span>}
                {runResult?.timed_out && <div className="console-timeout">Stopped after 3 seconds — possible infinite loop waiting for input.</div>}
              </div>
              <div className="console-stdin">
                <label htmlFor="py-stdin">stdin for Run</label>
                <textarea id="py-stdin" className="console-input" rows={4} value={stdin} onChange={(e) => setStdin(e.target.value)} placeholder={'5\n5'} spellCheck={false} />
              </div>
            </div>
          </div>
        </div>

        <aside className="stack python-side">
          <div className="card card-pad feedback-card">
            {feedback ? (
              <>
                <div className="feedback-head">
                  <ScoreRing score={feedback.score} max={10} size={86} subtitle="/ 10" />
                  <div style={{ flex: 1 }}>
                    <div className="eyebrow">Code check</div>
                    <h2 style={{ fontSize: 19 }}>{feedback.band}</h2>
                    <p>{feedback.summary}</p>
                  </div>
                </div>
                <div className="check-list compact">
                  {feedback.checks.map((c) => (
                    <div key={c.id} className={cls('check-item', c.status)}>
                      <CheckStatusIcon status={c.status} size={15} />
                      <div style={{ flex: 1 }}>
                        <div className="check-label">{c.label}</div>
                        {c.status !== 'pass' && c.detail && <div className="check-detail">{c.detail}</div>}
                        {c.status !== 'pass' && c.hint && <div className="check-hint">Tip: {c.hint}</div>}
                      </div>
                      <span className={cls('badge', c.status === 'pass' ? 'green' : 'red')}>{c.status === 'pass' ? 'Pass' : 'Fail'}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="feedback-empty compact-empty">
                <div className="feedback-empty-art green"><Target /></div>
                <h2>Scored 1–10, automatically</h2>
                <p>Press <strong>Check my work</strong> and Atlas runs your code against the scenario’s tests, checks the required logic, and tells you exactly what to fix next.</p>
                <div className="feedback-empty-tips">
                  <span><CheckCircle2 size={14} /> Hidden edge cases & exact output formats</span>
                  <span><CheckCircle2 size={14} /> Input parsing, validation, calculations, output format</span>
                  <span><CheckCircle2 size={14} /> Every attempt saved with your code</span>
                </div>
              </div>
            )}
          </div>

          <div className="card card-pad">
            <div className="card-header"><h3 className="card-title"><Sparkles /> Example</h3><span className="card-sub">Sample run</span></div>
            {scenario.examples?.map((ex: any, i: number) => (
              <div className="py-example" key={i}>
                <div><span className="py-example-label">Input</span><pre>{ex.input}</pre></div>
                <div><span className="py-example-label">Expected output</span><pre>{ex.output}</pre></div>
              </div>
            ))}
          </div>

          <div className="card card-pad">
            <div className="card-header"><h3 className="card-title"><History /> Attempt history</h3><span className="card-sub">{attempts.length} saved</span></div>
            {attempts.length === 0 ? <p className="card-sub">No attempts yet. Run Check my work to save your code and feedback.</p> : (
              <div className="history-list">
                {attempts.map((a) => (
                  <button key={a.id} className="history-row" onClick={() => loadAttempt(a)}>
                    <span className={cls('attempt-score small', a.score >= 8 ? 'good' : a.score >= 5 ? 'mid' : 'low')}>{a.score}</span>
                    <span style={{ flex: 1, textAlign: 'left' }}><strong>{formatWhen(a.created_at)}</strong><small>{a.feedback?.passed}/{a.feedback?.total_checks} checks passed · load code</small></span>
                    <ChevronRight size={15} />
                  </button>
                ))}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  )
}
