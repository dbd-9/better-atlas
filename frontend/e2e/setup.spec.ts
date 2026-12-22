import { expect, test as base, type Page } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { resolve, join } from 'node:path'

// A new local process, random port and disposable database for each test. No live profile or keys.
const test = base.extend<{ server: string }>({
  server: async ({}, use) => {
    const data = await mkdtemp(join(tmpdir(), 'atlas-setup-'))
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

function next(page: Page) { return page.getByRole('button', { name: 'Next', exact: true }).click() }
const note = (name: string, text: string) => ({ name, mimeType: 'text/plain', buffer: Buffer.from(text) })
async function checkStep(page: Page, title: string) {
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await expect(page.locator('.setup-pane')).toHaveCount(1)
  expect(await page.locator('.setup-window, .setup-scroll, .setup-pane, .setup-footer').evaluateAll(elements =>
    elements.filter(el => el.scrollWidth > el.clientWidth + 1).map(el => el.className))).toEqual([])
  await expect(page.locator('.setup-next')).toBeInViewport()
}

test('first launch, file review, marks and returning learner', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()) })
  await page.goto(server)
  await checkStep(page, 'Welcome to Atlas')
  await page.getByLabel('Your name').fill('Sam')
  await page.getByText('Dark', { exact: true }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await next(page)
  await checkStep(page, 'Choose how to study')
  await page.getByRole('button', { name: 'Back' }).click()
  await checkStep(page, 'Welcome to Atlas')
  await expect(page.getByLabel('Your name')).toHaveValue('Sam')
  await next(page)
  await checkStep(page, 'Choose how to study')
  await next(page)
  await checkStep(page, 'Bring your files')
  const [picker] = await Promise.all([page.waitForEvent('filechooser'), page.getByRole('button', { name: 'Add to Unit 3' }).click()])
  await picker.setFiles(note('handout.txt', 'Team planning'))
  await expect(page.getByText('1 file in your library')).toBeVisible()
  const [mix] = await Promise.all([page.waitForEvent('filechooser'), page.getByRole('button', { name: 'Sort a mix of files automatically' }).click()])
  await mix.setFiles([
    note('Unit 3 marks.txt', 'Unit 3. Part A: 20/36. Part B: 19/30. Total: 39/66.'),
    note('notes.txt', 'No topic yet'),
    note('Unit4.txt', 'Unit 4 exam practice'),
  ])
  await expect(page.getByText('Confirm one file')).toBeVisible()
  await expect(page.locator('.setup-next')).toBeDisabled()
  const pendingNote = page.locator('.setup-pending-note')
  await expect(pendingNote).toContainText('One file needs its unit confirmed before you continue.')
  await expect(pendingNote).toBeInViewport()
  await page.getByLabel('Destination for notes.txt').selectOption('unit4')
  await page.getByRole('button', { name: 'Confirm notes.txt in Unit 4' }).click()
  await expect(page.getByText('4 files in your library')).toBeVisible()
  await next(page)
  await checkStep(page, 'Add your marks')
  await expect(page.getByRole('spinbutton', { name: /Unit 3 Part A/ })).toHaveValue('20')
  await page.getByLabel('Marks reports').setInputFiles(resolve('../seed_assets/Marks.pdf'))
  await expect(page.getByLabel('Unit 4 total')).toHaveValue('24')
  await page.getByLabel('Unit 4 total').fill('0')
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(page.getByRole('heading', { name: /Sam/ })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: /Sam/ })).toBeVisible()
  const saved = await (await page.request.get(server + '/api/dashboard')).json()
  expect(saved.units.map((u: {total: number}) => u.total)).toEqual([0, 39])
  expect(saved.storage.file_count).toBe(5)
  expect(saved.storage.pending_sort).toBe(0)
  expect(saved.sessions).toHaveLength(5)
  await page.goto(server + '/grades')
  await expect(page.getByRole('button', { name: 'Edit Unit 4 total' })).toBeVisible()
  await expect(page.getByLabel('Unit 3 Part B number')).toHaveValue('19')
  await page.goto(server + '/settings')
  await page.getByRole('button', { name: 'Open setup' }).click()
  await checkStep(page, 'Welcome to Atlas')
  await expect(page.getByLabel('Your name')).toHaveValue('Sam')
  await page.getByLabel('Close setup').click()
  await expect(page.getByRole('heading', { name: 'Settings', exact: true })).toBeVisible()
  expect(errors).toEqual([])
})

