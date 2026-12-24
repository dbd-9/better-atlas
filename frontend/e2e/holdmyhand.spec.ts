import { expect, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { test } from './atlas'

const FIXTURE_PDF = fileURLToPath(new URL('./fixtures/hm-paper-fixture.pdf', import.meta.url))

async function uploadPdfFixture(page: Page, server: string): Promise<string> {
  const packRes = await page.request.post(server + '/api/library/packs', { data: { name: 'Isolated HoldMyHand PDF fixture' } })
  expect(packRes.ok()).toBeTruthy()
  const pack = (await packRes.json()).pack
  const uploadRes = await page.request.post(server + `/api/library/packs/${pack.id}/files`, {
    multipart: { file: { name: 'hm-paper-fixture.pdf', mimeType: 'application/pdf', buffer: readFileSync(FIXTURE_PDF) } },
  })
  expect(uploadRes.ok()).toBeTruthy()
  const upload = await uploadRes.json()
  expect(upload.files?.length).toBeTruthy()
  return upload.files[0].id
}

async function disableServiceWorker(page: Page) {
  await page.addInitScript(() => {
    try { Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: { register: () => Promise.reject(new Error('service worker disabled in fixture test')) } }) } catch {}
  })
}

async function routeLessonToFixture(page: Page, fileId: string) {
  await page.route('**/api/holdmyhand/lessons/u4-jan2026-typing', async route => {
    const response = await route.fetch()
    const json = await response.json()
    const doc = json.source_docs.find((d: any) => d.role === 'question_paper')
    doc.file_id = fileId
    doc.available = true
    doc.raw_url = `/api/library/files/${fileId}/raw`
    doc.library_url = `/library?file=${fileId}`
    doc.pages = 9
    await route.fulfill({ response, json })
  })
}

async function canvasHasInk(page: Page) {
  return await page.locator('.hm-paper-sheet canvas').evaluate((el: HTMLCanvasElement) => {
    if (!el.width || !el.height) return false
    const ctx = el.getContext('2d')
    if (!ctx) return false
    const data = ctx.getImageData(0, 0, Math.min(el.width, 500), Math.min(el.height, 500)).data
    let dark = 0
    for (let i = 0; i < data.length; i += 4) if (data[i] < 120 && data[i + 1] < 120 && data[i + 2] < 120) dark++
    return dark > 50
  })
}

async function expectTranslucent(page: Page) {
  const bg = await page.locator('.hm-ann-highlight.learner').first().evaluate(el => getComputedStyle(el).backgroundColor)
  const m = bg.match(/rgba?\(([^)]+)\)/) || bg.match(/color\(srgb ([^)]+)\)/)
  expect(m, `background was ${bg}`).toBeTruthy()
  const parts = m![1].split(/[\s,\/]+/).filter(Boolean)
  const alpha = parts.length >= 4 ? Number(parts[3]) : 1
  expect(alpha).toBeGreaterThan(0.15)
  expect(alpha).toBeLessThan(0.8)
}

