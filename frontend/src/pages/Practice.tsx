import React, { useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import {
  ArrowLeft, ArrowRight, BookOpen, Calendar, ClipboardCheck, ClipboardList, Code2, FileQuestion,
  Mail, PenLine, PoundSterling, Scale, Target, Timer, Workflow, Zap,
} from 'lucide-react'
import FlowchartLab from '../practice/FlowchartLab'
import TestPlanLab from '../practice/TestPlanLab'
import PythonLab from '../practice/PythonLab'
import Unit3Lab from '../practice/Unit3Lab'
import ExamQuestionsLab from '../practice/ExamQuestionsLab'
import TrapsLab from '../practice/TrapsLab'
import FlashcardsLab from '../practice/FlashcardsLab'
import WritingLab from '../practice/WritingLab'
import CostingLab from '../practice/CostingLab'
import ExaminerLab from '../practice/ExaminerLab'
import { useActiveUnit } from '../unitContext'
import { cls } from '../utils'
import '../practice/practice.css'

interface PracticeCard {
  key: string
  tab: string
  task?: string
  to?: string
  label: string
  short: string
  icon: React.ComponentType<any>
  iconColor: string
  group: 'labs' | 'quick'
  unit: 'unit3' | 'unit4'
  tag: string
  desc: string
}

const U4_CARDS: PracticeCard[] = [
  {
    key: 'mock', tab: 'mock', to: '/mock?unit=unit4', label: 'Timed mock', short: 'Mock', icon: Timer, iconColor: 'orange', group: 'labs',
    unit: 'unit4', tag: '3 sittings · 68 marks', desc: 'Sit a full Unit 4 paper in three 2-hour sittings, then get it marked against the bands.',
  },
  {
    key: 'flowchart', tab: 'flowchart', label: 'Flowchart builder', short: 'Flowchart', icon: Workflow, iconColor: 'blue', group: 'labs',
    unit: 'unit4', tag: 'Activity 1 · 10 marks', desc: 'Drag real BCS shapes onto a canvas, connect them and check your chart against the rubric.',
  },
  {
    key: 'pseudocode', tab: 'writing', task: 'pseudocode', label: 'Pseudocode', short: 'Pseudocode', icon: PenLine, iconColor: 'blue', group: 'labs',
    unit: 'unit4', tag: 'Activity 2 · 10 marks', desc: 'Write pseudocode for a past-paper scenario and see which band it reaches.',
  },
  {
    key: 'testplan', tab: 'testplan', label: 'Test Plan lab', short: 'Test plan', icon: ClipboardCheck, iconColor: 'blue', group: 'labs',
    unit: 'unit4', tag: 'Activity 3 · 6 marks', desc: 'Write normal, abnormal and extreme tests — marked automatically with exact expected results.',
  },
  {
    key: 'python', tab: 'python', label: 'Python lab', short: 'Python', icon: Code2, iconColor: 'green', group: 'labs',
    unit: 'unit4', tag: 'Activity 4 · 24 marks', desc: 'Write and run real Python with a mini IDE, then check it against the brief and scenario tests.',
  },
  {
    key: 'testing', tab: 'writing', task: 'testing', label: 'Testing evidence', short: 'Testing', icon: ClipboardList, iconColor: 'blue', group: 'labs',
    unit: 'unit4', tag: 'Activity 4 · 6 marks', desc: 'Log what broke, what you changed and why. This is where most students lose marks.',
  },
  {
    key: 'evaluation', tab: 'writing', task: 'evaluation', label: 'Evaluation', short: 'Evaluation', icon: Scale, iconColor: 'purple', group: 'labs',
    unit: 'unit4', tag: 'Activity 5 · 12 marks', desc: 'Judge your program with evidence instead of writing a diary.',
  },
  {
    key: 'exam', tab: 'exam', label: 'Exam questions', short: 'Exam Qs', icon: FileQuestion, iconColor: 'orange', group: 'labs',
    unit: 'unit4', tag: 'Past papers', desc: 'Clean Unit 4 exam sheets with bold key facts — plus unlimited freshly generated past-paper scenarios.',
  },
  {
    key: 'examiner', tab: 'examiner', label: 'Beat the examiner', short: 'Examiner', icon: Scale, iconColor: 'green', group: 'quick',
    unit: 'unit4', tag: 'Real answers', desc: 'Guess the mark a real student answer got, then see why.',
  },
  {
    key: 'traps', tab: 'traps', label: 'Examiner traps', short: 'Traps', icon: Zap, iconColor: 'orange', group: 'quick',
    unit: 'unit4', tag: 'Quick quiz', desc: 'Spot the Unit 4 mistakes examiners warn about again and again.',
  },
  {
    key: 'flashcards', tab: 'flashcards', label: 'Flashcards', short: 'Cards', icon: BookOpen, iconColor: 'purple', group: 'quick',
    unit: 'unit4', tag: 'Spaced recall', desc: 'Active recall on Unit 4 symbols, testing, Python and evaluation.',
  },
]

const U3_CARDS: PracticeCard[] = [
  {
    key: 'mock', tab: 'mock', to: '/mock?unit=unit3', label: 'Timed mock', short: 'Mock', icon: Timer, iconColor: 'orange', group: 'labs',
    unit: 'unit3', tag: 'Parts A and B · 66 marks', desc: 'Sit Part A in 3 hours and Part B in 2, with your Part A work carried over.',
  },
  {
    key: 'u3-pid', tab: 'unit3', task: 'u3-pid', label: 'Project Initiation Document', short: 'PID', icon: ClipboardList, iconColor: 'purple', group: 'labs',
    unit: 'unit3', tag: 'Part A · 22 marks', desc: 'Write SMART objectives, deliverables, constraints, assumptions and risk plans tied to the brief.',
  },
  {
    key: 'u3-plans', tab: 'unit3', task: 'u3-plans', label: 'Gantt, resources & cost plan', short: 'Gantt & cost', icon: Calendar, iconColor: 'purple', group: 'labs',
    unit: 'unit3', tag: 'Part A · 14 marks', desc: 'Sequence lifecycle tasks, assign resources and budgets, and test before launch.',
  },
  {
    key: 'costing', tab: 'costing', label: 'Costing trainer', short: 'Costing', icon: PoundSterling, iconColor: 'green', group: 'labs',
    unit: 'unit3', tag: 'Part A · feeds 14 marks', desc: 'Turn function points into hours, wages and dates, then rework them when Part B goes wrong.',
  },
  {
    key: 'u3-checkpoint', tab: 'unit3', task: 'u3-checkpoint', label: 'Project Checkpoint Report', short: 'Checkpoint', icon: Target, iconColor: 'blue', group: 'labs',
    unit: 'unit3', tag: 'Part B · 8 marks', desc: 'Log real Part B issues with actions and dates — plus transferable lessons learned.',
  },
  {
    key: 'u3-email', tab: 'unit3', task: 'u3-email', label: 'Sponsor email evaluation', short: 'Email', icon: Mail, iconColor: 'green', group: 'labs',
    unit: 'unit3', tag: 'Part B · 22 marks', desc: 'Evaluate against success criteria, review the lifecycle and give justified recommendations.',
  },
  {
    key: 'examiner', tab: 'examiner', label: 'Beat the examiner', short: 'Examiner', icon: Scale, iconColor: 'green', group: 'quick',
    unit: 'unit3', tag: 'Real answers', desc: 'Guess the marks real PIDs, Gantt charts and emails got, then see why.',
  },
  {
    key: 'traps', tab: 'traps', label: 'Examiner traps', short: 'Traps', icon: Zap, iconColor: 'orange', group: 'quick',
    unit: 'unit3', tag: 'Quick quiz', desc: 'Spot the Unit 3 mistakes examiners repeat in January and June reports.',
  },
  {
    key: 'flashcards', tab: 'flashcards', label: 'Flashcards', short: 'Cards', icon: BookOpen, iconColor: 'purple', group: 'quick',
    unit: 'unit3', tag: 'Spaced recall', desc: 'Active recall on PID, SMART, Gantt, risks, checkpoint reports and sponsor emails.',
  },
]

/** Tools both units share, so the address has to say which unit they're showing. */
const SHARED_TABS = new Set(['traps', 'flashcards', 'examiner'])

const TOOL_BAR_BY_UNIT: Record<'unit3' | 'unit4', { key: string; label: string; short: string; icon: React.ComponentType<any> }[]> = {
  unit4: [
    { key: 'flowchart', label: 'Flowchart builder', short: 'Flowchart', icon: Workflow },
    { key: 'testplan', label: 'Test Plan lab', short: 'Test plan', icon: ClipboardCheck },
    { key: 'python', label: 'Python lab', short: 'Python', icon: Code2 },
    { key: 'writing', label: 'Pseudocode, testing and evaluation', short: 'Writing', icon: PenLine },
    { key: 'exam', label: 'Exam questions', short: 'Exam Qs', icon: FileQuestion },
    { key: 'traps', label: 'Examiner traps', short: 'Traps', icon: Zap },
    { key: 'flashcards', label: 'Flashcards', short: 'Cards', icon: BookOpen },
  ],
  unit3: [
    { key: 'unit3', label: 'Unit 3 workspaces', short: 'Workspaces', icon: ClipboardList },
    { key: 'costing', label: 'Costing trainer', short: 'Costing', icon: PoundSterling },
    { key: 'traps', label: 'Examiner traps', short: 'Traps', icon: Zap },
    { key: 'flashcards', label: 'Flashcards', short: 'Cards', icon: BookOpen },
  ],
}

const VALID_TABS = new Set(['flowchart', 'testplan', 'python', 'unit3', 'exam', 'traps', 'flashcards', 'writing', 'costing', 'examiner'])

export default function Practice() {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const { activeUnit, unitMeta } = useActiveUnit()
  const rawTab = searchParams.get('tab') || ''
  const tab = VALID_TABS.has(rawTab) ? rawTab : ''
  const viewUnit: 'unit3' | 'unit4' =
    searchParams.get('unit') === 'unit3' || tab === 'unit3' || tab === 'costing'
      ? 'unit3'
      : searchParams.get('unit') === 'unit4' || ['flowchart', 'testplan', 'python', 'writing'].includes(tab)
        ? 'unit4'
        : activeUnit

  const cards = viewUnit === 'unit3' ? U3_CARDS : U4_CARDS
  const labs = useMemo(() => cards.filter((t) => t.group === 'labs'), [cards])
  const quick = useMemo(() => cards.filter((t) => t.group === 'quick'), [cards])
  const toolbarTabs = TOOL_BAR_BY_UNIT[viewUnit]

  const openCard = (card: PracticeCard) => {
    if (card.to) { navigate(card.to); return }
    const next = new URLSearchParams()
    next.set('tab', card.tab)
    if (card.task) next.set('task', card.task)
    if (SHARED_TABS.has(card.tab)) next.set('unit', card.unit)
    setSearchParams(next)
  }

  const openToolbarTab = (key: string) => {
    const next = new URLSearchParams()
    next.set('tab', key)
    if (SHARED_TABS.has(key)) next.set('unit', viewUnit)
    setSearchParams(next)
  }

  if (!tab) {
    return (
      <div className="page wide practice-home">
        <div className="page-header">
          <div>
            <div className={cls('practice-unit-kicker', viewUnit)}>
              <span className={cls('unit-switch-dot', viewUnit)} />
              <span>{unitMeta.id === viewUnit ? `${unitMeta.short} · ${unitMeta.code}` : viewUnit === 'unit3' ? 'Unit 3 · 31770H' : 'Unit 4 · 31771H'}</span>
            </div>
            <h1 className="page-title">{viewUnit === 'unit3' ? 'Unit 3 Practice' : 'Unit 4 Practice'}</h1>
            <p className="page-sub">
              {viewUnit === 'unit3'
                ? 'Workspaces matching Parts A and B — every check scores out of 10 with specific feedback.'
                : 'Pick one Unit 4 lab to work on. Every lab checks your answer and tells you what to fix next.'}
            </p>
          </div>
        </div>

        <div className="hub-section">
          <div className="hub-section-label">
            {viewUnit === 'unit3' ? 'Workspaces' : 'Labs'}
            <span>{viewUnit === 'unit3' ? 'Parts A & B' : 'write it, run it, check it'}</span>
          </div>
          <div className={cls('practice-hub-grid', viewUnit === 'unit3' && 'two')}>
            {labs.map((t, i) => {
              const Icon = t.icon
              return (
                <motion.button
                  key={t.key}
                  className="card practice-hub-card"
                  onClick={() => openCard(t)}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(i * 0.035, 0.2), duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
                >
                  <div className="hub-card-top">
                    <span className={cls('hub-card-icon', t.iconColor)}><Icon /></span>
                    <div className="hub-card-badges">
                      <span className={cls('badge', t.unit === 'unit3' ? 'unit3' : 'unit4')}>{t.unit === 'unit3' ? 'Unit 3' : 'Unit 4'}</span>
                      <span className="badge outline">{t.tag}</span>
                    </div>
                  </div>
                  <h2>{t.label}</h2>
                  <p>{t.desc}</p>
                  <span className="hub-card-cta">Open <ArrowRight size={15} /></span>
                </motion.button>
              )
            })}
          </div>
        </div>

        <div className="hub-section">
          <div className="hub-section-label">Quick recall <span>{viewUnit === 'unit3' ? 'Unit 3 warm-ups' : 'Unit 4 warm-ups'}</span></div>
          <div className="practice-hub-grid two">
            {quick.map((t) => {
              const Icon = t.icon
              return (
                <button key={t.key} className="card practice-hub-card compact" onClick={() => openCard(t)}>
                  <div className="hub-card-top">
                    <span className={cls('hub-card-icon', t.iconColor)}><Icon /></span>
                    <span className="badge outline">{t.tag}</span>
                  </div>
                  <h2>{t.label}</h2>
                  <p>{t.desc}</p>
                  <span className="hub-card-cta">Start <ArrowRight size={15} /></span>
                </button>
              )
            })}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="page wide practice-tool-page">
      <div className="practice-toolbar">
        <button className="btn btn-ghost btn-sm practice-back" onClick={() => navigate(`/practice?unit=${viewUnit}`)}>
          <ArrowLeft /> {viewUnit === 'unit3' ? 'Unit 3 practice' : 'Unit 4 practice'}
        </button>
        <div className="practice-toolbar-tabs" role="tablist" aria-label={`${viewUnit === 'unit3' ? 'Unit 3' : 'Unit 4'} practice tools`}>
          {toolbarTabs.map((t) => {
            const Icon = t.icon
            return (
              <button key={t.key} role="tab" aria-selected={tab === t.key} className={cls('practice-tool-tab', tab === t.key && 'active')} onClick={() => openToolbarTab(t.key)} title={t.label}>
                {tab === t.key && <motion.span layoutId="practice-tab-bg" className="practice-tool-tab-bg" transition={{ type: 'spring', bounce: 0.12, duration: 0.4 }} />}
                <Icon />
                <span>{t.short}</span>
              </button>
            )
          })}
        </div>
      </div>

      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
        >
          {tab === 'flowchart' && <FlowchartLab />}
          {tab === 'testplan' && <TestPlanLab />}
          {tab === 'python' && <PythonLab />}
          {tab === 'unit3' && <Unit3Lab />}
          {tab === 'exam' && <ExamQuestionsLab />}
          {tab === 'traps' && <TrapsLab />}
          {tab === 'flashcards' && <FlashcardsLab />}
          {tab === 'writing' && <WritingLab />}
          {tab === 'costing' && <CostingLab />}
          {tab === 'examiner' && <ExaminerLab key={viewUnit} unit={viewUnit} />}
        </motion.div>
      </AnimatePresence>
    </div>
  )
}
