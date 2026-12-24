import React, { useEffect, useState } from 'react'
import { AlertCircle, ArrowLeft, ArrowRight, BookOpen, Brain, ChevronDown, ChevronRight, Lightbulb, Loader2, Lock, RotateCcw, Send, Sparkles } from 'lucide-react'
import { post } from '../api'
import { usePreferences } from '../preferences'
import { cls } from '../utils'
import { cleanInlineText } from './hmUi'
import type { HmActivity, HmDepth, HmLesson, HmMode, HmStep } from './types'

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  submitted?: boolean
  sessionId?: string
  stepIndex: number
  onStepIndex: (i: number) => void
  attemptText?: string
  offline?: boolean
  onReplay?: () => void
}

const DEPTH_LABELS: Record<HmDepth, string> = { concise: 'Concise', standard: 'Standard', detailed: 'Detailed', extremely_detailed: 'Extremely detailed' }

export default function HmCoach({ lesson, activity, mode, submitted = false, sessionId, stepIndex, onStepIndex, attemptText, offline, onReplay }: Props) {
  const { prefs, saveSection } = usePreferences()
  const steps = activity.steps || []
  const safeIndex = Math.max(0, Math.min(Math.max(0, steps.length - 1), stepIndex))
  const step: HmStep | undefined = steps[safeIndex]
  const depth = (prefs?.holdmyhand?.explanation_depth || 'standard') as HmDepth
  const [hintIdx, setHintIdx] = useState(0)
  const [showPrediction, setShowPrediction] = useState(false)
  const [showErrors, setShowErrors] = useState(false)
  const [showMore, setShowMore] = useState(false)
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [coach, setCoach] = useState<any | null>(null)
  const [coachError, setCoachError] = useState('')

  useEffect(() => { setHintIdx(0); setShowPrediction(false); setShowErrors(false); setShowMore(false); setCoach(null); setCoachError(''); setQuestion('') }, [activity.id, step?.id, mode])

  const examLocked = mode === 'exam' && !submitted

  // Content-level Exam guard: no coaching text, hints, evidence walkthrough or model answer is rendered
  // into the DOM before manual submission, regardless of how this component was reached.
  if (examLocked) {
    return (
      <div className="hm-coach hm-coach-locked" data-exam-locked="true">
        <div className="hm-lock-card">
          <Lock size={22} />
          <h3>Coaching is locked during the Exam attempt</h3>
          <p>Read the question and use the ordinary tools and your own notes. Explanations, hints, worked examples and examiner comparisons unlock after you submit manually.</p>
          <p className="card-sub">The optional timer is reminder-only. It never submits, unlocks help or locks your work.</p>
        </div>
      </div>
    )
  }

  if (!step) return <div className="hm-coach-empty">No coaching steps are available for this activity.</div>

  const offlineAnswer = () => [
    `**${step.title}**`,
    step.depth?.[depth] || step.why,
    `**Evidence** — page ${step.evidence.page}: “${step.evidence.quote}”. ${step.evidence.explanation}`,
    `**Demonstration** — ${step.demonstration.summary}`,
    step.result?.check ? `**Check** — ${step.result.check}` : '',
    `**Why it matters** — ${step.why}`,
    step.prediction?.prompt ? `**Think** — ${step.prediction.prompt}` : '',
  ].filter(Boolean).join('\n\n')

  const askCoach = async (customQuestion?: string) => {
    // Offline guard too: never return reviewed coaching for an unsubmitted Exam attempt.
    if (mode === 'exam' && !submitted) {
      setCoach({ allowed: false, refused: true, answer: 'Coaching is locked until you submit the Exam attempt manually.' })
      return
    }
    const q = (customQuestion ?? question).trim()
    if (!q) return
    setAsking(true); setCoachError(''); setCoach(null)
    if (offline) {
      setCoach({ allowed: true, source: 'reviewed_offline', answer: offlineAnswer(), note: 'Reviewed offline explanation — no network required.' })
      setAsking(false); return
    }
    try {
      const res = await post('/holdmyhand/coach', {
        lesson_id: lesson.id, activity_id: activity.id, step_id: step.id, mode, session_id: sessionId || '',
        question: q, depth, attempt: attemptText || '',
      })
      setCoach(res)
    } catch (e: any) {
      setCoach({ allowed: true, source: 'reviewed_offline', answer: offlineAnswer(), note: `Provider unavailable (${e?.message || 'connection error'}). Your position and edits are preserved; the reviewed explanation is shown.` })
    } finally { setAsking(false) }
  }

  const changeDepth = (d: HmDepth) => { saveSection('holdmyhand', { explanation_depth: d }).catch(() => {}) }
  const hints = step.hints || []

  return (
    <div className="hm-coach">
      <div className="hm-coach-head">
        <div>
          <span className="eyebrow"><Brain size={13} /> Why this step?</span>
          <h3>{step.title}</h3>
        </div>
        <div className="hm-coach-head-actions">
          <label className="hm-depth-select"><span className="sr-only">Explanation depth</span><select className="input input-sm" value={depth} onChange={(e) => changeDepth(e.target.value as HmDepth)} aria-label="Explanation depth">{Object.entries(DEPTH_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          {onReplay && <button type="button" className="btn btn-secondary btn-sm" onClick={onReplay}><RotateCcw size={13} /> Replay</button>}
        </div>
      </div>
      <div className="hm-step-pager">
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => onStepIndex(Math.max(0, safeIndex - 1))} disabled={safeIndex <= 0}><ArrowLeft size={13} /> Previous</button>
        <span>Step {safeIndex + 1} of {steps.length}</span>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => onStepIndex(Math.min(steps.length - 1, safeIndex + 1))} disabled={safeIndex >= steps.length - 1}>Next <ArrowRight size={13} /></button>
      </div>

      <p className="hm-coach-lead">{step.depth?.[depth] || step.why}</p>
      <div className="hm-coach-evidence">
        <span className="hm-evidence-page">p.{step.evidence.page}</span>
        <div>
          <blockquote>“{step.evidence.quote}”</blockquote>
          <p>{step.evidence.explanation}</p>
        </div>
      </div>
      {step.why && <div className="hm-coach-why"><strong>Why it matters:</strong> {step.why}</div>}
      {step.result?.check && <div className="hm-coach-check"><strong>Check it:</strong> {step.result.check}</div>}

      {step.prediction?.prompt && (
        <div className="hm-predict-box">
          <button type="button" className="hm-predict-toggle" onClick={() => setShowPrediction(v => !v)} aria-expanded={showPrediction}>{showPrediction ? <ChevronDown size={14} /> : <ChevronRight size={14} />} Pause and predict: {step.prediction.prompt}</button>
          {showPrediction && <div className="hm-predict-answer"><strong>{step.prediction.answer}</strong><p>{step.prediction.explanation}</p></div>}
        </div>
      )}

      <div className="hm-coach-hints">
        <div className="hm-coach-hints-head">
          <strong><Lightbulb size={14} /> Hints {hints.length ? `(${Math.min(hintIdx, hints.length)}/${hints.length})` : ''}</strong>
          {hintIdx < hints.length && <button type="button" className="btn btn-secondary btn-sm" onClick={() => setHintIdx(i => Math.min(hints.length, i + 1))}>{hintIdx === 0 ? 'Give me a hint' : 'Another hint'}</button>}
        </div>
        {hintIdx > 0 && <ul className="hm-hint-list">{hints.slice(0, hintIdx).map((h, i) => <li key={i}>{h}</li>)}</ul>}
        {!hints.length && <p className="card-sub">No hints for this step.</p>}
      </div>

      <button type="button" className="hm-disclosure" onClick={() => setShowMore(v => !v)} aria-expanded={showMore}>{showMore ? <ChevronDown size={14} /> : <ChevronRight size={14} />} More detail & demonstration</button>
      {showMore && (
        <div className="hm-coach-more">
          <div className="hm-coach-goal"><span className="eyebrow">Goal</span><p>{step.goal}</p></div>
          <div className="hm-coach-grid">
            <div className="hm-coach-card"><span className="eyebrow">Starting point</span><p>{step.starting_point}</p></div>
            <div className="hm-coach-card"><span className="eyebrow">Demonstration</span><p>{step.demonstration.summary}</p></div>
            {step.result?.before && <div className="hm-coach-card"><span className="eyebrow">Before</span><p>{step.result.before}</p></div>}
            {step.result?.after && <div className="hm-coach-card"><span className="eyebrow">After</span><p>{step.result.after}</p></div>}
          </div>
          <div className="hm-coach-errors">
            <button type="button" className="hm-predict-toggle" onClick={() => setShowErrors(v => !v)} aria-expanded={showErrors}>{showErrors ? <ChevronDown size={14} /> : <ChevronRight size={14} />} Common mistakes & repairs ({step.error_recovery?.length || 0})</button>
            {showErrors && <div className="hm-error-list">{step.error_recovery?.map((e, i) => <div key={i} className="hm-error-row"><AlertCircle size={14} /><div><strong>{e.pattern}</strong><p>{e.response}</p><p className="hm-error-fix"><b>Repair:</b> {e.repair}</p></div></div>)}</div>}
          </div>
          <div className="hm-coach-assessment"><BookOpen size={14} /><p><strong>Assessment link:</strong> {step.assessment_link}</p></div>
          <div className="hm-coach-transfer"><Sparkles size={14} /><p><strong>Transfer:</strong> {step.transfer}</p></div>
        </div>
      )}

      <details className="hm-ai-coach">
        <summary><Sparkles size={14} /> Ask the coach <span className="card-sub">{offline ? 'Reviewed offline answer' : 'Reviewed first · optional online'}</span></summary>
        <div className="hm-ai-coach-body">
          <div className="hm-ai-quick">
            <button type="button" className="chip" onClick={() => askCoach('Explain this decision in simpler terms.')}>Explain simply</button>
            <button type="button" className="chip" onClick={() => askCoach('What mistake is most common here and how do I repair it?')}>Common mistake</button>
            <button type="button" className="chip" onClick={() => askCoach('What should I do next in my own answer?')}>What next?</button>
          </div>
          <div className="hm-ai-ask-row">
            <input className="input" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask about this step…" onKeyDown={(e) => { if (e.key === 'Enter') askCoach() }} aria-label="Ask the HoldMyHand coach" />
            <button type="button" className="btn btn-primary btn-sm" onClick={() => askCoach()} disabled={asking || !question.trim()}>{asking ? <Loader2 size={14} className="spin" /> : <Send size={14} />} Ask</button>
          </div>
          <p className="card-sub">Uses only this step, its evidence and your current attempt. Never invents marks or official judgements.</p>
          {coach && (
            <div className={cls('hm-ai-answer', coach.source === 'ai' ? 'ai' : 'offline', coach.refused && 'refused')}>
              <div className="hm-ai-answer-head"><span className="eyebrow">{coach.refused ? 'Study policy' : coach.source === 'ai' ? 'Online coaching' : 'Reviewed offline explanation'}</span>{coach.note && <span className="card-sub">{coach.note}</span>}</div>
              <div className="hm-ai-answer-body">{String(coach.answer || '').split('\n').map((ln: string, i: number) => ln.trim() ? <p key={i}>{cleanInlineText(ln)}</p> : null)}</div>
            </div>
          )}
          {coachError && <div className="hm-callout warn">{coachError}</div>}
        </div>
      </details>
    </div>
  )
}
