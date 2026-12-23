import React from 'react'
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react'
import { cls } from '../utils'
import './exam.css'

export interface MarkPoint { good: boolean; quote: string; why: string; fix: string }
export interface MarkCriterion { id: string; label: string; max: number; mark: number; band: number; bands: number; low: number; high: number; points: MarkPoint[] }
export interface Marked {
  status: 'marked' | 'unmarked'
  activity_id: string
  label: string
  max: number
  reason?: 'off' | 'short' | 'error'
  message?: string
  marked_by?: 'ai' | 'you'
  mark?: number
  low?: number
  high?: number
  score?: number
  criteria?: MarkCriterion[]
  next_fix?: string
}

function caveat(activityId: string) {
  if (activityId.startsWith('u3-')) return 'Unit 3 marks have only been checked against a few real ones. Use this to find what to fix, not to predict a grade.'
  if (activityId === 'u4-evaluation') return 'Evaluations are the hardest to mark, and weak ones often come out 2 or 3 marks too high. Use this to find what to fix, not to predict a grade.'
  return 'When we checked, about 8 in 10 real examiner marks fell inside this range. Use it to find what to fix, not to predict a grade.'
}

/** One marked activity: band and range per criterion, with the lines that earned or lost marks. */
export function MarkResult({ result }: { result: Marked }) {
  if (result.status !== 'marked') {
    return <div className="mk-note" role="status"><AlertTriangle size={16} /><span>{result.message}</span></div>
  }
  return (
    <div className="mk" role="status">
      <div className="mk-total">
        <strong>{result.low === result.high ? result.high : `${result.low}–${result.high}`}</strong>
        <span>out of {result.max}{result.marked_by === 'you' ? ' · marked by you' : ' · likely range, not an official mark'}</span>
      </div>
      {result.marked_by === 'ai' && <p className="mk-caveat">{caveat(result.activity_id)}</p>}
      {result.next_fix && <p className="mk-next"><b>Fix first:</b> {result.next_fix}</p>}
      {result.criteria?.map((c) => (
        <section key={c.id} className="mk-criterion">
          <header>
            <h4>{c.label}</h4>
            <span className={cls('badge', c.band === c.bands ? 'green' : c.band <= 1 ? 'red' : 'orange')}>
              {c.band ? `Band ${c.band} of ${c.bands}` : 'No marks yet'}
            </span>
          </header>
          {c.points.map((p, i) => (
            <div key={i} className={cls('mk-point', p.good ? 'good' : 'bad')}>
              {p.good ? <CheckCircle2 size={15} /> : <XCircle size={15} />}
              <div>
                {p.quote && <q>{p.quote}</q>}
                <p>{p.why}</p>
                {p.fix && <p className="mk-fix">{p.fix}</p>}
              </div>
            </div>
          ))}
        </section>
      ))}
    </div>
  )
}
