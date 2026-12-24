import React, { useMemo } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { python } from '@codemirror/lang-python'
import { BookOpen, CheckCircle2, Info } from 'lucide-react'
import { useTheme } from '../theme'
import HmFlowchart from './HmFlowchart'
import { buildPythonEditorTheme, HighlightedPseudocode, useHmUiPrefs } from './hmUi'
import { money } from '../gantt/ganttEngine'
import type { HmActivity, HmLesson, HmMode } from './types'

export default function HmWorkedSolution({ lesson, activity, mode }: { lesson: HmLesson; activity: HmActivity; mode: HmMode }) {
  const { resolved } = useTheme()
  const [uiPrefs] = useHmUiPrefs()
  const pyTheme = useMemo(() => buildPythonEditorTheme(uiPrefs.codeFontSize), [uiPrefs.codeFontSize])
  const pyExtensions = useMemo(() => (uiPrefs.syntaxColours ? [python(), pyTheme] : [pyTheme]), [uiPrefs.syntaxColours, pyTheme])
  const w = activity.worked || {}
  const tool = activity.tool

  return (
    <div className="hm-worked-solution">
      <div className="hm-worked-solution-head">
        <span className="hm-card-label"><BookOpen size={13} /> Worked solution</span>
        <h3>{activity.title}</h3>
        <p>{activity.requirement}</p>
        <div className="hm-worked-labels">
          <span className="badge outline">Atlas-reviewed</span>
          {lesson.source_kind === 'generated' && <span className="badge orange">Practice booklet — not official</span>}
          {mode === 'guided' && <span className="badge orange">Counts as assisted work</span>}
        </div>
      </div>

      {tool === 'flowchart' && (
        <>
          <div className="hm-worked-note"><Info size={14} /> Complete BCS flowchart. Every error retries back to input; timing wraps only the attempt; every path reaches END.</div>
          <HmFlowchart lesson={lesson} activity={activity} mode="guided" value={{ flowchart: w.flowchart }} onChange={() => {}} readOnly />
        </>
      )}
      {tool === 'pseudocode' && (
        <div className="hm-code-view">
          <pre className="hm-code-block" style={{ fontSize: `${uiPrefs.codeFontSize}px` }}>
            {(w.pseudocode || []).map((l: any, i: number) => (
              <div key={i} className="hm-code-line">
                <span className="hm-code-lineno">{i + 1}</span>
                <code><HighlightedPseudocode text={'  '.repeat(l.indent) + l.text} enabled={uiPrefs.syntaxColours} /></code>
              </div>
            ))}
          </pre>
          <p className="card-sub">{w.explanation}</p>
        </div>
      )}
      {tool === 'testplan' && (
        <div className="hm-table-scroll">
          <table className="hm-test-table">
            <thead><tr><th>#</th><th>Type</th><th>Purpose</th><th>Test data</th><th>Expected result</th></tr></thead>
            <tbody>{(w.rows || []).map((r: any, i: number) => <tr key={i}><td>{r.number}</td><td><span className={`hm-type-pill ${r.type}`}>{r.type}</span></td><td>{r.purpose}</td><td>{r.data}</td><td>{r.expected}</td></tr>)}</tbody>
          </table>
          <p className="card-sub">{w.illustrative_note}</p>
        </div>
      )}
      {tool === 'python' && (
        <>
          <div className="hm-code-view">
            <div className="hm-code-head"><strong>Worked Python 3 solution</strong><span className="badge outline">Read-only reference</span></div>
            <div className="hm-codemirror-wrap">
              <CodeMirror
                value={String(w.python?.code || '')}
                height="420px"
                theme={resolved === 'dark' ? 'dark' : 'light'}
                extensions={pyExtensions}
                editable={false}
                readOnly
                basicSetup={{ lineNumbers: true, foldGutter: false, highlightActiveLine: false, autocompletion: false }}
                aria-label="Worked Python solution code"
              />
            </div>
          </div>
          <div className="hm-code-assumptions">
            <strong>Assumptions</strong>
            <ul>{(w.python?.assumptions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}</ul>
            <p className="card-sub">Example trace (fixed demo data — not your run evidence): target {w.python?.illustrative_run?.target}, attempt {w.python?.illustrative_run?.attempt}, correct {w.python?.illustrative_run?.correct}, elapsed {w.python?.illustrative_run?.elapsed}s.</p>
          </div>
          {w.testing_log?.length > 0 && (
            <div className="hm-worked-table">
              <h4>Example iterative testing log (not your evidence)</h4>
              {w.testing_log.map((t: any, i: number) => <div key={i} className="hm-worked-row"><div><span>test</span><p>{t.test}</p></div><div><span>observed</span><p>{t.observed}</p></div><div><span>cause</span><p>{t.cause}</p></div><div><span>change</span><p>{t.change}</p></div><div><span>retest</span><p>{t.retest}</p></div></div>)}
            </div>
          )}
        </>
      )}
      {tool === 'evaluation' && (
        <div className="hm-worked-block">
          <div className="hm-eval-worked-cards">{(w.structure || []).map((s: any, i: number) => <div key={i} className="hm-eval-card"><h4>{s.heading}</h4><p><strong>Evidence:</strong> {s.evidence}</p><p><strong>Judgement:</strong> {s.judgement}</p></div>)}</div>
          <h4>Full worked evaluation</h4>
          <p>{w.text}</p>
          {w.illustrative && <p className="card-sub">Atlas illustration using fixed demo runs — never present it as evidence that you ran tests.</p>}
        </div>
      )}
      {tool === 'pid' && (
        <div className="hm-pid-worked">
          {(w.sections || []).map((s: any, i: number) => (
            <section key={i} className="hm-pid-section">
              <h4>{s.title}</h4>
              <p className="card-sub">{s.template_hint}</p>
              {s.worked?.rows ? <div className="hm-worked-table">{s.worked.rows.map((row: any, ri: number) => <div key={ri} className="hm-worked-row">{Object.entries(row).map(([k, v]) => <div key={k}><span>{k.replace(/_/g, ' ')}</span><p>{String(v)}</p></div>)}</div>)}</div> : null}
              {s.worked?.preserved_items ? <div className="hm-worked-block"><ul>{s.worked.preserved_items.map((b: string, bi: number) => <li key={bi}>{b}</li>)}</ul><p>{s.worked.commentary}</p></div> : null}
              {Object.entries(s.worked || {}).filter(([, v]) => v && typeof v !== 'object').map(([k, v]) => <p key={k}><strong>{k.replace(/_/g, ' ')}:</strong> {String(v)}</p>)}
              {Object.entries(s.worked || {}).filter(([, v]) => v && typeof v === 'object' && !Array.isArray(v)).map(([k, v]) => <div key={k} className="hm-worked-block"><strong>{k.replace(/_/g, ' ')}</strong>{Object.entries(v as any).map(([kk, vv]) => <p key={kk}><strong>{kk.replace(/_/g, ' ')}:</strong> {Array.isArray(vv) ? (vv as any[]).map(x => typeof x === 'object' ? Object.values(x).join(' — ') : String(x)).join(' · ') : String(vv)}</p>)}</div>)}
              <div className="hm-pid-check"><CheckCircle2 size={13} /> {s.check}</div>
            </section>
          ))}
        </div>
      )}
      {tool === 'gantt' && (
        <>
          <div className="hm-worked-block">
            <h4>Reconciled baseline outputs</h4>
            {(w.reconciliation || []).map((line: string, i: number) => <p key={i}>{line}</p>)}
            {w.cost_summary && <div className="hm-cost-summary"><span>Labour <strong>{money(w.cost_summary.labour)}</strong></span><span>Equipment <strong>{money(w.cost_summary.equipment)}</strong></span><span>Forecast <strong>{money(w.cost_summary.total)}</strong></span><span>Budget <strong>{money(w.cost_summary.budget)}</strong></span><span className={w.cost_summary.variance < 0 ? 'over' : 'ok'}>Variance <strong>{money(w.cost_summary.variance)}</strong></span></div>}
          </div>
          <div className="hm-worked-table">
            <h4>Worked task schedule</h4>
            {Object.entries(w.task_by_id || {}).map(([id, t]: any) => <div key={id} className="hm-worked-row"><div><span>task</span><p>{id}</p></div><div><span>dates</span><p>{t.start} → {t.finish}</p></div><div><span>duration</span><p>{t.duration_days} day(s)</p></div><div><span>hours</span><p>{t.work_hours} h</p></div><div><span>cost</span><p>{money(t.cost)}</p></div></div>)}
          </div>
        </>
      )}
      {tool === 'checkpoint' && (
        <>
          <div className="hm-worked-block"><h4>Products / work completed</h4><div className="hm-worked-table">{(w.products || []).map((p: any, i: number) => <div key={i} className="hm-worked-row"><div><span>product</span><p>{p.product}</p></div><div><span>work</span><p>{p.work}</p></div><div><span>status</span><p>{p.status}</p></div></div>)}</div></div>
          <div className="hm-worked-block"><h4>Issues log</h4><div className="hm-worked-table">{(w.issues_log || []).map((it: any, i: number) => <div key={i} className="hm-worked-row"><div><span>date</span><p>{it.date}</p></div><div><span>description</span><p>{it.description}</p></div><div><span>action</span><p>{it.action}</p></div><div><span>status</span><p>{it.status}</p></div></div>)}</div></div>
          <div className="hm-worked-block"><h4>Quality & tolerance</h4>{Object.entries(w.quality || {}).map(([k, v]) => <p key={k}><strong>{k}:</strong> {String(v)}</p>)}</div>
          <div className="hm-worked-block"><h4>Lessons learned</h4><div className="hm-worked-table">{(w.lessons || []).map((l: any, i: number) => <div key={i} className="hm-worked-row"><div><span>lesson</span><p>{l.lesson}</p></div><div><span>cause</span><p>{l.cause}</p></div><div><span>impact</span><p>{l.impact}</p></div><div><span>transfer</span><p>{l.transfer}</p></div></div>)}</div><p className="card-sub">{w.recalculated_note}</p></div>
        </>
      )}
      {tool === 'email' && (
        <>
          <div className="hm-email-card hm-email-worked">
            <div className="hm-email-meta"><span><strong>From:</strong> {w.from}</span><span><strong>To:</strong> {w.to}</span><span><strong>Subject:</strong> {w.subject}</span></div>
            <div className="hm-email-body">{String(w.text || '').split(/\n\s*\n/).map((p, i) => <p key={i}>{p.split('\n').map((ln, j) => <React.Fragment key={j}>{ln}<br /></React.Fragment>)}</p>)}</div>
          </div>
          {w.success_criteria_table?.length > 0 && <div className="hm-worked-block"><h4>Success criteria evidence table</h4><div className="hm-worked-table">{w.success_criteria_table.map((row: any, i: number) => <div key={i} className="hm-worked-row"><div><span>criterion</span><p>{row.criterion}</p></div><div><span>status</span><p>{row.status}</p></div><div><span>evidence</span><p>{row.evidence}</p></div><div><span>next step</span><p>{row.next_step}</p></div></div>)}</div></div>}
        </>
      )}
    </div>
  )
}
