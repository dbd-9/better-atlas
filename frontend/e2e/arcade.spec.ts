import { expect } from '@playwright/test'
import { test } from './atlas'

const shots = process.env.ATLAS_SHOTS

test('study in blocks, back yourself, then gamble the coins', async ({ page, server }, info) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  const shot = async (name: string, full = false) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-${name}.png`, fullPage: full }) }
  const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1)
  const api = page.request
  await api.post(server + '/api/setup/finish', { data: { marks: {} } })
  await api.patch(server + '/api/arcade/prefs', { data: { bedtime: '' } }) // so the test can run at night

  await page.goto(server + '/')
  await expect(page.locator('.session-card')).toContainText('Quick bursts')
  await fits()
  await shot('idle')

  // Starting a block opens the next quest and puts the timer in the top bar.
  await page.getByRole('button', { name: /^25 min/ }).click()
  await expect(page.locator('.session-chip')).toHaveText(/2[45]:\d\d/)
  await expect(page).toHaveURL(/\/practice/)
  await fits()
  await shot('block')
  await page.goto(server + '/arcade')
  await expect(page.locator('.arcade-closed')).toContainText('Opens in')
  await expect(page.locator('.machine').first().getByRole('button')).toHaveText('Closed')

  // Leaving early is allowed, after saying what it costs.
  await page.goto(server + '/')
  await page.getByRole('button', { name: 'Stop early' }).click()
  await expect(page.getByRole('dialog')).toContainText('Walk away from 25 coins?')
  await page.getByRole('button', { name: 'Stop and lose them' }).click()
  await expect(page.locator('.session-card')).toContainText('Quick bursts')
  await expect(page.locator('.session-chip')).toHaveCount(0)

  // Back yourself, then spin: the balance shown always ends up matching the server.
  await page.goto(server + '/arcade')
  await expect(page.locator('.bank-coins')).toContainText('50')
  await fits()
  await shot('arcade', true)
  await page.getByRole('button', { name: /next 3 traps right/ }).click()
  await expect(page.locator('.bet-live')).toContainText('25 coins down, 50 back')
  await page.getByRole('button', { name: /^Spin for 10/ }).click()
  await expect(page.locator('.machine-result').first()).toHaveText(/coins|Stake back/)
  const wallet = (await (await api.get(server + '/api/game')).json()).wallet
  await expect(page.locator('.coin-chip')).toHaveAccessibleName(new RegExp(`^${wallet.coins} coins`))
  await shot('spun')

  await page.getByRole('button', { name: /^Start with 10/ }).click()
  await page.getByRole('button', { name: /^Climb for/ }).click()
  await expect(page.locator('.machine-result').nth(1)).toHaveText(/if you stop now|Avalanche/)
  await shot('climb')

  // Winning the bet by actually getting three traps right.
  const { traps } = await (await api.get(server + '/api/practice/traps?unit=unit4')).json()
  await page.goto(server + '/practice?tab=traps&unit=unit4')
  for (const trap of traps.slice(0, 3)) {
    await expect(page.locator('.trap-question')).toHaveText(trap.question)
    await page.locator('.trap-option').nth(trap.answer).click()
    await page.getByRole('button', { name: /Next question|See results/ }).click()
  }
  await expect(page.locator('.reward-card.bet_won')).toBeVisible()
  await page.waitForTimeout(300)
  await shot('bet-won')
  expect(errors).toEqual([])
})
