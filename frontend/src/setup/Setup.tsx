import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { ArrowRight, Check, ChevronLeft, CircleHelp, FolderOpen, GraduationCap, Sparkles, X } from 'lucide-react'
import { get, patch, post } from '../api'
import { Spinner } from '../components/ui'
import ProviderForm from '../components/ProviderForm'
import { useTheme } from '../theme'
import Backdrop from './Backdrop'
import Appearance from './Appearance'
import MarksStep from './MarksStep'
import { proposedMarks } from './marks'
import StarterFiles from './StarterFiles'
import type { Grade, Imports, MarkDrafts, SettingsData } from './types'
import './setup.css'

const steps = [
  { title: 'Welcome to Atlas', sub: 'Set up your study space for Units 3 and 4.', icon: null },
  { title: 'Choose how to study', sub: 'Start offline or connect an AI tutor. You can change this in Settings.', icon: Sparkles },
  { title: 'Bring your files', sub: 'Choose a unit or let Atlas sort a mixed batch. Files, folders and ZIPs are saved to your library as you add them.', icon: FolderOpen },
  { title: 'Add your marks', sub: 'Enter your scores or check the marks found in your files. Leave unknown scores blank.', icon: GraduationCap },
]
const forms = ['atlas-profile', 'atlas-provider', '', 'atlas-marks']

export default function Setup({ settings, onFinish }: { settings: SettingsData; onFinish: () => void }) {
  const navigate = useNavigate()
  const { pref, setPref } = useTheme()
  const reduced = useReducedMotion()
  const [page, setPage] = useState(0)
  const [direction, setDirection] = useState(1)
  const [name, setName] = useState(settings.user_name)
  const [ai, setAI] = useState(settings.ai)
  const [imports, setImports] = useState<Imports>({ files: [], candidates: [] })
  const [grades, setGrades] = useState<Grade[]>([])
  const [edits, setEdits] = useState<MarkDrafts>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const scroller = useRef<HTMLDivElement>(null)
  const savedTheme = useRef(pref)
  const step = steps[page]
  const last = page === steps.length - 1
  const pendingCount = page >= 2 ? imports.files.filter(f => f.sort_status === 'pending').length : 0
  const pending = pendingCount > 0

  useEffect(() => {
    scroller.current?.scrollTo({ top: 0 })
    scroller.current?.querySelector<HTMLElement>('[data-step="' + page + '"] h1')?.focus({ preventScroll: true })
  }, [page])

  const go = (next: number) => {
    setError('')
    setDirection(next > page ? 1 : -1)
    setPage(next)
  }
  const saveProfile = async (event: FormEvent) => {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const [current, results] = await Promise.all([get<Imports>('/setup/imports'), get<{ units: Grade[] }>('/grades')])
      await patch('/settings', { user_name: name.trim(), theme: pref })
      savedTheme.current = pref
      setImports(current)
      setGrades([...results.units].sort((a, b) => a.id.localeCompare(b.id)))
      go(1)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save your profile.') }
    finally { setBusy(false) }
  }
  const finish = async (event: FormEvent) => {
    event.preventDefault()
    if (pending || busy) return
    setBusy(true)
    setError('')
    try {
      await post('/setup/finish', { marks: proposedMarks(grades, imports, edits) })
      onFinish()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not finish setup.') }
    finally { setBusy(false) }
  }
  const fileProps = { imports, onChange: setImports, onBusy: setBusy, busy, ai: ai.configured }
  return (
    <main className="setup-stage">
      <Backdrop />
      <div className="setup-window">
        <header className="setup-top">
          {settings.setup_complete && <button type="button" className="setup-close" aria-label="Close setup" disabled={busy}
            onClick={() => { setPref(savedTheme.current, false); navigate('/settings', { replace: true }) }}><X size={17} /></button>}
          <div className="setup-progress" role="progressbar" aria-label="Setup progress"
            aria-valuenow={page + 1} aria-valuemin={0} aria-valuemax={steps.length}>
            <span style={{ width: (page + 1) / steps.length * 100 + '%' }} />
          </div>
        </header>
        <div className="setup-scroll" ref={scroller}>
          <AnimatePresence initial={false} mode="popLayout" custom={direction}>
            <motion.div key={page} className="setup-pane" data-step={page}
              custom={direction} variants={{
                enter: (d: number) => ({ opacity: 0, x: reduced ? 0 : d * 115 }),
                leave: (d: number) => ({ opacity: 0, x: reduced ? 0 : -d * 115 }),
              }}
              initial="enter" animate={{ opacity: 1, x: 0 }} exit="leave"
              transition={{ duration: reduced ? 0 : .36, ease: [.22, .82, .28, 1] }}>
              <div className="setup-intro">
                {step.icon ? <span className="setup-symbol"><step.icon strokeWidth={1.7} /></span> : <span className="setup-mark" aria-hidden />}
                <h1 tabIndex={-1}>{step.title}</h1>
                <p>{step.sub}</p>
              </div>
              {page === 0 && <form className="setup-profile" id="atlas-profile" onSubmit={saveProfile}>
                <label>Your name
                  <input value={name} onChange={e => setName(e.target.value)} autoComplete="given-name"
                    placeholder="What should Atlas call you?" maxLength={40} />
                </label>
                <Appearance />
              </form>}
              {page === 1 && <ProviderForm initial={ai} onSaved={setAI} onNext={() => go(2)} onBusy={setBusy} />}
              {page === 2 && <StarterFiles {...fileProps} />}
              {last && <form id="atlas-marks" onSubmit={finish}>
                <MarksStep units={grades} imports={imports} edits={edits} onChange={setEdits} />
                <StarterFiles {...fileProps} marksOnly />
              </form>}
            </motion.div>
          </AnimatePresence>
        </div>
        {pending && <p role="status" className="setup-pending-note"><CircleHelp size={15} />
          {pendingCount === 1 ? 'One file needs its unit confirmed before you continue.' : `${pendingCount} files need their units confirmed before you continue.`}
        </p>}
        {error && <p role="alert" className="setup-error">{error}</p>}
        <footer className="setup-footer">
          {page > 0 && <button type="button" className="setup-back" disabled={busy} onClick={() => go(page - 1)}>
            <ChevronLeft size={17} /> Back
          </button>}
          <span className="setup-count" aria-live="polite">Step {page + 1} of {steps.length}</span>
          <button key={page} className="setup-next" type={page === 2 ? 'button' : 'submit'} form={forms[page] || undefined}
            disabled={busy || pending} onClick={page === 2 ? e => { e.preventDefault(); go(3) } : undefined}>
            {busy ? <Spinner /> : last ? <>Finish <Check size={17} /></> : <>Next <ArrowRight size={16} /></>}
          </button>
        </footer>
      </div>
    </main>
  )
}
