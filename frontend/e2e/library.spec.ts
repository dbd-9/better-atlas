import { expect, type APIRequestContext } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import fs from 'fs'
import path from 'path'
import { test } from './atlas'

// Build the two-file archive in memory using bundled reports. Never depend on
// a student's library or upload test duplicates into their profile.
async function seedLibrary(request: APIRequestContext, server: string) {
  const python = path.resolve('../backend/.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
  const archive = execFileSync(python, ['-c', `
import io, sys, zipfile
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.write("../seed_assets/31771h-unit-4-pef-20260812.pdf", "Main Student book.pdf")
    z.write("../seed_assets/Unit3_Examiner_Report_Jan2022.pdf", "Unit 3 Revision Guide.pdf")
sys.stdout.buffer.write(buf.getvalue())
`], { maxBuffer: 8 * 1024 * 1024 })
  const name = 'Sample Computing.zip'
  await request.post(server + '/api/setup/finish', { data: {} })
  const created = await request.post(server + '/api/library/packs', { data: { name, kind: 'upload' } })
  const packUrl = server + '/api/library/packs/' + (await created.json()).pack.id
  const uploaded = await request.post(packUrl + '/files', {
    multipart: { file: { name, mimeType: 'application/zip', buffer: archive }, rel_path: name },
  })
  expect(uploaded.ok()).toBeTruthy()
  expect((await request.post(packUrl + '/finalize')).ok()).toBeTruthy()
}

test('Finder Library UI, ZIP explorer, Inbox save, dedupe modal, Tutor RAG & responsive audit', async ({ page, server }, testInfo) => {
  const SHOT_DIR = testInfo.outputPath('library')
  fs.mkdirSync(SHOT_DIR, { recursive: true })
  await seedLibrary(page.request, server)
  const consoleErrors: string[] = []
  const pageErrors: string[] = []
  page.on('console', (m) => {
    if (m.type() === 'error') {
      const txt = m.text()
      if (!txt.includes('favicon')) consoleErrors.push(txt)
    }
  })
  page.on('pageerror', (err) => pageErrors.push(err.message))

  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(`${server}/library`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.finder-shell')
  await page.waitForSelector('.file-row')

  // Desktop light screenshot
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'))
  await page.waitForTimeout(150)
  await page.screenshot({ path: path.join(SHOT_DIR, 'library-desktop-1440-light.png'), fullPage: false })

  // Verify Finder sidebar color-coded locations exist
  for (const label of ['All Files', 'Unit 4', 'Unit 3', 'Inbox · General']) {
    await expect(page.locator('.finder-sidebar').getByText(label).first()).toBeVisible()
  }
  await expect(page.locator('.finder-sidebar').getByText('Archives & Packs')).toBeVisible()

  // Switch to Dark theme & List view
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'))
  await page.getByRole('button', { name: 'List' }).click()
  await page.waitForSelector('.finder-table')
  await page.screenshot({ path: path.join(SHOT_DIR, 'library-desktop-1440-dark-list.png'), fullPage: false })

  // Switch back to Folders view and test folding/unfolding
  await page.getByRole('button', { name: 'Folders' }).click()
  const firstFolder = page.locator('.finder-folder-head').first()
  await expect(firstFolder).toHaveAttribute('aria-expanded', 'true')
  await firstFolder.click()
  await expect(firstFolder).toHaveAttribute('aria-expanded', 'false')
  await firstFolder.click()
  await expect(firstFolder).toHaveAttribute('aria-expanded', 'true')

  // Open Inbox · General location
  await page.locator('.finder-sidebar').getByRole('button', { name: /Inbox · General/ }).click()
  await page.waitForSelector('.finder-banner.inbox')
  await expect(page.getByText('Main Student book.pdf').first()).toBeVisible()
  await page.screenshot({ path: path.join(SHOT_DIR, 'library-inbox-dark.png'), fullPage: false })

  // Edit Main Student book.pdf in Inbox — ensure Save in Inbox (General) button is enabled
  const bookRow = page.locator('.file-row', { hasText: 'Main Student book.pdf' }).first()
  await bookRow.getByTitle('Edit location & tags').click()
  await expect(bookRow.getByRole('button', { name: /Save in Inbox/i })).toBeEnabled()
  await bookRow.getByRole('button', { name: /Close/i }).click()

  // Go back to All Files and open the uploaded archive.
  await page.locator('.finder-sidebar').getByRole('button', { name: /All Files/ }).click()
  await page.waitForSelector('.file-row')
  await page.locator('.file-row-name[title="Sample Computing.zip"]').click()
  await page.waitForSelector('.zip-explorer')
  await expect(page.locator('.zip-entries-list')).toContainText('Main Student book.pdf')
  await expect(page.locator('.zip-entries-list')).toContainText('Unit 3 Revision Guide.pdf')
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'))
  await page.waitForTimeout(150)
  await page.screenshot({ path: path.join(SHOT_DIR, 'library-zip-explorer-light.png'), fullPage: false })

  // Click a file inside the ZIP, verify Back to archive button returns to the ZIP
  await page.locator('.zip-entry-row', { hasText: 'Unit 3 Revision Guide.pdf' }).click()
  await page.waitForSelector('.preview-archive-back')
  await page.getByRole('button', { name: /Back to archive/i }).click()
  await page.waitForSelector('.zip-explorer')

  // Test "Filter Library to this ZIP" button
  await page.getByRole('button', { name: /Filter Library to this ZIP/i }).click()
  await page.waitForSelector('.finder-filter-chip')
  await expect(page.locator('.finder-filter-chip')).toContainText('Sample Computing')
  await page.locator('.finder-filter-chip button').click()

  // Test Upload Modal SHA-256 duplicate pre-check (unique content per project so parallel runs don't collide)
  const uniq = `${test.info().project.name}-${Date.now()}`
  await page.getByRole('button', { name: /Upload/i }).first().click()
  await page.waitForSelector('.dropzone')
  const sampleFile = path.join(SHOT_DIR, `dup-${uniq}.txt`)
  fs.writeFileSync(sampleFile, `Unique checksum browser test file ${uniq} for Atlas Library.`)
  const fileInput = page.locator('input[type="file"]').first()
  await fileInput.setInputFiles(sampleFile)
  await page.waitForTimeout(400)
  await page.getByRole('button', { name: /Upload 1 new file/i }).click()
  await page.waitForSelector('.upload-result')
  await expect(page.locator('.upload-result')).toContainText('1 file added')
  await page.getByRole('button', { name: /Upload more/i }).click()
  await page.locator('input[type="file"]').first().setInputFiles(sampleFile)
  await expect(page.locator('.upload-queue')).toContainText('Duplicate')
  await page.getByRole('button', { name: /Skip duplicates/i }).click()
  await page.waitForSelector('.upload-result')
  await expect(page.locator('.upload-result')).toContainText('Duplicates skipped')
  await page.getByRole('button', { name: /Review in Library/i }).click()

  // Responsive overflow check across desktop & mobile viewports in Light and Dark
  for (const vp of [
    { width: 1440, height: 900 },
    { width: 1280, height: 800 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(vp)
    for (const theme of ['light', 'dark']) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme)
      await page.waitForTimeout(120)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      expect(overflow, `Overflow at ${vp.width}x${vp.height} ${theme}: ${overflow}px`).toBeLessThanOrEqual(1)
    }
    if (vp.width === 390) {
      await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'light'))
      await page.waitForTimeout(120)
      await page.screenshot({ path: path.join(SHOT_DIR, 'library-mobile-390-light.png'), fullPage: false })
      await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'))
      await page.waitForTimeout(120)
      await page.screenshot({ path: path.join(SHOT_DIR, 'library-mobile-390-dark.png'), fullPage: false })
    }
  }

  expect(pageErrors, `Page errors: ${pageErrors.join(' | ')}`).toEqual([])
  expect(consoleErrors, `Console errors: ${consoleErrors.join(' | ')}`).toEqual([])
})

test('Ask Tutor uses evidence beyond the cover and keeps the selected PDF for follow-ups', async ({ page, server }) => {
  await seedLibrary(page.request, server)
  await page.goto(server + '/library')
  await page.locator('.file-row-name[title="Main Student book.pdf"]').click()
  await page.getByRole('dialog').getByRole('button', { name: 'Ask Tutor' }).click()
  await expect(page.getByPlaceholder(/Ask about flowcharts/)).toHaveValue('Summarise Main Student book.pdf')
  const send = page.getByRole('button', { name: 'Send (Enter)' })
  const replies = page.locator('.msg-assistant-body')
  await send.click()
  await expect(replies.first()).toContainText('pseudocode')
  await expect(replies.first()).not.toContainText(/all rights reserved|grade boundary/i)
  await page.getByPlaceholder(/Ask a follow-up/).fill('Break it down a bit more')
  await send.click()
  const second = replies.nth(1)
  await expect(second).toContainText('Work on one point first.')
  await expect(second).toContainText('Practice example')
  await expect(second).toContainText('Try it')
  await second.locator('summary').click()
  await expect(second.locator('.source-chip')).toHaveCount(1)
  await expect(second.locator('.source-chip')).toContainText('Main Student book.pdf')
})