test('First visit chooses a paper, then Watch builds the flowchart with the brief beside it', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  const fileId = await uploadPdfFixture(page, server)
  await disableServiceWorker(page)
  await routeLessonToFixture(page, fileId)

  await page.goto(server + '/holdmyhand')
  await page.waitForSelector('.hm-choose-screen')
  await expect(page.getByRole('heading', { name: 'Choose a paper to learn from.' })).toBeVisible()
  await expect(page.locator('.hm-appbar')).toHaveCount(0)
  const before = await (await page.request.get(server + '/api/holdmyhand/sessions?limit=10')).json()
  expect(before.sessions.length).toBe(0)

  await page.getByRole('button', { name: 'Continue', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'How do you want to work?' })).toBeVisible()
  await expect(page.locator('.hm-timer-choice input')).not.toBeChecked()
  await page.getByRole('button', { name: /Begin/ }).click()
  await page.waitForSelector('.hm-flow-canvas-wrap', { timeout: 15000 })
  await expect(page.locator('.hm-appbar')).toContainText('Flowchart · 1 of 5')
  await expect(page.locator('.hm-appbar-mode')).toHaveText('Watch')
  await expect(page.locator('.sidebar')).toHaveCount(0)
  await expect(page.locator('.hmf-node-g')).toHaveCount(1)
  await expect(page.locator('.hmf-node-g').first()).toContainText('START')
  const canvasBox = await page.locator('.hm-flow-canvas-wrap').boundingBox()
  expect(canvasBox!.height).toBeGreaterThan(220)

  // Next advances one visible change; Why? reveals one explanation.
  await page.locator('.hm-flow-watch-bar').getByRole('button', { name: /Next/ }).click()
  await expect(page.locator('.hmf-node-g')).toHaveCount(2)
  await expect(page.locator('.hmf-node-g').nth(1)).toContainText('INPUT firstName')
  await page.locator('.hm-flow-watch-bar').getByRole('button', { name: /Why\?/ }).click()
  await expect(page.locator('.hm-watch-explain')).toBeVisible()
  await expect(page.locator('.hm-watch-explain')).toContainText(/firstName|input/i)

  // Paper opens on the relevant brief page 6, renders the real fixture PDF and returns to the same shapes.
  await page.getByRole('button', { name: 'Paper', exact: true }).click()
  await page.waitForSelector('.hm-paper-sheet canvas', { timeout: 15000 })
  await expect(page.locator('.hm-paper-page-control input')).toHaveValue('6')
  await page.waitForFunction(() => {
    const c = document.querySelector('.hm-paper-sheet canvas') as HTMLCanvasElement | null
    return !!c && c.width > 100 && c.height > 100
  })
  expect(await canvasHasInk(page)).toBeTruthy()
  await expect(page.locator('.hm-ann-tag')).toHaveCount(0)
  const inputHighlight = page.getByRole('button', { name: 'Teaching highlight: Inputs: names and count' })
  await expect(inputHighlight).toBeVisible()
  const overlayBox = await page.locator('.hm-annot-overlay').boundingBox()
  const highlightBox = await inputHighlight.boundingBox()
  expect(highlightBox!.width).toBeLessThan(overlayBox!.width * 0.55)
  await page.getByRole('button', { name: 'Close paper' }).click()
  await expect(page.locator('.hmf-node-g')).toHaveCount(2)
  expect(errors).toEqual([])
})

test('Menus, modals and attach popovers dismiss cleanly without applying drafts or losing focus', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=full')
  await page.waitForSelector('.hm-flow-canvas-wrap', { timeout: 15000 })
  const nodesBefore = await page.locator('.hmf-node-g').count()
  const more = page.getByRole('button', { name: 'More', exact: true })
  await more.click()
  await expect(page.locator('.hm-more-pop')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.locator('.hm-more-pop')).toHaveCount(0)
  await expect(more).toBeFocused()

  // Edit a timer draft then dismiss by clicking outside; reopening shows the saved timer, not the draft.
  await more.click()
  await page.getByRole('menuitem', { name: /Session options/ }).click()
  await page.waitForSelector('.hm-modal')
  const minutes = page.locator('.hm-modal input[type=number]').first()
  await expect(minutes).toHaveValue('60')
  await minutes.fill('99')
  await page.locator('.hm-modal-backdrop').click({ position: { x: 2, y: 2 } })
  await expect(page.locator('.hm-modal')).toHaveCount(0)
  await expect(page.locator('.hmf-node-g')).toHaveCount(nodesBefore)
  await more.click()
  await page.getByRole('menuitem', { name: /Session options/ }).click()
  await page.waitForSelector('.hm-modal')
  await expect(page.locator('.hm-modal input[type=number]').first()).toHaveValue('60')
  await page.keyboard.press('Escape')
  await expect(page.locator('.hm-modal')).toHaveCount(0)
  await expect(more).toBeFocused()

  // Activity picker stays open when clicking its contents and closes on outside click.
  await page.locator('.hm-activity-picker').click()
  await expect(page.locator('.hm-activity-pop')).toBeVisible()
  await page.locator('.hm-activity-pop .hm-popover-head').click()
  await expect(page.locator('.hm-activity-pop')).toBeVisible()
  await page.mouse.click(40, 300)
  await expect(page.locator('.hm-activity-pop')).toHaveCount(0)

  // Test-plan attach menu: Escape closes and returns focus; outside pointer closes.
  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a3-testplan')
  await page.waitForSelector('.hm-testplan-tool', { timeout: 15000 })
  await page.getByRole('button', { name: /Add row/ }).click()
  const attach = page.getByRole('button', { name: /Attach latest real run/ })
  await attach.click()
  await expect(page.locator('.hm-attach-menu')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.locator('.hm-attach-menu')).toHaveCount(0)
  await expect(attach).toBeFocused()
  await attach.click()
  await expect(page.locator('.hm-attach-menu')).toBeVisible()
  await page.mouse.click(20, 120)
  await expect(page.locator('.hm-attach-menu')).toHaveCount(0)
  expect(errors).toEqual([])
})

