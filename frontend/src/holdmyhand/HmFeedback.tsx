import React from 'react'
import { AlertTriangle, ArrowLeft, ArrowRight, BookOpen, CheckCircle2, ChevronDown, Info, Lock, RefreshCw, ShieldAlert, Sparkles, XCircle } from 'lucide-react'
import { cls } from '../utils'
import type { HmActivity, HmEvaluation, HmLesson, HmMode, HmSubmissionResult } from './types'

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  submitted: boolean
  evaluation: HmEvaluation | null
  submissionResult: HmSubmissionResult | null
  checking?: boolean
  submitting?: boolean
  onCheck?: () => void
  onSubmit?: () => void
  onStartTransfer?: (lessonId: string) => void
  onOpenWorked?: () => void
  onBackToWork?: () => void
  onStartNewAttempt?: () => void
  currentAnswer?: any
}

function StatusIcon({ status }: { status: string }) {
  if (status === 'pass') return <CheckCircle2 size={15} className="hm-st-pass" />
  if (status === 'partial') return <AlertTriangle size={15} className="hm-st-partial" />
  if (status === 'missing') return <XCircle size={15} className="hm-st-missing" />
  return <Info size={15} className="hm-st-info" />
}

function SummaryOfAnswer({ tool, answer }: { tool: string; answer: any }) {
  if (!answer) return <p className="card-sub">No answer was saved for this activity.</p>
  if (tool === 'flowchart') {
    const nodes = answer.flowchart?.nodes || answer.nodes || []
    const edges = answer.flowchart?.edges || answer.edges || []
    if (!nodes.length) return <p className="card-sub">Empty flowchart.</p>
    return (
      <div className="hm-compare-flow">
        <p><strong>{nodes.length} shapes, {edges.length} connections</strong></p>
        <ul>{nodes.slice(0, 12).map((n: any) => <li key={n.id}><span className={`hm-shape-dot ${n.type}`} />{n.label}</li>)}</ul>
        {nodes.length > 12 && <p className="card-sub">…and {nodes.length - 12} more shapes.</p>}
        <p className="card-sub">Branches: {edges.filter((e: any) => e.label).map((e: any) => e.label).slice(0, 8).join(', ') || 'none labelled'}</p>
      </div>
    )
  }
  if (tool === 'pseudocode') {
    const text = typeof answer === 'string' ? answer : answer.pseudocode || ''
    return <pre className="hm-compare-code">{text || '(empty)'}</pre>
  }
  if (tool === 'python') {
    const code = answer.code || answer.python || ''
    return <pre className="hm-compare-code">{code || '(empty)'}</pre>
  }
  if (tool === 'testplan') {
    const rows = answer.rows || []
    return rows.length ? <div className="hm-table-scroll"><table className="hm-compare-table"><thead><tr><th>#</th><th>Type</th><th>Purpose</th><th>Expected</th><th>Actual</th></tr></thead><tbody>{rows.map((r: any, i: number) => <tr key={i}><td>{i + 1}</td><td>{r.type}</td><td>{r.purpose}</td><td>{r.expected}</td><td>{r.actual || '—'}</td></tr>)}</tbody></table></div> : <p className="card-sub">No test rows saved.</p>
  }
  if (tool === 'gantt') {
    const project = answer.project || answer
    const tasks = project.tasks || []
    return <div><p><strong>{project.name}</strong> · {tasks.length} tasks · budget £{Number(project.budget || 0).toLocaleString('en-GB')}</p><ul className="hm-compare-list">{tasks.slice(0, 8).map((t: any) => <li key={t.id}>{t.name} — {t.duration_days || t.work_hours} {t.work_hours ? 'h' : 'days'}</li>)}</ul><p className="card-sub">Open the Gantt workspace to inspect the full submitted project.</p></div>
  }
  if (tool === 'pid') {
    const sections = answer.sections || answer
    return <div className="hm-compare-sections">{Object.entries(sections).map(([k, v]) => v && (typeof v !== 'object' || Object.keys(v).length) ? <div key={k}><strong>{k.replace(/_/g, ' ')}</strong><p>{typeof v === 'string' ? v : JSON.stringify(v)}</p></div> : null)}</div>
  }
  if (tool === 'checkpoint') {
    return <div className="hm-compare-sections">{answer.products && <div><strong>Products</strong><p>{answer.products.map((p: any) => `${p.product}: ${p.work} (${p.status})`).join(' · ')}</p></div>}{answer.issues_log && <div><strong>Issues</strong><p>{answer.issues_log.map((p: any) => `${p.description} → ${p.action}`).join(' · ')}</p></div>}{answer.lessons && <div><strong>Lessons</strong><p>{answer.lessons.map((l: any) => `${l.lesson}: ${l.transfer}`).join(' · ')}</p></div>}</div>
  }
  if (tool === 'email') {
    return <div className="hm-compare-sections"><div><strong>To</strong><p>{answer.to || '—'}</p></div><div><strong>Subject</strong><p>{answer.subject || '—'}</p></div><div><strong>Body</strong><p style={{ whiteSpace: 'pre-wrap' }}>{answer.body || answer.text || '—'}</p></div></div>
  }
  return <pre className="hm-compare-code">{typeof answer === 'string' ? answer : JSON.stringify(answer, null, 2)}</pre>
}

