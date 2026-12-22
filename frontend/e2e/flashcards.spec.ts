import { expect } from '@playwright/test'
import { test } from './atlas'

const shots = process.env.ATLAS_SHOTS

test('typed answers are marked by the AI, which counts for more than the rating', async ({ page, server }, info) => {
  const shot = async (name: string) => { if (shots) await page.screenshot({ path: `${shots}/${info.project.name}-card-${name}.png` }) }
  const fits = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1)
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  // Stands in for the AI. The first mark is held back until the rating has been given.
  let release = () => {}
  const held = new Promise<void>(r => { release = r })
  const replies = [{ score: 2, feedback: 'That shape is a process.' }, { score: 9, feedback: 'Both exits and their labels.' }, { score: null, feedback: '', reason: 'error', message: 'Timed out' }]
  let asked = 0
  await page.route('**/api/practice/flashcards/mark', async route => {
    const reply = replies[asked++]
    if (asked === 1) await held
    await route.fulfill({ json: reply })
  })

  await page.goto(server + '/practice?tab=flashcards&unit=unit4')
  const answer = page.getByLabel('Your answer')
  await expect(answer).toBeFocused()
  await expect(page.getByRole('button', { name: 'Check my answer' })).toBeDisabled()
  await expect(page.locator('.flashcard-back')).toHaveCount(0)
  await answer.fill('a rectangle')
  await shot('type')
  await page.keyboard.press('Enter')
  await expect(page.locator('.flashcard-back')).toBeVisible()
  await expect(page.locator('.flashcard-mark')).toHaveText('Marking your answer…')
  await page.keyboard.press('4') // felt easy
  await expect(page.getByText('Waiting for the AI’s mark…')).toBeVisible()
  await fits()
  await shot('waiting')
  release()
  // The AI's 2 beats "Easy".
  await expect(page.locator('.flashcard-verdict')).toContainText('Again · Back in your next round')
  await expect(page.locator('.flashcard-verdict')).toContainText('AI 2/10 counts for 75%, your “Easy” for 25%')
  await expect(page.locator('.flashcard-mark')).toContainText('That shape is a process.')

  await page.keyboard.press('Enter')
  await expect(answer).toHaveValue('')
  await answer.fill('yes and no exits')
  await page.getByRole('button', { name: 'Check my answer' }).click()
  await expect(page.locator('.flashcard-mark')).toContainText('Both exits')
  await fits()
  await shot('feel')
  await page.locator('.rate-btn', { hasText: 'Hard' }).click()
  await expect(page.locator('.flashcard-verdict')).toContainText('Good · Back in 1 day')
  await expect(page.locator('.reward-host')).toContainText('+8 XP')
  await page.waitForTimeout(700)
  await fits()
  await shot('done')

  // No mark: the rating stands alone. Not knowing is one tap.
  await page.getByRole('button', { name: 'Next card' }).click()
  await answer.fill('loop back')
  await page.keyboard.press('Enter')
  await expect(page.locator('.flashcard-mark')).toContainText('only your rating counts. Timed out')
  await page.locator('.rate-btn', { hasText: 'Easy' }).click()
  await expect(page.locator('.flashcard-verdict')).toContainText('Easy · Back in 4 days')
  await page.getByRole('button', { name: 'Next card' }).click()
  await page.getByRole('button', { name: 'I don’t know' }).click()
  await expect(page.locator('.flashcard-verdict')).toContainText('Again')
  expect(asked).toBe(3)
})