test('custom API, offline setup and blank scores', async ({ page, server }) => {
  await page.goto(server + '/setup')
  await checkStep(page, 'Welcome to Atlas')
  await next(page)
  await checkStep(page, 'Choose how to study')
  await page.getByRole('button', { name: 'Online' }).click()
  await page.getByRole('combobox', { name: 'Provider', exact: true }).selectOption('custom')
  await page.getByLabel('API format').selectOption('json')
  await page.getByLabel('Model ID').fill('local-model')
  await page.getByLabel('Exact endpoint URL').fill('http://localhost:11434/my-test')
  await page.getByLabel('Request and response JSON').fill('{')
  await next(page)
  await expect(page.getByRole('alert')).toContainText('JSON syntax')
  await expect(page.getByRole('alert')).toBeInViewport()
  await expect(page.getByLabel('Request and response JSON')).toHaveAttribute('aria-invalid', 'true')
  await page.getByLabel('Request and response JSON').fill('{"body":{"q":"$prompt"},"response_path":"answer"}')
  await next(page)
  await checkStep(page, 'Bring your files')
  await page.getByRole('button', { name: 'Back' }).click()
  await checkStep(page, 'Choose how to study')
  await expect(page.getByLabel('Model ID')).toHaveValue('local-model')
  await page.getByRole('button', { name: 'Offline' }).click()
  await next(page)
  await checkStep(page, 'Bring your files')
  await next(page)
  await checkStep(page, 'Add your marks')
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('')
  await expect(page.getByLabel('Unit 4 total')).toHaveValue('')
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(page).toHaveURL(server + '/')
  const data = await (await page.request.get(server + '/api/dashboard')).json()
  expect(data.units.map((u: {total: number | null}) => u.total)).toEqual([null, null])
  expect(data.ai.mode).toBe('offline')
  expect(data.ai.provider).toBe('custom')
  expect(data.storage.file_count).toBe(0)

  // Offline study stays fully local: the tutor answers from built-in lessons and makes no external requests.
  const host = new URL(server).host
  const external: string[] = []
  page.on('request', request => { if (new URL(request.url()).host !== host) external.push(request.url()) })
  await page.goto(server + '/tutor')
  const composer = page.getByPlaceholder(/Ask about flowcharts/)
  await composer.fill('Explain validation loops')
  const send = page.getByRole('button', { name: 'Send (Enter)' })
  await expect(send).toBeEnabled()
  await send.click()
  await expect(page.locator('.msg-assistant-body')).toContainText('Offline mode', { timeout: 15000 })
  expect(external).toEqual([])
})

test('recorded totals survive opening a breakdown and drafts survive toggling', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()) })
  const grades = async () => (await (await page.request.get(server + '/api/grades')).json()).units
  const reopen = async () => {
    await page.goto(server + '/settings')
    await page.getByRole('button', { name: 'Open setup' }).click()
    await checkStep(page, 'Welcome to Atlas')
    await next(page); await checkStep(page, 'Choose how to study')
    await next(page); await checkStep(page, 'Bring your files')
    await next(page); await checkStep(page, 'Add your marks')
  }

  await page.goto(server)
  await checkStep(page, 'Welcome to Atlas')
  await next(page); await checkStep(page, 'Choose how to study')
  await next(page); await checkStep(page, 'Bring your files')
  await next(page); await checkStep(page, 'Add your marks')
  await page.getByLabel('Unit 3 total').fill('39')
  await page.getByLabel('Unit 4 total').fill('52')
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(page).toHaveURL(server + '/')
  expect((await grades()).map((u: { total: number | null; total_override: number | null }) => [u.total, u.total_override])).toEqual([[52, 52], [39, 39]])

  await reopen()
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('39')
  await expect(page.getByLabel('Unit 4 total')).toHaveValue('52')
  // Opening a breakdown must not clear the recorded total if nothing is changed.
  await page.getByRole('button', { name: 'Enter breakdown for Unit 3' }).click()
  await expect(page.getByLabel(/Unit 3 Part A/)).toHaveValue('')
  await expect(page.getByLabel(/Unit 3 Part B/)).toHaveValue('')
  await page.getByLabel(/Unit 3 Part A/).fill('20')
  await page.getByLabel(/Unit 3 Part B/).fill('19')
  await expect(page.locator('.setup-unit.unit3 .setup-unit-head strong')).toHaveText('39 / 66')
  // Switching to the total keeps the calculated total; switching back restores the unsaved draft.
  await page.getByRole('button', { name: 'Use total for Unit 3' }).click()
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('39')
  await page.getByRole('button', { name: 'Enter breakdown for Unit 3' }).click()
  await expect(page.getByLabel(/Unit 3 Part A/)).toHaveValue('20')
  await expect(page.getByLabel(/Unit 3 Part B/)).toHaveValue('19')
  await page.getByRole('button', { name: 'Use total for Unit 3' }).click()
  await page.getByRole('button', { name: 'Enter breakdown for Unit 4' }).click()
  await expect(page.getByLabel(/Unit 4 Activity 1/)).toHaveValue('')
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(page).toHaveURL(server + '/')
  expect((await grades()).map((u: { total: number | null; total_override: number | null }) => [u.total, u.total_override])).toEqual([[52, 52], [39, 39]])

  // Deliberately editing a breakdown replaces the recorded total.
  await reopen()
  await page.getByRole('button', { name: 'Enter breakdown for Unit 3' }).click()
  await page.getByLabel(/Unit 3 Part A/).fill('22')
  await page.getByLabel(/Unit 3 Part B/).fill('19')
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(page).toHaveURL(server + '/')
  const [u4, u3] = await grades()
  expect([u4.total, u4.total_override]).toEqual([52, 52])
  expect([u3.total, u3.total_override, u3.grade]).toEqual([41, null, 'D'])
  expect([u3.parts[0].mark, u3.parts[1].mark]).toEqual([22, 19])
  expect(errors).toEqual([])
})