test('Guided paper highlights are translucent in reverse drags, survive view changes and stay removable', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  const fileId = await uploadPdfFixture(page, server)
  await disableServiceWorker(page)
  await routeLessonToFixture(page, fileId)

  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a1-flowchart')
  await page.waitForSelector('.hm-flow-canvas-wrap', { timeout: 15000 })
  await page.getByRole('button', { name: /Add START shape/ }).click()
  await expect(page.locator('.hmf-node-g')).toHaveCount(1)

  await page.getByRole('button', { name: 'Paper', exact: true }).click()
  await page.waitForSelector('.hm-paper-sheet canvas', { timeout: 15000 })
  await expect(page.locator('.hm-paper-page-control input')).toHaveValue('8')
  await page.waitForFunction(() => {
    const c = document.querySelector('.hm-paper-sheet canvas') as HTMLCanvasElement | null
    return !!c && c.width > 100 && c.height > 100
  })
  await page.waitForTimeout(700)
  await page.getByRole('button', { name: /Annotate/ }).click()
  await page.getByRole('button', { name: 'Highlight', exact: true }).click()
  await expect(page.locator('.hm-paper-text-layer.selectable')).toBeVisible()
  await page.getByRole('button', { name: 'Area', exact: true }).click()
  const overlay = page.locator('.hm-annot-overlay')
  await expect(overlay).toBeVisible()
  await page.waitForTimeout(300)
  const ob = await overlay.boundingBox()
  const vh = page.viewportSize()!.height
  const y = Math.min(ob!.y + ob!.height * 0.60, Math.max(ob!.y + 30, vh - 44))
  // Reverse drag: start on the right and drag left across a line of text.
  await page.mouse.move(ob!.x + ob!.width * 0.56, y)
  await page.mouse.down()
  await page.mouse.move(ob!.x + ob!.width * 0.16, y - 8, { steps: 8 })
  await page.mouse.up()
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(1)
  await expectTranslucent(page)
  const hlBox = await page.locator('.hm-ann-highlight.learner').boundingBox()
  expect(hlBox!.x).toBeGreaterThanOrEqual(ob!.x - 1)
  expect(hlBox!.x + hlBox!.width).toBeLessThanOrEqual(ob!.x + ob!.width + 1)

  // Toggle layer off/on.
  await page.getByRole('button', { name: 'My notes', exact: true }).click()
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(0)
  await page.getByRole('button', { name: 'My notes', exact: true }).click()
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(1)

  // Zoom, rotate and resize; overlay stays aligned inside the page.
  await page.locator('.hm-paper-zoom-controls .icon-btn[aria-label="Zoom in"]').click()
  await page.waitForTimeout(350)
  const zoomAfter = await page.locator('.hm-paper-zoom').innerText()
  await page.locator('.hm-paper-zoom-controls .icon-btn[aria-label="Rotate page"]').click()
  await page.waitForTimeout(450)
  const obRot = await overlay.boundingBox()
  const hlRot = await page.locator('.hm-ann-highlight.learner').boundingBox()
  expect(hlRot!.x).toBeGreaterThanOrEqual(obRot!.x - 2)
  expect(hlRot!.x + hlRot!.width).toBeLessThanOrEqual(obRot!.x + obRot!.width + 2)
  await page.setViewportSize({ width: 1120, height: 720 })
  await page.waitForTimeout(300)
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(1)

  // Close/reopen preserves page, zoom and the saved annotation; editor state survives.
  await page.getByRole('button', { name: 'Close paper' }).click()
  await expect(page.locator('.hmf-node-g')).toHaveCount(1)
  await page.getByRole('button', { name: 'Paper', exact: true }).click()
  await expect(page.locator('.hm-paper-page-control input')).toHaveValue('8')
  await expect(page.locator('.hm-paper-zoom')).toHaveText(zoomAfter)
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(1)

  // Remove the saved annotation.
  await page.getByRole('button', { name: /Inspect/ }).click()
  await page.locator('.hm-ann-mini').first().click()
  await page.getByRole('button', { name: /Delete annotation/ }).click()
  await expect(page.locator('.hm-ann-highlight.learner')).toHaveCount(0)

  // A permitted Guided check opens Review; returning restores the same attempt and shape.
  await page.getByRole('button', { name: 'Close paper' }).click()
  await page.getByRole('button', { name: /Check my work/ }).click()
  await page.waitForSelector('.hm-review')
  await expect(page.locator('.hm-review-priority')).toContainText('One START and one END oval')
  await page.getByRole('button', { name: /Back to work/ }).click()
  await expect(page.locator('.hmf-node-g')).toHaveCount(1)
  expect(errors).toEqual([])
})

