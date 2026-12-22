import { expect, test as base } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

// Disposable backend per test — no live profile, keys or data.
const test = base.extend<{ server: string }>({
  server: async ({}, use) => {
    const data = await mkdtemp(join(tmpdir(), 'atlas-undo-e2e-'))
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

test('text fields undo and redo whole typing bursts and stay in sync with React state', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/practice?tab=unit3&task=u3-pid')
  const field = page.locator('textarea:not(#u3-brief)').first()
  await field.waitFor()
  await field.click()
  await page.keyboard.type('hello')
  await expect(field).toHaveValue('hello')
  await page.keyboard.press('Meta+z')
  await expect(field).toHaveValue('')
  // The controlled draft reflects the undone value (React onChange ran for the undo).
  await expect.poll(() => page.evaluate(() => localStorage.getItem('atlas:u3:u3-pid') || '')).not.toContain('hello')
  await page.keyboard.press('Meta+Shift+z')
  await expect(field).toHaveValue('hello')
  await expect.poll(() => page.evaluate(() => localStorage.getItem('atlas:u3:u3-pid') || '')).toContain('hello')
  await page.keyboard.press('Control+z')
  await expect(field).toHaveValue('')
  await page.keyboard.press('Control+y')
  await expect(field).toHaveValue('hello')

  // Tutor composer uses the same universal manager.
  await page.goto(server + '/tutor')
  const composer = page.getByPlaceholder(/Ask about flowcharts/)
  await composer.waitFor()
  await composer.click()
  await page.keyboard.type('draft message')
  await expect(composer).toHaveValue('draft message')
  await page.keyboard.press('Meta+z')
  await expect(composer).toHaveValue('')
  await page.keyboard.press('Meta+Shift+z')
  await expect(composer).toHaveValue('draft message')
  expect(errors).toEqual([])
})

test('flowchart edits undo/redo and Windows-style devices get Ctrl labels and chords', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()) })
  // Simulate a Windows device so shortcut labels and Ctrl+Z / Ctrl+Y are deterministic in every browser.
  await page.addInitScript(() => {
    try { Object.defineProperty(navigator, 'platform', { get: () => 'Win32', configurable: true }) } catch {}
    try { Object.defineProperty(navigator, 'userAgentData', { get: () => ({ platform: 'Windows' }), configurable: true }) } catch {}
  })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/')
  await expect(page.locator('.cmdk-btn kbd')).toHaveText('Ctrl+K')
  await page.goto(server + '/practice?tab=python&scenario=py-bands')
  await expect(page.locator('.ide-hint')).toHaveText('Ctrl+↵ check')

  await page.goto(server + '/practice?tab=flowchart&scenario=solar-quote')
  await page.waitForTimeout(500)
  const nodes = page.locator('.flow-node')
  const count = () => nodes.count()
  const start = await count()
  expect(start).toBeGreaterThan(0)
  await page.locator('.palette-btn').first().click()
  await expect.poll(count).toBe(start + 1)
  await page.keyboard.press('Control+z')
  await expect.poll(count).toBe(start)
  await page.keyboard.press('Control+y')
  await expect.poll(count).toBe(start + 1)
  await page.keyboard.press('Control+z')
  await expect.poll(count).toBe(start)
  await page.keyboard.press('Control+Shift+z')
  await expect.poll(count).toBe(start + 1)

  // Deleting a shape is undoable too.
  await nodes.last().click({ position: { x: 20, y: 15 } })
  await page.keyboard.press('Delete')
  await expect.poll(count).toBe(start)
  await page.keyboard.press('Control+z')
  await expect.poll(count).toBe(start + 1)

  // Label typing is grouped into one undo step on the canvas history.
  await nodes.last().click({ position: { x: 20, y: 15 } })
  const editor = page.getByLabel('Shape label')
  await editor.waitFor()
  const original = await editor.inputValue()
  await editor.selectText()
  await page.keyboard.type('Updated label')
  await expect(editor).toHaveValue('Updated label')
  await page.keyboard.press('Control+z')
  await expect(editor).toHaveValue(original)
  await page.keyboard.press('Control+y')
  await expect(editor).toHaveValue('Updated label')
  await expect(nodes.last()).toContainText('Updated label')
  expect(errors).toEqual([])
})
