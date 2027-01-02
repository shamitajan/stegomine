import { expect, test, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import { choose, cover, evidence, openOriginal, saveDownload, unfold, watchPage } from './helpers'
import { chunk, samplePng } from './png'

watchPage()

const suspectInput = (page: Page) => page.getByLabel('Stego or suspected image')
const openSuspect = async (page: Page, file: typeof cover) => {
  await suspectInput(page).setInputFiles(file)
  await expect(evidence(page).getByText(file.name)).toBeVisible()
}
const analyze = async (page: Page) => {
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible()
  await unfold(page)
}
const hideFile = async (page: Page, size: number) => {
  let state = 1
  const data = Buffer.from(Array.from({ length: size }, () => (state = (state * 48271) % 2147483647) % 256))
  await choose(page, 'File')
  await page.getByLabel('File to hide').setInputFiles({ name: 'plan.bin', mimeType: 'application/octet-stream', buffer: data })
  await page.getByRole('checkbox', { name: /Encrypt with a password/ }).uncheck()
  await page.getByRole('button', { name: 'Hide payload' }).click()
  await expect(page.getByRole('link', { name: 'Download stego image' })).toBeVisible()
}

/** Pixels of a displayed picture at full size, once it has finished loading. */
async function shownPixels(page: Page, alt: string | RegExp): Promise<number[]> {
  const picture = page.getByAltText(alt)
  await expect(picture).toHaveAttribute('aria-busy', 'false')
  const encoded = await picture.evaluate((image: HTMLImageElement) => {
    const canvas = document.createElement('canvas')
    canvas.width = image.naturalWidth
    canvas.height = image.naturalHeight
    const context = canvas.getContext('2d')!
    context.drawImage(image, 0, 0)
    const { data } = context.getImageData(0, 0, canvas.width, canvas.height)
    let text = ''
    for (let i = 0; i < data.length; i += 8192) text += String.fromCharCode(...data.subarray(i, i + 8192))
    return btoa(text)
  })
  return [...Buffer.from(encoded, 'base64')]
}

test('bit planes and channels show the real bits of the open image', async ({ page }) => {
  await openOriginal(page)
  const picture = 'Original: valley.png'
  const full = await shownPixels(page, picture)
  const mismatches = (shown: number[], expected: (index: number) => number) =>
    shown.reduce((bad, value, index) => bad + (index % 4 < 3 && value !== expected(index) ? 1 : 0), 0)

  await choose(page, 'Bit 0')
  await expect(page.getByText(/^Bit 0 of every channel\./)).toBeVisible()
  expect(mismatches(await shownPixels(page, picture), (i) => (full[i]! & 1) * 255)).toBe(0)

  await choose(page, 'Green channel')
  await choose(page, 'Bit 5')
  await expect(page.getByText(/^Bit 5 of the green channel\. White is 1 and black is 0\./)).toBeVisible()
  const green = (i: number) => full[i - (i % 4) + 1]!
  expect(mismatches(await shownPixels(page, picture), (i) => ((green(i) >> 5) & 1) * 255)).toBe(0)

  await choose(page, 'All bits')
  expect(mismatches(await shownPixels(page, picture), green)).toBe(0)
  await choose(page, 'All channels')
  expect(mismatches(await shownPixels(page, picture), (i) => full[i]!)).toBe(0)
})

test('the bit plane choice applies to both images when comparing', async ({ page }) => {
  await openOriginal(page)
  await hideFile(page, 20_000)
  await choose(page, 'Side by side')
  await choose(page, 'Bit 0')
  const before = await shownPixels(page, 'Original: valley.png')
  const after = await shownPixels(page, 'Stego: valley-stego.png')
  expect(before.every((value) => value === 0 || value === 255)).toBe(true)
  expect(after).not.toEqual(before)
  await choose(page, 'Bit 1')
  expect(await shownPixels(page, 'Stego: valley-stego.png')).toEqual(await shownPixels(page, 'Original: valley.png'))
})

test('difference maps match the comparison figures', async ({ page }) => {
  await openOriginal(page)
  await hideFile(page, 20_000)
  await choose(page, 'Analyze')
  await choose(page, 'Difference')
  const caption = page.getByText(/^Orange marks each of the/)
  await expect(caption).toBeVisible()
  const stated = Number((await caption.innerText()).match(/each of the ([\d,]+)/)![1]!.replaceAll(',', ''))
  const map = await shownPixels(page, /^Difference between/)
  let orange = 0
  for (let i = 0; i < map.length; i += 4) if (map[i] === 255 && map[i + 1] === 170 && map[i + 2] === 40) orange++
  expect(orange).toBe(stated)
  expect(stated).toBeGreaterThan(10_000)
  await expect(evidence(page).getByText(new RegExp(`^${stated.toLocaleString('en-US')} \\(`))).toBeVisible()
  await expect(evidence(page).getByText(/^0\.9\d{5}$/)).toBeVisible()

  await choose(page, 'Amplified difference')
  await expect(page.getByText(/multiplied by 255\. .*largest real difference is 1 of 255/)).toBeVisible()
  const amplified = await shownPixels(page, /^Difference between/)
  expect(new Set(amplified)).toEqual(new Set([0, 255]))
})

test('analysis shows indicators, charts and the matching reports', async ({ page }) => {
  await openOriginal(page)
  await hideFile(page, 40_000)
  await analyze(page)
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText(/indicators, not proof/)).toBeVisible()
  await expect(findings.getByRole('heading', { name: 'STEGOMINE payload present' })).toBeVisible()
  await expect(findings.getByText('Statistical anomaly', { exact: true }).first()).toBeVisible()
  await expect(findings.getByRole('heading', { name: 'Replaced bits by plane' })).toBeVisible()
  await expect(findings.getByRole('heading', { name: 'Data stored in order' })).toBeVisible()
  await findings.getByText('What this means').nth(1).click()
  await expect(findings.getByText('Innocent explanation:').nth(1)).toBeVisible()

  const statistics = page.getByRole('region', { name: 'Statistics', exact: true })
  await expect(statistics.locator('.recharts-area')).toHaveCount(3)
  await statistics.locator('.recharts-surface').first().hover()
  await expect(statistics.getByText(/^Red value \d+$/)).toBeVisible()
  await choose(page, 'Chi-square')
  await expect(statistics.locator('.recharts-line')).toHaveCount(3)
  await choose(page, 'Bit planes')
  await statistics.getByRole('button', { name: 'Show bit 2' }).click()
  await expect(page.getByRole('radio', { name: 'Bit 2' })).toBeChecked()

  const json = await saveDownload(page, () => page.getByRole('button', { name: 'Save as JSON' }).click())
  expect(json.name).toBe('valley-stego-report.json')
  const report = JSON.parse(json.data.toString())
  await expect(evidence(page).getByText(`${report.comparison.psnr.toFixed(2)} dB`)).toBeVisible()
  await expect(evidence(page).getByText(report.image.sha256)).toBeVisible()
  for (const finding of report.findings) await expect(findings.getByText(finding.measured, { exact: true }).first()).toBeVisible()
  expect(report.comparison.original.sha256).toBe(createHash('sha256').update(cover.buffer).digest('hex'))

  const html = await saveDownload(page, () => page.getByRole('button', { name: 'Save as HTML' }).click())
  expect(html.name).toBe('valley-stego-report.html')
  const viewer = await page.context().newPage()
  const requests: string[] = []
  viewer.on('request', (request) => requests.push(request.url()))
  const blocked: string[] = []
  viewer.on('console', (message) => blocked.push(message.text()))
  await viewer.setContent(html.data.toString())
  await expect(viewer.getByRole('heading', { name: 'Forensic report' })).toBeVisible()
  await expect(viewer.getByText(report.image.sha256)).toBeVisible()
  await expect(viewer.getByText(`${report.comparison.psnr.toFixed(2)} dB`)).toBeVisible()
  expect(await viewer.locator('img').evaluateAll((all) => all.every((i) => (i as HTMLImageElement).naturalWidth > 0))).toBe(true)
  expect(requests.filter((url) => !url.startsWith('data:'))).toEqual([])
  expect(blocked).toEqual([])
})