test('Exam mode blocks coaching, hints, worked content, teacher overlays and revision export until submission', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  // Generated Unit 4 Exam pseudocode (screenshot-4 scenario): no pre-submission coaching content.
  await page.goto(server + '/holdmyhand?lesson=u4-typing-variant-1&mode=exam&scope=focused&activity=u4-a2-pseudocode')
  await page.waitForSelector('.hm-pseudo-tool', { timeout: 15000 })
  await expect(page.locator('.hm-pseudo-sync')).toHaveCount(0)
  await expect(page.locator('.hm-trace-lab')).toHaveCount(0)
  const generatedText = await page.locator('body').innerText()
  expect(generatedText).not.toMatch(/Trace lab|Matching instruction|worked solution|Generate a random|OUTPUT target/i)
  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await expect(page.locator('.hm-drawer')).toContainText('Help is locked during the Exam attempt')
  await expect(page.locator('.hm-drawer .hm-coach')).toHaveCount(0)
  await expect(page.locator('.hm-drawer .hm-worked-solution')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'More', exact: true }).click()
  await expect(page.getByRole('menuitem', { name: /Revision PDF/ })).toBeDisabled()
  await expect(page.getByRole('menuitem', { name: /Clean PDF/ })).toBeEnabled()
  await page.keyboard.press('Escape')

  // Switch Watch → Exam on the original paper, then check reload, overlays and export endpoint.
  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=watch&scope=full')
  await page.waitForSelector('.hm-flow-canvas-wrap', { timeout: 15000 })
  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await expect(page.locator('.hm-drawer .hm-coach')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'More', exact: true }).click()
  await page.getByRole('button', { name: 'Exam', exact: true }).click()
  await expect(page.locator('.hm-appbar-mode')).toHaveText('Exam')
  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await expect(page.locator('.hm-drawer')).toContainText('Help is locked during the Exam attempt')
  await expect(page.locator('.hm-drawer .hm-coach')).toHaveCount(0)
  await expect(page.locator('.hm-drawer')).not.toContainText('Give me a hint')
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: 'Paper', exact: true }).click()
  await page.waitForSelector('.hm-paper-pane', { timeout: 15000 })
  await expect(page.locator('.hm-ann-highlight.teacher')).toHaveCount(0)
  await expect(page.locator('.hm-req-chip')).toHaveCount(0)
  await page.getByRole('button', { name: /Annotate/ }).click()
  await expect(page.getByRole('button', { name: 'My notes', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Atlas highlights', exact: true })).toHaveCount(0)

  await page.reload()
  await page.waitForSelector('.hm-flow-canvas-wrap', { timeout: 15000 })
  await expect(page.locator('.hm-appbar-mode')).toHaveText('Exam')
  await page.getByRole('button', { name: 'Help', exact: true }).click()
  await expect(page.locator('.hm-drawer .hm-coach')).toHaveCount(0)
  await expect(page.locator('.hm-drawer')).toContainText('locked')

  const sessions = await (await page.request.get(server + '/api/holdmyhand/sessions?lesson_id=u4-jan2026-typing&limit=20')).json()
  const examSession = sessions.sessions.find((s: any) => s.mode === 'exam' && s.status === 'in_progress')
  expect(examSession).toBeTruthy()
  const revision = await page.request.get(server + `/api/holdmyhand/sessions/${examSession.id}/export?type=revision`)
  expect(revision.status()).toBe(400)
  expect(await revision.text()).toContain('locked during an unsubmitted Exam attempt')
  const clean = await page.request.get(server + `/api/holdmyhand/sessions/${examSession.id}/export?type=clean`)
  expect(clean.ok()).toBeTruthy()
  expect(errors).toEqual([])
})

test('Review shows the most useful improvement first and submits Guided evaluation without changing grades', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a5-evaluation')
  await page.waitForSelector('.hm-eval-tool', { timeout: 15000 })
  const boxes = page.locator('.hm-eval-field textarea')
  const answers = [
    'The program meets the requirement to validate the character count because test 1 shows 4 is rejected and 5 is accepted. It generates the target and outputs name, time and correct count. A limitation is history is not saved.',
    'The comparison loop is efficient because it checks each position once in O(n). It is robust because invalid input is rejected and readable with helper functions.',
    'I used snake_case naming, docstrings and constants such as MIN_CHARS so a third party can maintain the code; comments explain intent and PEP 8 indentation is consistent.',
    'During testing, test 4 failed because the loop used > 5 instead of >= 5. I fixed the bug and retested; test 2 then showed the boundary accepted.',
    'A limitation is the timer depends on perf_counter and history is not saved. This affects the user; I would improve it next time by saving results.',
  ]
  for (let i = 0; i < answers.length; i++) await boxes.nth(i).fill(answers[i])
  await page.getByRole('button', { name: /Check my work/ }).click()
  await page.waitForSelector('.hm-review')
  await expect(page.locator('.hm-review-summary')).toContainText('6 of 6 checks passed')
  await expect(page.locator('.hm-review-summary')).toContainText('instant check')
  const checksDetails = page.locator('.hm-review-section').filter({ hasText: 'All checks' })
  await expect(checksDetails).not.toHaveAttribute('open', '')
  await checksDetails.locator('summary').click()
  await expect(checksDetails.locator('.hm-check-row')).toHaveCount(6)

  // Returning restores the draft; submission is deliberate and cancellable.
  await page.getByRole('button', { name: /Back to work/ }).click()
  await expect(boxes.first()).toHaveValue(answers[0])
  await page.getByRole('button', { name: 'Submit for review', exact: true }).click()
  await expect(page.locator('.hm-modal')).toContainText('Submit this attempt?')
  await page.keyboard.press('Escape')
  await expect(page.locator('.hm-modal')).toHaveCount(0)
  await expect(page.locator('.hm-review')).toHaveCount(0)
  await page.getByRole('button', { name: 'Submit for review', exact: true }).click()
  await page.locator('.hm-modal').getByRole('button', { name: /Submit for review/ }).click()
  await page.waitForSelector('.hm-review')
  await expect(page.locator('.hm-review-head')).toContainText('submitted attempt')
  const summary = page.locator('.hm-review-section').filter({ hasText: 'Attempt summary & mastery' })
  await summary.locator('summary').click()
  await expect(summary).toContainText('Atlas practice estimate')
  await expect(summary).toContainText(/not an official mark/i)
  await expect(summary).toContainText('Mastery status')
  const compare = page.locator('.hm-review-section').filter({ hasText: 'Compare with the worked answer' })
  await compare.locator('summary').click()
  await expect(compare.locator('.hm-compare-grid')).toBeVisible()
  expect(errors).toEqual([])
})

