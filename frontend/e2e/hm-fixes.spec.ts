import { expect } from '@playwright/test'
import { test } from './atlas'

// Regression coverage for the student-journey fixes:
// four-port arrow drawing, keyboard undo/redo, practice booklets and the offline tutor opener.
test.describe('HoldMyHand student journey fixes', () => {
  test.skip(({ browserName, viewport }) => browserName !== 'chromium' || !viewport || viewport.width < 1000, 'desktop chromium only')

  test('flowchart: drag from a shape port to add an arrow, then undo/redo with the keyboard', async ({ page, server }) => {
    await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
    await page.goto(`${server}/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a1-flowchart`, { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Add START shape/ }).click()
    await page.getByRole('button', { name: 'Input', exact: true }).click()
    await expect(page.locator('.hmf-node-g')).toHaveCount(2)
    await expect(page.locator('.hmf-port')).toHaveCount(8)

    const start = await page.locator('.hmf-node-g', { hasText: 'START' }).boundingBox()
    const input = await page.locator('.hmf-node-g', { hasText: 'INPUT value' }).boundingBox()
    expect(start && input).toBeTruthy()
    await page.mouse.move(start!.x + start!.width / 2, start!.y + start!.height)
    await page.mouse.down()
    await page.mouse.move(input!.x + input!.width / 2, input!.y + input!.height / 2, { steps: 8 })
    await page.mouse.up()
    await expect(page.locator('.hmf-edge')).toHaveCount(1)

    await page.locator('.hm-flow-svg').click({ position: { x: 12, y: 12 } })
    await page.keyboard.press('Control+z')
    await expect(page.locator('.hmf-edge')).toHaveCount(0)
    await page.keyboard.press('Control+y')
    await expect(page.locator('.hmf-edge')).toHaveCount(1)
    await page.keyboard.press('Control+z')
    await expect(page.locator('.hmf-edge')).toHaveCount(0)
    await page.keyboard.press('Control+Shift+z')
    await expect(page.locator('.hmf-edge')).toHaveCount(1)
  })

  test('pseudocode: Ctrl/Cmd+Z and redo work inside the editor', async ({ page, server }) => {
    await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
    await page.goto(`${server}/holdmyhand?lesson=u4-jan2026-typing&mode=guided&scope=focused&activity=u4-a2-pseudocode`, { waitUntil: 'networkidle' })
    const ta = page.getByLabel('Pseudocode editor')
    await ta.click()
    await page.keyboard.type('START')
    await page.waitForTimeout(800)
    await page.keyboard.type('\nINPUT firstName')
    await page.waitForTimeout(800)
    await page.keyboard.press('Control+z')
    await expect(ta).toHaveValue('START')
    await page.keyboard.press('Control+y')
    await expect(ta).toHaveValue('START\nINPUT firstName')
    await page.keyboard.press('Control+Shift+z')
    await expect(ta).toHaveValue('START\nINPUT firstName')
  })

  test('practice booklets show their own scenario instead of typing-speed text', async ({ page, server }) => {
    await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
    await page.goto(`${server}/holdmyhand?lesson=u4-practice-car-rental&mode=guided&scope=focused&activity=u4-a1-flowchart`, { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: 'Paper', exact: true }).click()
    const booklet = page.locator('.hm-generated-booklet')
    await expect(booklet).toContainText('Car rental')
    await expect(booklet).toContainText('Car rental quote')
    await expect(booklet).not.toContainText(/typing speed/i)
  })

  test('offline tutor answers greetings and teaching requests without the refusal', async ({ page, server }) => {
    const put = await page.request.put(`${server}/api/settings/ai`, { data: { mode: 'offline' } })
    expect(put.ok()).toBeTruthy()
    for (const message of ['hi', 'h', 'teach me']) {
      const res = await page.request.post(`${server}/api/tutor/chat`, { data: { message, use_web: false } })
      const body = await res.json()
      expect(body.refused, message).toBeFalsy()
      expect(body.answer).toContain('Unit 4')
      expect(body.answer).not.toContain('anti-cheating confidence law')
    }
    const offTopic = await page.request.post(`${server}/api/tutor/chat`, { data: { message: 'What is the weather tomorrow?', use_web: false } })
    const offTopicBody = await offTopic.json()
    expect(offTopicBody.refused).toBeFalsy()
    expect(offTopicBody.answer.trim().length).toBeGreaterThan(0)
    expect(offTopicBody.answer).not.toContain('anti-cheating confidence law')
  })
})
