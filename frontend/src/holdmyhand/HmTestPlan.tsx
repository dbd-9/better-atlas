import React, { useEffect, useRef, useState } from 'react'
import { CheckCircle2, ClipboardCheck, Plus, Trash2, X, XCircle } from 'lucide-react'
import { cls } from '../utils'
import { cleanInlineText, WatchStepBar } from './hmUi'
import type { HmActivity, HmLesson, HmMode } from './types'

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  value: any
  onChange: (value: any) => void
  runEvidence: any[]
  onCheck?: () => void
}

const TYPES = ['normal', 'abnormal', 'extreme']

export default function HmTestPlan({ lesson, activity, mode, value, onChange, runEvidence, onCheck }: Props) {
  const isWatch = mode === 'watch'
  const exam = mode === 'exam'
  const worked: any[] = activity.worked?.rows || []
  const rows: any[] = Array.isArray(value?.rows) ? value.rows : (isWatch ? worked : [])
  const [selectedRow, setSelectedRow] = useState<number>(0)
  const [attachOpen, setAttachOpen] = useState(false)
  const attachWrapRef = useRef<HTMLDivElement>(null)
  const attachBtnRef = useRef<HTMLButtonElement>(null)
  const [reveal, setReveal] = useState(Math.min(1, worked.length))
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState(1)
  const [watchWhy, setWatchWhy] = useState(false)
  const hasLimits = lesson.facts.min_chars !== undefined && lesson.facts.max_chars !== undefined && Number.isFinite(Number(lesson.facts.min_chars)) && Number.isFinite(Number(lesson.facts.max_chars))
  const minC = hasLimits ? Number(lesson.facts.min_chars) : 0
  const maxC = hasLimits ? Number(lesson.facts.max_chars) : 0
  const rubricBoundaries: string[] = Array.isArray((activity.grading as any)?.boundary_values) ? (activity.grading as any).boundary_values.map(String) : []

  useEffect(() => {
    setReveal(Math.min(1, worked.length)); setPlaying(false); setWatchWhy(false); setSelectedRow(0); setAttachOpen(false)
  }, [activity.id, lesson.id, worked.length])

  useEffect(() => {
    if (!attachOpen) return
    const onDown = (e: PointerEvent) => {
      if (attachWrapRef.current && !attachWrapRef.current.contains(e.target as Node)) setAttachOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); setAttachOpen(false); requestAnimationFrame(() => attachBtnRef.current?.focus()) }
    }
    document.addEventListener('pointerdown', onDown)
    window.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('pointerdown', onDown); window.removeEventListener('keydown', onKey) }
  }, [attachOpen])

  useEffect(() => {
    if (!isWatch || !playing) return
    if (reveal >= worked.length) { setPlaying(false); return }
    const t = window.setTimeout(() => setReveal(r => Math.min(worked.length, r + 1)), Math.max(300, 1100 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, reveal, worked.length, watchSpeed])

  const setRows = (next: any[]) => onChange({ ...(value || {}), rows: next })
  const updateRow = (idx: number, patchValue: any) => setRows(rows.map((r, i) => i === idx ? { ...r, ...patchValue } : r))
  const addRow = (preset?: any) => {
    const next = [...rows, preset || { number: rows.length + 1, type: 'normal', purpose: '', data: '', expected: '', actual: '', comments: '' }]
    setRows(next); setSelectedRow(next.length - 1)
  }
  const removeRow = (idx: number) => {
    const next = rows.filter((_, i) => i !== idx).map((r, i) => ({ ...r, number: i + 1 }))
    setRows(next); setSelectedRow(Math.max(0, Math.min(selectedRow, next.length - 1)))
  }
  const attachLatest = (run: any) => {
    const idx = Math.min(selectedRow, rows.length - 1)
    if (idx < 0) return
    const actual = [run.stdout?.trim(), run.stderr?.trim()].filter(Boolean).join('\n--- stderr ---\n') || '(no output)'
    updateRow(idx, { actual: actual.slice(0, 2000), comments: `${rows[idx]?.comments ? rows[idx].comments + ' ' : ''}Observed in real run ${new Date(run.at || run.created_at || Date.now()).toLocaleString()} (${run.source === 'offline_pyodide' ? 'offline Pyodide' : 'local server'}).` })
    setAttachOpen(false)
  }
  const insertRowPreset = (kind: string) => {
    if (!hasLimits) {
      if (kind === 'boundary-low' || kind === 'boundary-high') addRow({ number: rows.length + 1, type: 'extreme', purpose: 'Boundary: exact limit value accepted or rejected', data: rubricBoundaries.length ? `Boundary value (e.g. ${rubricBoundaries[0]})` : 'Exact boundary value from the brief', expected: '', actual: '', comments: '' })
      else if (kind === 'invalid') addRow({ number: rows.length + 1, type: 'abnormal', purpose: 'Abnormal: invalid input rejected without crashing', data: 'Invalid input from the brief (e.g. non-numeric or out of range)', expected: '', actual: '', comments: '' })
      else if (kind === 'accuracy') addRow({ number: rows.length + 1, type: 'normal', purpose: 'Normal: typical valid case', data: 'Typical valid input from the brief', expected: '', actual: '', comments: '' })
      else addRow()
      return
    }
    if (kind === 'boundary-low') addRow({ number: rows.length + 1, type: 'extreme', purpose: `Boundary: one below minimum rejected, then ${minC} accepted`, data: `Count ${minC - 1}, then ${minC}`, expected: '', actual: '', comments: '' })
    else if (kind === 'boundary-high') addRow({ number: rows.length + 1, type: 'extreme', purpose: `Boundary: ${maxC} accepted and ${maxC + 1} rejected`, data: `Count ${maxC + 1}, then ${maxC}`, expected: '', actual: '', comments: '' })
    else if (kind === 'invalid') addRow({ number: rows.length + 1, type: 'abnormal', purpose: 'Abnormal: non-numeric count rejected without crashing', data: 'Count abc, then 5', expected: '', actual: '', comments: '' })
    else if (kind === 'accuracy') addRow({ number: rows.length + 1, type: 'normal', purpose: 'Normal: partly incorrect characters counted by position', data: 'Count 5; target ABCDE; attempt ABXDY', expected: '', actual: '', comments: '' })
    else addRow()
  }

  if (isWatch) {
    const activeRow = worked[Math.max(0, Math.min(worked.length - 1, reveal - 1))]
    const step = activity.steps.find(s => /bound|extreme|normal|abnormal|actual|expected/i.test(s.title) && activeRow?.type && s.title.toLowerCase().includes(activeRow.type)) || activity.steps[Math.min(activity.steps.length - 1, Math.max(0, reveal - 1))] || activity.steps[0]
    return (
      <div className="hm-testplan-tool">
        <WatchStepBar
          index={Math.max(0, reveal - 1)}
          total={Math.max(1, worked.length)}
          title={activeRow ? `Test ${activeRow.number}: ${activeRow.type}` : 'Test plan'}
          cue={activeRow ? activeRow.purpose : 'Expected results are planned first; actual results come only from a real run.'}
          playing={playing}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setReveal(Math.min(1, worked.length)); setPlaying(false) }}
          onBack={() => { setPlaying(false); setReveal(r => Math.max(1, r - 1)) }}
          onNext={() => { setPlaying(false); setReveal(r => Math.min(worked.length, r + 1)) }}
          onTogglePlay={() => setPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          whyContent={<><p>{cleanInlineText(step?.depth?.standard || step?.why)}</p><p className="card-sub">Actual Result stays blank until you run your own program.</p></>}
        />
        <div className="hm-table-scroll">
          <table className="hm-test-table">
            <thead><tr><th>#</th><th>Type</th><th>Purpose</th><th>Test data</th><th>Expected result</th><th>Actual result</th></tr></thead>
            <tbody>
              {worked.slice(0, reveal).map((r, i) => (
                <tr key={i} className={cls(i === reveal - 1 && 'active-row')}>
                  <td>{r.number}</td><td><span className={cls('hm-type-pill', r.type)}>{r.type}</span></td><td>{r.purpose}</td><td>{r.data}</td><td>{r.expected}</td><td className="hm-actual-blank">{r.actual || <em>blank until real run</em>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    )
  }

  return (
    <div className="hm-testplan-tool">
      <div className="hm-tool-head">
        <div><strong><ClipboardCheck size={14} /> Test plan</strong><p>Plan normal, abnormal and extreme tests before running. Keep Expected Result separate from Actual Result; only a real run can fill Actual Result.</p></div>
        <div className="hm-tool-head-actions">
          {!exam && <>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertRowPreset('accuracy')}>+ Accuracy case</button>
            {hasLimits ? <>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertRowPreset('boundary-low')}>+ Lower boundary</button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertRowPreset('boundary-high')}>+ Upper boundary</button>
            </> : <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertRowPreset('boundary-low')}>+ Boundary case</button>}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => insertRowPreset('invalid')}>+ Invalid type</button>
          </>}
          <button type="button" className="btn btn-primary btn-sm" onClick={() => insertRowPreset('blank')}><Plus size={13} /> Add row</button>
        </div>
      </div>
      <div className="hm-limit-strip">
        {hasLimits && <span>Inclusive limits: <strong>{minC}–{maxC}</strong></span>}
        {!exam && hasLimits && <span>Boundary values to plan: <strong>{minC - 1}, {minC}, {maxC}, {maxC + 1}</strong></span>}
        {!exam && !hasLimits && rubricBoundaries.length > 0 && <span>Boundary values to plan: <strong>{rubricBoundaries.join(', ')}</strong></span>}
        <span>Evidence saved: <strong>{runEvidence.length} real run(s)</strong></span>
      </div>
      <div className="hm-table-scroll">
        <table className="hm-test-table hm-test-edit-table">
          <thead><tr><th>#</th><th>Type</th><th>Purpose of test</th><th>Test data</th><th>Expected result</th><th>Actual result</th><th>Comments / actions</th><th /></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className={cls(selectedRow === i && 'active-row')} onClick={() => setSelectedRow(i)}>
                <td>{i + 1}</td>
                <td><select className="input input-sm" value={r.type || 'normal'} onChange={(e) => updateRow(i, { type: e.target.value })} aria-label={`Test ${i + 1} type`}>{TYPES.map(t => <option key={t} value={t}>{t}</option>)}</select></td>
                <td><textarea className="input input-sm" rows={2} value={r.purpose || ''} onChange={(e) => updateRow(i, { purpose: e.target.value })} aria-label={`Test ${i + 1} purpose`} /></td>
                <td><textarea className="input input-sm" rows={2} value={r.data || ''} onChange={(e) => updateRow(i, { data: e.target.value })} aria-label={`Test ${i + 1} data`} /></td>
                <td><textarea className="input input-sm" rows={2} value={r.expected || ''} onChange={(e) => updateRow(i, { expected: e.target.value })} aria-label={`Test ${i + 1} expected result`} /></td>
                <td><textarea className="input input-sm" rows={2} value={r.actual || ''} onChange={(e) => updateRow(i, { actual: e.target.value })} placeholder="Only from a real run" aria-label={`Test ${i + 1} actual result`} /></td>
                <td><textarea className="input input-sm" rows={2} value={r.comments || ''} onChange={(e) => updateRow(i, { comments: e.target.value })} aria-label={`Test ${i + 1} comments`} /></td>
                <td><button type="button" className="icon-btn" onClick={(e) => { e.stopPropagation(); removeRow(i) }} aria-label={`Delete test ${i + 1}`}><Trash2 size={14} /></button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={8}><div className="hm-empty-inline"><strong>No test rows yet.</strong> {hasLimits ? `Add a normal accuracy case and boundary rows around ${minC} and ${maxC}.` : 'Add normal, boundary and abnormal cases from the scenario brief.'}</div></td></tr>}
          </tbody>
        </table>
      </div>
      <div className="hm-testplan-foot">
        <div className="hm-attach-wrap" ref={attachWrapRef}>
          <button ref={attachBtnRef} type="button" className="btn btn-secondary btn-sm" onClick={() => setAttachOpen(o => !o)} disabled={!rows.length} aria-haspopup="dialog" aria-expanded={attachOpen}><CheckCircle2 size={13} /> Attach latest real run to selected row</button>
          {attachOpen && (
            <div className="hm-attach-menu" role="dialog" aria-label="Attach a saved real run">
              <div className="hm-attach-head"><strong>Choose a genuine saved run</strong><button type="button" className="icon-btn" onClick={() => { setAttachOpen(false); attachBtnRef.current?.focus() }} aria-label="Close attach menu"><X size={14} /></button></div>
              {runEvidence.length ? runEvidence.slice().reverse().map((run, idx) => (
                <button key={run.id || idx} type="button" className="hm-attach-item" onClick={() => attachLatest(run)}>
                  <span><strong>{new Date(run.at || Date.now()).toLocaleTimeString()}</strong> · {run.source === 'offline_pyodide' ? 'offline Pyodide' : 'local server'} · {run.elapsed ?? '?'}s</span>
                  <code>{(run.stdout || run.stderr || '(no output)').slice(0, 140)}</code>
                </button>
              )) : <p className="card-sub">No real runs saved yet. Open Activity 4, run your code in the Python sandbox, then return here. Atlas never fabricates run evidence.</p>}
            </div>
          )}
        </div>
        {onCheck && <button type="button" className="btn btn-primary btn-sm" onClick={onCheck}><ClipboardCheck size={13} /> Check test plan</button>}
      </div>
      {rows.some(r => String(r.actual || '').trim()) && !runEvidence.length && (
        <div className="hm-callout warn"><XCircle size={14} /><div><strong>Actual results need real run evidence.</strong> You have typed actual results but no saved sandbox run is attached. Run the program in the Python sandbox and attach the observed output, or remove unverified actual results.</div></div>
      )}
    </div>
  )
}
