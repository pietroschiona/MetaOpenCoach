const fs = require('fs');
const path = require('path');
const { defineConfig, devices } = require('@playwright/test');

// Su Linux la build Node può non riconoscere la distro (es. Ubuntu 26.04) e
// rifiutare il download; si usa il Chromium già presente nella cache ms-playwright.
function localChromium() {
  const cache = path.join(process.env.HOME || '', '.cache', 'ms-playwright');
  try {
    const rev = fs.readdirSync(cache).filter((n) => /^chromium-\d+$/.test(n)).sort().pop();
    const bin = path.join(cache, rev, 'chrome-linux64', 'chrome');
    return fs.existsSync(bin) ? bin : undefined;
  } catch {
    return undefined;
  }
}

module.exports = defineConfig({
  testDir: './tests',
  timeout: 60000,
  expect: { timeout: 10000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:3100',
    headless: true,
    viewport: { width: 1440, height: 900 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure'
  },
  webServer: {
    command: 'python ../../tools/e2e_env.py --serve --port 3100',
    url: 'http://127.0.0.1:3100/api/auth/status',
    reuseExistingServer: false,
    timeout: 60000
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], launchOptions: { executablePath: localChromium() } } }]
});
