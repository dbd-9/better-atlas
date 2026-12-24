import React, { useEffect, useState } from 'react'
import { CheckCircle2, ClipboardCheck, Plus, Trash2 } from 'lucide-react'
import { cls } from '../utils'
import { cleanInlineText, WatchStepBar } from './hmUi'
import type { HmActivity, HmLesson, HmMode } from './types'

interface Props { lesson: HmLesson; activity: HmActivity; mode: HmMode; value: any; onChange: (v: any) => void; onCheck?: () => void }

export default function HmCheckpoint({ lesson, activity, mode, value, onChange, onCheck }: Props) {
  const isWatch = mode === 'watch'
  const exam = mode === 'exam'
  const worked = activity.worked || {}
  const facts = lesson.facts
  const issues = facts.part_b_issues || {}
  const [reveal, setReveal] = useState(1)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState(1)
  const [watchWhy, setWatchWhy] = useState(false)
  const ans = value && typeof value === 'object' ? value : {}
  const patch = (p: any) => onChange({ ...ans, ...p })

  useEffect(() => { setReveal(1); setPlaying(false); setWatchWhy(false) }, [activity.id, lesson.id])
  useEffect(() => {
    if (!isWatch || !playing) return
    if (reveal >= 4) { setPlaying(false); return }
    const t = window.setTimeout(() => setReveal(r => Math.min(4, r + 1)), Math.max(300, 1400 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, reveal, watchSpeed])

  if (isWatch) {
    const titles = ['Products completed', 'Issues log', 'Quality & tolerance status', 'Lessons learned']
    const cues = [
      'Summarise what is finished from Part A before discussing delays.',
      'Record the cabling delay, absence and security issue with facts and actions.',
      'State time and cost tolerance status clearly without inventing a new date.',
      'Write cause → impact → transferable action for future projects.',
    ]
    const step = activity.steps[Math.min(activity.steps.length - 1, Math.max(0, reveal - 1))] || activity.steps[0]
    return (
      <div className="hm-checkpoint-tool">
        <WatchStepBar
          index={Math.max(0, reveal - 1)}
          total={4}
          title={titles[reveal - 1] || step?.title || 'Checkpoint section'}
          cue={cues[reveal - 1]}
          playing={playing}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setReveal(1); setPlaying(false) }}
          onBack={() => { setPlaying(false); setReveal(r => Math.max(1, r - 1)) }}
          onNext={() => { setPlaying(false); setReveal(r => Math.min(4, r + 1)) }}
          onTogglePlay={() => setPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          whyContent={<p>{cleanInlineText(step?.depth?.standard || step?.why)}</p>}
        />
        <div className="hm-checkpoint-worked">
          {reveal >= 1 && <section className="hm-worked-block"><h4>Products / work completed</h4><div className="hm-worked-table">{worked.products?.map((p: any, i: number) => <div key={i} className="hm-worked-row"><div><span>product</span><p>{p.product}</p></div><div><span>work</span><p>{p.work}</p></div><div><span>status</span><p>{p.status}</p></div></div>)}</div></section>}
          {reveal >= 2 && <section className="hm-worked-block"><h4>Issues log</h4><div className="hm-worked-table">{worked.issues_log?.map((it: any, i: number) => <div key={i} className="hm-worked-row"><div><span>date</span><p>{it.date}</p></div><div><span>description</span><p>{it.description}</p></div><div><span>action</span><p>{it.action}</p></div><div><span>status</span><p>{it.status}</p></div></div>)}</div></section>}
          {reveal >= 3 && <section className="hm-worked-block"><h4>Quality & tolerance status</h4>{Object.entries(worked.quality || {}).map(([k, v]) => <p key={k}><strong>{k}:</strong> {String(v)}</p>)}</section>}
          {reveal >= 4 && <section className="hm-worked-block"><h4>Lessons learned</h4><div className="hm-worked-table">{worked.lessons?.map((l: any, i: number) => <div key={i} className="hm-worked-row"><div><span>lesson</span><p>{l.lesson}</p></div><div><span>cause</span><p>{l.cause}</p></div><div><span>impact</span><p>{l.impact}</p></div><div><span>transfer</span><p>{l.transfer}</p></div></div>)}</div><p className="card-sub">{worked.recalculated_note}</p></section>}
        </div>
      </div>
    )
  }

  const setList = (key: string, rows: any[]) => patch({ [key]: rows })
  const products = ans.products?.length ? ans.products : [{ product: '', work: '', status: '' }]
  const issuesRows = ans.issues_log?.length ? ans.issues_log : [{ date: '', raised_by: '', description: '', action: '', status: '' }]
  const lessonsRows = ans.lessons?.length ? ans.lessons : [{ lesson: '', cause: '', impact: '', transfer: '' }]

  return (
    <div className="hm-checkpoint-tool">
      <div className="hm-tool-head">
        <div><strong><ClipboardCheck size={14} /> Project checkpoint report</strong><p>Summarise work completed, log the Part B issues with facts and actions, report quality/tolerance status and write transferable lessons. Do not write a final evaluation here.</p></div>
        {onCheck && <button type="button" className="btn btn-primary btn-sm" onClick={onCheck}><CheckCircle2 size={13} /> Check report</button>}
      </div>
      <div className="hm-fact-strip">
        <strong>Part B facts (reference):</strong>
        <span>Cabling delivery delayed by {issues.cabling_delay_days} days.</span>
        <span>{issues.absence}.</span>
        <span>{issues.security_issue}</span>
        {!exam && <em>Roles: Kia Hails is the Senior Software Engineer; Sophia Hurrell is the Senior Network Engineer. Do not add delays together or invent a precise new finish date.</em>}
      </div>
      <section className="hm-pid-section">
        <h4>Products / work completed</h4>
        <div className="hm-table-scroll"><table className="hm-pid-edit-table"><thead><tr><th>Product</th><th>Work undertaken</th><th>Status / date complete</th><th /></tr></thead><tbody>
          {products.map((p: any, i: number) => <tr key={i}><td><input className="input input-sm" value={p.product || ''} onChange={(e) => setList('products', products.map((x: any, j: number) => j === i ? { ...x, product: e.target.value } : x))} /></td><td><textarea className="input input-sm" rows={2} value={p.work || ''} onChange={(e) => setList('products', products.map((x: any, j: number) => j === i ? { ...x, work: e.target.value } : x))} /></td><td><input className="input input-sm" value={p.status || ''} onChange={(e) => setList('products', products.map((x: any, j: number) => j === i ? { ...x, status: e.target.value } : x))} /></td><td><button type="button" className="icon-btn" onClick={() => setList('products', products.filter((_: any, j: number) => j !== i))} disabled={products.length <= 1}><Trash2 size={13} /></button></td></tr>)}
        </tbody></table></div>
        <button type="button" className="btn btn-secondary btn-sm hm-add-row" onClick={() => setList('products', [...products, { product: '', work: '', status: '' }])}><Plus size={13} /> Add product</button>
      </section>
      <section className="hm-pid-section">
        <h4>Issues log</h4>
        <div className="hm-table-scroll"><table className="hm-pid-edit-table"><thead><tr><th>Date raised</th><th>Raised by</th><th>Description</th><th>Action taken</th><th>Status / date closed</th><th /></tr></thead><tbody>
          {issuesRows.map((p: any, i: number) => <tr key={i}>
            <td><input className="input input-sm" value={p.date || ''} onChange={(e) => setList('issues_log', issuesRows.map((x: any, j: number) => j === i ? { ...x, date: e.target.value } : x))} /></td>
            <td><input className="input input-sm" value={p.raised_by || ''} onChange={(e) => setList('issues_log', issuesRows.map((x: any, j: number) => j === i ? { ...x, raised_by: e.target.value } : x))} /></td>
            <td><textarea className="input input-sm" rows={2} value={p.description || ''} onChange={(e) => setList('issues_log', issuesRows.map((x: any, j: number) => j === i ? { ...x, description: e.target.value } : x))} /></td>
            <td><textarea className="input input-sm" rows={2} value={p.action || ''} onChange={(e) => setList('issues_log', issuesRows.map((x: any, j: number) => j === i ? { ...x, action: e.target.value } : x))} /></td>
            <td><input className="input input-sm" value={p.status || ''} onChange={(e) => setList('issues_log', issuesRows.map((x: any, j: number) => j === i ? { ...x, status: e.target.value } : x))} /></td>
            <td><button type="button" className="icon-btn" onClick={() => setList('issues_log', issuesRows.filter((_: any, j: number) => j !== i))} disabled={issuesRows.length <= 1}><Trash2 size={13} /></button></td>
          </tr>)}
        </tbody></table></div>
        <button type="button" className="btn btn-secondary btn-sm hm-add-row" onClick={() => setList('issues_log', [...issuesRows, { date: '', raised_by: '', description: '', action: '', status: '' }])}><Plus size={13} /> Add issue</button>
      </section>
      <section className="hm-pid-section">
        <h4>Quality management & tolerance status</h4>
        <div className="hm-form-grid">
          <label><span>Time tolerance status</span><textarea className="input input-sm" rows={2} value={ans.quality?.time || ''} onChange={(e) => patch({ quality: { ...(ans.quality || {}), time: e.target.value } })} placeholder="On target / variance and assumptions; do not invent a precise finish date" /></label>
          <label><span>Cost tolerance status</span><textarea className="input input-sm" rows={2} value={ans.quality?.cost || ''} onChange={(e) => patch({ quality: { ...(ans.quality || {}), cost: e.target.value } })} placeholder="Forecast vs budget and variance" /></label>
          <label className="hm-span-2"><span>Quality activities / acceptance evidence</span><textarea className="input input-sm" rows={3} value={ans.quality?.quality || ''} onChange={(e) => patch({ quality: { ...(ans.quality || {}), quality: e.target.value } })} placeholder="Reviews, testing, fault repairs, regression and sign-off" /></label>
        </div>
      </section>
      <section className="hm-pid-section">
        <h4>Lessons learned (transferable)</h4>
        <p className="card-sub">Write cause → impact → what future projects should do differently. Include the cabling delay, engineer absence, security incident and overlapping delays.</p>
        <div className="hm-table-scroll"><table className="hm-pid-edit-table"><thead><tr><th>Lesson</th><th>Cause</th><th>Impact</th><th>Transfer to future projects</th><th /></tr></thead><tbody>
          {lessonsRows.map((p: any, i: number) => <tr key={i}>
            <td><input className="input input-sm" value={p.lesson || ''} onChange={(e) => setList('lessons', lessonsRows.map((x: any, j: number) => j === i ? { ...x, lesson: e.target.value } : x))} /></td>
            <td><textarea className="input input-sm" rows={2} value={p.cause || ''} onChange={(e) => setList('lessons', lessonsRows.map((x: any, j: number) => j === i ? { ...x, cause: e.target.value } : x))} /></td>
            <td><textarea className="input input-sm" rows={2} value={p.impact || ''} onChange={(e) => setList('lessons', lessonsRows.map((x: any, j: number) => j === i ? { ...x, impact: e.target.value } : x))} /></td>
            <td><textarea className="input input-sm" rows={2} value={p.transfer || ''} onChange={(e) => setList('lessons', lessonsRows.map((x: any, j: number) => j === i ? { ...x, transfer: e.target.value } : x))} /></td>
            <td><button type="button" className="icon-btn" onClick={() => setList('lessons', lessonsRows.filter((_: any, j: number) => j !== i))} disabled={lessonsRows.length <= 1}><Trash2 size={13} /></button></td>
          </tr>)}
        </tbody></table></div>
        <button type="button" className="btn btn-secondary btn-sm hm-add-row" onClick={() => setList('lessons', [...lessonsRows, { lesson: '', cause: '', impact: '', transfer: '' }])}><Plus size={13} /> Add lesson</button>
      </section>
    </div>
  )
}