async function openMarks(page: Page, server: string) {
  await page.goto(server + '/setup')
  for (const title of ['Welcome to Atlas', 'Choose how to study', 'Bring your files']) {
    await checkStep(page, title)
    await next(page)
  }
  await checkStep(page, 'Add your marks')
}

async function saveAndRead(page: Page, server: string, id: string) {
  const [finished] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/setup/finish')),
    page.getByRole('button', { name: 'Finish', exact: true }).click(),
  ])
  expect(finished.status()).toBe(200)
  const result = await (await page.request.get(server + '/api/grades')).json()
  return result.units.find((unit: { id: string }) => unit.id === id)
}

async function importReport(page: Page, name: string, text: string) {
  const [loaded] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/setup/imports')),
    page.getByLabel('Marks reports').setInputFiles(note(name, text)),
  ])
  expect(loaded.status()).toBe(200)
  await expect(page.getByRole('button', { name: 'Finish', exact: true })).toBeEnabled()
}

test('toggling the breakdown preserves a freshly typed total and an explicit zero', async ({ page, server }) => {
  await openMarks(page, server)
  await page.getByLabel('Unit 3 total').fill('47')
  await page.getByLabel('Unit 4 total').fill('0')
  await page.getByRole('button', { name: 'Enter breakdown for Unit 3' }).click()
  await page.getByRole('button', { name: 'Use total for Unit 3' }).click()
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('47')
  await page.getByRole('button', { name: 'Enter breakdown for Unit 4' }).click()
  await expect(page.locator('.setup-unit.unit4 .setup-unit-head strong')).toHaveText('0 / 68')
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.total_override).toBe(47)
  const units = (await (await page.request.get(server + '/api/grades')).json()).units
  expect(units.find((u: { id: string }) => u.id === 'unit4').total_override).toBe(0)
})

test('opening and closing a stale breakdown preserves the recorded total', async ({ page, server }) => {
  await page.request.put(server + '/api/grades/unit3', { data: { part_a: 20, part_b: 19 } })
  await page.request.post(server + '/api/setup/finish', { data: { marks: { unit3: { total: 47 } } } })
  await openMarks(page, server)
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('47')
  await page.getByRole('button', { name: 'Enter breakdown for Unit 3' }).click()
  await expect(page.locator('.setup-unit.unit3 .setup-unit-head strong')).toHaveText('47 / 66')
  await page.getByRole('button', { name: 'Use total for Unit 3' }).click()
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('47')
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.total_override).toBe(47)
  expect(saved.parts.map((p: { mark: number }) => p.mark)).toEqual([20, 19])
})

