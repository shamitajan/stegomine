import { expect, test, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { samplePng } from './png'

const PASSWORD = 'correct horse battery'
const cover = { name: 'valley.png', mimeType: 'image/png', buffer: samplePng() }

const evidence = (page: Page) => page.getByRole('complementary', { name: 'Evidence' })
const openOriginal = async (page: Page, file = cover) => {
  await page.getByLabel('Original image', { exact: true }).setInputFiles(file)
  await expect(evidence(page).getByText(file.name)).toBeVisible()
}
const choose = (page: Page, name: string) => page.getByRole('radio', { name, exact: true }).check()

async function saveDownload(page: Page, action: () => Promise<void>) {
  const [download] = await Promise.all([page.waitForEvent('download'), action()])
  return { name: download.suggestedFilename(), data: readFileSync(await download.path()) }
}
const downloadStego = (page: Page) =>
  saveDownload(page, () => page.getByRole('link', { name: 'Download stego image' }).click())

const problems = new WeakMap<Page, string[]>()
test.beforeEach(async ({ page }) => {
  const seen: string[] = []
  problems.set(page, seen)
  page.on('pageerror', (error) => seen.push(error.message))
  page.on('console', (message) => {
    // Expected API refusals are logged by the browser as failed resources.
    if (message.type() === 'error' && !message.text().includes('Failed to load resource')) seen.push(message.text())
  })
  await page.goto('/')
})
test.afterEach(({ page }) => {
  expect(problems.get(page)).toEqual([])
})

test('hide an encrypted message, share the file and recover it', async ({ page }) => {
  const message = 'Meet at the old mine.\nयह गुप्त है 🔐'
  await openOriginal(page)
  await page.getByLabel('Message to hide').fill(message)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Encrypt and hide' }).click()

  await expect(evidence(page).getByText('AES-256-GCM')).toBeVisible()
  await expect(evidence(page).getByText(/^\d+\.\d\d dB$/)).toBeVisible()
  await expect(page.getByRole('slider', { name: 'Comparison position' })).toBeVisible()
  const stego = await downloadStego(page)
  expect(stego.name).toBe('valley-stego.png')

  // Start again, as the recipient would.
  await page.reload()
  await choose(page, 'Extract')
  await page
    .getByLabel('Stego or suspected image')
    .setInputFiles({ name: stego.name, mimeType: 'image/png', buffer: stego.data })
  await expect(page.getByText('An encrypted message was found.')).toBeVisible()

  await page.getByLabel('Password', { exact: true }).fill('not the password')
  await page.getByRole('button', { name: 'Decrypt and recover' }).click()
  await expect(page.getByRole('alert')).toContainText('The password is wrong')
  await expect(page.getByTestId('recovered-text')).toHaveCount(0)

  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Decrypt and recover' }).click()
  await expect(page.getByTestId('recovered-text')).toHaveText(message, { useInnerText: true })
  await expect(page.getByText('Decrypted and authenticated')).toBeVisible()
  // The digest covers every byte, including the line break.
  await expect(evidence(page).getByText(createHash('sha256').update(message).digest('hex'))).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('hide a file and recover it byte for byte in the same session', async ({ page }) => {
  const secret = Buffer.from(Array.from({ length: 5000 }, (_, i) => (i * 31) % 256))
  await openOriginal(page)
  await choose(page, 'File')
  await page
    .getByLabel('File to hide')
    .setInputFiles({ name: 'plan.bin', mimeType: 'application/octet-stream', buffer: secret })
  await page.getByRole('checkbox', { name: 'Green' }).uncheck()
  await choose(page, '2')
  await choose(page, 'Scattered')
  await page.getByRole('checkbox', { name: /Encrypt with a password/ }).uncheck()
  await page.getByRole('button', { name: 'Hide payload' }).click()
  await expect(evidence(page).getByText('RB, 2 bits, scattered')).toBeVisible()

  await choose(page, 'Extract')
  await page.getByRole('button', { name: 'Recover payload' }).click()
  await expect(page.getByText('Integrity verified')).toBeVisible()
  const saved = await saveDownload(page, () => page.getByRole('button', { name: 'Save recovered file' }).click())
  expect(saved.name).toBe('plan.bin')
  expect(saved.data.equals(secret)).toBe(true)
})

test('capacity follows the settings and blocks a payload that is too large', async ({ page }) => {
  await openOriginal(page)
  await page.getByRole('checkbox', { name: /Encrypt with a password/ }).uncheck()
  // 480 x 320 x 3 bits = 57,600 bytes, less 98 bytes of overhead.
  await expect(evidence(page).getByText('57,502 bytes')).toBeVisible()
  await page.getByRole('checkbox', { name: 'Red' }).uncheck()
  await page.getByRole('checkbox', { name: 'Blue' }).uncheck()
  await expect(evidence(page).getByText('19,102 bytes')).toBeVisible()

  await page.getByLabel('Message to hide').fill('x'.repeat(19_103))
  await expect(page.getByText('The payload is 1 byte too large for these settings.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Hide payload' })).toBeDisabled()
  await page.getByLabel('Message to hide').fill('x'.repeat(19_102))
  await page.getByRole('button', { name: 'Hide payload' }).click()
  await expect(page.getByRole('link', { name: 'Download stego image' })).toBeVisible()
})

test('clean, damaged and unsupported images are reported honestly', async ({ page }) => {
  await choose(page, 'Extract')
  const suspect = page.getByLabel('Stego or suspected image')
  await suspect.setInputFiles(cover)
  await expect(page.getByText(/No STEGOMINE payload was found\. The image may still/)).toBeVisible()

  await suspect.setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: Buffer.from('not a png') })
  await expect(page.getByRole('alert')).toContainText('Only PNG images are supported.')
  await suspect.setInputFiles({ name: 'deep.png', mimeType: 'image/png', buffer: samplePng(20, 20, 16) })
  await expect(page.getByRole('alert')).toContainText('16-bit PNG images are not supported')
  await suspect.setInputFiles({ name: 'cut.png', mimeType: 'image/png', buffer: cover.buffer.subarray(0, 900) })
  await expect(page.getByRole('alert')).toContainText('truncated')
  // The last good image is still open.
  await expect(evidence(page).getByText('valley.png')).toBeVisible()
})

