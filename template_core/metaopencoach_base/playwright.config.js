const fs = require('fs');
const path = require('path');
const { chromium, defineConfig, devices } = require('@playwright/test');

// Su Linux la build Node può non riconoscere la distro (es. Ubuntu 26.04) e
// rifiutare il download; si usa il Chromium già presente nella cache ms-playwright.
// La revisione viene da playwright-core/browsers.json: ordinare le cartelle come
// stringhe sbaglia quando le revisioni hanno lunghezze diverse. Se la revisione
// attesa non è in cache si ripiega su quelle installate, in ordine numerico.
function localChromium() {
  const cache = path.join(process.env.HOME || '', '.cache', 'ms-playwright');
  try {
    const core = path.dirname(require.resolve('playwright-core'));
    const browsers = JSON.parse(fs.readFileSync(path.join(core, 'browsers.json'), 'utf8')).browsers;
    const revision = browsers.find((browser) => browser.name === 'chromium').revision;
    const suffix = chromium.executablePath().split(`chromium-${revision}`)[1];
    if (!suffix) return undefined;
    const cached = fs.readdirSync(cache)
      .map((name) => /^chromium-(\d+)$/.exec(name))
      .filter(Boolean)
      .map((match) => match[1])
      .sort((a, b) => Number(b) - Number(a));
    for (const rev of [revision, ...cached]) {
      const bin = path.join(cache, `chromium-${rev}`, suffix);
      if (fs.existsSync(bin)) return bin;
    }
    return undefined;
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