function WorkedSummary({ activity }: { activity: HmActivity }) {
  const w = activity.worked || {}
  const tool = activity.tool
  if (tool === 'flowchart') {
    const nodes = w.flowchart?.nodes || []
    return <div className="hm-compare-flow"><p><strong>{nodes.length} shapes, {w.flowchart?.edges?.length || 0} connections</strong></p><ul>{nodes.slice(0, 14).map((n: any) => <li key={n.id}><span className={`hm-shape-dot ${n.type}`} />{n.label}</li>)}</ul><p className="card-sub">{w.explanation}</p></div>
  }
  if (tool === 'pseudocode') return <pre className="hm-compare-code">{(w.pseudocode || []).map((l: any) => '  '.repeat(l.indent) + l.text).join('\n')}</pre>
  if (tool === 'python') return <pre className="hm-compare-code">{w.python?.code || ''}</pre>
  if (tool === 'testplan') return <div className="hm-table-scroll"><table className="hm-compare-table"><thead><tr><th>#</th><th>Type</th><th>Purpose</th><th>Expected</th></tr></thead><tbody>{(w.rows || []).map((r: any, i: number) => <tr key={i}><td>{r.number}</td><td>{r.type}</td><td>{r.purpose}</td><td>{r.expected}</td></tr>)}</tbody></table></div>
  if (tool === 'gantt') return <div><p><strong>Reconciled baseline</strong></p><ul className="hm-compare-list">{(w.reconciliation || []).map((line: string, i: number) => <li key={i}>{line}</li>)}</ul></div>
  if (tool === 'pid') return <div className="hm-compare-sections">{(w.sections || []).map((s: any) => <div key={s.id}><strong>{s.title}</strong><p>{s.worked?.commentary || s.worked?.aims || (s.worked?.rows ? s.worked.rows.map((r: any) => Object.values(r).join(' — ')).join(' · ') : '')}</p></div>)}</div>
  if (tool === 'checkpoint') return <div className="hm-compare-sections"><div><strong>Issues log</strong><p>{(w.issues_log || []).map((it: any) => `${it.description} → ${it.action}`).join(' · ')}</p></div><div><strong>Lessons</strong><p>{(w.lessons || []).map((l: any) => `${l.lesson}: ${l.transfer}`).join(' · ')}</p></div></div>
  if (tool === 'email') return <div className="hm-compare-sections"><div><strong>Subject</strong><p>{w.subject}</p></div><div><strong>Body</strong><p style={{ whiteSpace: 'pre-wrap' }}>{w.text}</p></div></div>
  if (w.text) return <p style={{ whiteSpace: 'pre-wrap' }}>{w.text}</p>
  return <p className="card-sub">See the worked panel for the reviewed solution.</p>
}

