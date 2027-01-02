import { expect, test, type Page } from '@playwright/test'
import { choose, cover, evidence, saveDownload, watchPage } from './helpers'
import { samplePng } from './png'

watchPage()

const open = async (page: Page, buffer: Buffer, name = 'odd.png') => {
  await choose(page, 'Extract')
  await page.getByLabel('Stego or suspected image').setInputFiles({ ...cover, name, buffer })
  await expect(evidence(page).getByText(name)).toBeVisible()
}
const raw = (page: Page) => page.getByRole('region', { name: 'Raw data' })

/** Store bits in one plane of every channel, by rows, highest bit first. */
function hideBits(data: Buffer, plane = 0) {
  let index = 0
  return samplePng(480, 320, 8, [], (_x, _y, value) => {
    const byte = data[index >> 3]
    if (byte === undefined) return value
    const bit = (byte >> (7 - (index++ & 7))) & 1
    return (value & ~(1 << plane)) | (bit << plane)
  })
}

test('text from another program is found, previewed as plain text and saved', async ({ page }) => {
  const message = '<img src=x onerror=alert(1)> Meet at the north gate.'
  await open(page, hideBits(Buffer.from(`${message}\0`)))
  await expect(page.getByText(/^No STEGOMINE payload was found/)).toBeVisible()
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByText('1 layout with readable data.')).toBeVisible()
  const preview = page.getByRole('region', { name: 'Preview' })
  await expect(preview.getByText(`Readable text, ${message.length} bytes`)).toBeVisible()
  await expect(preview.getByText('<img src')).toBeVisible()
  await expect(preview.getByText('3c 69 6d 67')).toBeVisible()
  const saved = await saveDownload(page, () => preview.getByRole('button', { name: /^Save/ }).click())
  expect(saved.name).toBe('odd-raw.bin')
  expect(saved.data.toString()).toBe(message)

  // The analysis reports the same place.
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText(`RGB, plane 0, rows, highest bit first: readable text, ${message.length} bytes`)).toBeVisible()
})

test('a complete file is confirmed and saved with its exact size', async ({ page }) => {
  const file = samplePng(20, 10)
  await open(page, hideBits(file, 2))
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByRole('button', { name: /^Complete PNG image/ })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Read plane 2' })).toHaveAttribute('aria-pressed', 'true')
  const saved = await saveDownload(page, () => page.getByRole('button', { name: /as a \.bin file$/ }).click())
  expect(saved.data.equals(file)).toBe(true)
})

test('a layout can be chosen by hand, and mistakes are explained', async ({ page }) => {
  await open(page, samplePng())
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByText(/^No common layout starts with/)).toBeVisible()
  await page.getByRole('button', { name: 'Choose a layout yourself' }).click()
  await expect(raw(page).getByText('Nothing recognized')).toBeVisible()
  await expect(raw(page).getByText(/This layout holds 56\.3 KB/)).toBeVisible()
  await page.getByRole('button', { name: 'Read plane 1' }).click()
  await expect(raw(page).getByText(/This layout holds 112\.5 KB/)).toBeVisible()
  await choose(page, 'BGR')
  await choose(page, 'Lowest plane first')
  await choose(page, 'By columns')
  await expect(page.getByRole('button', { name: /^Save 112\.5 KB/ })).toBeVisible()
  await page.getByLabel('Bytes to save').fill('16')
  await expect(page.getByRole('button', { name: 'Save 16 bytes as a .bin file' })).toBeVisible()
  await page.getByLabel('Bytes to skip').fill('999999999')
  await expect(raw(page).getByText('That position is behind the last byte of this layout.')).toBeVisible()
  await page.getByLabel('Bytes to skip').fill('-1')
  await expect(raw(page).getByText('Bytes to skip must be a whole number.')).toBeVisible()
  await page.getByLabel('Bytes to skip').fill('0')
  for (const plane of [0, 1]) await page.getByRole('button', { name: `Read plane ${plane}` }).click()
  await expect(raw(page).getByText('Choose at least one bit plane.')).toBeVisible()
})

