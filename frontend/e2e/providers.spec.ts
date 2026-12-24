import { expect } from '@playwright/test'
import { test } from './atlas'

test('provider menus group by company, then connection, then that option’s models and efforts', async ({ page, server }) => {
  await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
  await page.goto(server + '/settings#ai')
  const form = page.locator('#atlas-provider')
  await form.getByRole('button', { name: 'Online' }).click()
  const company = form.getByRole('combobox', { name: 'Provider', exact: true })
  const method = form.getByRole('combobox', { name: 'Connect with' })
  const model = form.getByRole('combobox', { name: 'Model', exact: true })
  const effort = form.getByRole('combobox', { name: 'Reasoning effort' })

  await expect(company.locator('option')).toHaveText([
    'OpenAI', 'Anthropic (Claude)', 'Google', 'OpenCode', 'DeepSeek', 'Z.ai (GLM)', 'Ollama (on this computer)', 'Custom API',
  ])

  // OpenAI: the ChatGPT plan comes first and needs no key.
  await company.selectOption('openai')
  await expect(method.locator('option')).toHaveText(['ChatGPT plan (Codex app)', 'API key (pay as you go)'])
  await expect(method).toHaveValue('codex-cli')
  await expect(model).toHaveValue('default')
  await expect(form.getByLabel('Model ID')).toHaveCount(0)
  await expect(form.getByPlaceholder('Paste your key')).toHaveCount(0)
  await expect(effort.locator('option')).toHaveText(['Model default', 'Low', 'Medium', 'High', 'Extra high'])
  await method.selectOption('openai')
  await expect(form.getByPlaceholder('Paste your key')).toBeVisible()
  await expect(effort.locator('option')).toHaveText(['Model default', 'Low', 'High', 'Max'])

  // Anthropic has one way to connect, so the second menu is fixed.
  await company.selectOption('anthropic')
  await expect(method).toBeDisabled()
  await expect(method).toHaveValue('claude-cli')
  await expect(model.locator('option')).toHaveText(['Plan default', 'Fable (most capable)', 'Opus', 'Sonnet', 'Haiku (fastest)', 'Other model…'])
  await expect(effort.locator('option')).toHaveText(['Model default', 'Low', 'Medium', 'High', 'Extra high', 'Max'])

  // Google: Antigravity plan or a Gemini API key.
  await company.selectOption('google')
  await expect(method.locator('option')).toHaveText(['Google AI plan (Antigravity)', 'Gemini API key'])

  // OpenCode sign-ins have no effort setting.
  await company.selectOption('opencode')
  await expect(method).toHaveValue('opencode-cli')
  await expect(effort).toHaveCount(0)

  // Saving a subscription option keeps the chosen model and shows it again after reload.
  await company.selectOption('anthropic')
  await model.selectOption('sonnet')
  await effort.selectOption('high')
  await form.getByRole('button', { name: 'Save AI settings' }).click()
  await expect(form.getByRole('status').filter({ hasText: 'AI settings saved.' })).toBeVisible()
  await page.reload()
  await expect(form.getByRole('combobox', { name: 'Model', exact: true })).toHaveValue('sonnet')
  await expect(form.getByRole('combobox', { name: 'Reasoning effort' })).toHaveValue('high')
})

test.describe('with remembered settings', () => {
  test.use({ serviceWorkers: 'block' }) // so the test can hold back the server's answer
  test('the AI form replaces remembered settings with the saved ones, but keeps your edits', async ({ page, server }) => {
    await page.request.post(server + '/api/setup/finish', { data: { marks: {} } })
    await page.goto(server + '/settings#ai')
    const provider = page.locator('#atlas-provider').getByRole('combobox', { name: 'Provider', exact: true })
    const model = page.locator('#atlas-provider').getByRole('combobox', { name: 'Model', exact: true })
    await expect(page.locator('#atlas-provider')).toBeVisible()
    await page.request.put(server + '/api/settings/ai', { data: { mode: 'online', provider: 'claude-cli', model: 'sonnet' } })

    // Hold the server's answer back so the page has to open from its older copy.
    let release = () => {}
    const held = new Promise<void>(done => { release = done })
    await page.route('**/api/settings', async route => { await held; await route.continue() })
    await page.reload()
    await page.locator('#atlas-provider').getByRole('button', { name: 'Online' }).click()
    await expect(provider).not.toHaveValue('anthropic')
    release()
    await expect(provider).toHaveValue('anthropic')
    await expect(model).toHaveValue('sonnet')

    await model.selectOption('opus')
    await page.request.put(server + '/api/settings/ai', { data: { mode: 'online', provider: 'claude-cli', model: 'haiku' } })
    await Promise.all([
      page.waitForResponse('**/api/settings'),
      page.evaluate(() => { window.dispatchEvent(new Event('online')) }),
    ])
    await expect(model).toHaveValue('opus')
  })
})
