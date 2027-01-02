import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { samplePng } from './png'

export const cover = { name: 'valley.png', mimeType: 'image/png', buffer: samplePng() }

export const evidence = (page: Page) => page.getByRole('complementary', { name: 'Evidence' })
export const openOriginal = async (page: Page, file = cover) => {
  await page.getByLabel('Original image', { exact: true }).setInputFiles(file)
  await expect(evidence(page).getByText(file.name)).toBeVisible()
}
export const choose = (page: Page, name: string) => page.getByRole('radio', { name, exact: true }).check()

export async function saveDownload(page: Page, action: () => Promise<void>) {
  const [download] = await Promise.all([page.waitForEvent('download'), action()])
  return { name: download.suggestedFilename(), data: readFileSync(await download.path()) }
}
/** Shows the checks without a find, which are folded at first. */
export async function unfold(page: Page) {
  const quiet = page.getByText(/^Nothing found \(\d+\)$/)
  if (await quiet.count()) await quiet.click()
}
/** Open the app for each test, and fail it on any page error or blocked resource. */
export function watchPage() {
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
}
