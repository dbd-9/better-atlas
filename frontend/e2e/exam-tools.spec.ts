import { expect, type Page } from '@playwright/test'
import { test } from './atlas'

const shots = process.env.ATLAS_SHOTS
const fits = async (page: Page) => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1)

test('a timed mock keeps answers, runs its three sittings and gets marked', async ({ page, server }, info) => {
  test.setTimeout(120_000)
  const shot = async (name: string) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-mock-${name}.png` }) }
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  await page.goto(server + '/mock?unit=unit4')
  await page.getByLabel(/Short version/).check()
  await shot('setup')
  await page.getByRole('button', { name: 'Set up mock' }).click()
  await page.getByRole('button', { name: 'Start', exact: true }).click()
  await expect(page.getByRole('timer')).toContainText(/\d+:\d\d/)
  await fits(page)
  await shot('running')

  const answer = page.locator('textarea').nth(1)
  await answer.fill('START\nINPUT name\nREPEAT\n    INPUT width\nUNTIL width >= 3')
  await answer.blur()
  await expect(page.getByText('Saved', { exact: true }).first()).toBeVisible()
  await answer.scrollIntoViewIfNeeded()
  await shot('answer')
  const locked = await page.request.post(server + '/api/tutor/chat', { data: { message: 'write my pseudocode' } })
  expect(locked.status()).toBe(409)
  await page.reload()
  await expect(page.locator('textarea').nth(1)).toHaveValue(/UNTIL width >= 3/)

  page.on('dialog', d => d.accept())
  for (let sitting = 0; sitting < 3; sitting++) {
    if (sitting) await page.getByRole('button', { name: 'Start', exact: true }).click()
    await page.getByRole('button', { name: 'Finish sitting' }).click()
    const confirm = page.getByRole('button', { name: /^(Yes|Finish now|Finish)$/ })
    if (await confirm.count()) await confirm.first().click()
    if (sitting < 2) await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeVisible()
  }
  await expect(page.getByRole('heading', { name: 'Mark your mock' })).toBeVisible()
  await expect(page.getByText('AI is off, so mark each activity yourself')).toBeVisible()
  await fits(page)
  await shot('marking')
  expect((await page.request.post(server + '/api/tutor/chat', { data: { message: 'What is SMART?' } })).status()).toBe(200)
})

test('writing practice keeps drafts and says when marking is off', async ({ page, server }, info) => {
  const shot = async (name: string) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-writing-${name}.png`, fullPage: true }) }
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  await page.goto(server + '/practice?tab=writing&task=pseudocode')
  const editor = page.getByLabel('Your pseudocode')
  await editor.fill('START\nINPUT number of cars\nIF cars > 5 THEN OUTPUT error\nCALCULATE total cost\nOUTPUT total\nEND')
  await page.reload()
  await expect(editor).toHaveValue(/OUTPUT total/)
  await page.getByRole('button', { name: /Mark it/ }).click()
  await expect(page.getByText(/Marking needs AI/)).toBeVisible()
  await fits(page)
  await shot('pseudocode')
  for (const task of ['testing', 'evaluation']) {
    await page.goto(server + `/practice?tab=writing&task=${task}`)
    await expect(page.getByRole('button', { name: /Mark it/ })).toBeVisible()
    await fits(page)
    await shot(task)
  }
})

test('costing, Unit 3 marking and Beat the examiner open and fit', async ({ page, server }, info) => {
  const shot = async (name: string) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-${name}.png`, fullPage: true }) }
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  await page.goto(server + '/practice?tab=costing')
  const inputs = page.locator('form input[inputmode="decimal"]')
  await expect(inputs.first()).toBeVisible()
  for (const input of await inputs.all()) await input.fill('1')
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeVisible()
  await fits(page)
  await shot('costing')

  await page.goto(server + '/practice?tab=unit3&task=u3-email')
  await page.getByRole('button', { name: 'Give me a project' }).click()
  await expect(page.getByLabel('Project brief')).toHaveValue(/Budget/)
  await fits(page)
  await shot('unit3')

  await page.goto(server + '/practice?tab=examiner')
  await expect(page.getByText('No marked answers yet')).toBeVisible()
  // Unit 3 rounds come from the same tool, one section at a time.
  await page.route('**/api/practice/examiner?unit_id=unit3', (route) => route.fulfill({ json: { seen: 0, right: 0, examples: [{
    id: 'ex_1', unit_id: 'unit3', activity_id: 'u3-pid', label: 'Activity 1 · PID · Risk planning', max: 6, bands: 2, source: 'June 2030 examiner report', shown: 'Excerpt',
    answer: 'Risk | Probability | Impact | Severity | Contingency Plan\nCabling arrives late | 2 | 3 | 6 | Order from a second supplier',
    rubric: { bands: [{ band: 1, low: 1, high: 3, text: 'Generic risks.' }, { band: 2, low: 4, high: 6, text: 'Risks from the scenario.' }] },
  }] } }))
  await page.goto(server + '/practice?unit=unit3')
  await page.getByRole('button', { name: /Beat the examiner/ }).click()
  await expect(page.getByRole('heading', { name: /Risk planning/ })).toBeVisible()
  await expect(page.getByText('Shown here: excerpt.')).toBeVisible()
  await expect(page.getByText('Unit 3 practice')).toBeVisible()
  await fits(page)
  await shot('examiner-unit3')
  await page.goto(server + '/practice?unit=unit4')
  await expect(page.getByRole('heading', { name: 'Timed mock' })).toBeVisible()
  await fits(page)
  await shot('hub')
})