test('viewer keeps comparison unavailable until both images fit it', async ({ page }) => {
  const slider = page.getByRole('radio', { name: 'Slider' })
  await expect(slider).toBeDisabled()
  await openOriginal(page)
  const suspect = page.getByLabel('Stego or suspected image')
  await suspect.setInputFiles({ name: 'small.png', mimeType: 'image/png', buffer: samplePng(100, 80) })
  await expect(evidence(page).getByText('small.png')).toBeVisible()
  await expect(slider).toBeDisabled()
  await suspect.setInputFiles({ ...cover, name: 'copy.png' })
  await expect(slider).toBeEnabled()
  await choose(page, 'Side by side')
  await expect(page.getByAltText('Original: valley.png')).toBeVisible()
  await expect(page.getByAltText('Stego: copy.png')).toBeVisible()

  const zoom = page.getByLabel('Zoom level')
  const before = parseInt(await zoom.innerText())
  await page.getByRole('button', { name: 'Zoom in' }).click()
  expect(parseInt(await zoom.innerText())).toBeGreaterThan(before)
  await page.getByRole('button', { name: 'Fit to window' }).click()
  await expect(zoom).toHaveText(`${before}%`)
})

test('session history reopens and removes images', async ({ page }) => {
  await openOriginal(page, { ...cover, name: 'history-check.png' })
  await page.reload()
  await page.getByRole('button', { name: 'History', exact: true }).click()
  const row = page.getByRole('listitem').filter({ hasText: 'history-check.png' })
  await row.getByRole('button', { name: 'Examine' }).click()
  await expect(page.getByAltText('Stego: history-check.png')).toBeVisible()
  await page.getByRole('button', { name: 'History', exact: true }).click()
  await row.getByRole('button', { name: 'Remove history-check.png' }).click()
  await expect(row).toHaveCount(0)
  await page.getByRole('button', { name: 'Close history' }).click()
  await expect(page.getByAltText('Stego: history-check.png')).toHaveCount(0)
})

test('small screens reach every panel', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 })
  await page.getByLabel('Original image', { exact: true }).setInputFiles(cover)
  await page.getByRole('checkbox', { name: /Encrypt with a password/ }).uncheck()
  await page.getByLabel('Message to hide').fill('pocket sized')
  await page.getByRole('button', { name: 'Hide payload' }).click()
  await expect(page.getByRole('link', { name: 'Download stego image' })).toBeVisible()
  await page.getByRole('button', { name: 'Controls' }).click()
  await expect(page.getByLabel('Message to hide')).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
  expect(overflow).toBe(false)
})

test('keyboard focus is never hidden behind the action bar', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 620 })
  await openOriginal(page)
  await page.getByLabel('Message to hide').focus()
  const bar = page.getByRole('button', { name: 'Encrypt and hide' }).locator('..')
  for (let step = 0; step < 8; step++) {
    await page.keyboard.press('Tab')
    const focused = await page.locator(':focus').boundingBox()
    const top = (await bar.boundingBox())!.y
    expect(focused!.y + focused!.height, `focus step ${step + 1}`).toBeLessThanOrEqual(top)
  }
  await expect(page.getByRole('button', { name: 'Show password' })).toBeFocused()
})
