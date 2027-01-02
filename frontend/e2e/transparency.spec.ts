import { expect, test, type Page } from '@playwright/test'
import { choose, cover, evidence, openOriginal, unfold, watchPage } from './helpers'
import { chunk, palettePng, transparentPng } from './png'

watchPage()

const analyze = async (page: Page) => {
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible()
  await unfold(page)
}
const finding = (page: Page, title: string) =>
  page.getByRole('region', { name: 'Findings' }).getByRole('listitem').filter({ has: page.getByRole('heading', { name: title, exact: true }) })

test('the transparency channel can be viewed and measured', async ({ page }) => {
  await openOriginal(page, { ...cover, name: 'glass.png', buffer: transparentPng() })
  await choose(page, 'Transparency channel')
  await expect(page.getByText(/^Transparency, from 0/)).toBeVisible()
  await expect(page.getByAltText('Original: glass.png')).toHaveAttribute('src', /channel=A$/)
  await page.getByRole('group', { name: /^Image area/ }).hover()
  await expect(page.getByRole('group', { name: 'Pixel values' })).toContainText(/A\s+12[78]/)

  await analyze(page)
  await expect(finding(page, 'Transparency channel').getByText('No result')).toBeVisible()
  await expect(finding(page, 'Transparency channel')).toContainText('0.4% opaque, 99.2% partly and 0.4% fully transparent, with 256 values')
  await expect(finding(page, 'Transparency channel')).toContainText('Fully transparent pixels store 120 colors')
  await choose(page, 'Transparency')
  await expect(page.getByText('These figures raise no alarm')).toBeVisible()
  await page.getByRole('button', { name: 'Show transparency bit 7' }).click()
  await expect(page.getByRole('radio', { name: 'Bit 7' })).toBeChecked()
  await expect(page.getByAltText('Original: glass.png')).toHaveAttribute('src', /channel=A&plane=7$/)

  // An image without transparency has no such view, and shows its colors instead.
  await openOriginal(page)
  await expect(page.getByRole('radio', { name: 'Transparency channel' })).toHaveCount(0)
  await expect(page.getByRole('radio', { name: 'All channels' })).toBeChecked()
  await expect(page.getByAltText('Original: valley.png')).toHaveAttribute('src', /channel=RGB&plane=7$/)
})

test('a palette image gets an explanation, and its file is still checked', async ({ page }) => {
  await openOriginal(page, { ...cover, name: 'icon.png', buffer: palettePng() })
  await analyze(page)
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText('Pixels not examined')).toBeVisible()
  await expect(findings.getByText('Not used for images with a color palette')).toHaveCount(5)
  for (const tab of ['Data in order', 'Chi-square', 'Bit planes']) {
    await choose(page, tab)
    await expect(page.getByRole('region', { name: 'Statistics', exact: true }).getByText(/^This image uses a color palette/)).toBeVisible()
  }
  await expect(page.getByRole('table', { name: 'Replaced bits by plane' })).toHaveCount(0)

  await choose(page, 'Playground')
  await expect(page.getByText(/^The original image uses a color palette/)).toBeVisible()

  await openOriginal(page, { ...cover, name: 'odd-icon.png', buffer: palettePng(200, 120, [chunk('stEg', Buffer.from('12345'))]) })
  await analyze(page)
  await expect(evidence(page).getByText('Suspected hidden data').first()).toBeVisible()
  await expect(finding(page, 'Nonstandard PNG sections')).toContainText('stEg (5 bytes)')
})
