import type { GanttProject, GanttTask } from './ganttEngine'

// In Watch mode the worked project is revealed the way a learner builds it:
// blank sheet → calendar → first task → effort (function points) → resource →
// duration → cost → dependency → remaining work packages → milestone → review → export.

export function watchStage(steps: any[] | undefined, idx: number): { stage: string; ts: any } {
  const st = steps?.[Math.max(0, Math.min(idx, (steps?.length || 1) - 1))]
  const ts = st?.frame?.tool_state || {}
  return { stage: String(ts.stage || ''), ts }
}

function copy<T>(v: T): T { return JSON.parse(JSON.stringify(v)) as T }

export function buildWatchProject(full: GanttProject, idx: number, steps: any[] | undefined): GanttProject {
  const base = copy(full)
  const { stage, ts } = watchStage(steps, idx)
  const blank: GanttProject = { ...base, tasks: [], resources: [], cost_items: [] }
  if (!stage || stage === 'brief' || stage === 'calendar') return blank

  const states: any[] = (steps || []).map((s: any) => s?.frame?.tool_state || {})
  const find = (name: string) => states.find((x: any) => x.stage === name) || {}
  const taskState = find('task')
  const effortState = find('effort')
  const resourceState = find('resource')
  const depState = find('dependency')
  const order = ['task', 'effort', 'resource', 'duration', 'assignment_cost', 'dependency', 'schedule', 'milestone', 'summary', 'conflict', 'report']
  const rank = order.indexOf(stage)
  if (rank < 0) return base

  const anchorId = String(taskState.task_id || effortState.task_id || ts.task_id || '')
  const anchorFull: GanttTask | undefined = base.tasks.find(t => t.id === anchorId) || base.tasks.find(t => t.work_hours) || base.tasks[0]
  if (!anchorFull) return base
  const anchorBase: GanttTask = { ...anchorFull, predecessors: [], resource_ids: [], hours_by_resource: undefined, assignments: [] }
  const anchorRes = base.resources.find(r => r.id === (resourceState.resource_id || (anchorFull.resource_ids || [])[0])) || base.resources[0]

  // 1 — create the task row (name only, one day placeholder until effort is worked out)
  if (rank === 0) {
    return { ...blank, tasks: [{ ...anchorBase, work_hours: undefined, duration_days: 1 }] }
  }
  // 2 — turn function points into effort hours
  const hours = Number(effortState.work_hours ?? anchorFull.work_hours ?? 8)
  const effortTask: GanttTask = { ...anchorBase, work_hours: hours }
  if (rank === 1) {
    return { ...blank, tasks: [effortTask] }
  }
  // 3 — assign the named engineer and hourly rate
  const resources = anchorRes ? [anchorRes] : []
  const assignedTask: GanttTask = anchorRes
    ? { ...effortTask, resource_ids: [anchorRes.id], hours_by_resource: { [anchorRes.id]: hours } }
    : effortTask
  if (rank === 2) return { ...blank, resources, tasks: [assignedTask] }
  // 4 — duration in working days
  if (rank === 3) return { ...blank, resources, tasks: [assignedTask] }
  // 5 — labour + equipment costs for the first task
  const anchorCosts = (base.cost_items || []).filter(ci => ci.task_id === anchorId)
  if (rank === 4) return { ...blank, resources, tasks: [assignedTask], cost_items: anchorCosts }
  // 6 — link the next task with a finish-to-start dependency
  if (rank === 5) {
    const nextId = String(depState.task_id || '')
    const nextFull = base.tasks.find(t => t.id === nextId)
    if (!nextFull) return { ...blank, resources, tasks: [assignedTask], cost_items: anchorCosts }
    const nextResIds = nextFull.resource_ids || []
    const nextRes = base.resources.filter(r => nextResIds.includes(r.id))
    const allRes = [...resources]
    for (const r of nextRes) if (!allRes.some(x => x.id === r.id)) allRes.push(r)
    const depTask: GanttTask = {
      ...nextFull,
      predecessors: [{ id: anchorId, type: 'FS', lag: 0 }],
      resource_ids: nextResIds,
      hours_by_resource: nextFull.hours_by_resource,
    }
    const ids = new Set([anchorId, nextId])
    const costs = (base.cost_items || []).filter(ci => ci.task_id && ids.has(ci.task_id))
    return { ...blank, resources: allRes, tasks: [assignedTask, depTask], cost_items: costs }
  }
  // 7 onwards — the remaining work packages, milestone, summary, conflict and export use the full schedule
  return base
}

export function watchViewForStage(stage: string): {
  view: 'gantt' | 'resources' | 'reports'
  pane: 'sheet' | 'chart' | 'details'
  reportKey?: 'cost'
  critical?: boolean
  ribbon?: 'task' | 'resource' | 'project' | 'report'
} {
  switch (stage) {
    case 'brief': return { view: 'gantt', pane: 'chart', ribbon: 'task' }
    case 'calendar': return { view: 'gantt', pane: 'chart', ribbon: 'project' }
    case 'resource': return { view: 'gantt', pane: 'sheet', ribbon: 'resource' }
    case 'assignment_cost': return { view: 'gantt', pane: 'sheet', ribbon: 'resource' }
    case 'dependency': return { view: 'gantt', pane: 'chart', ribbon: 'task' }
    case 'schedule': return { view: 'gantt', pane: 'chart', ribbon: 'task' }
    case 'milestone': return { view: 'gantt', pane: 'chart', ribbon: 'task' }
    case 'summary': return { view: 'gantt', pane: 'chart', critical: true, ribbon: 'project' }
    case 'conflict': return { view: 'gantt', pane: 'chart', critical: true, ribbon: 'project' }
    case 'report': return { view: 'reports', pane: 'sheet', reportKey: 'cost', ribbon: 'report' }
    default: return { view: 'gantt', pane: 'sheet', ribbon: 'task' }
  }
}
