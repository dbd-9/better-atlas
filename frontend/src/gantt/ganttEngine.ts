/* Genuine scheduling engine for Atlas Gantt Studio (mirrors backend/app/gantt_engine.py).
 * All dates use UTC calendar days so DST never shifts a working day.
 */
export type DepType = 'FS' | 'SS' | 'FF' | 'SF'

export interface GanttCalendar {
  workdays: number[]
  hours_per_day: number
  holidays?: string[]
}

export interface GanttResource {
  id: string
  name: string
  role: string
  rate_per_hour: number
  available_hours_per_day?: number
  max_units?: number
  [key: string]: any
}

export interface GanttPredecessor {
  id: string
  type: DepType
  lag: number
}

export interface GanttAssignment {
  resource_id: string
  hours: number
  rate_per_hour?: number
  cost?: number
}

export interface GanttTask {
  id: string
  name: string
  parent_id?: string | null
  manual?: boolean
  start?: string
  milestone?: boolean
  duration_days?: number
  work_hours?: number | string
  predecessors?: (GanttPredecessor | string)[]
  assignments?: GanttAssignment[]
  resource_ids?: string[]
  resource_id?: string
  allowed_resource_ids?: string[]
  hours_by_resource?: Record<string, number>
  fixed_cost?: number
  notes?: string
  [key: string]: any
}

export interface GanttCostItem {
  id?: string
  name: string
  category?: string
  amount: number
  task_id?: string
  notes?: string
}

export interface GanttProject {
  id?: string
  name: string
  start_date: string
  deadline?: string
  budget?: number
  calendar?: GanttCalendar
  resources: GanttResource[]
  tasks: GanttTask[]
  cost_items?: GanttCostItem[]
  imported?: Record<string, any>
  [key: string]: any
}

export interface ComputedTask extends GanttTask {
  duration_days: number
  start: string
  finish: string
  predecessors: GanttPredecessor[]
  assignments: (GanttAssignment & { rate_per_hour: number; cost: number })[]
  work_hours: number
  labour_cost: number
  fixed_cost: number
  cost: number
  milestone: boolean
  manual: boolean
  summary: boolean
  outline_level: number
  resource_names?: string
}

export interface ComputedResource extends GanttResource {
  assigned_task_ids: string[]
  assigned_hours: number
  cost: number
  overload_dates: { date: string; hours: number; capacity: number }[]
  overloaded: boolean
  available: boolean
}

export interface ComputedProject {
  id: string
  name: string
  start_date: string
  deadline: string
  budget: number
  calendar: { workdays: number[]; hours_per_day: number; holidays: string[] }
  tasks: ComputedTask[]
  resources: ComputedResource[]
  cost_items: (GanttCostItem & { id: string; name: string; category: string; amount: number; task_id: string; notes: string })[]
  critical_path: string[]
  summary: {
    finish_date: string
    deadline: string
    late_calendar_days: number
    late_working_days: number
    labour_cost: number
    task_fixed_cost: number
    equipment_cost: number
    total_cost: number
    budget: number
    variance: number
    over_budget: boolean
    task_count: number
    resource_count: number
    overloaded_resources: string[]
  }
  warnings: string[]
}

const DAY_MS = 86400000