test('an ordinary image is analyzed alone, and results never carry over', async ({ page }) => {
  await choose(page, 'Analyze')
  await expect(page.getByRole('button', { name: 'Analyze image' })).toBeDisabled()
  await openOriginal(page)
  await analyze(page)
  await expect(evidence(page).getByText('STEGOMINE payload present')).toHaveCount(0)
  await expect(page.getByText(/Covers the original image only\./)).toBeVisible()
  const json = await saveDownload(page, () => page.getByRole('button', { name: 'Save as JSON' }).click())
  expect(JSON.parse(json.data.toString()).comparison).toBeNull()

  await openOriginal(page, { ...cover, name: 'other.png', buffer: samplePng(200, 100) })
  await expect(page.getByRole('heading', { name: 'Findings' })).toHaveCount(0)
  await expect(page.getByRole('region', { name: 'Statistics', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Analyze image' })).toBeEnabled()
})

test('metadata and data after the image are shown as plain text', async ({ page }) => {
  const hostile = '<img src=x onerror=alert(1)>'
  const buffer = Buffer.concat([
    samplePng(120, 90, 8, [chunk('tEXt', Buffer.from(`Comment\0${hostile}`)), chunk('stEg', Buffer.from('12345'))]),
    Buffer.from('PK\x03\x04 hidden archive'),
  ])
  await openSuspect(page, { ...cover, name: 'odd.png', buffer })
  await analyze(page)
  const metadata = page.getByRole('region', { name: 'Metadata' })
  await expect(metadata.getByText(hostile)).toBeVisible()
  await expect(metadata.getByText('ZIP archive or Office document')).toBeVisible()
  await metadata.getByText('PNG sections').click()
  await expect(metadata.getByText('Not standard')).toBeVisible()
  await expect(evidence(page).getByText('stEg (5 bytes)')).toBeVisible()
})

test('bytes hidden inside a PNG file are told apart by their place', async ({ page }) => {
  const hidden = { rows: Buffer.from('%PDF-1.7 below the picture'), stream: Buffer.from('MZ behind the pixels') }
  const sections = [chunk('gAMA', Buffer.from('not a gamma value'))]
  const buffer = Buffer.concat([samplePng(120, 90, 8, sections, undefined, hidden), Buffer.from('PK\x03\x04 after the end')])
  await openSuspect(page, { ...cover, name: 'layers.png', buffer })
  await analyze(page)
  const findings = page.getByRole('region', { name: 'Findings' })
  const shown = (title: string) => findings.getByRole('listitem').filter({ has: page.getByRole('heading', { name: title }) })
  for (const [title, measured] of [
    ['Bytes behind the compressed pixels', '20 bytes, recognized as Windows program'],
    ['Pixel data below the last row', '26 bytes, recognized as PDF document, enough for 0.1 more rows'],
    ['Data after the end of the image', '18 bytes, recognized as ZIP archive or Office document'],
    ['Content of standard PNG sections', 'gAMA: wrong size for this section (17 bytes)'],
  ] as const) {
    await expect(shown(title).getByText('Suspected hidden data')).toBeVisible()
    await expect(shown(title).getByText(measured, { exact: true })).toBeVisible()
  }
  const metadata = page.getByRole('region', { name: 'Metadata' })
  await expect(metadata.getByRole('heading', { name: 'Bytes outside the picture' })).toBeVisible()
  await expect(metadata.getByText('17 bytes, type unknown')).toBeVisible()
  await expect(metadata.getByText('4d 5a 20 62')).toBeVisible()
})

test('pixel values are exact and do not move the layout', async ({ page }) => {
  await openOriginal(page)
  await openSuspect(page, { ...cover, name: 'copy.png' })
  await choose(page, 'Side by side')
  const pixels = await shownPixels(page, 'Original: valley.png')
  const stage = page.getByRole('group', { name: /^Image area/ })
  const before = await stage.boundingBox()
  await page.mouse.move(before!.x + 100, before!.y + before!.height / 2)
  const readout = page.getByRole('group', { name: 'Pixel values' })
  await expect(readout.getByText('R', { exact: true })).toHaveCount(2)
  const text = await readout.innerText()
  const [, x, y] = text.match(/x (\d+), y (\d+)/)!
  const start = (Number(y) * 480 + Number(x)) * 4
  const seen = [...text.matchAll(/([RGB])\s+(\d+)\s+([01]{8})/g)]
  expect(seen.map((match) => Number(match[2]))).toEqual([...pixels.slice(start, start + 3), ...pixels.slice(start, start + 3)])
  expect(seen.every((match) => parseInt(match[3]!, 2) === Number(match[2]))).toBe(true)
  expect(await stage.boundingBox()).toEqual(before)

  await stage.focus()
  await page.keyboard.press('ArrowLeft')
  await expect(readout.getByText(/^x \d+, y \d+$/)).toBeVisible()
})

test('a view that cannot load says so', async ({ page, request }) => {
  await openOriginal(page, { ...cover, name: 'gone.png' })
  const images: { id: string; filename: string }[] = await (await request.get('/api/v1/images')).json()
  for (const image of images.filter((item) => item.filename === 'gone.png')) await request.delete(`/api/v1/images/${image.id}`)
  await choose(page, 'Bit 3')
  await expect(page.getByRole('alert')).toContainText('This view could not be loaded.')
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('complementary', { name: 'Controls' }).getByRole('alert')).toBeVisible()
})

test('a payload from another version is explained', async ({ page }) => {
  // The service tests create such an image. Here only the display matters.
  await page.route('**/detect', (route) => route.fulfill({ json: { status: 'unsupported', payloads: [] } }))
  await openSuspect(page, cover)
  await choose(page, 'Extract')
  await expect(page.getByRole('alert')).toContainText('made by a different version of STEGOMINE')
  await expect(evidence(page).getByText('A STEGOMINE payload from a different version is present.')).toBeVisible()
})

test('analysis fits small screens', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 })
  await page.getByLabel('Original image', { exact: true }).setInputFiles(cover)
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible()
  await page.getByRole('button', { name: 'Evidence' }).click()
  await page.getByRole('radio', { name: 'Bit 0' }).check()
  await expect(page.getByText(/^Bit 0 of every channel\./)).toBeVisible()
  const stage = await page.getByRole('group', { name: /^Image area/ }).boundingBox()
  expect(stage!.height).toBeGreaterThan(120)
  expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)).toBe(false)
})

