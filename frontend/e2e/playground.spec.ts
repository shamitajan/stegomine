import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { choose, cover, evidence, openOriginal, saveDownload, watchPage } from './helpers'
import { samplePng } from './png'

watchPage()

const table = (page: Page) => page.getByRole('table', { name: 'Results by configuration' })
const row = (page: Page, name: string) => table(page).getByRole('row').filter({ hasText: name })
const run = (page: Page) => page.getByRole('button', { name: /^Run \d+ configurations?$/ })
const finished = (page: Page) => expect(run(page)).toBeVisible({ timeout: 60_000 })
const openPlayground = async (page: Page, file = cover) => {
  await openOriginal(page, file)
  await choose(page, 'Playground')
}
const violations = async (page: Page) => {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  return violations.map((item) => `${item.id}: ${item.nodes.map((node) => node.target.join(' ')).join(', ')}`)
}

test('configurations are compared with each other and with the original', async ({ page }) => {
  await openPlayground(page)
  await page.getByLabel('Size in bytes').fill('30000')
  await page.getByRole('button', { name: 'Single bit planes' }).click()
  await expect(page.getByRole('button', { name: /^Edit [A-L] / })).toHaveCount(9)
  await run(page).click()
  await finished(page)
  await expect(table(page).getByRole('row')).toHaveCount(11)
  await expect(table(page).getByText('Verified')).toHaveCount(9)
  await expect(row(page, 'Original image')).toContainText('–')
  await expect(row(page, 'RGB, 1 bit, sequential')).toContainText('Anomaly')
  await expect(page.getByText('Only the check of JPEG colors can notice data in planes 6 and 7 (H, I).')).toBeVisible()

  // The first finished row is selected, and choosing another one shows its details.
  await expect(evidence(page).getByRole('heading', { name: 'A: RGB, 1 bit, sequential' })).toBeVisible()
  await row(page, 'plane 3').click()
  await expect(evidence(page).getByRole('heading', { name: 'E: RGB, plane 3, scattered' })).toBeVisible()
  await expect(evidence(page).getByText('Every byte, digest valid')).toBeVisible()
  await expect(evidence(page).getByText(/^Replaced bits/).first()).toBeVisible()
  await expect(evidence(page).getByText(/^About [\d,]+ to [\d,]+ bytes, if this alarm is right/)).toBeVisible()
  // Every plane that the tests read holds data in one row, and that row shows it.
  for (const plane of [2, 3, 4, 5]) await expect(row(page, `plane ${plane}`)).toContainText('Anomaly')
  await row(page, 'plane 6').click()
  await expect(evidence(page).getByText('Planes 6 and 7 are not estimated.')).toBeVisible()

  // The figures stay when the user looks at something else and comes back.
  await choose(page, 'Hide')
  await expect(table(page)).toBeHidden()
  await choose(page, 'Playground')
  await expect(table(page).getByText('Verified')).toHaveCount(9)
  // Experiments leave the open images and the history alone.
  await expect(page.getByText('Open an image to examine')).toBeVisible()
})

test('the same seed repeats a run and a changed list is pointed out', async ({ page }) => {
  await openPlayground(page)
  const hashes: string[][] = [[], []]
  let pass = 0
  page.on('response', async (response) => {
    if (response.url().endsWith('/trials')) hashes[pass]!.push((await response.json()).pixels_sha256)
  })
  await page.getByLabel('Seed', { exact: true }).fill('00FF10203040506F')
  await run(page).click()
  await finished(page)
  await expect.poll(() => hashes[0]!.length).toBe(2)
  pass = 1
  await run(page).click()
  await expect.poll(() => hashes[1]!.length, { timeout: 60_000 }).toBe(2)
  await finished(page)
  expect(hashes[1]).toEqual(hashes[0])
  await expect(page.getByText('The settings have changed since this run.')).toBeHidden()
  await page.getByRole('button', { name: 'New seed' }).click()
  await expect(page.getByText('The settings have changed since this run.')).toBeVisible()
})