export function parseDate(s: string | Date): Date {
  if (s instanceof Date) return new Date(Date.UTC(s.getUTCFullYear(), s.getUTCMonth(), s.getUTCDate()))
  const [y, m, d] = String(s).slice(0, 10).split('-').map(Number)
  return new Date(Date.UTC(y || 2026, (m || 1) - 1, d || 1))
}
export function fmtDate(d: Date): string {
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`
}
export function addDays(d: Date, n: number): Date { return new Date(d.getTime() + n * DAY_MS) }
export function weekdayMon0(d: Date): number { return (d.getUTCDay() + 6) % 7 }
export function daysBetween(a: Date, b: Date): number { return Math.round((b.getTime() - a.getTime()) / DAY_MS) }
export function humanDate(iso: string, opts: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }): string {
  if (!iso) return '—'
  return parseDate(iso).toLocaleDateString('en-GB', { timeZone: 'UTC', ...opts })
}

export function calendarOf(project: Partial<GanttProject>): { workdays: Set<number>; hoursPerDay: number; holidays: Set<string>; holidaysList: string[] } {
  const cal = project.calendar || { workdays: [0, 1, 2, 3, 4], hours_per_day: 8 }
  const wd = new Set((cal.workdays && cal.workdays.length ? cal.workdays : [0, 1, 2, 3, 4]).map(Number))
  const hpd = Number(cal.hours_per_day || 8) > 0 ? Number(cal.hours_per_day || 8) : 8
  const holidaysList = (cal.holidays || []).map(h => String(h).slice(0, 10))
  return { workdays: wd, hoursPerDay: hpd, holidays: new Set(holidaysList), holidaysList }
}
function isWorking(d: Date, cal: { workdays: Set<number>; holidays: Set<string> }): boolean {
  return cal.workdays.has(weekdayMon0(d)) && !cal.holidays.has(fmtDate(d))
}
export function nextWorking(d: Date, cal: { workdays: Set<number>; holidays: Set<string> }): Date {
  let c = new Date(d.getTime()); let guard = 0
  while (!isWorking(c, cal)) { c = addDays(c, 1); if (++guard > 3700) throw new Error('Calendar has no working days') }
  return c
}
export function shiftWorking(d: Date, delta: number, cal: { workdays: Set<number>; holidays: Set<string> }): Date {
  if (delta === 0) return nextWorking(d, cal)
  let c = new Date(d.getTime())
  let rem = Math.abs(delta)
  const step = delta > 0 ? 1 : -1
  while (rem > 0) { c = addDays(c, step); if (isWorking(c, cal)) rem-- }
  return c
}
export function addWorkingDays(start: Date, days: number, cal: { workdays: Set<number>; holidays: Set<string> }): Date {
  let c = nextWorking(start, cal)
  let rem = Math.max(0, days - 1)
  while (rem > 0) { c = addDays(c, 1); if (isWorking(c, cal)) rem-- }
  return c
}
export function countWorkingDays(start: Date, finish: Date, cal: { workdays: Set<number>; holidays: Set<string> }): number {
  if (finish < start) return 0
  let n = 0; let c = new Date(start.getTime())
  while (c <= finish) { if (isWorking(c, cal)) n++; c = addDays(c, 1) }
  return n
}

function predsOf(task: GanttTask): GanttPredecessor[] {
  return (task.predecessors || []).map(p => typeof p === 'string' ? { id: p, type: 'FS' as DepType, lag: 0 } : ({ id: p.id, type: (['FS', 'SS', 'FF', 'SF'].includes(p.type) ? p.type : 'FS') as DepType, lag: Number(p.lag || 0) }))
}

function durationOf(task: GanttTask, hoursPerDay: number): number {
  if (task.milestone) return 0
  if (task.work_hours !== undefined && task.work_hours !== null && task.work_hours !== '') {
    const h = Number(task.work_hours)
    if (h > 0) return Math.max(1, Math.ceil(h / hoursPerDay - 1e-9))
  }
  return Math.max(0, Math.round(Number(task.duration_days || 0)))
}

function outlineLevel(tid: string, byId: Map<string, GanttTask>): number {
  let level = 0; let cur = byId.get(tid); const seen = new Set<string>()
  while (cur?.parent_id && byId.has(String(cur.parent_id)) && !seen.has(String(cur.parent_id))) {
    seen.add(String(cur.parent_id)); level++; cur = byId.get(String(cur.parent_id))
  }
  return level
}

export function computeProject(input: GanttProject): ComputedProject {
  const project: GanttProject = JSON.parse(JSON.stringify(input || {}))
  const cal = calendarOf(project)
  const calObj = { workdays: cal.workdays, holidays: cal.holidays }
  const startDate = nextWorking(parseDate(project.start_date || '2023-01-09'), calObj)
  const budget = Number(project.budget || 0)
  const tasksIn = (project.tasks || []).filter(t => t && t.id)
  const byId = new Map(tasksIn.map(t => [String(t.id), t]))
  const order = new Map(tasksIn.map((t, i) => [String(t.id), i]))
  const resourcesIn = (project.resources || []).filter(r => r && r.id)
  const resById = new Map(resourcesIn.map(r => [String(r.id), r]))
  const computed = new Map<string, ComputedTask>()
  const visiting = new Set<string>()

  const computeTask = (tid: string): ComputedTask => {
    if (computed.has(tid)) return computed.get(tid)!
    if (visiting.has(tid)) throw new Error(`Circular dependency involving task ${tid}`)
    visiting.add(tid)
    const task = byId.get(tid)!
    const duration = durationOf(task, cal.hoursPerDay)
    const predLinks = predsOf(task).filter(p => byId.has(p.id))
    let start: Date
    if (task.manual && task.start) {
      start = nextWorking(parseDate(task.start), calObj)
    } else {
      start = startDate
      for (const link of predLinks) {
        const pred = computeTask(link.id)
        const pStart = parseDate(pred.start)
        const pFinish = parseDate(pred.finish)
        const lag = Number(link.lag || 0)
        let cand: Date
        if (link.type === 'FS') cand = shiftWorking(pFinish, 1 + lag, calObj)
        else if (link.type === 'SS') cand = shiftWorking(pStart, lag, calObj)
        else if (link.type === 'FF') {
          const targetFinish = shiftWorking(pFinish, lag, calObj)
          cand = shiftWorking(targetFinish, -Math.max(0, duration - 1), calObj)
        } else {
          const targetFinish = shiftWorking(pStart, lag, calObj)
          cand = shiftWorking(targetFinish, -Math.max(0, duration - 1), calObj)
        }
        cand = nextWorking(cand, calObj)
        if (cand > start) start = cand
      }
    }
    const finish = duration > 0 ? addWorkingDays(start, duration, calObj) : start
    let assignments: (GanttAssignment & { rate_per_hour: number; cost: number })[] = []
    const rawAssignments = task.assignments
    if (Array.isArray(rawAssignments) && rawAssignments.length) {
      for (const a of rawAssignments) {
        if (!a?.resource_id || !resById.has(String(a.resource_id))) continue
        const rid = String(a.resource_id)
        const hours = Number(a.hours ?? task.work_hours ?? duration * cal.hoursPerDay) || 0
        assignments.push({ resource_id: rid, hours: round2(hours), rate_per_hour: 0, cost: 0 })
      }
    } else {
      const rids = (task.resource_ids || (task.resource_id ? [task.resource_id] : [])).map(String).filter(r => resById.has(r))
      if (rids.length) {
        const totalHours = Number(task.work_hours || duration * cal.hoursPerDay)
        const share = totalHours / rids.length
        assignments = rids.map(rid => ({ resource_id: rid, hours: round2(share), rate_per_hour: 0, cost: 0 }))
      }
    }
    let labour = 0
    assignments = assignments.map(a => {
      const rate = Number(resById.get(a.resource_id)?.rate_per_hour || 0)
      const cost = round2(a.hours * rate)
      labour += cost
      return { ...a, rate_per_hour: rate, cost }
    })
    const fixedCost = Number(task.fixed_cost || 0)
    const out: ComputedTask = {
      ...task,
      id: tid,
      name: String(task.name || tid),
      duration_days: duration,
      start: fmtDate(start),
      finish: fmtDate(finish),
      predecessors: predLinks,
      assignments,
      work_hours: round2(assignments.reduce((s, a) => s + a.hours, 0)),
      labour_cost: round2(labour),
      fixed_cost: round2(fixedCost),
      cost: round2(labour + fixedCost),
      milestone: !!task.milestone,
      manual: !!task.manual,
      notes: String(task.notes || ''),
      summary: false,
      outline_level: outlineLevel(tid, byId),
    }
    visiting.delete(tid)
    computed.set(tid, out)
    return out
  }

  for (const t of tasksIn) computeTask(String(t.id))

  const children = new Map<string, string[]>()
  for (const t of tasksIn) {
    if (t.parent_id && computed.has(String(t.parent_id))) {
      const pid = String(t.parent_id)
      if (!children.has(pid)) children.set(pid, [])
      children.get(pid)!.push(String(t.id))
    }
  }
  const sortedIds = [...computed.keys()].sort((a, b) => (order.get(b) || 0) - (order.get(a) || 0))
  for (const tid of sortedIds) {
    const node = computed.get(tid)!
    const kids = (children.get(tid) || []).map(k => computed.get(k)!).filter(Boolean)
    if (kids.length) {
      node.summary = true
      node.start = kids.map(k => k.start).sort()[0]
      node.finish = kids.map(k => k.finish).sort().slice(-1)[0]
      node.duration_days = countWorkingDays(parseDate(node.start), parseDate(node.finish), calObj)
      node.work_hours = round2(kids.reduce((s, k) => s + k.work_hours, 0))
      node.labour_cost = round2(kids.reduce((s, k) => s + k.labour_cost, 0))
      node.fixed_cost = round2(kids.reduce((s, k) => s + k.fixed_cost, 0))
      node.cost = round2(kids.reduce((s, k) => s + k.cost, 0))
    }
  }

  const costItemsIn = (project.cost_items || []).filter(c => c && c.name)
  const costItems = costItemsIn.map((c, idx) => ({
    id: String(c.id || `cost-${idx + 1}`), name: String(c.name), category: String(c.category || 'Equipment'),
    amount: round2(Number(c.amount || 0)), task_id: String(c.task_id || ''), notes: String(c.notes || ''),
  }))
  const equipmentTotal = round2(costItems.reduce((s, c) => s + c.amount, 0))

  const resourcesOut: ComputedResource[] = []
  const dailyLoads = new Map<string, Map<string, number>>()
  for (const r of resourcesIn) {
    const rid = String(r.id)
    const rate = Number(r.rate_per_hour || 0)
    const avail = Number(r.available_hours_per_day || cal.hoursPerDay)
    const maxUnits = Number(r.max_units || 1)
    let hours = 0; let cost = 0; const assignedTaskIds: string[] = []
    for (const t of computed.values()) {
      if (t.summary) continue
      for (const a of t.assignments) {
        if (a.resource_id !== rid) continue
        hours += a.hours; cost += a.cost; assignedTaskIds.push(t.id)
        const daily = t.duration_days ? a.hours / t.duration_days : 0
        if (daily > 0) {
          let cur = parseDate(t.start); const fin = parseDate(t.finish)
          while (cur <= fin) {
            if (isWorking(cur, calObj)) {
              if (!dailyLoads.has(rid)) dailyLoads.set(rid, new Map())
              const key = fmtDate(cur)
              dailyLoads.get(rid)!.set(key, (dailyLoads.get(rid)!.get(key) || 0) + daily)
            }
            cur = addDays(cur, 1)
          }
        }
      }
    }
    const overloadDates: { date: string; hours: number; capacity: number }[] = []
    for (const [date, load] of [...(dailyLoads.get(rid) || new Map()).entries()].sort()) {
      if (load > avail * maxUnits + 0.01) overloadDates.push({ date, hours: round2(load), capacity: round2(avail * maxUnits) })
    }
    resourcesOut.push({
      ...r, id: rid, name: String(r.name || rid), role: String(r.role || ''),
      rate_per_hour: rate, available_hours_per_day: avail, max_units: maxUnits,
      assigned_task_ids: assignedTaskIds, assigned_hours: round2(hours), cost: round2(cost),
      overload_dates: overloadDates, overloaded: overloadDates.length > 0, available: hours === 0,
    })
  }

  const leaves = [...computed.values()].filter(t => !t.summary)
  const labourTotal = round2(leaves.reduce((s, t) => s + t.labour_cost, 0))
  const taskFixedTotal = round2(leaves.reduce((s, t) => s + t.fixed_cost, 0))
  const total = round2(labourTotal + taskFixedTotal + equipmentTotal)
  const variance = round2(budget - total)
  const finishDates = leaves.map(t => parseDate(t.finish)).sort((a, b) => a.getTime() - b.getTime())
  const finishDate = finishDates.length ? finishDates[finishDates.length - 1] : startDate
  const deadline = project.deadline ? parseDate(project.deadline) : null
  let lateCalendar = 0; let lateWorking = 0
  if (deadline && finishDate > deadline) {
    lateCalendar = daysBetween(deadline, finishDate)
    let c = addDays(deadline, 1)
    while (c <= finishDate) { if (isWorking(c, calObj)) lateWorking++; c = addDays(c, 1) }
  }
  const criticalPath = computeCriticalPath(leaves, calObj, startDate)
  const warnings: string[] = []
  for (const r of resourcesOut) if (r.overloaded) warnings.push(`${r.name} is overallocated on ${r.overload_dates.length} working day(s).`)
  if (variance < -0.005) warnings.push(`Forecast is £${Math.abs(variance).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} over the £${budget.toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} budget.`)
  if (deadline && finishDate > deadline) warnings.push(`Forecast finishes ${fmtDate(finishDate)}, after the ${fmtDate(deadline)} deadline.`)

  return {
    id: project.id || '', name: project.name || 'Untitled project',
    start_date: fmtDate(startDate), deadline: deadline ? fmtDate(deadline) : '', budget,
    calendar: { workdays: [...cal.workdays].sort(), hours_per_day: cal.hoursPerDay, holidays: cal.holidaysList },
    tasks: tasksIn.map(t => computed.get(String(t.id))!),
    resources: resourcesOut, cost_items: costItems, critical_path: criticalPath,
    summary: {
      finish_date: fmtDate(finishDate), deadline: deadline ? fmtDate(deadline) : '',
      late_calendar_days: lateCalendar, late_working_days: lateWorking,
      labour_cost: labourTotal, task_fixed_cost: taskFixedTotal, equipment_cost: equipmentTotal,
      total_cost: total, budget, variance, over_budget: variance < -0.005,
      task_count: leaves.length, resource_count: resourcesOut.length,
      overloaded_resources: resourcesOut.filter(r => r.overloaded).map(r => r.id),
    },
    warnings,
  }
}

function computeCriticalPath(leaves: ComputedTask[], calObj: { workdays: Set<number>; holidays: Set<string> }, projectStart: Date): string[] {
  if (!leaves.length) return []
  const idx = (iso: string) => {
    const d = parseDate(iso)
    if (d <= projectStart) return 0
    return Math.max(0, countWorkingDays(projectStart, d, calObj) - 1)
  }
  const earlyStart = new Map<string, number>(); const earlyFinish = new Map<string, number>()
  for (const t of leaves) { earlyStart.set(t.id, idx(t.start)); earlyFinish.set(t.id, idx(t.finish)) }
  const projectFinish = Math.max(...leaves.map(t => earlyFinish.get(t.id)!))
  const lateFinish = new Map<string, number>(); for (const t of leaves) lateFinish.set(t.id, projectFinish)
  for (let iter = 0; iter < leaves.length + 2; iter++) {
    let changed = false
    for (const t of [...leaves].reverse()) {
      let latest = lateFinish.get(t.id)!
      for (const succ of leaves) {
        for (const link of succ.predecessors) {
          if (link.id !== t.id) continue
          const lag = Number(link.lag || 0)
          const succLate = lateFinish.get(succ.id)!
          const dur = Math.max(0, t.duration_days - 1)
          let maxFinish: number
          if (link.type === 'FS') maxFinish = (succ.manual ? earlyStart.get(succ.id)! : succLate) - 1 - lag
          else if (link.type === 'SS') maxFinish = (succ.manual ? earlyStart.get(succ.id)! : succLate - Math.max(1, succ.duration_days) + 1) - lag + dur
          else if (link.type === 'FF') maxFinish = (succ.manual ? earlyFinish.get(succ.id)! : succLate) - lag
          else maxFinish = (succ.manual ? earlyFinish.get(succ.id)! : succLate) - lag + dur
          if (maxFinish < latest) latest = maxFinish
        }
      }
      if (latest !== lateFinish.get(t.id)) { lateFinish.set(t.id, latest); changed = true }
    }
    if (!changed) break
  }
  const critical = leaves.filter(t => (lateFinish.get(t.id)! - earlyFinish.get(t.id)!) <= 0).map(t => t.id)
  return critical.length ? critical : leaves.filter(t => earlyFinish.get(t.id) === projectFinish).map(t => t.id)
}

function round2(n: number): number { return Math.round((Number(n) || 0) * 100) / 100 }

export function money(n: number): string {
  return `£${Number(n || 0).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function moveTask(project: GanttProject, taskId: string, newStart: string): GanttProject {
  const out: GanttProject = JSON.parse(JSON.stringify(project))
  const t = out.tasks.find(x => x.id === taskId)
  if (t) { t.manual = true; t.start = newStart }
  return out
}

export function assignResourceToTask(project: GanttProject, taskId: string, resourceId: string): GanttProject {
  const out: GanttProject = JSON.parse(JSON.stringify(project))
  const res = out.resources.find(r => r.id === resourceId)
  const t = out.tasks.find(x => x.id === taskId)
  if (!t || !res) return out
  const oldHours = t.assignments?.reduce((s, a) => s + Number(a.hours || 0), 0) || Number(t.work_hours || 0) || Number(t.duration_days || 0) * Number(out.calendar?.hours_per_day || 8)
  const hours = t.hours_by_resource?.[resourceId] ?? oldHours
  t.assignments = [{ resource_id: resourceId, hours }]
  t.work_hours = hours
  t.resource_ids = [resourceId]
  delete t.resource_id
  return out
}

export interface BudgetAlternative {
  id: string
  kind: 'reassign' | 'remove_cost'
  task_id: string
  task_name: string
  from_resource: string
  from_resource_name: string
  to_resource: string
  to_resource_name: string
  label: string
  cost: number
  delta_cost: number
  delta_hours: number
  finish_date: string
  late_working_days: number
  over_budget: boolean
  fits_budget: boolean
  shortfall: number
  project: GanttProject
  computed: ComputedProject
}

export function budgetAlternatives(project: GanttProject, computed: ComputedProject, budgetOverride?: number): BudgetAlternative[] {
  const budget = budgetOverride ?? Number(project.budget || 0)
  const options: BudgetAlternative[] = []
  const seen = new Set<string>()
  for (const t of computed.tasks) {
    if (t.summary || t.milestone) continue
    const currentIds = t.assignments.map(a => a.resource_id)
    if (!currentIds.length) continue
    const currentId = currentIds[0]
    const allowed = t.allowed_resource_ids?.length ? t.allowed_resource_ids : project.resources.map(r => r.id)
    const currentHours = t.assignments.reduce((s, a) => s + Number(a.hours || 0), 0)
    for (const rid of allowed) {
      if (rid === currentId) continue
      const r = project.resources.find(x => x.id === rid)
      if (!r) continue
      const newHours = t.hours_by_resource?.[rid] ?? currentHours
      const candidate = assignResourceToTask(project, t.id, rid)
      if (t.hours_by_resource?.[rid] !== undefined) {
        const ct = candidate.tasks.find(x => x.id === t.id)!
        ct.work_hours = newHours
        ct.assignments = [{ resource_id: rid, hours: newHours }]
      }
      const comp = computeProject({ ...candidate, budget })
      const delta = round2(comp.summary.total_cost - computed.summary.total_cost)
      if (delta >= -0.005) continue
      const key = `${t.id}:${rid}`
      if (seen.has(key)) continue
      seen.add(key)
      const fromR = project.resources.find(x => x.id === currentId)
      options.push({
        id: `alt-${t.id}-${rid}`, kind: 'reassign', task_id: t.id, task_name: t.name,
        from_resource: currentId, from_resource_name: fromR?.name || currentId,
        to_resource: rid, to_resource_name: r.name,
        label: `Reassign “${t.name}” from ${fromR?.name || currentId} to ${r.name} (${r.role})`,
        cost: comp.summary.total_cost, delta_cost: delta, delta_hours: round2(newHours - currentHours),
        finish_date: comp.summary.finish_date, late_working_days: comp.summary.late_working_days,
        over_budget: comp.summary.over_budget, fits_budget: comp.summary.total_cost <= budget + 0.005,
        shortfall: round2(Math.max(0, comp.summary.total_cost - budget)),
        project: candidate, computed: comp,
      })
    }
  }
  // Only qualified staff reassignments are suggested automatically. Required equipment
  // and scope changes need an explicit sponsor/learner decision, never a silent removal.
  return options.sort((a, b) => (a.over_budget === b.over_budget ? a.cost - b.cost : a.over_budget ? 1 : -1)).slice(0, 6)
}

export function parseProjectFileJson(project: any): GanttProject {
  return {
    id: project.id || 'project', name: project.name || 'Untitled project', start_date: project.start_date || new Date().toISOString().slice(0, 10),
    deadline: project.deadline || '', budget: Number(project.budget || 0),
    calendar: project.calendar || { workdays: [0, 1, 2, 3, 4], hours_per_day: 8, holidays: [] },
    resources: (project.resources || []).map((r: any) => ({ ...r, rate_per_hour: Number(r.rate_per_hour || 0) })),
    tasks: (project.tasks || []).map((t: any) => ({ ...t })),
    cost_items: (project.cost_items || []).map((c: any) => ({ ...c, amount: Number(c.amount || 0) })),
    imported: project.imported,
  }
}
