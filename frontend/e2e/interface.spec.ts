import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { choose, cover, evidence, openOriginal, watchPage } from './helpers'
import { samplePng } from './png'

watchPage()

const controls = (page: Page) => page.getByRole('complementary', { name: 'Controls' })
const hideMessage = async (page: Page, password?: string) => {
  await page.getByLabel('Message to hide').fill('Meet at the old mine.')
  if (password) await page.getByLabel('Password', { exact: true }).fill(password)
  else await page.getByRole('checkbox', { name: /Encrypt with a password/ }).uncheck()
  await page.getByRole('button', { name: password ? 'Encrypt and hide' : 'Hide payload' }).click()
  await expect(page.getByRole('link', { name: 'Download stego image' })).toBeVisible()
}
const violations = async (page: Page) => {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  return violations.map((item) => `${item.id}: ${item.nodes.map((node) => node.target.join(' ')).join(', ')}`)
}
const dropFile = async (page: Page, target: string, name: string) => {
  const data = await page.evaluateHandle(
    ([encoded, fileName]) => {
      const bytes = Uint8Array.from(atob(encoded!), (char) => char.charCodeAt(0))
      const transfer = new DataTransfer()
      transfer.items.add(new File([bytes], fileName!, { type: 'image/png' }))
      return transfer
    },
    [cover.buffer.toString('base64'), name],
  )
  await page.dispatchEvent(target, 'drop', { dataTransfer: data })
}

test('every state meets the automated accessibility rules', async ({ page }) => {
  expect(await violations(page)).toEqual([])
  await openOriginal(page)
  await hideMessage(page, 'correct horse battery')
  expect(await violations(page)).toEqual([])
  await choose(page, 'Extract')
  await page.getByLabel('Password', { exact: true }).fill('wrong password')
  await page.getByRole('button', { name: 'Decrypt and recover' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  expect(await violations(page)).toEqual([])
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible()
  for (const tab of ['Histograms', 'Bit planes', 'Data in order', 'Chi-square']) {
    await choose(page, tab)
    expect(await violations(page), tab).toEqual([])
  }
  await page.getByRole('button', { name: 'History', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  expect(await violations(page)).toEqual([])
})

test('payload and encryption status stay visible beside each image', async ({ page }) => {
  await openOriginal(page)
  await expect(controls(page).getByText('No STEGOMINE payload')).toBeVisible()
  await hideMessage(page, 'correct horse battery')
  await expect(page.getByRole('status').filter({ hasText: 'The original image is unchanged.' })).toBeVisible()
  await expect(controls(page).getByText('Encrypted message', { exact: true })).toBeVisible()
  await expect(controls(page).getByText('Stego image, created here')).toBeVisible()
  await choose(page, 'Analyze')
  await expect(controls(page).getByText('Encrypted message', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Dismiss message' }).click()
  await expect(page.getByText('The original image is unchanged.')).toHaveCount(0)
})

test('an examined image is only called stego once a payload is found', async ({ page }) => {
  await page.getByLabel('Stego or suspected image').setInputFiles({ ...cover, name: 'unknown.png' })
  await expect(page.getByText('Suspected: unknown.png')).toBeVisible()
  await expect(controls(page).getByText('Suspected image', { exact: true })).toBeVisible()
  await expect(page.getByRole('radio', { name: 'Suspected' })).toBeChecked()
  await openOriginal(page)
  await hideMessage(page)
  await expect(page.getByRole('radio', { name: 'Stego' })).toBeVisible()
  await expect(controls(page).getByText('Unencrypted message', { exact: true })).toBeVisible()
})

test('images can be dropped on the viewer, and stray drops are harmless', async ({ page }) => {
  await expect(page.getByText('Drop a PNG here to hide data in it')).toBeVisible()
  await dropFile(page, '[role=group][aria-label^="Image area"]', 'dropped.png')
  await expect(page.getByAltText('Original: dropped.png')).toBeVisible()
  await dropFile(page, 'header', 'stray.png')
  await expect(page.getByAltText('Original: dropped.png')).toBeVisible()
  await expect(page.getByText('stray.png')).toHaveCount(0)
})

test('findings separate confirmed payloads from statistics', async ({ page }) => {
  await openOriginal(page)
  await hideMessage(page)
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText('Confirmed STEGOMINE payload')).toBeVisible()
  await page.getByRole('radio', { name: 'Original', exact: true }).last().check()
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(findings.getByText('Confirmed STEGOMINE payload')).toHaveCount(0)
  await expect(findings.getByText(/Nothing unusual found|Statistical anomaly only|No alarm, but some checks are inconclusive/)).toBeVisible()
  await findings.getByText('How to read these labels').click()
  await expect(findings.getByText('A valid STEGOMINE header was read from the pixels.')).toBeVisible()
  for (const kind of ['Confirmed finding', 'Direct observation', 'Statistical observation', 'Estimate'])
    await expect(findings.getByRole('term').filter({ hasText: new RegExp(`^${kind}$`) })).toBeVisible()
})

test('a recovered message opens on small screens', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 })
  await page.getByLabel('Original image', { exact: true }).setInputFiles({ ...cover, buffer: samplePng(200, 150) })
  await hideMessage(page)
  await page.getByRole('button', { name: 'Controls' }).click()
  await choose(page, 'Extract')
  await page.getByRole('button', { name: 'Recover payload' }).click()
  await expect(page.getByTestId('recovered-text')).toBeVisible()
  await expect(evidence(page).getByText('Integrity verified')).toBeVisible()
})

test('an unreachable service is explained and can be retried', async ({ page }) => {
  await page.route('**/api/v1/health', (route) => route.abort())
  await page.reload()
  await expect(page.getByRole('alert')).toContainText('The STEGOMINE service is not responding.')
  await page.unroute('**/api/v1/health')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
})