/** A shaded picture with fine grain. Some rows of one plane hold bits that look random, as another program would write them. */
function marked(plane: number, from: number, to: number): typeof cover {
  let state = 7
  const next = () => (state = (state * 48271) % 2147483647) >> 9
  const values = (x: number, y: number) => {
    const value = Math.floor(120 + 45 * Math.sin(x / 41) + 25 * Math.cos(y / 23)) + (next() % 7)
    return y >= from && y < to ? (value & ~(1 << plane)) | ((next() & 1) << plane) : value
  }
  return { ...cover, name: 'marked.png', buffer: samplePng(480, 320, 8, [], values) }
}

test('data in one plane is marked in the grid, the chart and both reports', async ({ page }) => {
  await openSuspect(page, marked(2, 64, 160))
  await analyze(page)
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText(/^Plane 2: rows from (19|20)\.\d% to (49|50)\.\d% of the height, in the red, green and blue channels$/)).toBeVisible()
  await expect(page.getByText('Statistical anomaly only')).toBeVisible()

  const statistics = page.getByRole('region', { name: 'Statistics', exact: true })
  await choose(page, 'Data in order')
  await expect(page.getByRole('radio', { name: 'Plane 2', exact: true })).toBeChecked()
  await expect(statistics.getByText(/^Estimated share .* Marked: rows from/)).toBeVisible()
  await expect(statistics.locator('.recharts-reference-area')).toHaveCount(1)
  await expect(statistics.locator('.recharts-line')).toHaveCount(3)
  // The choice works with the keyboard, and other planes have no mark.
  await page.getByRole('radio', { name: 'Plane 2', exact: true }).focus()
  await page.keyboard.press('ArrowRight')
  await expect(page.getByRole('radio', { name: 'Plane 3', exact: true })).toBeChecked()
  await expect(statistics.locator('.recharts-reference-area')).toHaveCount(0)

  const json = JSON.parse((await saveDownload(page, () => page.getByRole('button', { name: 'Save as JSON' }).click())).data.toString())
  // Kind, size and comparison read the same in the workspace and in the report.
  for (const finding of json.findings) {
    const item = findings.getByRole('listitem').filter({ has: page.getByRole('heading', { name: finding.title, exact: true }) })
    await expect(item).toContainText(json.vocabulary.kinds[finding.kind].label)
    await expect(item).toContainText(json.vocabulary.levels[finding.level].label)
    const reasons = finding.reasons.map(({ where, text }: { where: string; text: string }) => `${where && ` (${where})`}. ${text}`)
    const related = finding.related.map(({ text }: { text: string }) => text)
    for (const note of [finding.size?.text, finding.reference?.text, ...finding.supported_by, ...finding.contradicted_by, ...reasons, ...related])
      if (note) await expect(item).toContainText(note)
    await expect(findings.getByRole('list', { name: json.vocabulary.groups[finding.group].label })).toContainText(finding.title)
  }
  // The five pixel tests are one line of evidence, and the overview has no score.
  const overview = findings.getByRole('region', { name: 'Lines of evidence' })
  await expect(overview.getByRole('term')).toHaveCount(json.overview.lines.length)
  for (const line of json.overview.lines) await expect(overview).toContainText(line.text)
  await overview.getByText('Not examined, and known limits').click()
  for (const name of ['disagreements', 'notes', 'not_examined', 'limits'])
    for (const text of json.overview[name]) await expect(overview.getByText(text, { exact: true })).toBeVisible()
  expect(json.findings.filter((finding: { size: unknown }) => finding.size)).toHaveLength(1)
  await choose(page, 'Bit planes')
  const grid = statistics.getByRole('table', { name: 'Replaced bits by plane' })
  for (const channel of json.channels)
    for (const { plane, estimate } of channel.weighted.planes) {
      const name = { R: 'Red', G: 'Green', B: 'Blue' }[channel.channel as 'R' | 'G' | 'B']
      const shown = estimate === null ? '–' : `${(Math.min(1, Math.max(0, estimate)) * 100).toFixed(1)}%`
      await expect(grid.getByRole('button', { name: `${name}, bit ${plane}: ${shown}` })).toBeVisible()
    }
  await grid.getByRole('button', { name: /^Green, bit 2/ }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText(/^Bit 2 of the green channel\./)).toBeVisible()
  await expect(page.getByRole('radio', { name: 'Green channel' })).toBeChecked()

  const html = await saveDownload(page, () => page.getByRole('button', { name: 'Save as HTML' }).click())
  const viewer = await page.context().newPage()
  await viewer.setContent(html.data.toString())
  await expect(viewer.getByRole('img', { name: 'Estimated share of replaced bits in plane 2 by row' })).toBeVisible()
  const shown = `${(json.channels[0].weighted.planes[2].estimate * 100).toFixed(1)}%`
  await expect(viewer.getByRole('row').filter({ hasText: shown }).first()).toContainText('2')
})