test('U3 Gantt embed gives the full workspace, keeps sheet and timeline together, and shows the honest overrun', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/holdmyhand?lesson=u3-jan2023-smart-town&mode=guided&scope=focused&activity=u3-a2-planning')
  await page.waitForSelector('.hm-gantt-embed .gantt-app', { timeout: 15000 })
  const gantt = page.locator('.hm-gantt-embed .gantt-app')
  await expect(gantt.locator('.gantt-row')).toHaveCount(17)
  const status = gantt.locator('.gantt-status-budget')
  await expect(status).toContainText('£101,227.43')
  await expect(status).toContainText('£90,000.00')
  await expect(status).toContainText('over')
  await expect(gantt.locator('.gantt-status-deadline')).toContainText('10 May')
  await expect(gantt.locator('.gantt-status-overload')).toContainText('1 overload')
  const viewport = page.viewportSize()!
  if (viewport.width > 900) {
    await expect(gantt.locator('.gantt-sheet-pane')).toBeVisible()
    await expect(gantt.locator('.gantt-chart-pane')).toBeVisible()
    await expect(gantt.locator('.gantt-mobile-tabs')).toBeHidden()
    const box = await gantt.boundingBox()
    expect(box!.width).toBeGreaterThan(viewport.width * 0.8)
    expect(box!.height).toBeGreaterThan(400)
  } else {
    await expect(gantt.locator('.gantt-mobile-tabs')).toBeVisible()
    await gantt.getByRole('tab', { name: 'Chart', exact: true }).click()
    await expect(gantt.locator('.gantt-chart-pane')).toBeVisible()
  }
  expect(errors).toEqual([])
})

