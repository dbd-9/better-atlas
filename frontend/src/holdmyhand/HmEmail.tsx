import React, { useEffect, useState } from 'react'
import { CheckCircle2, Mail } from 'lucide-react'
import { cls } from '../utils'
import { cleanInlineText, WatchStepBar } from './hmUi'
import type { HmActivity, HmLesson, HmMode } from './types'

interface Props { lesson: HmLesson; activity: HmActivity; mode: HmMode; value: any; onChange: (v: any) => void; onCheck?: () => void }

const STRUCTURE_BLOCKS = [
  { key: 'opening', label: 'Opening & decision', hint: 'Who are you writing to, what is the outcome and what do you need from them?' },
  { key: 'cost', label: 'Final cost & variance', hint: 'Forecast, budget, over/underspend and justified causes.' },
  { key: 'criteria', label: 'Success criteria & evidence', hint: 'Each criterion, paper-supported evidence and what is not yet measured.' },
  { key: 'lifecycle', label: 'Project management across the lifecycle', hint: 'Initiation, planning, execution, monitoring/control, closure.' },
  { key: 'lessons', label: 'Lessons learned & recommendations', hint: 'Successes and issues, transferable actions, clear next steps.' },
]

export default function HmEmail({ lesson, activity, mode, value, onChange, onCheck }: Props) {
  const isWatch = mode === 'watch'
  const exam = mode === 'exam'
  const worked = activity.worked || {}
  const [reveal, setReveal] = useState(1)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState(1)
  const [watchWhy, setWatchWhy] = useState(false)
  const ans = value && typeof value === 'object' ? value : {}
  const patch = (p: any) => onChange({ ...ans, ...p })
  const facts = lesson.facts
  const email = String(worked.text || '')
  const paragraphs: string[] = email.split(/\n\s*\n/).filter(Boolean)

  useEffect(() => { setReveal(1); setPlaying(false); setWatchWhy(false) }, [activity.id, lesson.id])
  useEffect(() => {
    if (!isWatch || !playing) return
    if (reveal >= paragraphs.length) { setPlaying(false); return }
    const t = window.setTimeout(() => setReveal(r => Math.min(paragraphs.length, r + 1)), Math.max(300, 1200 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, reveal, paragraphs.length, watchSpeed])

  if (isWatch) {
    const step = activity.steps[Math.min(activity.steps.length - 1, Math.max(0, reveal - 1))] || activity.steps[0]
    return (
      <div className="hm-email-tool">
        <WatchStepBar
          index={Math.max(0, reveal - 1)}
          total={Math.max(1, paragraphs.length)}
          title={step?.title || `Paragraph ${reveal}`}
          cue={paragraphs[reveal - 1]?.slice(0, 96)}
          playing={playing}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setReveal(1); setPlaying(false) }}
          onBack={() => { setPlaying(false); setReveal(r => Math.max(1, r - 1)) }}
          onNext={() => { setPlaying(false); setReveal(r => Math.min(paragraphs.length, r + 1)) }}
          onTogglePlay={() => setPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          whyContent={<p>{cleanInlineText(step?.depth?.standard || step?.why)}</p>}
        />
        <div className="hm-email-card hm-email-worked">
          <div className="hm-email-meta"><span><strong>From:</strong> {worked.from}</span><span><strong>To:</strong> {worked.to}</span><span><strong>Subject:</strong> {worked.subject}</span></div>
          <div className="hm-email-body">{paragraphs.slice(0, reveal).map((p, i) => <p key={i} className={cls(i === reveal - 1 && 'active')}>{p.split('\n').map((ln, j) => <React.Fragment key={j}>{ln}<br /></React.Fragment>)}</p>)}</div>
        </div>
        {reveal >= paragraphs.length && worked.success_criteria_table && (
          <section className="hm-worked-block"><h4>Success criteria evidence table</h4><div className="hm-worked-table">{worked.success_criteria_table.map((row: any, i: number) => <div key={i} className="hm-worked-row"><div><span>criterion</span><p>{row.criterion}</p></div><div><span>status</span><p>{row.status}</p></div><div><span>evidence</span><p>{row.evidence}</p></div><div><span>next step</span><p>{row.next_step}</p></div></div>)}</div></section>
        )}
      </div>
    )
  }

  const insertBlock = (label: string, hint: string) => {
    const next = `${ans.body || ''}${ans.body ? '\n\n' : ''}${label.toUpperCase()}\n[${hint}]\n`
    patch({ body: next })
  }

  return (
    <div className="hm-email-tool">
      <div className="hm-tool-head">
        <div><strong><Mail size={14} /> Sponsor email</strong><p>Write to Imran Hussain using the Email.rtf structure. Lead with the outcome and decision, justify the final cost, evaluate criteria and lifecycle, and include transferable lessons.</p></div>
        {onCheck && <button type="button" className="btn btn-primary btn-sm" onClick={onCheck}><CheckCircle2 size={13} /> Check email</button>}
      </div>
      {!exam && <div className="hm-fact-strip">
        <strong>Evidence boundary:</strong>
        <span>The paper reports the system is performing well and improved efficiency/environmental impact. It does not give a measured 40% utility saving — mark that as requiring baseline measurement.</span>
        <span>Forecast from the reconciled cost plan: <strong>£{Number(lesson.activities.find(a => a.tool === 'gantt')?.worked?.cost_summary?.total ?? 0).toLocaleString('en-GB', { minimumFractionDigits: 2 })}</strong> vs budget £{Number(facts.budget || 0).toLocaleString('en-GB')}.</span>
      </div>}
      <div className="hm-email-card">
        <div className="hm-email-fields">
          <label><span>From</span><input className="input input-sm" value={ans.from || ''} onChange={(e) => patch({ from: e.target.value })} placeholder="You, Project Manager, SmartOneDevices Ltd" /></label>
          <label><span>To</span><input className="input input-sm" value={ans.to || ''} onChange={(e) => patch({ to: e.target.value })} placeholder="Imran Hussain, Council Leader" /></label>
          <label className="hm-span-2"><span>Subject</span><input className="input input-sm" value={ans.subject || ''} onChange={(e) => patch({ subject: e.target.value })} placeholder="Decision-focused subject line" /></label>
        </div>
        {!exam && <div className="hm-email-helper"><span className="eyebrow">Structure helper — inserts headings only</span><div>{STRUCTURE_BLOCKS.map(b => <button key={b.key} type="button" className="chip" onClick={() => insertBlock(b.label, b.hint)} title={b.hint}>+ {b.label}</button>)}</div></div>}
        <label className="hm-email-body-label"><span>Email body</span><textarea className="input" rows={18} value={ans.body || ''} onChange={(e) => patch({ body: e.target.value })} placeholder={exam ? 'Write your email to Imran Hussain.' : `Dear Imran,\n\n[Lead with the outcome and decision needed]\n\n1. Final cost\n...\n\n2. Performance against success criteria\n...\n\n3. Project management across the lifecycle\n...\n\n4. Lessons learned\n...\n\n5. Recommended next steps\n...\n\nKind regards,\nYou`} /></label>
        {!exam && <div className="hm-eval-tips"><strong>Check before submitting:</strong> Is the final cost and variance explicit? Is each success criterion evidence-based? Are all lifecycle stages evaluated? Do lessons include successes and issues? Is every recommendation justified?</div>}
      </div>
    </div>
  )
}
