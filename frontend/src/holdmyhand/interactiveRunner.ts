/* Typed client for bounded, genuine interactive Python runs on the Atlas server.
 *
 * Contract agreed with the HoldMyHand UI (Antigravity):
 *   const handle = await startInteractiveRun(code, onEvent, { owner })
 *   handle.sendInput('Ada')   // one learner answer at a time
 *   handle.stop()             // cancel and clean up
 *
 * Events distinguish observed output, an input request (including prompts written
 * without a newline), completion, typed errors and an unavailable capability.
 * When the server (or the network) is unavailable the client reports
 * `{ type: 'unavailable' }` honestly. It never simulates execution or falls back
 * to unrestricted code. Offline batch execution stays in pyodideRunner.ts.
 */

export type InteractiveRunEvent =
  | { type: 'output'; text: string }
  | { type: 'input_request'; prompt: string }
  | { type: 'completed'; exit_code: number; elapsed_ms: number; observed: true }
  | { type: 'error'; code: string; message: string }
  | { type: 'unavailable'; reason: string }

export type InteractiveRunErrorCode =
  | 'unavailable'
  | 'not_found'
  | 'forbidden'
  | 'limit_concurrency'
  | 'not_waiting_for_input'
  | 'already_finished'
  | 'timeout'
  | 'output_limit'
  | 'code_too_long'
  | 'bad_request'
  | 'network'
  | 'stopped'

export class InteractiveRunError extends Error {
  code: InteractiveRunErrorCode | string
  constructor(code: InteractiveRunErrorCode | string, message: string) {
    super(message)
    this.name = 'InteractiveRunError'
    this.code = code
  }
}

export interface InteractiveCapability {
  available: boolean
  reason: string
  mode: 'server' | 'offline' | 'unsupported'
  limits?: { max_runtime_ms?: number; idle_timeout_ms?: number; max_output_chars?: number; max_concurrent?: number }
}

export interface InteractiveRunOptions {
  /** Stable scope for the handle (session id or device id). Defaults to 'local'. */
  owner?: string
  /** Optional requested wall-clock limit; the server clamps it to its own maximum. */
  timeoutMs?: number
  /** How long the client waits for the next event batch. */
  waitMs?: number
}

export interface InteractiveRunHandle {
  readonly runId: string | null
  readonly done: boolean
  sendInput(text: string): Promise<void>
  stop(): Promise<void>
}

const API_BASE = '/api/holdmyhand/python/interactive'
const DEFAULT_OWNER = 'local'

function offlineReason(): string | null {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return 'You are offline. Genuine interactive runs need the Atlas server; offline batch runs stay available.'
  }
  if (typeof fetch === 'undefined') return 'This environment cannot make HTTP requests.'
  return null
}

export async function checkInteractiveCapability(): Promise<InteractiveCapability> {
  const off = offlineReason()
  if (off) return { available: false, reason: off, mode: 'offline' }
  try {
    const res = await fetch(`${API_BASE}/capability`, { headers: { Accept: 'application/json' } })
    if (!res.ok) return { available: false, reason: `Server capability check failed (${res.status}).`, mode: 'unsupported' }
    const data = await res.json()
    if (!data || data.available !== true) {
      return { available: false, reason: String(data?.reason || 'Interactive execution is not available on this server.'), mode: 'unsupported' }
    }
    return { available: true, reason: '', mode: 'server', limits: data.limits || {} }
  } catch {
    return { available: false, reason: 'The Atlas server could not be reached for interactive execution.', mode: 'offline' }
  }
}

interface Batch {
  run_id?: string
  events?: InteractiveRunEvent[]
  done?: boolean
  seq?: number
}

async function parseError(res: Response): Promise<InteractiveRunError> {
  let code = `http_${res.status}`
  let message = `Interactive run request failed (${res.status}).`
  try {
    const body = await res.json()
    const detail = body?.detail
    if (detail && typeof detail === 'object') {
      code = String(detail.code || code)
      message = String(detail.message || message)
    } else if (typeof detail === 'string' && detail) {
      message = detail
    }
  } catch { /* keep generic */ }
  return new InteractiveRunError(code, message)
}

