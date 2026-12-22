import { expect } from '@playwright/test'
import { test } from './atlas'

const shots = process.env.ATLAS_SHOTS

test('studying earns XP, starts a streak and completes quests', async ({ page, server }, info) => {
  test.setTimeout(90_000)
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  const shot = async (name: string) => { if (!shots) return; await page.waitForTimeout(350); await page.screenshot({ path: `${shots}/${info.project.name}-${name}.png` }) }
  const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1)
  const api = page.request
  await api.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/')
  const chip = page.locator('.streak-chip')
  await expect(chip).toHaveAccessibleName(/0 days streak, 0 XP today/)
  await expect(page.locator('.momentum')).toContainText('Earn 20 XP today to start a streak.')
  await expect(page.locator('.quest')).toHaveCount(3)
  await fits()

  // Four cards make the streak safe, whatever the ratings were.
  await page.goto(server + '/practice?tab=flashcards&unit=unit4')
  for (const [i, rating] of ['Again', 'Easy', 'Hard', 'Good'].entries()) {
    await page.getByLabel('Your answer').fill('my best guess')
    await page.keyboard.press('Enter')
    await page.locator('.rate-btn', { hasText: rating }).click()
    if (i === 0) {
      await expect(page.locator('.reward-pop')).toContainText('+5 XP')
      await shot('pop')
    }
    await expect(page.getByText(`${i + 1} reviewed`)).toBeVisible()
    await page.getByRole('button', { name: 'Next card' }).click()
  }
  await expect(page.locator('.reward-card')).toContainText('1 day streak')
  await expect(chip).toHaveClass(/safe/)
  await shot('streak')

  // Traps: a run builds, and the fifth in a row pays a bonus.
  const { traps } = await (await api.get(server + '/api/practice/traps?unit=unit4')).json()
  await page.goto(server + '/practice?tab=traps&unit=unit4')
  for (const trap of traps.slice(0, 5)) {
    await expect(page.locator('.trap-question')).toHaveText(trap.question)
    await page.locator('.trap-option').nth(trap.answer).click()
    await page.getByRole('button', { name: /Next question|See results/ }).click()
  }
  await expect(page.locator('.reward-host')).toContainText('5 in a row')
  await shot('run')
  if (traps.length > 5) await expect(page.locator('.run-chip')).toHaveText(/5 in a row/)

  await page.goto(server + '/')
  await expect(page.locator('.momentum')).toContainText('1 day streak')
  await expect(page.locator('.goal-ring')).toHaveClass(/full/)
  await page.locator('.momentum').scrollIntoViewIfNeeded()
  await page.waitForTimeout(1000)
  await fits()
  await shot('overview')
  if (shots) await page.locator('.momentum').screenshot({ path: `${shots}/${info.project.name}-momentum.png` })

  await page.getByRole('button', { name: /of 15 badges/ }).click()
  await expect(page.getByRole('dialog')).toContainText('Untrappable')
  await page.waitForTimeout(500)
  await shot('badges')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(errors).toEqual([])
})
