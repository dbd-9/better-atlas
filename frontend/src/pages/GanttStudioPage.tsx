import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { get } from '../api'
import { ErrorState } from '../components/ui'
import GanttStudio from '../gantt/GanttStudio'
import type { GanttProject } from '../gantt/ganttEngine'

const CACHE_KEY = 'atlas:gantt-last-project'

export default function GanttStudioPage() {
  const [project, setProject] = useState<GanttProject | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    setError('')
    get('/holdmyhand/lessons/u3-jan2023-smart-town').then((lesson) => {
      if (cancelled) return
      const act = (lesson.activities || []).find((a: any) => a.id === 'u3-a2-planning')
      const base = act?.worked?.project
      if (!base) throw new Error('Smart town project baseline is unavailable.')
      setProject(JSON.parse(JSON.stringify(base)))
    }).catch((e) => {
      if (cancelled) return
      try {
        const raw = localStorage.getItem(CACHE_KEY)
        if (raw) { setProject(JSON.parse(raw)); return }
      } catch {}
      setError(e?.message || 'Could not load the Gantt project')
    })
    return () => { cancelled = true }
  }, [attempt])

  if (error) return <div className="page"><div className="card card-pad"><ErrorState message={error} onRetry={() => setAttempt(a => a + 1)} /></div></div>
  if (!project) return <div className="setup-stage"><div className="empty-state"><Loader2 className="spin" size={24} /><p>Opening Gantt Studio…</p></div></div>
  return (
    <GanttStudio
      initialProject={project}
      mode="standalone"
      backHref="/"
      backLabel="Back to Atlas"
      onChange={(p) => { try { localStorage.setItem(CACHE_KEY, JSON.stringify(p)) } catch {} }}
    />
  )
}