test('a message is tried exactly as typed', async ({ page }) => {
  await openPlayground(page)
  await choose(page, 'Message')
  await expect(page.getByText('Enter a message to hide.')).toBeVisible()
  await expect(run(page)).toBeDisabled()
  await page.getByLabel('Message to hide').fill('Line one\nLine two')
  await run(page).click()
  await finished(page)
  await expect(evidence(page).getByText('17 bytes')).toBeVisible()
  await expect(table(page).getByText('Verified')).toHaveCount(2)
})

test('a payload that is too large for one configuration skips only that one', async ({ page }) => {
  await openPlayground(page)
  await page.getByLabel('Size in bytes').fill('30000')
  await page.getByRole('button', { name: 'Channels', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Edit C R, 1 bit, scattered' })).toContainText('Too large')
  await run(page).click()
  await finished(page)
  await expect(table(page).getByText('Too large, skipped')).toHaveCount(3)
  await expect(table(page).getByText('Verified')).toHaveCount(2)
  await page.getByLabel('Size in bytes').fill('9000000')
  await expect(page.getByText('The payload is too large for every configuration.')).toBeVisible()
  await expect(run(page)).toBeDisabled()
})

test('a run can be stopped and started again', async ({ page }) => {
  await openPlayground(page)
  let calls = 0
  let hold = true
  await page.route('**/trials', async (route) => {
    calls += 1
    if (hold && calls === 2) return // Never answered, like a very slow trial.
    await route.continue()
  })
  await page.getByRole('button', { name: 'Bit depth' }).click()
  await run(page).click()
  await expect(page.getByText('1 of 5 finished')).toBeVisible()
  await expect(table(page).getByText('Running')).toBeVisible()
  await expect(table(page).getByText('Waiting')).toHaveCount(3)
  await page.getByRole('button', { name: 'Stop' }).click()
  await expect(table(page).getByText('Stopped')).toHaveCount(4)
  await expect(table(page).getByText('Verified')).toHaveCount(1)
  await expect(page.getByRole('alert')).toBeHidden()
  hold = false
  await run(page).click()
  await finished(page)
  await expect(table(page).getByText('Verified')).toHaveCount(5)
})

test('a failure during a run is explained and keeps finished rows', async ({ page }) => {
  await openPlayground(page)
  let calls = 0
  await page.route('**/trials', (route) => (++calls === 2 ? route.abort() : route.continue()))
  await run(page).click()
  await expect(page.getByRole('alert')).toContainText('not responding')
  await expect(table(page).getByText('Verified')).toHaveCount(1)
  await expect(table(page).getByText('Stopped')).toHaveCount(1)
})

test('configurations are edited with the keyboard alone', async ({ page }) => {
  await openPlayground(page)
  await page.getByRole('button', { name: 'Add configuration' }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByText('C is the same as B. Change or remove one.')).toBeVisible()
  const settings = page.getByRole('group', { name: 'Settings of C' })
  await settings.getByRole('checkbox', { name: 'Plane 5' }).focus()
  await page.keyboard.press('Space')
  await settings.getByRole('checkbox', { name: 'Plane 0' }).focus()
  await page.keyboard.press('Space')
  await settings.getByRole('checkbox', { name: 'Red' }).focus()
  await page.keyboard.press('Space')
  await expect(page.getByRole('button', { name: 'Edit C GB, plane 5, scattered' })).toBeVisible()
  // The last plane stays, because a configuration needs one.
  await settings.getByRole('checkbox', { name: 'Plane 5' }).focus()
  await page.keyboard.press('Space')
  await expect(settings.getByRole('checkbox', { name: 'Plane 5' })).toBeChecked()
  await page.getByLabel('Seed', { exact: true }).focus()
  await page.keyboard.press('Enter')
  await finished(page)
  await table(page).getByRole('button', { name: /GB, plane 5/ }).focus()
  await page.keyboard.press('Enter')
  await expect(evidence(page).getByRole('heading', { name: 'C: GB, plane 5, scattered' })).toBeVisible()
  await expect(table(page).getByRole('button', { name: /GB, plane 5/ })).toHaveAttribute('aria-pressed', 'true')
})

test('the list has a limit and sets add no duplicates', async ({ page }) => {
  await openPlayground(page)
  await page.getByRole('button', { name: 'Placement', exact: true }).click()
  await expect(page.getByText('All of these are in the list already.')).toBeVisible()
  await page.getByRole('button', { name: 'Single bit planes' }).click()
  await page.getByRole('button', { name: 'Bit depth' }).click()
  await page.getByRole('button', { name: 'Remove A' }).click()
  await page.getByRole('button', { name: 'Channels', exact: true }).click()
  await expect(page.getByText('Added 1 of 3. The list holds up to 12.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Add configuration' })).toBeDisabled()
})

test('results disappear with their image', async ({ page }) => {
  await openPlayground(page)
  await run(page).click()
  await finished(page)
  await expect(table(page)).toBeVisible()
  await openOriginal(page, { ...cover, name: 'other.png', buffer: samplePng(200, 150) })
  await expect(table(page)).toBeHidden()
  await expect(run(page)).toBeEnabled()
})

test('the playground meets the automated accessibility rules', async ({ page }) => {
  await openPlayground(page)
  await page.getByRole('button', { name: /^Edit A / }).click()
  await page.getByRole('button', { name: 'Channels', exact: true }).click()
  expect(await violations(page)).toEqual([])
  await page.getByLabel('Size in bytes').fill('30000')
  await run(page).click()
  await finished(page)
  await expect(table(page).getByText('Verified').first()).toBeVisible()
  expect(await violations(page)).toEqual([])
})

for (const [width, height] of [[1280, 720], [1024, 600], [390, 780]] as const) {
  test(`the playground fits a ${width} × ${height} window`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await page.getByLabel('Original image', { exact: true }).setInputFiles(cover)
    await choose(page, 'Playground')
    await run(page).click()
    await expect(table(page).getByText('Verified')).toHaveCount(2)
    const inside = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight)
    expect(inside).toBe(true)
    await table(page).getByRole('button', { name: /scattered/ }).click()
    await expect(evidence(page).getByText('Every byte, digest valid')).toBeVisible()
    const stage = await page.getByRole('region', { name: 'Results' }).boundingBox()
    expect(stage!.y).toBeGreaterThan(height * 0.35)
  })
}