test('clearing a total explains which breakdown will be restored', async ({ page, server }) => {
  await page.request.put(server + '/api/grades/unit3', { data: { part_a: 20, part_b: 19 } })
  await page.request.post(server + '/api/setup/finish', { data: { marks: { unit3: { total: 47 } } } })
  await openMarks(page, server)
  await page.getByLabel('Unit 3 total').clear()
  await expect(page.locator('.setup-unit.unit3 .setup-hint')).toContainText('39/66')
  const saved = await saveAndRead(page, server, 'unit3')
  expect([saved.total, saved.total_override]).toEqual([39, null])
})

test('drafts survive Back and Next and a subsequent total takes precedence', async ({ page, server }) => {
  await openMarks(page, server)
  const expand = page.getByRole('button', { name: 'Enter breakdown for Unit 3' })
  const collapse = page.getByRole('button', { name: 'Use total for Unit 3' })
  await expand.click()
  await page.getByLabel(/Unit 3 Part A/).fill('0')
  await collapse.click()
  await page.getByRole('button', { name: 'Back' }).click()
  await checkStep(page, 'Bring your files')
  await next(page)
  await checkStep(page, 'Add your marks')
  await expand.click()
  await expect(page.getByLabel(/Unit 3 Part A/)).toHaveValue('0')
  await page.getByLabel(/Unit 3 Part B/).fill('19')
  await collapse.click()
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('19')
  await page.getByLabel('Unit 3 total').fill('47')
  await expand.click()
  await expect(page.getByLabel(/Unit 3 Part B/)).toHaveValue('19')
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.total_override).toBe(47)
})

test('grade boundaries are never saved as student results without consent', async ({ page, server }) => {
  await openMarks(page, server)
  await importReport(page, 'Unit 4 Grade Boundaries.txt', 'Unit 4. Distinction: 55/68.')
  const saved = await saveAndRead(page, server, 'unit4')
  expect(saved.total).toBeNull()
})

test('target files and totals beyond the remaining marks require review', async ({ page, server }) => {
  await openMarks(page, server)
  await importReport(page, 'Unit 4 Target Marks.txt', 'Unit 4: 55/68')
  await importReport(page, 'Unit 3 results.txt', 'Part A 1/36. Total 60/66.')
  // Part B can supply at most 30 marks. Neither score is a credible personal result.
  await expect(page.getByLabel('Unit 3 total')).toHaveValue('')
  await expect(page.getByLabel('Unit 4 total')).toHaveValue('')
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.total).toBeNull()
})

test('conflicting part marks cannot produce an empty applicable suggestion', async ({ page, server }) => {
  await page.request.post(server + '/api/setup/finish', { data: { marks: { unit3: { total: 47 } } } })
  await openMarks(page, server)
  await importReport(page, 'Unit 3 marks.txt', 'Part A 14/36. Part A 24/36.')
  const options = (await (await page.request.get(server + '/api/setup/imports')).json()).candidates
  const empty = options.filter((c: { total: number | null; breakdown: object }) =>
    c.total == null && Object.keys(c.breakdown).length === 0)
  expect(empty).toEqual([])
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.total_override).toBe(47)
})

test('a partial result saves the same breakdown the learner sees', async ({ page, server }) => {
  await page.request.post(server + '/api/setup/finish', { data: { marks: { unit3: { part_a: 20, part_b: 19 } } } })
  await openMarks(page, server)
  await importReport(page, 'Unit 3 report.txt', 'Unit 3 results. Part A: 9/36.')
  await page.getByRole('button', { name: 'Use marks' }).click()
  await expect(page.getByLabel(/Unit 3 Part A/)).toHaveValue('9')
  await expect(page.getByLabel(/Unit 3 Part B/)).toHaveValue('19')
  await expect(page.locator('.setup-unit.unit3 .setup-unit-head strong')).toHaveText('28 / 66')
  const saved = await saveAndRead(page, server, 'unit3')
  expect(saved.parts.map((p: { mark: number }) => p.mark)).toEqual([9, 19])
  expect(saved.total).toBe(28)
})