export async function startInteractiveRun(
  code: string,
  onEvent: (event: InteractiveRunEvent) => void,
  options: InteractiveRunOptions = {},
): Promise<InteractiveRunHandle> {
  const owner = String(options.owner || DEFAULT_OWNER).slice(0, 120)
  const off = offlineReason()
  if (off) {
    onEvent({ type: 'unavailable', reason: off })
    return unavailableHandle(off)
  }
  const cap = await checkInteractiveCapability()
  if (!cap.available) {
    onEvent({ type: 'unavailable', reason: cap.reason })
    return unavailableHandle(cap.reason)
  }

  let seq = 0
  let finished = false
  let stopped = false
  let runId: string | null = null
  let waitingForInput = false
  let queue: Promise<void> = Promise.resolve()
  const waitMs = Math.max(0, Math.min(15_000, options.waitMs ?? 8_000))

  const emit = (events: InteractiveRunEvent[] | undefined) => {
    for (const ev of events || []) {
      if (!ev || typeof ev !== 'object') continue
      if (ev.type === 'input_request') waitingForInput = true
      if (ev.type === 'output' || ev.type === 'error') waitingForInput = false
      if (ev.type === 'completed') { finished = true; waitingForInput = false }
      onEvent(ev)
    }
  }

  const pollOnce = async (): Promise<void> => {
    if (!runId || finished || stopped) return
    let res: Response
    try {
      res = await fetch(`${API_BASE}/${encodeURIComponent(runId)}?owner=${encodeURIComponent(owner)}&after=${seq}&wait_ms=${waitMs}`, {
        headers: { Accept: 'application/json' },
      })
    } catch {
      if (stopped || finished) return
      finished = true
      onEvent({ type: 'error', code: 'network', message: 'Connection to the running program was lost. Start a new run; the previous process has been cleaned up.' })
      return
    }
    if (!res.ok) {
      const err = await parseError(res)
      finished = true
      onEvent({ type: 'error', code: err.code, message: err.message })
      return
    }
    const batch = (await res.json()) as Batch
    if (typeof batch.seq === 'number' && batch.seq > seq) seq = batch.seq
    emit(batch.events)
    if (batch.done) finished = true
  }

  const drain = async (initial: Batch) => {
    if (typeof initial.seq === 'number') seq = Math.max(seq, initial.seq)
    emit(initial.events)
    if (initial.done) finished = true
    while (!finished && !stopped) {
      await pollOnce()
      if (!finished && !stopped) await new Promise(r => setTimeout(r, 40))
    }
  }

  let res: Response
  try {
    res = await fetch(API_BASE, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ code, owner, timeout_ms: options.timeoutMs }),
    })
  } catch {
    onEvent({ type: 'unavailable', reason: 'The Atlas server could not be reached for interactive execution.' })
    return unavailableHandle('The Atlas server could not be reached for interactive execution.')
  }
  if (res.status === 404 || res.status === 501 || res.status === 503) {
    const reason = 'Interactive execution is not available on this server.'
    onEvent({ type: 'unavailable', reason })
    return unavailableHandle(reason)
  }
  if (!res.ok) {
    const err = await parseError(res)
    onEvent({ type: 'error', code: err.code, message: err.message })
    return {
      get runId() { return null },
      get done() { return true },
      async sendInput() { throw err },
      async stop() { /* nothing started */ },
    }
  }
  const first = (await res.json()) as Batch
  runId = first.run_id || null
  emit(first.events)
  if (first.done) finished = true
  queue = queue.then(() => drain({ ...first, events: [] })).catch(() => { /* surfaced through events */ })
  await new Promise(r => setTimeout(r, 0))

  const handle: InteractiveRunHandle = {
    get runId() { return runId },
    get done() { return finished },
    sendInput(text: string) {
      const task = queue.then(async () => {
        if (stopped) throw new InteractiveRunError('stopped', 'This run was stopped.')
        if (finished || !runId) throw new InteractiveRunError('already_finished', 'The program has already finished.')
        if (!waitingForInput) throw new InteractiveRunError('not_waiting_for_input', 'The program is not waiting for input yet.')
        let r: Response
        try {
          r = await fetch(`${API_BASE}/${encodeURIComponent(runId)}/input`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify({ owner, text }),
          })
        } catch {
          finished = true
          onEvent({ type: 'error', code: 'network', message: 'Could not send your answer to the running program.' })
          throw new InteractiveRunError('network', 'Could not send your answer to the running program.')
        }
        if (!r.ok) {
          const err = await parseError(r)
          onEvent({ type: 'error', code: err.code, message: err.message })
          throw err
        }
        waitingForInput = false
        const batch = (await r.json()) as Batch
        if (typeof batch.seq === 'number') seq = Math.max(seq, batch.seq)
        emit(batch.events)
        if (batch.done) finished = true
      })
      queue = task.catch(() => { /* keep the queue alive for stop() */ })
      return task
    },
    async stop() {
      if (stopped) return
      stopped = true
      if (runId && !finished) {
        try {
          await fetch(`${API_BASE}/${encodeURIComponent(runId)}/stop`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify({ owner }),
          })
        } catch { /* server will reap the run on idle timeout */ }
      }
      finished = true
    },
  }
  return handle
}

function unavailableHandle(reason: string): InteractiveRunHandle {
  return {
    runId: null,
    done: true,
    async sendInput() { throw new InteractiveRunError('unavailable', reason) },
    async stop() { /* nothing to stop */ },
  }
}

/** True when a saved run-evidence record came from a genuine observed interactive run. */
export function isGenuineInteractiveEvidence(evidence: any): boolean {
  if (!evidence || typeof evidence !== 'object') return false
  if (evidence.source !== 'interactive') return false
  if (evidence.observed === false || evidence.simulated === true) return false
  return typeof evidence.stdout === 'string'
}

/** A prefilled batch run cannot prove typing speed (no live clock around the attempt). */
export function countsAsTypingSpeedEvidence(evidence: any): boolean {
  if (!isGenuineInteractiveEvidence(evidence)) return false
  const supplied = Array.isArray(evidence.inputs_supplied) ? evidence.inputs_supplied.length : 0
  const prompts = Number(evidence.input_requests ?? 0)
  const elapsed = Number(evidence.elapsed_ms ?? 0)
  return prompts > 0 && supplied >= prompts && elapsed > 0
}
