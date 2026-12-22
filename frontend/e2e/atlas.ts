import { test as base } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

// Shared fixture: a disposable backend per test — no live profile, keys or data.
export const test = base.extend<{ server: string }>({
  server: async ({}, use) => {
    const data = await mkdtemp(join(tmpdir(), 'atlas-e2e-'))
    const backend = resolve('../backend')
    const python = join(backend, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
    const child = spawn(python, ['-m', 'uvicorn', 'app.main:app', '--port', '0', '--host', '127.0.0.1'], {
      cwd: backend, env: { ...process.env, ATLAS_DATA_DIR: data, ATLAS_FRONTEND_DIST: resolve('dist-test'), OPENCODE_API_KEY: '', ATLAS_WEB_ENABLED: '0' },
    })
    try {
      const address = await new Promise<string>((ready, fail) => {
        child.once('error', fail)
        let log = ''
        child.stderr.on('data', chunk => {
          log += chunk
          const match = log.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/)
          if (match) ready(match[1])
        })
        child.once('exit', () => fail(new Error(log)))
      })
      await use(address)
    } finally {
      if (child.exitCode == null && !child.signalCode && child.pid) {
        const closed = once(child, 'exit')
        child.kill()
        await closed
      }
      await rm(data, { recursive: true, force: true })
    }
  },
})
