/* Main-thread wrapper for the offline Python worker. */
export interface OfflineRunResult {
  ok: boolean
  stdout: string
  stderr: string
  error?: string
  timed_out?: boolean
  elapsed?: number
  unavailable?: boolean
}

let worker: Worker | null = null
let seq = 0
const pending = new Map<number, { resolve: (v: OfflineRunResult) => void; timer: number }>()

function ensureWorker(): Worker | null {
  if (typeof Worker === 'undefined') return null
  if (worker) return worker
  try {
    worker = new Worker('/pyodide-worker.js')
    worker.onmessage = (event) => {
      const data = event.data || {}
      const p = pending.get(data.id)
      if (!p) return
      window.clearTimeout(p.timer)
      pending.delete(data.id)
      p.resolve({ ok: !!data.ok, stdout: data.stdout || '', stderr: data.stderr || '', error: data.error || '' })
    }
    worker.onerror = (event) => {
      const err = event.message || 'Offline Python worker failed to start.'
      for (const [id, p] of pending) {
        window.clearTimeout(p.timer)
        p.resolve({ ok: false, stdout: '', stderr: err, error: err, unavailable: true })
        pending.delete(id)
      }
      try { worker?.terminate() } catch {}
      worker = null
    }
    return worker
  } catch {
    return null
  }
}

export function resetOfflinePythonWorker() {
  try { worker?.terminate() } catch {}
  worker = null
  for (const [, p] of pending) { window.clearTimeout(p.timer); p.resolve({ ok: false, stdout: '', stderr: 'Worker reset', error: 'Worker reset', unavailable: true }) }
  pending.clear()
}

export async function runPythonOffline(code: string, stdin = '', timeoutMs = 6000): Promise<OfflineRunResult> {
  const started = performance.now()
  const w = ensureWorker()
  if (!w) return { ok: false, stdout: '', stderr: 'Offline Python is not available in this browser.', error: 'Worker unavailable', unavailable: true, elapsed: 0 }
  return new Promise<OfflineRunResult>((resolve) => {
    const id = ++seq
    const timer = window.setTimeout(() => {
      pending.delete(id)
      try { worker?.terminate() } catch {}
      worker = null
      resolve({ ok: false, stdout: '', stderr: 'Execution stopped after timeout (possible runaway loop). Your draft is preserved.', error: 'Timed out', timed_out: true, elapsed: Math.round((performance.now() - started) / 100) / 10 })
    }, timeoutMs)
    pending.set(id, { resolve: (v) => resolve({ ...v, elapsed: Math.round((performance.now() - started) / 100) / 10 }), timer })
    w.postMessage({ id, code, stdin })
  })
}

function regexTest(pattern: string, text: string): boolean {
  try { return new RegExp(pattern, 'i').test(text) } catch { return false }
}

export async function runPythonTestsOffline(tests: any[], code: string, timeoutMs = 7000): Promise<any[]> {
  const results: any[] = []
  for (const test of tests || []) {
    const problems: string[] = []
    const runs = test.runs || [{ stdin: test.stdin || '' }]
    for (let idx = 0; idx < runs.length; idx++) {
      const run = runs[idx]
      const label = runs.length > 1 ? `run ${idx + 1}: ` : ''
      const fullCode = (run.prelude || test.prelude ? `${run.prelude || test.prelude}\n` : '') + code
      const res = await runPythonOffline(fullCode, run.stdin || '', timeoutMs)
      if (res.timed_out) { problems.push(`${label}timed out after ${Math.round(timeoutMs / 1000)}s (possible infinite loop waiting for input).`); continue }
      if (!res.ok) { problems.push(`${label}offline Python could not run: ${res.error || 'unavailable'}`); continue }
      if (res.error) {
        const last = (res.stderr || res.error).trim().split('\n').slice(-1)[0] || 'runtime error'
        problems.push(`${label}runtime error — ${last.slice(0, 180)}`)
        continue
      }
      const out = res.stdout || ''
      for (const needle of run.stdout_contains || []) if (!out.toLowerCase().includes(String(needle).toLowerCase())) problems.push(`${label}expected output to contain “${needle}”.`)
      for (const pattern of run.stdout_regex || []) if (!regexTest(pattern, out)) problems.push(`${label}output didn’t match pattern /${pattern}/.`)
      for (const bad of run.stdout_forbidden || []) if (out.toLowerCase().includes(String(bad).toLowerCase())) problems.push(`${label}output should not contain “${bad}”.`)
    }
    results.push({ name: test.name, passed: problems.length === 0, problems: problems.slice(0, 4) })
  }
  return results
}