export default function HmFeedback({ lesson, activity, mode, submitted, evaluation, submissionResult, checking, submitting, onCheck, onSubmit, onStartTransfer, onOpenWorked, onBackToWork, onStartNewAttempt, currentAnswer }: Props) {
  const examLocked = mode === 'exam' && !submitted
  const activeEval = evaluation || (submissionResult ? submissionResult.activities.find(a => a.activity_id === activity.id) || submissionResult.activities[0] : null)
  const estimate = activeEval?.estimate || (submissionResult && submissionResult.scope === 'focused' ? submissionResult.overall_estimate : null)
  const mastery = submissionResult?.mastery
  const savedAnswers = (submissionResult as any)?.state?.answers || {}
  // Online submit responses do not echo the full state; fall back to the loaded session's answer.
  const submittedAnswer = savedAnswers[activity.id] ?? currentAnswer
  const checks = activeEval?.checks || []
  const firstIssue = activeEval?.first_error || checks.find(c => c.status === 'missing') || checks.find(c => c.status === 'partial')
  const passedCount = checks.filter(c => c.status === 'pass').length

  if (examLocked) {
    return (
      <div className="hm-feedback hm-feedback-locked" data-exam-locked="true">
        <Lock size={26} />
        <h3>Feedback is locked during the Exam attempt</h3>
        <p>Coaching, hints, checks, worked solutions and mark estimates are withheld until you submit manually. Your work saves automatically and the optional timer never submits for you.</p>
      </div>
    )
  }

  if (mode === 'watch') {
    return (
      <div className="hm-feedback hm-feedback-watch">
        <BookOpen size={26} />
        <h3>Watch mode is for learning, not assessment</h3>
        <p>Watching never records an attempt, mark, streak or mastery. Switch to Guided or Exam when you want to build your own answer.</p>
      </div>
    )
  }

  const priorityTitle = firstIssue ? (firstIssue.label || 'First improvement') : activeEval ? 'This looks complete' : 'Keep building your answer'
  const priorityDetail = firstIssue ? (firstIssue.detail || 'Revisit this part of your answer.') : activeEval ? 'All checks for this activity passed. Compare your answer with the worked version to see how it could be presented even more clearly.' : 'Return to the workspace and build your answer. Check your work whenever you are ready.'

  return (
    <div className="hm-review">
      <div className="hm-review-head">
        <div>
          <span className="eyebrow">{submitted ? 'Review · submitted attempt' : 'Review · instant check'} {submissionResult?.scope === 'focused' ? '· focused' : ''}</span>
          <h2>{activity.title}</h2>
          {activeEval && <p className="hm-review-summary">{passedCount} of {checks.length} checks passed · {submitted ? 'submitted attempt' : 'instant check — not recorded as an attempt yet'}</p>}
          {!activeEval && submissionResult && <p className="hm-review-summary">{submissionResult.summary.headline} · {submissionResult.summary.passed} passed · {submissionResult.summary.partial} partial · {submissionResult.summary.missing} to fix</p>}
        </div>
        <div className="hm-review-actions">
          {onBackToWork && <button type="button" className="btn btn-primary" onClick={onBackToWork}><ArrowLeft size={15} /> Back to work</button>}
          {!submitted && onSubmit && <button type="button" className="btn btn-secondary" onClick={onSubmit} disabled={submitting}>{submitting ? <RefreshCw size={15} className="spin" /> : <CheckCircle2 size={15} />} Submit for review</button>}
          {!submitted && onCheck && <button type="button" className="btn btn-secondary btn-sm" onClick={onCheck} disabled={checking}>{checking ? <RefreshCw size={14} className="spin" /> : <RefreshCw size={14} />} Check again</button>}
        </div>
      </div>

      <section className="hm-review-priority" aria-label="Most useful next step">
        <span className="eyebrow">Most useful next step</span>
        <h3>{priorityTitle}</h3>
        <p>{priorityDetail}</p>
        {activeEval?.next_steps?.[0] && activeEval.next_steps[0] !== priorityDetail && <p className="hm-review-next-first">{activeEval.next_steps[0]}</p>}
        {estimate?.note && <p className="hm-review-fine"><Info size={12} /> {estimate.note}</p>}
      </section>

      {checks.length > 0 && (
        <details className="hm-review-section">
          <summary><span><CheckCircle2 size={16} /> All checks <small>{passedCount} of {checks.length} passed</small></span><ChevronDown size={16} /></summary>
          <div className="hm-check-list">
            {checks.map(c => (
              <div key={c.id} className={cls('hm-check-row', c.status)}>
                <StatusIcon status={c.status} />
                <div><strong>{c.label}</strong>{c.detail && <p>{c.detail}</p>}</div>
                <span className="hm-check-status">{c.status === 'pass' ? 'Passed' : c.status === 'partial' ? 'Partly right' : c.status === 'missing' ? 'Fix this' : 'Info'}</span>
              </div>
            ))}
          </div>
        </details>
      )}

      {(activeEval?.next_steps?.length || 0) > 0 && (
        <details className="hm-review-section">
          <summary><span><Sparkles size={16} /> Next steps <small>{activeEval!.next_steps!.length} suggestion{activeEval!.next_steps!.length === 1 ? '' : 's'}</small></span><ChevronDown size={16} /></summary>
          <ol className="hm-review-steps">{(activeEval!.next_steps || []).map((s: string, i: number) => <li key={i}>{s}</li>)}</ol>
        </details>
      )}

      <details className="hm-review-section">
        <summary><span><RefreshCw size={16} /> Compare with the worked answer <small>side by side</small></span><ChevronDown size={16} /></summary>
        {!submitted && mode === 'guided' && <p className="hm-review-note">The reviewed answer is a learning aid. Copying it into your draft is recorded as assisted; mastery needs a fresh independent scenario.</p>}
        {onOpenWorked && <div className="hm-review-section-action"><button type="button" className="btn btn-secondary btn-sm" onClick={onOpenWorked}><BookOpen size={14} /> Open full worked solution</button></div>}
        <div className="hm-compare-grid">
          <div><h4>Your answer</h4><SummaryOfAnswer tool={activity.tool} answer={submitted ? submittedAnswer : currentAnswer} /></div>
          <div><h4>Reviewed worked answer</h4><WorkedSummary activity={activity} /></div>
        </div>
        {submissionResult && submissionResult.scope === 'full' && (
          <div className="hm-compare-all"><strong>All activities in this submission</strong>{submissionResult.activities.map(a => <div key={a.activity_id} className="hm-compare-act-row"><span>{a.title}</span><span>{a.passed}/{a.total_checks} checks · {a.status === 'complete' ? 'complete' : 'needs work'}</span></div>)}</div>
        )}
      </details>

      <details className="hm-review-section">
        <summary><span><ShieldAlert size={16} /> Examiner guidance & mark bands <small>{activity.mark_bands?.length ? 'published descriptors' : 'unassessed'}</small></span><ChevronDown size={16} /></summary>
        {activity.mark_bands?.length > 0 ? (
          <div className="hm-band-table">
            <p className="card-sub">Descriptors from the matched mark scheme. Atlas never converts practice checks into an official mark.</p>
            {activity.mark_bands.map((b, i) => <div key={i} className="hm-band-row"><div><strong>{b.band}</strong><span>{b.marks}</span></div><p>{b.descriptor}</p></div>)}
          </div>
        ) : <div className="hm-unassessed-note"><Info size={14} /><span>{activity.assessment_note || 'No matched mark scheme is available for this activity. Verified feedback is shown; no band or submark estimate is invented.'}</span></div>}
        {activity.examiner_evidence?.length > 0 && (
          <div className="hm-examiner-list">
            <h4>Examiner evidence & commentary</h4>
            {activity.examiner_evidence.map((e, i) => (
              <div key={i} className={cls('hm-examiner-card', e.cross_series && 'cross')}>
                <div className="hm-examiner-head"><strong>{e.label}</strong>{e.cross_series && <span className="badge orange">Cross-series advice</span>}</div>
                <span className="card-sub">{e.source}</span>
                <p>{e.finding}</p>
                {e.lesson && <p className="hm-examiner-lesson"><strong>Lesson:</strong> {e.lesson}</p>}
              </div>
            ))}
          </div>
        )}
        {activity.common_mistakes?.length > 0 && (
          <div className="hm-mistakes-list">
            <h4>Common mistakes & corrections</h4>
            {activity.common_mistakes.map((m, i) => <div key={i} className="hm-mistake-row"><div><strong>{m.mistake}</strong><p>{m.why}</p></div><div><span>Correction</span><p>{m.fix}</p></div></div>)}
          </div>
        )}
        {lesson.source_kind === 'original' && lesson.unit_id === 'unit3' && <div className="hm-unassessed-note"><Info size={14} /><span>{lesson.facts.evidence_status_note}</span></div>}
        {lesson.source_kind === 'generated' && <div className="hm-unassessed-note"><Info size={14} /><span>Generated practice booklet: no official examiner report or matched mark scheme applies.</span></div>}
      </details>

      {(submissionResult || mastery) && (
        <details className="hm-review-section">
          <summary><span><ClipboardCheckIcon /> Attempt summary & mastery <small>{submissionResult?.summary.headline || 'not submitted'}</small></span><ChevronDown size={16} /></summary>
          {submissionResult?.overall_estimate?.available && (
            <div className="hm-estimate-box"><span className="eyebrow">Atlas practice estimate — not an official mark</span><strong>{submissionResult.overall_estimate.label}</strong><p>{submissionResult.overall_estimate.note}</p></div>
          )}
          {!submissionResult?.overall_estimate?.available && submissionResult?.overall_estimate?.note && <div className="hm-unassessed-note"><Info size={14} /><span>{submissionResult.overall_estimate.note}</span></div>}
          {mastery && (
            <div className={cls('hm-mastery-box', mastery.independent ? 'independent' : mastery.assisted ? 'assisted' : 'attempted')}>
              <span className="eyebrow">Mastery status</span>
              <strong>{mastery.label}</strong>
              <p>{mastery.note}</p>
              {mastery.transfer_required && mastery.transfer_lesson_id && onStartTransfer && <button type="button" className="btn btn-primary btn-sm" onClick={() => onStartTransfer(mastery.transfer_lesson_id)}><Sparkles size={14} /> Try a changed scenario independently <ArrowRight size={14} /></button>}
            </div>
          )}
          <p className="hm-official-note"><ShieldAlert size={13} /> {submissionResult?.official_marks?.note || 'Atlas never changes recorded grades or official marks.'}</p>
          {submitted && onStartNewAttempt && <div className="hm-review-section-action"><button type="button" className="btn btn-secondary btn-sm" onClick={onStartNewAttempt}><RefreshCw size={14} /> Start a new / correction attempt</button></div>}
        </details>
      )}
    </div>
  )
}

function ClipboardCheckIcon() {
  return <CheckCircle2 size={16} />
}
