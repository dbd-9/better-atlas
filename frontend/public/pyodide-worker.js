/* Offline Python runtime worker for Atlas HoldMyHand (Pyodide 0.26.4, loaded from local /pyodide/).
 * Runs in a Web Worker so a runaway loop can be terminated without freezing Atlas.
 */
let pyodidePromise = null

async function getPyodide() {
  if (!pyodidePromise) {
    importScripts('/pyodide/pyodide.js')
    pyodidePromise = self.loadPyodide({ indexURL: '/pyodide/' })
  }
  return pyodidePromise
}

self.onmessage = async (event) => {
  const data = event.data || {}
  const { id, code, stdin } = data
  try {
    const py = await getPyodide()
    const lines = String(stdin || '').split('\n')
    let lineIndex = 0
    let stdout = ''
    let stderr = ''
    py.setStdin({
      stdin: () => {
        if (lineIndex >= lines.length) return ''
        const line = lines[lineIndex++]
        return lineIndex < lines.length ? line + '\n' : line
      },
    })
    py.setStdout({ batched: (s) => { stdout += s + '\n' } })
    py.setStderr({ batched: (s) => { stderr += s + '\n' } })
    let error = ''
    try {
      await py.runPythonAsync(String(code || ''))
    } catch (err) {
      error = err && err.message ? err.message : String(err)
      if (!stderr.trim()) stderr = error
    }
    self.postMessage({ id, ok: true, stdout, stderr, error, timed_out: false })
  } catch (err) {
    self.postMessage({ id, ok: false, error: err && err.message ? err.message : String(err), stdout: '', stderr: String(err) })
  }
}
