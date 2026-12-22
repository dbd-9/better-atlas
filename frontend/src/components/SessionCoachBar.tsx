import { useLocation, useNavigate } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Compass, Pause, Play, X } from 'lucide-react'
import { formatSessionClock, useGuidedSession } from '../sessionContext'
import { cls } from '../utils'

export default function SessionCoachBar() {
  const { session, nextStep, togglePause, endSession } = useGuidedSession()
  const location = useLocation()
  const navigate = useNavigate()

  if (!session || session.status !== 'active') return null
  // Full runner already shows everything on /session
  if (location.pathname === '/session') return null

  const idx = session.current_index
  const block = session.blocks[idx]
  if (!block) return null

  const checked = session.checked_steps[String(idx)] || []
  const nextMicro = block.steps.find((_, i) => !checked.includes(i)) || block.done_criteria
  const currentFullRoute = location.pathname + location.search
  const onTargetRoute = block.route && currentFullRoute === block.route

  return (
    <div className={cls('coach-bar', session.paused && 'paused')} role="region" aria-label="Guided session coach">
      <div className="coach-bar-left">
        <span className="coach-step-pill">
          <span className={cls('dot', block.unit_id === 'unit3' ? 'unit3' : 'unit4')} />
          Step {idx + 1}/{session.blocks.length}
        </span>
        <div className="coach-bar-text">
          <div className="coach-bar-title">
            <strong>{block.title}</strong>
            <span className="coach-bar-clock">{formatSessionClock(session.step_seconds_left)}</span>
          </div>
          <div className="coach-bar-next">
            <span>Next:</span> {nextMicro}
          </div>
        </div>
      </div>

      <div className="coach-bar-actions">
        {block.route && !onTargetRoute && (
          <button className="btn btn-secondary btn-sm" onClick={() => navigate(block.route)}>
            Open task <ArrowRight />
          </button>
        )}
        <button className="btn btn-ghost btn-sm" onClick={() => navigate('/session')} title="Open full guided session view">
          <Compass /> Coach view
        </button>
        <button className="btn btn-primary btn-sm" onClick={nextStep}>
          <CheckCircle2 /> {idx + 1 >= session.blocks.length ? 'Finish session' : 'Done → Next'}
        </button>
        <button className="icon-btn" onClick={togglePause} title={session.paused ? 'Resume timer' : 'Pause timer'} aria-label={session.paused ? 'Resume timer' : 'Pause timer'}>
          {session.paused ? <Play /> : <Pause />}
        </button>
        <button className="icon-btn" onClick={() => endSession('ended')} title="End guided session" aria-label="End guided session">
          <X />
        </button>
      </div>
    </div>
  )
}