test('results are shown as a chart and as histograms', async ({ page }) => {
  await openPlayground(page)
  await page.getByLabel('Size in bytes').fill('30000')
  await page.getByRole('button', { name: 'Single bit planes' }).click()
  await run(page).click()
  await finished(page)
  await choose(page, 'Chart')
  const results = page.getByRole('region', { name: 'Results' })
  await expect(results.getByTestId(/^point-/)).toHaveCount(9)
  await expect(results.getByText('Hollow points hide data in planes 6 and 7')).toBeVisible()
  await results.getByTestId('point-E').click()
  await expect(evidence(page).getByRole('heading', { name: 'E: RGB, plane 3, scattered' })).toBeVisible()
  expect(await violations(page)).toEqual([])
  await page.getByRole('radio', { name: 'Histogram change' }).check()
  await expect(results.getByText('Filled: result E: RGB, plane 3, scattered.')).toBeVisible()
  await expect(results.getByRole('figure')).toHaveCount(3)
  expect(await violations(page)).toEqual([])
})

test('a result opens as the stego image that was measured', async ({ page, request }) => {
  await openPlayground(page)
  await choose(page, 'File')
  const secret = Buffer.from('private notes\r\n'.repeat(50))
  await page.getByLabel('File to hide').setInputFiles({ name: 'private name.txt', mimeType: 'text/plain', buffer: secret })
  await page.getByRole('button', { name: 'Remove A' }).click()
  await page.getByRole('button', { name: /^Edit A / }).click()
  await page.getByRole('checkbox', { name: 'Plane 2' }).check()
  await page.getByRole('checkbox', { name: 'Plane 0' }).uncheck()
  await page.getByRole('button', { name: 'Placement', exact: true }).click()
  await run(page).click()
  await finished(page)
  await evidence(page).getByRole('button', { name: 'Open as stego image' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Result A is open as valley-stego.png.' })).toBeVisible()
  await expect(evidence(page).getByText('STEGOMINE 1.0.0 finds nothing in this image.')).toBeVisible()
  const link = evidence(page).getByRole('link', { name: 'Download stego image' })
  const first = (await link.getAttribute('href'))!
  expect((await request.get(first)).status()).toBe(200)
  await expect(page.getByRole('radio', { name: 'Slider' })).toBeChecked()

  // Opening another result replaces the first one instead of filling the memory.
  await row(page, 'RGB, 1 bit, scattered').click()
  await expect(evidence(page).getByText('The viewer now shows A.')).toBeVisible()
  await evidence(page).getByRole('button', { name: 'Open as stego image' }).click()
  await expect(evidence(page).getByText('This result is open in the viewer.')).toBeVisible()
  await expect.poll(async () => (await request.get(first)).status()).toBe(404)
  expect((await request.get((await link.getAttribute('href'))!)).status()).toBe(200)

  await choose(page, 'Extract')
  await page.getByRole('button', { name: 'Recover payload' }).click()
  await expect(evidence(page).getByText('payload.bin')).toBeVisible()
  await expect(evidence(page).getByText('Integrity verified')).toBeVisible()
})

test('an image that differs from the measured one is not opened', async ({ page }) => {
  await openPlayground(page)
  await run(page).click()
  await finished(page)
  await page.route('**/embed', async (route) => {
    const response = await route.fetch()
    const body = await response.json()
    body.embed.pixels_sha256 = '0'.repeat(64)
    await route.fulfill({ response, json: body })
  })
  await evidence(page).getByRole('button', { name: 'Open as stego image' }).click()
  await expect(page.getByRole('alert')).toContainText('differs from the measured one')
  await expect(page.getByText('Open an image to examine')).toBeVisible()
})

const exportJson = (page: Page) =>
  saveDownload(page, () => page.getByRole('button', { name: 'Save as JSON' }).click())
const openResults = (page: Page, buffer: Buffer) =>
  page.getByLabel('Open exported results').setInputFiles({ name: 'results.json', mimeType: 'application/json', buffer })

test('an exported experiment is repeated with the same result', async ({ page }) => {
  await openPlayground(page)
  await page.getByRole('button', { name: 'Bit depth' }).click()
  await run(page).click()
  await finished(page)
  await page.getByRole('button', { name: 'Export', exact: true }).click()
  await expect(page.getByLabel('Include fingerprints')).toBeHidden()
  const { name, data } = await exportJson(page)
  expect(name).toBe('valley-experiment.json')
  const html = await saveDownload(page, () => page.getByRole('button', { name: 'Save as HTML' }).click())
  expect(html.name).toBe('valley-experiment.html')
  expect(html.data.toString()).toContain('Algorithm Playground results')

  await page.reload()
  await choose(page, 'Playground')
  await openResults(page, data)
  await expect(page.getByText('Open the original image valley.png, 480 × 320.')).toBeVisible()
  await expect(page.getByRole('button', { name: /^Edit [A-L] / })).toHaveCount(5)
  expect(await violations(page)).toEqual([])
  await page.getByLabel('Original image', { exact: true }).setInputFiles(cover)
  await run(page).click()
  await finished(page)
  await expect(page.getByText('Same result as the opened file')).toBeVisible()

  // Another image gives other figures, and the list names them.
  await openOriginal(page, { ...cover, name: 'other.png', buffer: samplePng(480, 321) })
  await expect(page.getByText('The open image is another file than valley.png.')).toBeVisible()
  await run(page).click()
  await page.getByText(/^\d+ figures differ from the opened file$/).click()
  await expect(page.getByText('Original: Image')).toBeVisible()
  await expect(page.getByText(/Number 1 in the file: MSE, .* in the file and .* here/)).toBeVisible()
  expect(await violations(page)).toEqual([])
})

/** The picture of the stored file, whose colors were reduced to 5, 6 and 5 bits. */
function highColor() {
  const grain = createHash('shake256', { outputLength: 240 * 320 * 3 }).update('stegomine-test-scene').digest()
  let index = 0
  return samplePng(320, 240, 8, [], (x, y) => {
    const channel = index % 3
    const shade = [40 + Math.floor(x / 3) + Math.floor(y / 5), 60 + Math.floor(y / 2), 200 - Math.floor(x / 4)][channel]!
    const value = shade + grain[index++]! % 5
    const bits = [5, 6, 5][channel]!
    const high = value >> (8 - bits)
    return (high << (8 - bits)) | (high >> (2 * bits - 8))
  })
}

test('a file from version 1.5.0 keeps its results apart from those of today', async ({ page }) => {
  await openPlayground(page, { ...cover, name: 'scene.png', buffer: highColor() })
  await openResults(page, readFileSync(new URL('../../backend/tests/data/experiment-1.5.0-high-color.json', import.meta.url)))
  await expect(page.getByText(/^STEGOMINE 1\.5\.0, file version 3, /)).toBeVisible()
  await page.getByText('Recorded results in this file').click()
  await expect(page.getByText(/^Recorded by STEGOMINE 1\.5\.0 .* not calculated again\.$/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Number 2: RGB, 1 bit, scattered' })).toBeVisible()
  await run(page).click()
  await finished(page)

  // The rules changed, which is neither an error nor a difference of the image.
  await expect(page.getByText('Same figures as the opened file')).toBeVisible()
  await page.getByText('3 results differ because the rules changed since STEGOMINE 1.5.0').click()
  await expect(page.getByText('Original: Data stored in order, recorded as Statistical anomaly, now Mixed signals')).toBeVisible()
  await expect(
    page.getByText('Number 1 in the file: Data stored in order, recorded as Statistical anomaly, now still Statistical anomaly, but for other planes'),
  ).toBeVisible()
  const both = evidence(page).getByRole('region', { name: 'Recorded and recalculated' })
  await expect(both.getByRole('row')).toHaveCount(6)
  await expect(both.getByRole('columnheader', { name: 'Recalculated' })).toBeVisible()
  expect(await violations(page)).toEqual([])
})

test('a private message leaves no fingerprint in an export unless asked', async ({ page }) => {
  await openPlayground(page)
  await choose(page, 'Message')
  await page.getByLabel('Message to hide').fill('Meet at the old mine.')
  await run(page).click()
  await finished(page)
  await page.getByRole('button', { name: 'Export', exact: true }).click()
  const plain = await exportJson(page)
  await page.getByLabel('Include fingerprints').check()
  const marked = await exportJson(page)
  expect(JSON.parse(plain.data.toString()).payload.sha256).toBeNull()
  expect(JSON.parse(marked.data.toString()).payload.sha256).toHaveLength(64)
  for (const { data } of [plain, marked]) expect(data.toString()).not.toContain('old mine')

  await openResults(page, plain.data)
  await expect(page.getByText('Enter the same message above. It has 21 bytes.')).toBeVisible()
  await run(page).click()
  await finished(page)
  await expect(page.getByText('Same result as the opened file')).toBeVisible()
  await page.getByLabel('Message to hide').fill('Meet at the new mine.')
  await run(page).click()
  await finished(page)
  await expect(page.getByText(/differs? from the opened file/)).toBeVisible()
})

test('a file that is not an experiment is refused and changes nothing', async ({ page }) => {
  await openPlayground(page)
  await openResults(page, Buffer.from('{"format": "something else"}'))
  await expect(page.getByRole('alert')).toContainText('not an exported STEGOMINE experiment')
  await expect(page.getByRole('button', { name: /^Edit [A-L] / })).toHaveCount(2)
  await expect(run(page)).toBeEnabled()
})
