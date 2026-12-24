import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Scale, XCircle } from 'lucide-react'
import { get, post } from '../api'
import { useToast } from '../components/toast'
import { ErrorState, Spinner } from '../components/ui'
import { cls } from '../utils'
import '../exam/exam.css'

interface Band { band: number; low: number; high: number; text: string }
interface Example { id: string; activity_id: string; label: string; max: number; bands: number; answer: string; source: string; shown: string; rubric: { bands: Band[] } }
interface Verdict { right: boolean; off: number; mark: number; max: number; band: number; commentary: string; source: string }

export default function ExaminerLab({ unit }: { unit: 'unit3' | 'unit4' }) {
  const navigate = useNavigate()
  const { toast } = useToast()
  const [items, setItems] = useState<Example[] | null>(null)
  const [error, setError] = useState('')
  const [index, setIndex] = useState(0)
  const [verdict, setVerdict] = useState<Verdict | null>(null)
  const [picked, setPicked] = useState(0)
  const [busy, setBusy] = useState(false)
  const [tally, setTally] = useState({ right: 0, seen: 0 })
  const topRef = useRef<HTMLDivElement>(null)

  const load = () => {
    setError('')
    get(`/practice/examiner?unit_id=${unit}`).then((d) => { setItems(d.examples); setTally({ right: d.right, seen: d.seen }) }).catch((e) => setError(e.message))
  }
  useEffect(load, [unit])

  if (error) return <div className="card"><ErrorState message={error} onRetry={load} /></div>
  if (!items) return <div className="card card-pad"><div className="empty-state"><Spinner size={22} /><p>Reading your examiner reports…</p></div></div>
  if (!items.length) {
    return (
      <div className="card card-pad"><div className="empty-state">
        <div className="empty-icon"><Scale /></div>
        <h3>No marked answers yet</h3>
        <p>{unit === 'unit3' ? 'Unit 3 answers are pictures in the reports, so they need typing up before Atlas can use them.' : 'Add Unit 4 examiner reports to your Library. Atlas pulls out the student answers and their marks.'}</p>
        <button className="btn btn-primary" onClick={() => navigate('/library')}>Open Library</button>
      </div></div>
    )
  }

  const item = items[index % items.length]
  const guess = async (band: number) => {
    if (busy || verdict) return
    setBusy(true); setPicked(band)
    try {
      const v = await post('/practice/examiner/guess', { id: item.id, band })
      setVerdict(v)
      if (v.reward) {
        setTally((t) => ({ right: t.right + (v.right ? 1 : 0), seen: t.seen + 1 }))
        window.dispatchEvent(new CustomEvent('atlas:progress-updated', { detail: { source: 'examiner' } }))
      }
    } catch (e: any) {
      toast(e.message || 'Could not check that guess', 'error')
    } finally {
      setBusy(false)
    }
  }
  const next = () => { setVerdict(null); setPicked(0); setIndex((i) => i + 1); topRef.current?.scrollIntoView({ block: 'start' }) }

  return (
    <div className="ex-lab" ref={topRef}>
      <div className="card card-pad ex-answer">
        <header>
          <div>
            <h2>{item.label}</h2>
            <p className="card-sub">A real student answer, marked out of {item.max}. Tables and screenshots are shown as text.{item.shown && ` Shown here: ${item.shown.charAt(0).toLowerCase()}${item.shown.slice(1)}.`}</p>
          </div>
          <span className="badge outline">{tally.right} right of {tally.seen}</span>
        </header>
        <pre className={cls(['u4-evaluation', 'u3-email'].includes(item.activity_id) && 'prose')} tabIndex={0} aria-label="Student answer">{item.answer}</pre>
      </div>
      <div className="card card-pad ex-guess">
        <h3>{verdict ? (verdict.right ? 'You agreed with the examiner' : 'The examiner disagreed') : 'Which band did it get?'}</h3>
        {verdict && (
          <div className="ex-verdict" role="status">
            <strong>{verdict.mark}/{verdict.max} · band {verdict.band}</strong>
            <p>{verdict.commentary}</p>
            <small>{verdict.source}</small>
          </div>
        )}
        <div className="ex-bands">
          {item.rubric.bands.map((b) => {
            const actual = verdict && b.band === Math.max(1, verdict.band)
            return (
              <button key={b.band} className={cls('ex-band', actual && 'right', verdict && !actual && picked === b.band && 'wrong')} disabled={busy || Boolean(verdict)} onClick={() => guess(b.band)}>
                <span className="ex-band-top"><b>Band {b.band}</b><small>{b.low === b.high ? b.low : `${b.low}–${b.high}`} marks</small>{actual ? <CheckCircle2 size={16} /> : verdict && picked === b.band ? <XCircle size={16} /> : null}</span>
                <span>{b.text}</span>
              </button>
            )
          })}
        </div>
        {verdict && <button className="btn btn-primary" onClick={next}>Next answer <ArrowRight /></button>}
      </div>
    </div>
  )
}
