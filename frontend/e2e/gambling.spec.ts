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
  await api.patch(server + '/api/gambling/prefs', { data: { bedtime: '' } }) // so the test can run at night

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
  await page.goto(server + '/gambling')
  await expect(page.locator('.gambling-closed')).toContainText('Opens in')
  await expect(page.locator('.machine .btn-primary')).toHaveText('Closed')

  // Leaving early is allowed, after saying what it costs.
  await page.goto(server + '/')
  await page.getByRole('button', { name: 'Stop early' }).click()
  await expect(page.getByRole('dialog')).toContainText('Walk away from 25 coins?')
  await page.getByRole('button', { name: 'Stop and lose them' }).click()
  await expect(page.locator('.session-card')).toContainText('Quick bursts')
  await expect(page.locator('.session-chip')).toHaveCount(0)

  // Back yourself, then spin: the balance shown always ends up matching the server.
  await page.goto(server + '/gambling')
  await expect(page.locator('.bank-coins')).toContainText('50')
  await fits()
  await shot('gambling', true)
  await page.getByRole('button', { name: /next 3 traps right/ }).click()
  await expect(page.locator('.bet-live')).toContainText('25 coins down, 50 back')
  await page.getByRole('button', { name: /^Spin for 10/ }).click()
  await expect(page.locator('.machine-result')).toHaveText(/coins|Stake back/)
  const wallet = (await (await api.get(server + '/api/game')).json()).wallet
  await expect(page.locator('.coin-chip')).toHaveAccessibleName(new RegExp(`^${wallet.coins} coins`))
  await shot('spun')

  await page.getByRole('button', { name: 'The Climb' }).click()
  await page.getByRole('button', { name: /^Start with 10/ }).click()
  await page.getByRole('button', { name: /^Climb for/ }).click()
  await expect(page.locator('.machine-result')).toHaveText(/if you stop now|Avalanche/)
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

test('every game plays to a result and matches the server', async ({ page, server }, info) => {
  test.setTimeout(90_000)
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  const shot = async (name: string) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-${name}.png`, fullPage: true }) }
  const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1)
  const api = page.request
  await api.post(server + '/api/setup/finish', { data: { marks: {} } })
  await api.patch(server + '/api/gambling/prefs', { data: { bedtime: '' } })
  const wallet = async () => (await (await api.get(server + '/api/game')).json()).wallet
  const result = page.locator('.machine-result')
  const main = page.locator('.machine-side .btn-primary')
  const open = async (name: string) => {
    await page.getByRole('navigation', { name: 'Games' }).getByRole('button', { name }).click()
    await expect(page.getByRole('region', { name })).toBeVisible()
    await fits()
  }
  const settled = async () => { await expect(page.locator('.coin-chip')).toHaveAccessibleName(new RegExp(`^${(await wallet()).coins} coins`)) }

  await page.goto(server + '/arcade') // the old address still works
  await expect(page).toHaveURL(/\/gambling$/)

  await open('Roulette')
  await page.getByRole('button', { name: '17', exact: true }).click()
  await expect(main).toHaveText('10 on 17')
  await page.getByRole('button', { name: 'Black', exact: true }).click()
  await shot('roulette')
  await main.click()
  await expect(result).toHaveText(/^\d+ (red|black|green)\. (\+\d+|Lost 10) coins$/, { timeout: 10_000 })
  await settled()
  await shot('roulette-done')

  await open('Mines')
  await page.getByRole('button', { name: '3', exact: true }).click()
  await main.click()
  await expect(result).toHaveText(/Pick a tile/)
  await page.getByRole('button', { name: 'Tile 13' }).click()
  await expect(result).toHaveText(/if you stop now|Boom/)
  await shot('mines')
  if (/stop now/.test(await result.innerText())) {
    // An open round survives looking at another game.
    await open('Reels'); await open('Mines')
    await expect(result).toHaveText(/if you stop now/)
    await main.click()
    await expect(page.locator('.mines .bomb')).toHaveCount(3)
  }
  await settled()

  if ((await wallet()).coins >= 10) {
    await open('Blackjack')
    await main.click()
    await expect(result).toHaveText(/You have|coins|draw/, { timeout: 8_000 })
    await shot('blackjack')
    const stand = page.getByRole('button', { name: 'Stand' })
    if (await stand.isVisible()) await stand.click()
    await expect(result).toHaveText(/coins|draw/, { timeout: 12_000 })
    await expect(page.getByRole('button', { name: /Deal for|Not enough|XP for/ })).toBeVisible()
    await settled()
    await shot('blackjack-done')
  }
  if ((await wallet()).coins >= 10) {
    await open('Plinko')
    await main.click()
    await page.waitForTimeout(900)
    await shot('plinko')
    await expect(page.locator('.plinko .hit')).toBeVisible({ timeout: 8_000 })
    await settled()
  }
  if ((await wallet()).coins >= 10) {
    await open('Crash')
    await main.click()
    await page.waitForTimeout(1500)
    await shot('crash')
    const cash = page.getByRole('button', { name: /^Cash out/ })
    if (await cash.isVisible()) await cash.click({ timeout: 2000 }).catch(() => {}) // it may crash first
    await expect(result).toHaveText(/Out at|Crashed at/, { timeout: 60_000 })
    await settled()
    await shot('crash-done')
  }
  expect(errors).toEqual([])
})
