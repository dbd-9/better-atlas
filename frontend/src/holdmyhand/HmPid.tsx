import React, { useEffect, useMemo, useState } from 'react'
import { CheckCircle2, ClipboardList, Plus, Trash2 } from 'lucide-react'
import { cls } from '../utils'
import { cleanInlineText, WatchStepBar } from './hmUi'
import type { HmActivity, HmLesson, HmMode } from './types'

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  value: any
  onChange: (value: any) => void
  onCheck?: () => void
}

function RowTable({ columns, rows, onChange, addLabel, minRows = 1 }: { columns: { key: string; label: string; placeholder?: string; wide?: boolean }[]; rows: any[]; onChange: (rows: any[]) => void; addLabel: string; minRows?: number }) {
  const list = rows?.length ? rows : Array.from({ length: minRows }, () => ({}))
  const update = (i: number, key: string, v: string) => onChange(list.map((r, idx) => idx === i ? { ...r, [key]: v } : r))
  const add = () => onChange([...list, {}])
  const remove = (i: number) => onChange(list.filter((_, idx) => idx !== i))
  return (
    <div className="hm-pid-table">
      <div className="hm-table-scroll">
        <table className="hm-pid-edit-table">
          <thead><tr>{columns.map(c => <th key={c.key}>{c.label}</th>)}<th /></tr></thead>
          <tbody>
            {list.map((row, i) => (
              <tr key={i}>
                {columns.map(c => <td key={c.key}><textarea className="input input-sm" rows={c.wide ? 3 : 2} value={row?.[c.key] || ''} placeholder={c.placeholder} onChange={(e) => update(i, c.key, e.target.value)} aria-label={`${c.label} row ${i + 1}`} /></td>)}
                <td><button type="button" className="icon-btn" onClick={() => remove(i)} disabled={list.length <= 1} aria-label={`Delete row ${i + 1}`}><Trash2 size={13} /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button type="button" className="btn btn-secondary btn-sm hm-add-row" onClick={add}><Plus size={13} /> {addLabel}</button>
    </div>
  )
}

function WorkedSection({ section }: { section: any }) {
  const w = section.worked || {}
  if (w.rows) return (
    <div className="hm-worked-table">
      {w.rows.map((row: any, i: number) => (
        <div key={i} className="hm-worked-row">
          {Object.entries(row).map(([k, v]) => <div key={k}><span>{k.replace(/_/g, ' ')}</span><p>{String(v)}</p></div>)}
        </div>
      ))}
    </div>
  )
  if (w.preserved_items) return (
    <div className="hm-worked-block">
      <ul>{w.preserved_items.map((b: string, i: number) => <li key={i}>{b}</li>)}</ul>
      <p>{w.commentary}</p>
    </div>
  )
  return (
    <div className="hm-worked-block">
      {Object.entries(w).filter(([, v]) => v && typeof v !== 'object').map(([k, v]) => <p key={k}><strong>{k.replace(/_/g, ' ')}:</strong> {String(v)}</p>)}
      {Object.entries(w).filter(([, v]) => v && typeof v === 'object').map(([k, v]) => <p key={k}><strong>{k.replace(/_/g, ' ')}:</strong> {Array.isArray(v) ? v.map((x: any) => typeof x === 'object' ? Object.values(x).join(' — ') : String(x)).join(' · ') : JSON.stringify(v)}</p>)}
    </div>
  )
}

export default function HmPid({ lesson, activity, mode, value, onChange, onCheck }: Props) {
  const isWatch = mode === 'watch'
  const sections: any[] = activity.worked?.sections || []
  const [reveal, setReveal] = useState(1)
  const [playing, setPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState(1)
  const [watchWhy, setWatchWhy] = useState(false)
  const answers = useMemo(() => (value && typeof value === 'object' ? value : {}), [value])
  const preservedBenefits: string[] = sections.find((s: any) => s.id === 'business_case')?.worked?.preserved_items || lesson.facts.benefits || []
  const sec = (id: string) => (answers[id] && typeof answers[id] === 'object' ? answers[id] : {})
  const setSec = (id: string, patchValue: any) => onChange({
    ...answers,
    // The business case is pre-populated and locked in the paper template; include the preserved
    // bullets in the saved answer so checks and exports can verify they were kept intact.
    business_case: { preserved_items: preservedBenefits, ...(answers.business_case || {}) },
    [id]: { ...sec(id), ...patchValue },
  })

  useEffect(() => { setReveal(1); setPlaying(false); setWatchWhy(false) }, [activity.id, lesson.id, sections.length])
  useEffect(() => {
    if (!isWatch || !playing) return
    if (reveal >= sections.length) { setPlaying(false); return }
    const t = window.setTimeout(() => setReveal(r => Math.min(sections.length, r + 1)), Math.max(300, 1400 / watchSpeed))
    return () => window.clearTimeout(t)
  }, [isWatch, playing, reveal, sections.length, watchSpeed])

  if (isWatch) {
    const activeSec = sections[Math.max(0, Math.min(sections.length - 1, reveal - 1))]
    const step = activity.steps[Math.min(activity.steps.length - 1, Math.max(0, reveal - 1))] || activity.steps[0]
    return (
      <div className="hm-pid-tool">
        <WatchStepBar
          index={Math.max(0, reveal - 1)}
          total={Math.max(1, sections.length)}
          title={activeSec?.title || step?.title || 'PID section'}
          cue={activeSec?.template_hint || step?.goal}
          playing={playing}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setReveal(1); setPlaying(false) }}
          onBack={() => { setPlaying(false); setReveal(r => Math.max(1, r - 1)) }}
          onNext={() => { setPlaying(false); setReveal(r => Math.min(sections.length, r + 1)) }}
          onTogglePlay={() => setPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          whyContent={<p>{cleanInlineText(step?.depth?.standard || step?.why)}</p>}
        />
        <div className="hm-pid-worked">
          {sections.slice(0, reveal).map((s, i) => (
            <section key={s.id} className={cls('hm-pid-section', i === reveal - 1 && 'active')}>
              <h4>{s.title}</h4>
              <p className="card-sub">{s.template_hint}</p>
              <WorkedSection section={s} />
              <div className="hm-pid-check"><CheckCircle2 size={13} /> {s.check}</div>
            </section>
          ))}
        </div>
      </div>
    )
  }

  const facts = lesson.facts
  return (
    <div className="hm-pid-tool">
      <div className="hm-tool-head">
        <div><strong><ClipboardList size={14} /> Project Initiation Document</strong><p>Complete the template sections. The business case is already populated on the paper — keep it intact and build the rest from the brief.</p></div>
        {onCheck && <button type="button" className="btn btn-primary btn-sm" onClick={onCheck}><ClipboardList size={13} /> Check my PID</button>}
      </div>

      <section className="hm-pid-section">
        <h4>Project details</h4>
        <p className="card-sub">Use the scenario names, dates and budget. Estimated cost must agree with your cost plan.</p>
        <div className="hm-form-grid">
          <label><span>Project title</span><input className="input input-sm" value={sec('project_details').project_title || ''} onChange={(e) => setSec('project_details', { project_title: e.target.value })} placeholder="e.g. Smart town technology hub — phase 1" /></label>
          <label><span>Project sponsor</span><input className="input input-sm" value={sec('project_details').project_sponsor || ''} onChange={(e) => setSec('project_details', { project_sponsor: e.target.value })} placeholder="Who is the sponsor?" /></label>
          <label><span>Project client</span><input className="input input-sm" value={sec('project_details').project_client || ''} onChange={(e) => setSec('project_details', { project_client: e.target.value })} /></label>
          <label><span>Project manager</span><input className="input input-sm" value={sec('project_details').project_manager || ''} onChange={(e) => setSec('project_details', { project_manager: e.target.value })} /></label>
          <label><span>Start date</span><input className="input input-sm" type="date" value={sec('project_details').start_date || ''} onChange={(e) => setSec('project_details', { start_date: e.target.value })} /></label>
          <label><span>Completion date</span><input className="input input-sm" type="date" value={sec('project_details').completion_date || ''} onChange={(e) => setSec('project_details', { completion_date: e.target.value })} /></label>
          <label className="hm-span-2"><span>Estimated cost</span><input className="input input-sm" value={sec('project_details').estimated_cost || ''} onChange={(e) => setSec('project_details', { estimated_cost: e.target.value })} placeholder="Forecast against the allocated budget" /></label>
        </div>
      </section>

      <section className="hm-pid-section hm-pid-locked">
        <h4>Business case <span className="badge outline">Already populated — keep intact</span></h4>
        <p className="card-sub">The paper states this section is already populated. These are intended benefits, not proof a 40% saving has yet occurred.</p>
        <ul className="hm-preserved-list">{(facts.benefits || []).map((b: string, i: number) => <li key={i}>{b}</li>)}</ul>
        <label><span>Add any commentary (optional)</span><textarea className="input input-sm" rows={2} value={sec('business_case').commentary || ''} onChange={(e) => setSec('business_case', { commentary: e.target.value })} placeholder="Keep the original bullets; add notes such as how the 40% target will be measured." /></label>
      </section>

      <section className="hm-pid-section">
        <h4>SMART objectives</h4>
        <p className="card-sub">Specific, Measurable, Achievable, Relevant, Time-bound. Include a number/percentage and a date or review point. Label planning assumptions (e.g. a 3-month review period) as assumptions.</p>
        <RowTable columns={[{ key: 'objective', label: 'SMART objective', placeholder: 'Specific action + measurable target + date', wide: true }, { key: 'date', label: 'Target date', placeholder: 'e.g. 27 Mar 2023' }, { key: 'comment', label: 'Date and comments / justification', placeholder: 'Why it matters and how it will be measured', wide: true }]} rows={sec('objectives').rows || []} onChange={(rows) => setSec('objectives', { rows })} addLabel="Add objective" minRows={3} />
      </section>

      <section className="hm-pid-section">
        <h4>Scope</h4>
        <div className="hm-form-grid">
          <label className="hm-span-2"><span>Project aims / purpose</span><textarea className="input input-sm" rows={2} value={sec('scope').aims || ''} onChange={(e) => setSec('scope', { aims: e.target.value })} placeholder="What will the hub do for the town?" /></label>
          <label><span>In scope</span><textarea className="input input-sm" rows={4} value={sec('scope').in_scope || ''} onChange={(e) => setSec('scope', { in_scope: e.target.value })} placeholder="Monitoring functions, server, network, app, devices, hub hardware/software…" /></label>
          <label><span>Out of scope / boundaries</span><textarea className="input input-sm" rows={4} value={sec('scope').out_of_scope || ''} onChange={(e) => setSec('scope', { out_of_scope: e.target.value })} placeholder="What is not included in phase 1?" /></label>
          <label><span>Responsibilities</span><textarea className="input input-sm" rows={3} value={sec('scope').responsibilities || ''} onChange={(e) => setSec('scope', { responsibilities: e.target.value })} placeholder="Who is responsible for what?" /></label>
          <label><span>Materials / templates</span><textarea className="input input-sm" rows={3} value={sec('scope').materials || ''} onChange={(e) => setSec('scope', { materials: e.target.value })} placeholder="PID, Gantt, resource list, cost plan, checkpoint, email…" /></label>
        </div>
      </section>

      <section className="hm-pid-section">
        <h4>Assumptions & constraints</h4>
        <p className="card-sub">Use the real dates, budget, working hours, rates and fault assumptions. Reference where each came from and justify any assumption.</p>
        <h5>Assumptions</h5>
        <RowTable columns={[{ key: 'item', label: 'Assumption', placeholder: 'e.g. Staff work five days a week, eight hours a day', wide: true }, { key: 'validated_by', label: 'Validated by', placeholder: 'Paper page / project manager' }, { key: 'comments', label: 'Status & comments', placeholder: 'Given / assumption and justification', wide: true }]} rows={sec('assumptions_constraints').assumptions || []} onChange={(rows) => setSec('assumptions_constraints', { assumptions: rows })} addLabel="Add assumption" minRows={2} />
        <h5>Constraints</h5>
        <RowTable columns={[{ key: 'item', label: 'Constraint', placeholder: 'e.g. Allocated budget £90,000', wide: true }, { key: 'validated_by', label: 'Validated by', placeholder: 'Paper page / source' }, { key: 'comments', label: 'Status & comments', placeholder: 'How it limits the project', wide: true }]} rows={sec('assumptions_constraints').constraints || []} onChange={(rows) => setSec('assumptions_constraints', { constraints: rows })} addLabel="Add constraint" minRows={2} />
      </section>

      <section className="hm-pid-section">
        <h4>Risk management strategy</h4>
        <p className="card-sub">Use a consistent 3-point scale (1 Low – 3 High): severity = probability × impact. Write scenario-specific risks with an actionable contingency.</p>
        <RowTable columns={[{ key: 'risk', label: 'Risk', placeholder: 'Specific event that could affect this project', wide: true }, { key: 'probability', label: 'Probability (1–3)', placeholder: '1–3' }, { key: 'impact', label: 'Impact (1–3)', placeholder: '1–3' }, { key: 'severity', label: 'Severity', placeholder: 'P × I' }, { key: 'contingency', label: 'Contingency plan', placeholder: 'What will you do to prevent or recover?', wide: true }]} rows={sec('risks').rows || []} onChange={(rows) => setSec('risks', { rows })} addLabel="Add risk" minRows={3} />
      </section>

      <section className="hm-pid-section">
        <h4>Deliverables</h4>
        <RowTable columns={[{ key: 'item', label: 'Deliverable', placeholder: 'e.g. Server and network' }, { key: 'components', label: 'Components', placeholder: 'Server, routers, cabling…' }, { key: 'description', label: 'Description', placeholder: 'What is delivered and accepted', wide: true }]} rows={sec('deliverables').rows || []} onChange={(rows) => setSec('deliverables', { rows })} addLabel="Add deliverable" minRows={3} />
      </section>

      <section className="hm-pid-section">
        <h4>Stakeholders & communication plan</h4>
        <h5>Stakeholders</h5>
        <RowTable columns={[{ key: 'stakeholder', label: 'Stakeholder', placeholder: 'Name / group' }, { key: 'responsibility', label: 'Responsibility', placeholder: 'Role in the project', wide: true }]} rows={sec('stakeholders').rows || []} onChange={(rows) => setSec('stakeholders', { rows })} addLabel="Add stakeholder" minRows={3} />
        <h5>Communication plan</h5>
        <RowTable columns={[{ key: 'stakeholders', label: 'Stakeholder(s)', placeholder: 'Who' }, { key: 'frequency', label: 'Frequency', placeholder: 'Weekly / daily / milestone' }, { key: 'type', label: 'Type', placeholder: 'Face-to-face, email, video, phone' }, { key: 'purpose', label: 'Purpose', placeholder: 'Why this communication happens', wide: true }]} rows={sec('communication').rows || []} onChange={(rows) => setSec('communication', { rows })} addLabel="Add communication row" minRows={3} />
      </section>

      <section className="hm-pid-section">
        <h4>Quality management & team structure</h4>
        <div className="hm-form-grid">
          <label><span>Quality gates and checks</span><textarea className="input input-sm" rows={4} value={sec('quality').quality_gates || ''} onChange={(e) => setSec('quality', { quality_gates: e.target.value })} placeholder="Reviews, tests, acceptance criteria, owners and sign-off" /></label>
          <label><span>Team structure / reporting lines</span><textarea className="input input-sm" rows={4} value={sec('quality').team_structure || ''} onChange={(e) => setSec('quality', { team_structure: e.target.value })} placeholder="Sponsor → Project Manager → senior roles → junior roles / subcontractors" /></label>
        </div>
      </section>
    </div>
  )
}