test('empty suggestions stay hidden and partial reports preserve unsaved component edits', async ({ page, server }) => {
  await page.route('**/api/setup/imports', route => route.fulfill({ json: {
    files: [],
    candidates: [
      { unit_id: 'unit3', total: null, confidence: .6, breakdown: {}, source: 'conflicting.txt' },
      { unit_id: 'unit4', total: null, confidence: .97, breakdown: { testing: 0 }, source: 'testing.txt' },
    ],
  } }))
  await openMarks(page, server)
  await expect(page.getByText('conflicting.txt')).toHaveCount(0)
  await expect(page.getByLabel('Unit 4 total')).toHaveValue('')
  await page.getByRole('button', { name: 'Enter breakdown for Unit 4' }).click()
  await page.getByLabel(/Unit 4 Activity 1/).fill('8')
  await page.getByRole('button', { name: 'Use marks' }).click()
  await expect(page.getByLabel(/Unit 4 Activity 1/)).toHaveValue('8')
  await expect(page.getByLabel(/Unit 4 Activity 4 · Testing/)).toHaveValue('0')
  const saved = await saveAndRead(page, server, 'unit4')
  expect(saved.components.map((p: { mark: number | null }) => p.mark)).toEqual([8, null, null, null, 0, null])
  expect(saved.grade).toBeNull()
})

test('first connection error is visible and unrelated Settings edits survive', async ({ page, server }) => {
  await page.request.post(server + '/api/setup/finish', { data: {} })
  await page.route('**/api/settings/ai/test', route => route.fulfill({
    json: { ok: false, error: 'AI provider returned HTTP 401. Check your API key.' },
  }))
  await page.goto(server + '/settings')
  await page.getByLabel('Your name').fill('Taylor')
  const room = page.getByLabel('Room').first()
  await room.fill('A12')
  const limit = page.getByRole('slider')
  await limit.press('ArrowLeft')
  const provider = page.locator('#atlas-provider')
  await provider.getByRole('button', { name: 'Online', exact: true }).click()
  await provider.getByRole('combobox', { name: 'Provider', exact: true }).selectOption('ollama')
  await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/settings/ai/test')),
    provider.getByRole('button', { name: 'Save and test' }).click(),
  ])
  await expect(provider.getByRole('alert')).toContainText('HTTP 401')
  await expect(provider.getByRole('alert')).toBeInViewport()
  await expect(page.getByLabel('Your name')).toHaveValue('Taylor')
  await expect(room).toHaveValue('A12')
  await expect(limit).toHaveValue('55')
})

test('successful first test and top-bar mode changes keep Settings in sync', async ({ page, server }) => {
  await page.request.post(server + '/api/setup/finish', { data: {} })
  await page.route('**/api/settings/ai/test', route => route.fulfill({
    json: { ok: true, model_label: 'Local test model' },
  }))
  await page.goto(server + '/settings')
  const provider = page.locator('#atlas-provider')
  const online = provider.getByRole('button', { name: 'Online', exact: true })
  await online.click()
  await provider.getByRole('combobox', { name: 'Provider', exact: true }).selectOption('ollama')
  await provider.getByRole('button', { name: 'Save and test' }).click()
  await expect(provider.getByRole('status')).toContainText('Connected to Local test model')
  await page.getByLabel('Your name').fill('Alex')
  await provider.getByLabel('Base URL').fill('http://localhost:11435/v1')
  const chip = page.locator('.mode-chip')
  await chip.click()
  await expect(provider.getByRole('button', { name: 'Offline', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await chip.click()
  await expect(online).toHaveAttribute('aria-pressed', 'true')
  await expect(provider.getByLabel('Base URL')).toHaveValue('http://localhost:11435/v1')
  await expect(page.getByLabel('Your name')).toHaveValue('Alex')
})

test('a chosen folder uploads every file inside it', async ({ page, server }) => {
  const dir = await mkdtemp(join(tmpdir(), 'atlas-folder-'))
  try {
    await mkdir(join(dir, 'nested'))
    await writeFile(join(dir, 'one.txt'), 'Unit 4 flowchart and test plan')
    await writeFile(join(dir, 'nested', 'two.txt'), 'Unit 4 pseudocode for the solar quotation program')
    await page.goto(server)
    await checkStep(page, 'Welcome to Atlas')
    await next(page); await checkStep(page, 'Choose how to study')
    await next(page); await checkStep(page, 'Bring your files')
    const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.getByRole('button', { name: 'Choose a folder for Unit 4' }).click()])
    await chooser.setFiles(dir)
    await expect(page.getByText('2 files in your library')).toBeVisible()
    await checkStep(page, 'Bring your files')
  } finally { await rm(dir, { recursive: true, force: true }) }
})