/** Saves the sample as JPEG and opens it with the browser, then adds or subtracts 1 in some values. */
async function fromJpeg(page: Page, share: number) {
  const source = samplePng(480, 320, 8, [], (x, y, value) => value + ((x * 31 + y * 17) % 5)).toString('base64')
  const result = await page.evaluate(async ([png, changed]) => {
    const canvas = new OffscreenCanvas(480, 320)
    const pen = canvas.getContext('2d')!
    const read = async (blob: Blob) => pen.drawImage(await createImageBitmap(blob), 0, 0)
    await read(new Blob([Uint8Array.from(atob(png), (letter) => letter.charCodeAt(0))]))
    await read(await canvas.convertToBlob({ type: 'image/jpeg', quality: 0.9 }))
    const pixels = pen.getImageData(0, 0, 480, 320)
    let state = 1
    const random = () => (state = (state * 48271) % 2147483647) / 2147483647
    for (let i = 0; i < pixels.data.length; i++)
      if (i % 4 < 3 && random() < changed / 2) pixels.data[i]! += random() < 0.5 ? -1 : 1
    pen.putImageData(pixels, 0, 0)
    return [...new Uint8Array(await (await canvas.convertToBlob({ type: 'image/png' })).arrayBuffer())]
  }, [source, share] as const)
  return { ...cover, name: share ? 'changed.png' : 'opened.png', buffer: Buffer.from(result) }
}

