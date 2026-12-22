import { expect, test } from '@playwright/test'
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

test('a block that reaches zero pays, rests and chains', async ({ page }, info) => {
  test.setTimeout(90_000)
  const data = mkdtempSync(join(tmpdir(), 'atlas-finish-')), backend = resolve('../backend'), py = join(backend, '.venv/bin/python')
  const child = spawn(py, ['-m', 'uvicorn', 'app.main:app', '--port', '0', '--host', '127.0.0.1'], { cwd: backend, env: { ...process.env, ATLAS_DATA_DIR: data, ATLAS_FRONTEND_DIST: resolve('dist-test'), ATLAS_WEB_ENABLED: '0' } })
  try {
    const url = await new Promise<string>(ok => { let log = ''; child.stderr.on('data', c => { log += c; const m = log.match(/running on (http:\S+)/); if (m) ok(m[1]) }) })
    const sql = (q: string) => execFileSync(py, ['-c', 'import sqlite3,sys,glob;c=sqlite3.connect(glob.glob(sys.argv[1]+"/*.db")[0],timeout=20);c.execute(sys.argv[2]);c.commit()', data, q])
    const ago = (s: number) => new Date(Date.now() - s * 1000).toISOString().slice(0, 19) + '+00:00'
    await page.request.post(url + '/api/setup/finish', { data: { marks: {} } })
    await page.goto(url + '/')
    await page.getByRole('button', { name: /^25 min/ }).click()
    await expect(page.locator('.session-chip')).toBeVisible()
    for (const id of ['a', 'b', 'c']) sql(`INSERT INTO activity_log(kind, detail, created_at) VALUES('flashcard','${id} · good','${ago(60)}')`)
    sql(`UPDATE focus_blocks SET started_at='${ago(25 * 60 - 7)}'`)
    await page.goto(url + '/')
    await expect(page.locator('.session-card')).toContainText('15 XP so far')
    if (process.env.ATLAS_SHOTS) await page.screenshot({ path: `${process.env.ATLAS_SHOTS}/${info.project.name}-running.png` })
    await expect(page.locator('.reward-card')).toContainText('25 minute block complete', { timeout: 15000 })
    await page.waitForTimeout(350)
    if (process.env.ATLAS_SHOTS) await page.screenshot({ path: `${process.env.ATLAS_SHOTS}/${info.project.name}-complete.png` })
    await expect(page.locator('.session-card')).toContainText('Step away for a bit')
    await expect(page.locator('.session-chip')).toHaveText(/4:\d\d/)
    sql(`UPDATE focus_blocks SET started_at='${ago(30 * 60 - 4)}'`)
    sql(`UPDATE activity_log SET created_at='${ago(20 * 60)}'`)
    await page.reload()
    await expect(page.locator('.session-card')).toContainText('Break’s over', { timeout: 12000 })
    if (process.env.ATLAS_SHOTS) await page.screenshot({ path: `${process.env.ATLAS_SHOTS}/${info.project.name}-back.png` })
    await page.getByRole('button', { name: 'Start 25 minutes' }).click()
    await page.goto(url + '/')
    await expect(page.locator('.session-card')).toContainText('31 coins on the line')
    // Level-up takeover
    const { traps } = await (await page.request.get(url + '/api/practice/traps?unit=unit4')).json()
    await page.goto(url + '/practice?tab=traps&unit=unit4')
    let levelled = false
    for (const t of traps) {
      await expect(page.locator('.trap-question')).toHaveText(t.question)
      await page.locator('.trap-option').nth(t.answer).click()
      await expect(page.locator('.trap-feedback')).toBeVisible()
      if (await page.locator('.takeover').count()) {
        levelled = true
        await page.waitForTimeout(600)
        if (process.env.ATLAS_SHOTS) await page.screenshot({ path: `${process.env.ATLAS_SHOTS}/${info.project.name}-level.png` })
        break
      }
      await page.getByRole('button', { name: /Next question|See results/ }).click()
    }
    expect(levelled).toBe(true)
  } finally { child.kill(); rmSync(data, { recursive: true, force: true }) }
})
