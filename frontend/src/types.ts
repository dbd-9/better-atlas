export type UnitId = 'unit3' | 'unit4' | 'inbox' | 'exams'

export interface ExamSession {
  id: string
  unit_id: 'unit3' | 'unit4'
  label: string
  part: string
  date: string
  start_time: string
  end_time: string
  room: string
  sort: number
  start_iso: string
  end_iso: string
  starts_in_seconds?: number
  is_live?: boolean
}

export interface PlanTask {
  key: string
  slot: string
  title: string
  unit_id: string
  minutes: number
  route: string
  detail: string
  kind: string
  done: boolean
  date: string
}

export interface Plan {
  date: string
  phase: string
  phase_label: string
  paused: boolean
  daily_cap: number
  tasks: PlanTask[]
  total_minutes: number
  done_minutes: number
  completed_count: number
  task_count: number
  all_done: boolean
  split_label: string
}

export interface GradeCheck {
  id: string
  label: string
  got: number
  weight: number
  status: 'pass' | 'partial' | 'fail'
  hint: string
  detail: string
}

export interface GradeFeedback {
  score: number
  raw_score: number
  band: string
  checks: GradeCheck[]
  passed: number
  total_checks: number
  summary: string
  test_results?: { name: string; passed: boolean; problems: string[] }[]
  attempt?: { id: number; created_at: string }
  marked?: import('./exam/Marks').Marked
}

export interface ArchiveEntry {
  name: string
  rel_path: string
  ext: string
  size: number
  status: 'in_library' | 'duplicate' | 'skipped' | 'missing'
  file_id?: string | null
  unit_id?: UnitId | null
  assignment?: string | null
  sort_status?: 'pending' | 'confirmed' | 'inbox' | null
  preview_type?: string | null
  note?: string
}

export interface ArchiveSummary {
  total: number
  in_library: number
  duplicates: number
  skipped: number
}

export interface LibraryFile {
  id: string
  pack_id?: string
  name: string
  rel_path: string
  ext: string
  size: number
  preview_type: string
  status?: string
  unit_id: UnitId
  assignment: string
  topic: string
  doc_type: string
  confidence: number
  sort_reason: string
  sort_status: 'pending' | 'confirmed' | 'inbox'
  source_kind: string
  meta?: any
  created_at: string
  preview_text?: string
  text_length?: number
  chunk_count?: number
  truncated_preview?: boolean
  pack?: any
  archive_files?: ArchiveEntry[]
  archive_summary?: ArchiveSummary
  parent_archive?: { id: string | null; name: string }
}

export interface SourcePack {
  id: string
  name: string
  kind: string
  original_filename?: string
  created_at: string
  file_count: number
  duplicate_count: number
  skipped_count: number
  status: string
  note?: string
}

export interface Attempt {
  id: number
  tool: string
  scenario_id: string
  score: number
  payload: any
  feedback: any
  created_at: string
}

export interface Source {
  id: string
  kind: string
  title: string
  locator?: string
  route?: string
  file_id?: string
  lesson_id?: string
  url?: string
  unit_id?: string | null
  scope?: string
  snippet?: string
}

export interface ChatMessage {
  id?: number
  role: 'user' | 'assistant'
  content: string
  refused?: boolean
  sources?: Source[]
  created_at?: string
  used_ai?: boolean
  web_used?: boolean
  online?: boolean
  mode?: string
  ai_error?: string | null
  ai_configured?: boolean
  pending?: boolean
}
