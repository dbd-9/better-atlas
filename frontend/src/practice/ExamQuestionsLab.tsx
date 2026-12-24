import React, { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import {
  ArrowRight, ArrowUpRight, BookOpen, BookOpenCheck, Clock, FileQuestion, Layers, Loader2, RefreshCw,
  Sparkles, Target, Wand2,
} from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import ScenarioBrief from '../components/ScenarioBrief'
import { ErrorState, InlineText, Spinner } from '../components/ui'
import { cls, formatWhen, unitLabel } from '../utils'
import ExamPaperView from './ExamPaperView'

const UNIT3_TASKS = [
  { key: 'u3-pid', label: 'PID workspace' },
  { key: 'u3-plans', label: 'Gantt & costs' },
  { key: 'u3-checkpoint', label: 'Checkpoint report' },
  { key: 'u3-email', label: 'Sponsor email' },
]

function GeneratedPaperCard({ b, i, navigate }: { b: any; i: number; navigate: ReturnType<typeof useNavigate> }) {
  const [booklet, setBooklet] = useState<'unit4' | 'unit3'>('unit4')
  const fresh = b.template === 'solar-quotation' || !b.template
  const activeExam = booklet === 'unit4' ? b.unit4 : b.unit3
  const markScheme: string[] = activeExam?.mark_scheme || []
  return (
    <motion.article
      className="card generated-paper"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(i * 0.03, 0.2) }}
    >
      <div className="generated-paper-head">
        <div>
          <div className="eyebrow">Generated exam paper · {formatWhen(b.created_at)}{b.series ? ` · ${b.series}` : ''}</div>
          <h3>{b.title}</h3>
        </div>
        <span className={cls('badge', fresh ? 'purple' : 'blue')}>
          {fresh ? <><Sparkles size={12} /> Fresh numbers &amp; limits</> : <><Layers size={12} /> Past paper · {b.series || 'Unit 4'}</>}
        </span>
      </div>

      <div className="exam-booklet-switch" role="tablist" aria-label="Exam paper booklet">
        <button
          type="button"
          role="tab"
          aria-selected={booklet === 'unit4'}
          className={cls(booklet === 'unit4' && 'active')}
          onClick={() => setBooklet('unit4')}
        >
          <span className="dot unit4" /> Unit 4 · 31771H <small>Software Design &amp; Development</small>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={booklet === 'unit3'}
          className={cls(booklet === 'unit3' && 'active')}
          onClick={() => setBooklet('unit3')}
        >
          <span className="dot unit3" /> Unit 3 · 31770H <small>Planning &amp; Management</small>
        </button>
      </div>

      <ExamPaperView
        key={`${b.id}-${booklet}`}
        unit={booklet}
        paper4={b.paper4}
        paper3={b.paper3}
      />

      <div className="generated-paper-foot">
        <div className="generated-actions">
          {booklet === 'unit4' ? (
            <>
              {b.unit4?.flow_id && (
                <button className="btn btn-primary btn-sm" onClick={() => navigate(`/practice?tab=flowchart&scenario=${b.unit4.flow_id}`)}>
                  <Layers /> Open Flowchart builder <ArrowRight />
                </button>
              )}
              {b.unit4?.testplan_id && (
                <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/practice?tab=testplan&scenario=${b.unit4.testplan_id}`)}>
                  <BookOpenCheck /> Open Test Plan lab
                </button>
              )}
              {b.unit4?.python_id && (
                <button className="btn btn-secondary btn-sm" onClick={() => navigate(`/practice?tab=python&scenario=${b.unit4.python_id}`)}>
                  <BookOpen /> Open Python lab
                </button>
              )}
            </>
          ) : (
            UNIT3_TASKS.map((t) => (
              <button key={t.key} className="btn btn-secondary btn-sm" onClick={() => navigate(`/practice?tab=unit3&task=${t.key}`)}>
                <BookOpen /> {t.label}
              </button>
            ))
          )}
        </div>
        {markScheme.length > 0 && (
          <details className="generated-mark-scheme">
            <summary><BookOpenCheck size={14} /> Mark scheme &amp; examiner notes</summary>
            <ul>
              {markScheme.map((line, idx) => <li key={idx}><InlineText text={line} /></li>)}
            </ul>
          </details>
        )}
      </div>
    </motion.article>
  )
}

export default function ExamQuestionsLab() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const [data, setData] = useState<{ questions: any[]; bundles: any[]; past_papers?: any } | null>(null)
  const [error, setError] = useState('')
  const [unit, setUnit] = useState<'all' | 'unit4' | 'unit3'>('all')
  const [selectedId, setSelectedId] = useState<string>('')
  const [generating, setGenerating] = useState(false)
  const [checkingPapers, setCheckingPapers] = useState(false)

  const load = () => {
    setError('')
    return get('/practice/exam')
      .then((d) => {
        setData({ questions: d.questions || [], bundles: d.bundles || [], past_papers: d.past_papers || null })
        setSelectedId((prev) => prev || d.questions?.[0]?.id || '')
      })
      .catch((e) => setError(e.message))
  }
  useEffect(() => { load() }, [])

  const checkPapers = async () => {
    setCheckingPapers(true)
    try {
      const d = await get('/practice/exam')
      setData({ questions: d.questions || [], bundles: d.bundles || [], past_papers: d.past_papers || null })
      const n = d.past_papers?.topics?.length || 0
      const papers = d.past_papers?.paper_count || 0
      toast(`Checked Library — ${papers} Unit 4 paper${papers === 1 ? '' : 's'} detected · ${n} scenarios ready`)
    } catch (e: any) {
      toast(e.message || 'Could not check for new past papers', 'error')
    } finally {
      setCheckingPapers(false)
    }
  }

  const filtered = useMemo(() => (data?.questions || []).filter((q) => unit === 'all' || q.unit_id === unit), [data, unit])
  const selected = useMemo(() => filtered.find((q) => q.id === selectedId) || filtered[0] || null, [filtered, selectedId])

  const pickUnit = (u: 'all' | 'unit4' | 'unit3') => {
    setUnit(u)
    const next = (data?.questions || []).find((q) => u === 'all' || q.unit_id === u)
    if (next) setSelectedId(next.id)
  }

  const generate = async () => {
    setGenerating(true)
    try {
      const res = await post('/practice/generate', { tool: 'exam' })
      const d = await get('/practice/exam')
      setData({ questions: d.questions || [], bundles: d.bundles || [], past_papers: d.past_papers || null })
      const topic = res.scenario?.topic || res.scenario?.unit4?.title || 'new scenario'
      toast(`New exam paper generated — ${topic} + Unit 3 project`)
      window.setTimeout(() => document.getElementById('generated-papers')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 100)
    } catch (e: any) {
      toast(e.message || 'Could not generate an exam paper', 'error')
    } finally {
      setGenerating(false)
    }
  }

  if (error) return <div className="card"><ErrorState message={error} onRetry={load} /></div>
  if (!data) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Loading exam questions…</p></div></div>

  return (
    <div className="exam-lab">
      <div className="card exam-hero">
        <div className="exam-hero-icon"><FileQuestion /></div>
        <div style={{ flex: 1, minWidth: 230 }}>
          <h2>Exam questions, decluttered</h2>
          <p>Scenario first, <strong>key facts in bold</strong>, band data in a table, and the mark scheme tucked away until you’ve tried. Generate a fresh paper from the <strong>Unit 4 past-paper bank</strong> — each one opens as a realistic exam booklet with a Pearson cover, set task brief, information and activities, just like the PDFs.</p>
        </div>
        <button className="btn btn-primary" onClick={generate} disabled={generating}>
          {generating ? <Loader2 className="spin" /> : <Wand2 />} Generate new exam paper
        </button>
      </div>

      <section id="generated-papers" className="generated-section">
        <div className="section-head">
          <div>
            <div className="eyebrow">Infinite practice</div>
            <h2>Generated exam papers <span className="badge outline">{data.bundles.length}</span></h2>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={generate} disabled={generating}>{generating ? <Loader2 className="spin" /> : <RefreshCw />} Another paper</button>
        </div>
        {data.past_papers && (
          <div className="past-paper-bank card card-pad">
            <div className="past-paper-bank-main">
              <span className="past-paper-bank-icon"><Sparkles /></span>
              <div style={{ flex: '1 1 170px', minWidth: 0 }}>
                <strong>{data.past_papers.topics?.length || 0} Unit 4 past-paper scenarios ready</strong>
                <p>
                  {data.past_papers.paper_count
                    ? `${data.past_papers.paper_count} Unit 4 question paper${data.past_papers.paper_count === 1 ? '' : 's'} detected in your Library`
                    : 'Built-in past-paper bank — upload a past-paper ZIP or PDF to add more'}
                  {' · '}checked every time you generate. Solar is just 1 of {data.past_papers.topics?.length || 0}; the least-used topic comes next.
                </p>
                {(data.past_papers.unseen_count || 0) > 0 && (
                  <p className="past-paper-new">
                    New from uploads: {(data.past_papers.topics || []).filter((t: any) => t.unseen).map((t: any) => t.topic).join(' · ')}
                  </p>
                )}
                <details className="past-paper-topics">
                  <summary>See all {data.past_papers.topics?.length || 0} topics</summary>
                  <div className="past-paper-chips">
                    {(data.past_papers.topics || []).map((t: any) => (
                      <span key={t.key} className={cls('past-paper-chip', t.unseen && 'new')}>
                        <strong>{t.topic}</strong><small>{t.series}{t.from_upload ? '' : ' · built in'}</small>
                      </span>
                    ))}
                  </div>
                </details>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={checkPapers} disabled={checkingPapers}>
                {checkingPapers ? <Loader2 className="spin" /> : <RefreshCw />} Check papers
              </button>
            </div>
          </div>
        )}
        {data.bundles.length === 0 ? (
          <div className="card card-pad generated-empty">
            <div className="generated-empty-art"><Sparkles /></div>
            <div style={{ flex: 1, minWidth: 220 }}>
              <strong>No generated papers yet</strong>
              <p>Each generated paper picks a different Unit 4 past-paper scenario (with its own brief and linked labs) plus a Unit 3 project scenario. New papers uploaded to your Library are checked automatically.</p>
            </div>
            <button className="btn btn-primary" onClick={generate} disabled={generating}>{generating ? <Loader2 className="spin" /> : <Wand2 />} Generate first paper</button>
          </div>
        ) : (
          <div className="generated-list">
            {data.bundles.slice(0, 6).map((b: any, i: number) => (
              <GeneratedPaperCard key={b.id} b={b} i={i} navigate={navigate} />
            ))}
          </div>
        )}
      </section>

      <section className="curated-section">
        <div className="section-head">
          <div>
            <div className="eyebrow">Curated exam-style questions</div>
            <h2>Pick a question, read it cleanly</h2>
          </div>
          <div className="seg">
            <button className={cls(unit === 'all' && 'active')} onClick={() => pickUnit('all')}>All</button>
            <button className={cls(unit === 'unit4' && 'active')} onClick={() => pickUnit('unit4')}><span className="dot unit4" /> Unit 4</button>
            <button className={cls(unit === 'unit3' && 'active')} onClick={() => pickUnit('unit3')}><span className="dot unit3" /> Unit 3</button>
          </div>
        </div>
        <div className="exam-split">
          <div className="exam-list">
            {filtered.map((q) => (
              <button key={q.id} className={cls('exam-list-item', selected?.id === q.id && 'active')} onClick={() => setSelectedId(q.id)}>
                <span className={cls('exam-list-bar', q.unit_id)} />
                <div className="exam-list-body">
                  <div className="module-badges">
                    <span className={cls('badge', q.unit_id === 'unit3' ? 'unit3' : 'unit4')}>{unitLabel(q.unit_id)}</span>
                    {q.priority && <span className="badge orange">Exam priority</span>}
                  </div>
                  <strong>{q.title}</strong>
                  <div className="exam-list-meta"><span><Target size={12} /> {q.marks} marks</span><span><Clock size={12} /> {q.minutes} min</span></div>
                </div>
                <ArrowRight size={15} className="exam-list-arrow" />
              </button>
            ))}
            {filtered.length === 0 && <div className="card empty-state"><p>No questions for this unit.</p></div>}
          </div>

          <div className="exam-sheet card">
            <AnimatePresence mode="wait">
              {selected && (
                <motion.div key={selected.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
                  <div className="exam-sheet-head">
                    <div>
                      <div className="module-badges">
                        <span className={cls('badge', selected.unit_id === 'unit3' ? 'unit3' : 'unit4')}>{unitLabel(selected.unit_id)}</span>
                        <span className="badge outline">{selected.marks} marks</span>
                        <span className="badge outline"><Clock size={12} /> {selected.minutes} min</span>
                      </div>
                      <h3>{selected.title}</h3>
                    </div>
                  </div>
                  <ScenarioBrief exam={{ context: selected.context, key_facts: selected.key_facts, bands: selected.bands, tasks: selected.tasks, mark_scheme: selected.mark_scheme }} />
                  <div className="exam-sheet-foot">
                    {selected.route && <button className="btn btn-primary" onClick={() => navigate(selected.route)}><ArrowUpRight /> {selected.practice_label || 'Practise this question'}</button>}
                    {selected.lesson_id && <button className="btn btn-secondary" onClick={() => navigate(`/learn/${selected.lesson_id}`)}><BookOpenCheck /> Revisit the module</button>}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </section>
    </div>
  )
}