test('added and subtracted values are found in a picture from a JPEG file', async ({ page }) => {
  await openSuspect(page, await fromJpeg(page, 0.01))
  await analyze(page)
  const findings = page.getByRole('region', { name: 'Findings' })
  await expect(findings.getByText(/checked pixels \(.*%\), spread evenly over the picture$/)).toBeVisible()
  await expect(page.getByText('Statistical anomaly only')).toBeVisible()

  await openSuspect(page, await fromJpeg(page, 0))
  await analyze(page)
  await expect(findings.getByText(/^None of 1\d\d,\d\d\d$/)).toBeVisible()
})

test('unusual planes are marked in the grid', async ({ page }) => {
  await openSuspect(page, marked(1, 0, 320))
  await analyze(page)
  await choose(page, 'Bit planes')
  const grid = page.getByRole('table', { name: 'Replaced bits by plane' })
  await expect(grid.getByRole('button', { name: /unusual$/ })).toHaveCount(3)
  await expect(grid.getByRole('button', { name: /^Red, bit 1: .*, unusual$/ })).toBeVisible()
})

test('the new statistics fit small screens', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 780 })
  await page.getByLabel('Stego or suspected image').setInputFiles(marked(0, 0, 100))
  await choose(page, 'Analyze')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByRole('heading', { name: 'Findings' })).toBeVisible()
  await page.getByRole('button', { name: 'Evidence' }).click()
  for (const tab of ['Bit planes', 'Data in order']) {
    await page.getByRole('radio', { name: tab }).check()
    expect(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), tab).toBe(false)
  }
  const chart = await page.getByRole('region', { name: 'Statistics', exact: true }).locator('.recharts-wrapper').boundingBox()
  expect(chart!.height).toBeGreaterThan(80)
})
