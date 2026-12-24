import React, { useEffect, useState } from 'react'
import { CheckCircle2, FileText, Sparkles } from 'lucide-react'
import { cls } from '../utils'
import { cleanInlineText, WatchStepBar } from './hmUi'
import type { HmActivity, HmLesson, HmMode } from './types'

interface EvalProps { lesson: HmLesson; activity: HmActivity; mode: HmMode; value: any; onChange: (v: any) => void; onCheck?: () => void }

const EVAL_FIELDS = [
  { key: 'requirements', label: 'How well does the program meet the requirements?', prompt: 'Name specific requirements, cite code or real run evidence, then judge how well each is met. Include one limitation or assumption.', starter: 'The program meets [requirement] because [evidence]. However, [limitation] means…' },
  { key: 'quality', label: 'Quality and performance', prompt: 'Judge efficiency, robustness, readability and output quality with technical vocabulary. Refer to real evidence.', starter: 'The [function/loop] is efficient because… It is robust because…' },
  { key: 'conventions', label: 'Coding conventions chosen', prompt: 'Name conventions (naming, comments/docstrings, constants, indentation) and justify why they help a third party maintain the code.', starter: 'I used snake_case names such as… so that… Constants such as MIN_CHARS make…' },
  { key: 'changes', label: 'Changes made during development', prompt: 'Explain a real bug or change: what failed, the cause, what you changed, and the retest evidence. Never invent a run.', starter: 'During testing, test [n] failed because… I changed… Retesting showed…' },
  { key: 'limitations', label: 'Limitations and justified improvements', prompt: 'State a genuine limitation and its effect on the user, then a specific improvement you would make next.', starter: 'A limitation is… This affects the user because… I would improve it by…' },
]

export default function HmEvaluation({ lesson, activity, mode, value, onChange, onCheck }: EvalProps) {
  const isWatch = mode === 'watch'
  const exam = mode === 'exam'
  const worked = activity.worked || {}
  const structure: any[] = worked.structure || []
  const [reveal, setReveal] = useState(1)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState(1)
  const [watchWhy, setWatchWhy] = useState(false)
  const sections = (value && typeof value === 'object' && value.sections) || {}
  const [modeFree, setModeFree] = useState(false)
  const [freeText, setFreeText] = useState(() => (value && typeof value === 'object' && value.text) || '')

  useEffect(() => { setReveal(1); setPlaying(false); setWatchWhy(false) }, [activity.id, lesson.id, structure.length])
  useEffect(() => {
    if (!isWatch || !playing) return
    if (reveal >= structure.length) { setPlaying(false); return }
    const t = window.setTimeout(() => setReveal(r => Math.min(structure.length, r + 1)), Math.max(300, 1400 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, reveal, structure.length, watchSpeed])

  const setSection = (key: string, text: string) => onChange({ ...(value || {}), sections: { ...sections, [key]: text } })

  if (isWatch) {
    const activeItem = structure[Math.max(0, Math.min(structure.length - 1, reveal - 1))]
    const step = activity.steps[Math.min(activity.steps.length - 1, Math.max(0, reveal - 1))] || activity.steps[0]
    return (
      <div className="hm-eval-tool">
        <WatchStepBar
          index={Math.max(0, reveal - 1)}
          total={Math.max(1, structure.length)}
          title={activeItem?.heading || step?.title || 'Evaluation paragraph'}
          cue={activeItem ? `Evidence → Judgement: ${activeItem.evidence}` : step?.goal}
          playing={playing}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setReveal(1); setPlaying(false) }}
          onBack={() => { setPlaying(false); setReveal(r => Math.max(1, r - 1)) }}
          onNext={() => { setPlaying(false); setReveal(r => Math.min(structure.length, r + 1)) }}
          onTogglePlay={() => setPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          whyContent={<p>{cleanInlineText(step?.depth?.standard || step?.why)}</p>}
        />
        <div className="hm-eval-worked">
          {structure.slice(0, reveal).map((s, i) => (
            <section key={i} className={cls('hm-eval-card', i === reveal - 1 && 'active')}>
              <h4>{s.heading}</h4>
              <div className="hm-eval-structure-row"><span>Evidence</span><p>{s.evidence}</p></div>
              <div className="hm-eval-structure-row"><span>Judgement</span><p>{s.judgement}</p></div>
            </section>
          ))}
          {reveal >= structure.length && <div className="hm-worked-block"><h4>Reviewed worked evaluation</h4><p>{worked.text}</p>{worked.illustrative && <p className="card-sub">This worked evaluation is an Atlas illustration using illustrative runs — it is not evidence that you ran tests.</p>}</div>}
        </div>
      </div>
    )
  }

  return (
    <div className="hm-eval-tool">
      <div className="hm-tool-head">
        <div><strong><FileText size={14} /> Evaluation builder</strong><p>Build justified, evidence-based judgements. Each paragraph needs a claim, evidence, a judgement and its effect on the user.</p></div>
        <div className="hm-tool-head-actions">
          <button type="button" className={cls('btn btn-sm', !modeFree ? 'btn-primary' : 'btn-secondary')} onClick={() => setModeFree(false)}>Structured paragraphs</button>
          <button type="button" className={cls('btn btn-sm', modeFree ? 'btn-primary' : 'btn-secondary')} onClick={() => { setModeFree(true); onChange({ ...(value || {}), text: freeText, sections }) }}>Free-form essay</button>
          {onCheck && <button type="button" className="btn btn-primary btn-sm" onClick={onCheck}><CheckCircle2 size={13} /> Check my evaluation</button>}
        </div>
      </div>
      {modeFree ? (
        <div className="hm-eval-free">
          <label><span>Evaluation (aim for 250–450 words with evidence for every judgement)</span><textarea className="input" rows={14} value={freeText} onChange={(e) => { setFreeText(e.target.value); onChange({ ...(value || {}), text: e.target.value, sections }) }} placeholder="Write your evaluation covering requirements, quality/performance, coding conventions, changes and limitations." /></label>
          {!exam && <div className="hm-eval-tips"><strong>Self-review:</strong> highlight each judgement. Can you point to a code line or real run that proves it? If not, add evidence or soften the claim.</div>}
        </div>
      ) : (
        <div className="hm-eval-fields">
          {EVAL_FIELDS.map(f => {
            const text = sections[f.key] || ''
            return (
              <section key={f.key} className="hm-eval-field">
                <label><strong>{f.label}</strong>{!exam && <span>{f.prompt}</span>}</label>
                <textarea className="input" rows={5} value={text} onChange={(e) => setSection(f.key, e.target.value)} placeholder={exam ? 'Write your answer…' : f.starter} />
                <div className="hm-eval-field-foot"><span className="card-sub">{(text.trim().match(/\S+/g) || []).length} words</span><span className="card-sub">Evidence check: point to code or a real run.</span></div>
              </section>
            )
          })}
        </div>
      )}
      {!exam && <div className="hm-eval-tips"><Sparkles size={13} /> <span><strong>Structure:</strong> requirement → evidence → judgement → effect on user → limitation/improvement. Never claim a test passed unless you have real evidence.</span></div>}
    </div>
  )
}