test('Offline assets and the Python sandbox remain wired into HoldMyHand', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a4-program')
  await page.waitForSelector('.hm-python-tool', { timeout: 15000 })
  await expect(page.locator('.hm-code-head-actions')).toContainText('Local server sandbox')
  await page.getByRole('button', { name: 'More', exact: true }).click()
  await page.getByRole('menuitem', { name: /Download for offline/ }).click()
  await expect(page.locator('.hm-modal')).toContainText('Download this lesson for offline study')
  await expect(page.locator('.hm-modal')).toContainText('Offline Python execution via Pyodide')
  await page.locator('.hm-modal .icon-btn').click()

  await page.waitForFunction(async () => {
    if (!('serviceWorker' in navigator)) return false
    const reg = await navigator.serviceWorker.ready
    return !!reg.active
  }, null, { timeout: 15000 })
  for (const path of ['/sw.js', '/pyodide-worker.js', '/pyodide/pyodide.js', '/pyodide/pyodide.asm.wasm']) {
    const res = await page.request.get(server + path)
    expect(res.ok(), path).toBeTruthy()
  }

  const lesson = await (await page.request.get(server + '/api/holdmyhand/lessons/u4-jan2026-typing')).json()
  const code = lesson.activities.find((a: any) => a.tool === 'python').worked.python.code
  await page.locator('.hm-python-tool .cm-content').click()
  await page.keyboard.press('ControlOrMeta+A')
  await page.keyboard.insertText(code)
  await page.locator('.hm-python-actions button', { hasText: 'Run code' }).click()
  await page.waitForSelector('.hm-run-output', { timeout: 20000 })
  await expect(page.locator('.hm-run-output')).toContainText('Typing test result')
  await expect(page.locator('.hm-evidence-count')).toContainText('1')
  expect(errors).toEqual([])
})
