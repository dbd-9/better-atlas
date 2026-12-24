import { expect } from '@playwright/test'
import { test } from './atlas'

test('Gantt Studio calculates the live schedule, guards the budget and supports Undo', async ({ page, server }) => {
  const errors: string[] = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(msg.text()) })
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })

  await page.goto(server + '/gantt')
  await page.waitForSelector('.gantt-row')
  const app = page.locator('.gantt-app')
  await expect(app.locator('.gantt-row')).toHaveCount(17)
  const budget = app.locator('.gantt-status-budget')
  await expect(budget).toContainText('£101,227.43')
  await expect(budget).toContainText('£90,000.00')
  await expect(budget).toContainText('over')
  await expect(app.locator('.gantt-status-deadline')).toContainText('10 May')
  await expect(app.locator('.gantt-status-overload')).toContainText('1 overload')

  // Editing a rate that would increase the overrun triggers the budget guard before changing the plan.
  await app.locator('.gantt-view-switch button', { hasText: 'Resources' }).click()
  const rate = app.locator('input[aria-label="Hourly rate for Sophia Hurrell"]')
  await rate.fill('42')
  await rate.blur()
  const dialog = app.locator('.gantt-budget-dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('would put the forecast over the allocated budget')
  await dialog.locator('button', { hasText: 'Cancel' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(rate).toHaveValue('35')
  await expect(budget).toContainText('£101,227.43')

  // A cost-reducing edit applies immediately and Undo restores the previous plan.
  await rate.fill('30')
  await rate.blur()
  await expect(budget).toContainText('£100,377.43')
  await page.keyboard.press('Control+z')
  await expect(budget).toContainText('£101,227.43')
  await expect(rate).toHaveValue('35')

  // Reports derive every figure from the live schedule.
  await app.locator('.gantt-view-switch button', { hasText: 'Reports' }).click()
  await app.locator('.gantt-report-tabs button', { hasText: 'Cost report' }).click()
  await expect(app.locator('.gantt-report-card')).toContainText('Forecast total')
  await expect(app.locator('.gantt-report-card')).toContainText('£101,227.43')
  expect(errors).toEqual([])
})
