import { defineConfig, devices } from '@playwright/test'

const port = Number(process.env.STEGOMINE_TEST_PORT ?? 8123)
const python = process.platform === 'win32' ? '.venv\\Scripts\\python' : '.venv/bin/python'

export default defineConfig({
  testDir: 'e2e',
  // Tests share one server and read its session history.
  workers: 1,
  reporter: 'list',
  // The Windows computers of GitHub sometimes stand still for half a minute.
  timeout: 120_000,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: 'retain-on-failure',
    // Set this to use an installed Chromium instead of the one Playwright downloads.
    launchOptions: { executablePath: process.env.STEGOMINE_TEST_BROWSER },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } }],
  webServer: {
    command: `${python} -m stegomine --port ${port}`,
    cwd: '../backend',
    url: `http://127.0.0.1:${port}/api/v1/health`,
  },
})