test('raw data fits a small screen', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  await choose(page, 'Extract')
  await page.getByLabel('Stego or suspected image').setInputFiles({ ...cover, buffer: hideBits(Buffer.from('Meet at the north gate at nine.\0')) })
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(page.getByRole('region', { name: 'Preview' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
})

test('JSON and text in another script are named and shown as they are', async ({ page }) => {
  const json = '{"to":"anna","at":9}'
  await open(page, hideBits(Buffer.from(`${json}\0`), 3), 'json.png')
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByText('1 layout with readable data.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Read plane 3' })).toHaveAttribute('aria-pressed', 'true')
  const preview = page.getByRole('region', { name: 'Preview' })
  await expect(preview.getByText(`JSON data, ${json.length} bytes`)).toBeVisible()

  const text = 'Встреча в девять часов'
  await open(page, hideBits(Buffer.from(`${text}\0`)), 'other.png')
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(preview.getByText(`Readable text, ${Buffer.byteLength(text)} bytes`)).toBeVisible()
  await expect(preview.getByText(text)).toBeVisible()
})

test('text that starts anywhere is found with its place, and saved', async ({ page }) => {
  const message = 'Meet at the north gate at nine, and bring the old map.'
  // 1,003 bits come first, so the text does not start at a whole byte.
  const bits = [...Buffer.from(message)].map((byte) => byte.toString(2).padStart(8, '0')).join('')
  let index = 0
  await open(page, samplePng(480, 320, 8, [], (_x, _y, value) => {
    const bit = bits[index++ - 1003]
    return bit === undefined ? value : (value & ~1) | Number(bit)
  }))
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByText('1 text at another position.')).toBeVisible()
  await expect(raw(page).getByText('RGB, plane 0, rows, from column 334 and row 0')).toBeVisible()
  await expect(page.getByLabel('Bits to skip before the first byte, 0 to 7')).toHaveValue('3')
  await expect(page.getByLabel('Bytes to skip')).toHaveValue('125')
  const preview = page.getByRole('region', { name: 'Preview' })
  await expect(preview.getByText(`Readable text, ${message.length} bytes`)).toBeVisible()
  const saved = await saveDownload(page, () => preview.getByRole('button', { name: /^Save/ }).click())
  expect(saved.data.toString()).toBe(message)
  await page.getByLabel('Bits to skip before the first byte, 0 to 7').fill('8')
  await expect(raw(page).getByText('Bits to skip must be a number from 0 to 7.')).toBeVisible()

  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByRole('heading', { name: 'Readable text at another position' })).toBeVisible()
  await expect(findings.getByText(/3 bits skipped, from column 334 and row 0: readable text, 54 bytes/)).toBeVisible()
})

test('data that is stored again and again is found without being readable', async ({ page }) => {
  // Bytes without any pattern, like encrypted data.
  let state = 1
  const block = Buffer.from(Array.from({ length: 300 }, () => (state = (state * 48271) % 2147483647) >> 12 & 255))
  const bits = [...block].map((byte) => byte.toString(2).padStart(8, '0')).join('')
  let index = 0
  await open(page, samplePng(480, 320, 8, [], (x, y, value) => {
    const place = index++ - 24_000
    const shade = (value + ((x * 7 + y * 13) ^ (x * y)) % 5) & 255
    return place < 0 || place >= bits.length * 20 ? shade : (shade & ~1) | Number(bits[place % bits.length])
  }))
  await page.getByRole('button', { name: 'Search common layouts' }).click()
  await expect(raw(page).getByText('1 place with bits that are stored more than once.')).toBeVisible()
  await expect(raw(page).getByText(/^Repeated bits do not prove hidden data/)).toBeVisible()
  await expect(raw(page).getByRole('button', { name: /^Repeated bits: 300 bytes, 20 times/ })).toBeVisible()
  const saved = await saveDownload(page, () => page.getByRole('button', { name: 'Save 300 bytes as a .bin file' }).click())
  const stream = [...saved.data].map((byte) => byte.toString(2).padStart(8, '0')).join('')
  // In front of the data, a few bits can be equal by chance.
  expect((bits + bits).includes(stream.slice(10))).toBe(true)

  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByRole('heading', { name: 'Repeated bits', exact: true })).toBeVisible()
  await expect(findings.getByText(/300 bytes, 20 times, in one place from column/)).toBeVisible()
})
