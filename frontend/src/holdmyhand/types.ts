export type HmMode = 'watch' | 'guided' | 'exam'
export type HmScope = 'full' | 'focused'
export type HmDepth = 'concise' | 'standard' | 'detailed' | 'extremely_detailed'
export type HmPauseFor = 'prediction' | 'input' | 'retry' | 'output'

/** Deterministic state visible at a teaching step. Omit fields that are irrelevant to the tool. */
export interface HmFrame {
  /** Cumulative flowchart shape ids visible at this step. */
  node_ids?: string[]
  /** Cumulative flowchart edge ids visible at this step. */
  edge_ids?: string[]
  /** Ids (nodes or edges) that changed or are being taught at this step. */
  active_ids?: string[]
  /** One-based inclusive range of worked Python lines active at this step. */
  python_lines?: [number, number]
  /** One-based inclusive range of worked pseudocode lines active at this step. */
  pseudocode_lines?: [number, number]
  /** Number of worked Python lines revealed so far (1..n). */
  python_until?: number
  /** Number of worked pseudocode lines revealed so far (1..n). */
  pseudocode_until?: number
  variables?: Record<string, any>
  outputs?: string[]
  /** Tool-specific visible state (for example a Gantt cell, a test-plan row or a PID section). */
  tool_state?: Record<string, any>
}

export interface HmStep {
  id: string
  title: string
  goal: string
  evidence: { page: number | string; quote: string; explanation: string }
  starting_point: string
  demonstration: { summary: string }
  prediction: { prompt: string; answer: string; explanation: string }
  result: { before: string; after: string; check: string }
  why: string
  depth: Record<HmDepth, string>
  hints: string[]
  error_recovery: { pattern: string; response: string; repair: string }[]
  assessment_link: string
  transfer: string
  /** Stable ids from lesson.requirements (and annotation requirement_ids) linked to this step. */
  requirement_ids?: string[]
  /** When the step should stop for learner thinking or input. */
  pause_for?: HmPauseFor
  /** Deterministic visible state for this step. */
  frame?: HmFrame
}

export interface HmRect {
  x: number
  y: number
  w: number
  h: number
}

/** Stable text anchor for a paper phrase; page is one-based. */
export interface HmTextAnchor {
  quote: string
  prefix?: string
  suffix?: string
  page?: number
}

export interface HmAnnotation {
  id: string
  page: number
  rect: HmRect
  quote: string
  label: string
  explanation: string
  activity_id: string
  layer?: string
  kind?: string
  colour?: string
  text?: string
  points?: { x: number; y: number }[] | number[][]
  /** Optional multiple per-line rectangles in normalized page coordinates. */
  rects?: HmRect[]
  /** Stable quote/prefix/suffix anchor so highlights can be restored after reflow or reload. */
  anchor?: HmTextAnchor
  /** Requirement ids from lesson.requirements that this annotation evidences. */
  requirement_ids?: string[]
  /** Every activity that may surface this annotation (activity_id remains for older packs). */
  activity_ids?: string[]
}

/** One paper requirement shared across activities. Ids are stable inside a lesson pack. */
export interface HmRequirement {
  id: string
  title: string
  page: number
  quote: string
  description?: string
  activity_ids: string[]
  annotation_ids?: string[]
}

export interface HmCheck { id: string; label: string; type?: string }

export interface HmActivity {
  id: string
  number: number
  part: string
  title: string
  short_title: string
  marks: number
  advised_minutes: number
  tool: string
  submission?: string
  requirement: string
  brief: string
  steps: HmStep[]
  worked: Record<string, any>
  checks: HmCheck[]
  mark_bands: { band: string; marks: string; descriptor: string }[]
  assessment_note?: string
  examiner_evidence: { label: string; source: string; finding: string; lesson?: string; cross_series?: boolean; file_id?: string }[]
  common_mistakes: { mistake: string; why: string; fix: string }[]
  transfer?: { prompt: string; answer: string }
  runnable?: boolean
  /** Stable practice family grouping (e.g. u4-parcel, u4-cinema) and human title. */
  family_id?: string
  family_title?: string
  /** Optional deterministic grading hints for non-typing scenarios. */
  grading?: Record<string, any>
}

export interface HmLesson {
  id: string
  unit_id: 'unit3' | 'unit4'
  source_kind: 'original' | 'generated'
  lesson_version: string
  /** Versioned pack contract. Older downloaded packs may omit this. */
  pack_version?: string
  family_id?: string
  family_title?: string
  title: string
  subtitle: string
  paper_ref: string
  paper_code: string
  series: string
  file_id: string
  file_name: string
  source_docs: { role: string; file_id: string; name: string; pages: number; status: string; note?: string; available?: boolean; raw_url?: string; download_url?: string; library_url?: string; missing_note?: string; identity_note?: string; sha256?: string; stored_name?: string; unit_id?: string }[]
  source_status: Record<string, any>
  total_marks: number
  duration: Record<string, any>
  variant_seed?: number | null
  variation_notes: string[]
  facts: Record<string, any>
  requirements?: HmRequirement[]
  annotations: HmAnnotation[]
  activities: HmActivity[]
  examiner_examples: any[]
  official_document_notes?: Record<string, any>
  planning_note_correction?: string
  download_manifest?: Record<string, any>
}

export interface HmTimer {
  enabled: boolean
  label?: string
  rule?: string
  duration_mode?: string
  source_label?: string
  base_minutes?: number
  extra_time_percent?: number
  extra_minutes?: number
  effective_minutes?: number
  formula?: string
  reminders?: boolean
  sound?: boolean
  allow_pause?: boolean
  hide_clock?: boolean
  warnings?: number[]
  started_at?: string | null
  paused?: boolean
  paused_at?: string | null
  paused_seconds?: number
  elapsed_seconds?: number
  expired?: boolean
  expired_reminder_shown?: boolean
  continued_untimed?: boolean
}

export interface HmSession {
  id: string
  lesson_id: string
  paper_id: string
  unit_id: string
  mode: HmMode
  scope: HmScope
  activity_id: string
  scenario_id: string
  paper_version: string
  device_id: string
  status: 'in_progress' | 'submitted' | 'completed'
  version: number
  timer: HmTimer
  state: Record<string, any>
  result: Record<string, any>
  created_at: string
  updated_at: string
  submitted_at: string
  pending?: boolean
  offline_only?: boolean
  server_version?: number
}

export interface HmCheckResult {
  id: string
  label: string
  status: 'pass' | 'partial' | 'missing' | 'info'
  detail: string
  evidence?: any
}

export interface HmEvaluation {
  activity_id?: string
  title?: string
  marks_available?: number
  mode?: string
  checks: HmCheckResult[]
  first_error?: { id: string; label: string; detail: string; evidence?: any } | null
  estimate?: Record<string, any>
  worked_comparison?: string
  status?: string
  passed?: number
  partial?: number
  missing?: number
  total_checks?: number
  next_steps?: string[]
  assessment_note?: string
  examiner_evidence?: any[]
  mark_bands?: any[]
  official_marks?: Record<string, any>
  [key: string]: any
}

export interface HmSubmissionResult {
  kind: string
  mode: string
  scope: string
  activity_id?: string
  lesson_id: string
  lesson_version: string
  generated_at: string
  activities: HmEvaluation[]
  summary: { activities: number; checks_total: number; passed: number; partial: number; missing: number; complete: boolean; headline: string }
  overall_estimate: Record<string, any>
  official_marks: Record<string, any>
  evidence_boundary: string
  mastery?: Record<string, any>
  submission_id?: string
  recorded?: boolean
  [key: string]: any
}
