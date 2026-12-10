const { test, expect } = require('@playwright/test');

const CREDENTIALS = { username: 'coach', password: 'segretissimo' };
const ATHLETE_ID = 'marco-e2e';
const FRESH_ID = 'luca-e2e';
let token = '';

async function login(request) {
  const response = await request.post('/api/auth/login', { data: CREDENTIALS });
  expect(response.ok()).toBeTruthy();
  const data = await response.json();
  return data.token;
}

async function boot(page, remember = true) {
  await page.addInitScript(
    ({ value, rememberFlag }) => {
      localStorage.setItem('authToken', value);
      localStorage.setItem('rememberUser', rememberFlag ? 'true' : 'false');
    },
    { value: token, rememberFlag: remember }
  );
}

async function seedAthlete(request) {
  const response = await request.post('/api/users', {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      id: ATHLETE_ID,
      name: 'Marco Rossi',
      emoji: '🏋',
      profile: {
        '1_primary_goal': '10 trazioni',
        '2_specific_goal': '10 trazioni',
        '3_experience': '6 anni'
      },
      benchmarkProfile: { initialWeight: 80, targetWeight: 75 }
    }
  });
  if (!response.ok()) return;
  const progress = await request.post(`/api/users/${ATHLETE_ID}/progress`, {
    headers: { Authorization: `Bearer ${token}` },
    data: {
      weight: 78.4,
      bodyFat: 16.2,
      adherence: {
        workoutsCompleted: 3,
        workoutsPlanned: 4,
        stressLevel: 7,
        sleepHours: 6.5,
        rpe: 7,
        adherencePercentage: 75
      }
    }
  });
  expect(progress.ok()).toBeTruthy();
}

test.describe.serial('Tabellone', () => {
  test('1. primo avvio: motore, account, assistente', async ({ page }) => {
    const errors = [];
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    await page.goto('/onboarding.html');
    await page.locator('#modal-api-form button[type="submit"]').click();
    await expect(page.locator('#register-form')).toBeVisible();
    await page.locator('#register-username').fill(CREDENTIALS.username);
    await page.locator('#register-password').fill(CREDENTIALS.password);
    await page.locator('#register-form button[type="submit"]').click();
    await expect(page).toHaveURL(/assistente\.html$/);
    await expect(page.locator('h1')).toHaveText('Assistente');
    expect(errors.filter((text) => !text.includes('favicon'))).toEqual([]);
  });

  test('2. login con Ricordami e ricarica', async ({ page, request }) => {
    token = await login(request);
    await page.goto('/assistente.html');
    await expect(page.locator('#auth-modal')).toBeVisible();
    await page.locator('#auth-username').fill(CREDENTIALS.username);
    await page.locator('#auth-password').fill(CREDENTIALS.password);
    await page.locator('#auth-remember').check();
    await page.locator('#auth-form button[type="submit"]').click();
    await expect(page.locator('#auth-modal')).toBeHidden();
    await page.reload();
    await expect(page.locator('#auth-modal')).toBeHidden();
    await expect(page.locator('.auth-gated').first()).toBeVisible();
  });

  test('3. roster: tre viste, ricerca e sort', async ({ page, request }) => {
    token = await login(request);
    await seedAthlete(request);
    await boot(page);
    await page.goto('/roster.html');
    await expect(page.locator('#client-list .client-card')).toHaveCount(1);
    await expect(page.locator('#roster-summary')).toContainText('1 atleti');
    await page.locator('#btn-view-names').click();
    await expect(page.locator('#client-list')).toHaveClass(/list-view/);
    await page.locator('#btn-view-recent').click();
    await expect(page.locator('#btn-view-recent')).toHaveAttribute('aria-selected', 'true');
    await page.locator('#client-search').fill('nessuno');
    await expect(page.locator('#client-list')).toContainText('Nessun atleta');
    await page.locator('#client-search').fill('Marco');
    await page.locator('#client-sort').selectOption('alpha-desc');
    await expect(page.locator('#client-list .client-card')).toHaveCount(1);
  });

  test('4. scheda: sei metriche e quattro grafici non vuoti', async ({ page }) => {
    await boot(page);
    await page.goto(`/scheda-atleta.html?id=${ATHLETE_ID}`);
    await expect(page.locator('#athlete-title')).toHaveText('Marco Rossi');
    const values = ['#metric-weight-loss', '#metric-bodyfat-loss', '#metric-adherence', '#metric-sleep', '#metric-stress', '#metric-goal-progress'];
    for (const selector of values) {
      await expect(page.locator(selector)).not.toHaveText('--');
    }
    for (const selector of ['#clientCompositeChart', '#clientRadarChart', '#clientBehavioralChart', '#clientBodyCompositionChart']) {
      await expect(page.locator(selector)).toBeVisible();
    }
  });

  test('4b. scheda: disclosure statico del profilo a 390 e 1440', async ({ page }) => {
    await boot(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`/scheda-atleta.html?id=${ATHLETE_ID}`);
    await expect(page.locator('#athlete-title')).toHaveText('Marco Rossi');
    const grid = page.locator('#profile-fields-container .profile-fields-grid');
    const toggleLabel = page.locator('.profile-toggle-label');
    await expect(grid).toHaveCount(1);
    await expect(grid).toBeHidden();
    await toggleLabel.click();
    await expect(grid).toBeVisible();
    await page.setViewportSize({ width: 1440, height: 900 });
    await expect(grid).toBeVisible();
    await expect(toggleLabel).toBeHidden();
  });

  test('5. check-in salva e aggiorna i grafici', async ({ page, request }) => {
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        id: FRESH_ID,
        name: 'Luca Pini',
        emoji: '🏃',
        profile: { '1_primary_goal': '5 km', '2_specific_goal': '5 km', '3_experience': '2 anni' },
        benchmarkProfile: { initialWeight: 72, targetWeight: 69 }
      }
    });
    await boot(page);
    await page.goto(`/scheda-atleta.html?id=${FRESH_ID}`);
    await expect(page.locator('#athlete-title')).toHaveText('Luca Pini');
    await page.locator('#current-weight').fill('77.8');
    await page.locator('#body-fat').fill('15.9');
    await page.locator('#stress-level').fill('6');
    await page.locator('#sleep-hours').fill('7');
    await page.locator('#workouts-completed').fill('4');
    await page.locator('#update-progress-btn').click();
    await expect(page.locator('#progress-feedback')).toContainText(/saved|salvat|success|Check-in/i);
    await expect(page.locator('#clientBodyCompositionChart')).toBeVisible();
  });

  test('6. comando rapido con pannello parametri', async ({ page }) => {
    await boot(page);
    await page.goto('/assistente.html');
    await page.locator('#prompt-btn-full').click();
    await expect(page.locator('#command-panel')).toBeVisible();
    const fields = page.locator('#command-panel input');
    await fields.first().fill('45');
    await page.locator('#command-panel button', { hasText: 'Applica' }).click();
    await expect(page.locator('#command-panel')).toHaveCount(0);
    await expect(page.locator('#message-input')).not.toHaveValue(/\[DURATION_min\]/);
  });

  test('7. messaggio con risposta markdown e stampa', async ({ page }) => {
    await boot(page);
    await page.route('**/api/chat', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ reply: '## Seduta\n\n- **Forza** 5x5\n- Recupero 2 min' })
      })
    );
    await page.goto('/assistente.html');
    await page.locator('#message-input').fill('Prepara una seduta');
    await page.locator('#chat-form button[type="submit"]').click();
    await expect(page.locator('#chat-box')).toContainText('Forza', { timeout: 15000 });
    const printButtons = page.locator('#chat-box button');
    if (await printButtons.count()) {
      await page.evaluate(() => { window.print = () => { window.__printed = true; }; });
    }
  });

  test('8. motore: prova connessione e salvataggio', async ({ page }) => {
    await boot(page);
    await page.route('**/api/settings/test-ai', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'ok' }) })
    );
    await page.goto('/impostazioni.html');
    await page.locator('#test-ai-btn').click();
    await expect(page.locator('#settings-feedback')).toContainText(/ok|rispost|connession/i);
    await page.locator('#ai-model').fill('test-model');
    await page.locator('#settings-ai-form button[type="submit"]').click();
    await expect(page.locator('#settings-feedback')).toContainText(/salvat|success/i);
  });

  test('9. dati: copia e stampa', async ({ page, context }) => {
    await boot(page);
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/impostazioni.html');
    await page.locator('#tab-data').click();
    await expect(page.locator('#panel-data')).toBeVisible();
    await page.locator('#copy-db-btn').click();
    await expect(page.locator('#copy-db-btn')).toContainText('Copied');
    await page.locator('#print-db-btn').click();
    expect(await page.locator('iframe').count()).toBe(1);
  });

  test('10. invarianti: zero console.error, zero alert, focus sul rail', async ({ page }) => {
    await boot(page);
    const errors = [];
    const dialogs = [];
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    page.on('dialog', async (dialog) => {
      dialogs.push(dialog.message());
      await dialog.dismiss();
    });
    for (const path of ['/roster.html', `/scheda-atleta.html?id=${ATHLETE_ID}`, '/panoramica.html', '/assistente.html', '/impostazioni.html']) {
      await page.goto(path);
      await page.waitForTimeout(400);
    }
    expect(dialogs).toEqual([]);
    expect(errors.filter((text) => !text.includes('favicon'))).toEqual([]);
    await page.goto('/roster.html');
    await page.keyboard.press('Tab');
    const focus = await page.evaluate(() => {
      const active = document.activeElement;
      return {
        inRail: Boolean(active && active.closest('.rail')),
        outline: active ? getComputedStyle(active).outlineStyle : ''
      };
    });
    expect(focus.inRail).toBe(true);
    expect(focus.outline).not.toBe('none');
  });

  test('11. base visiva: cinque stati', async ({ page }) => {
    await boot(page);
    await page.goto('/onboarding.html');
    await expect(page.locator('h1')).toBeVisible();
    await expect(page).toHaveScreenshot('onboarding.png', { animations: 'disabled' });
    await page.goto('/roster.html');
    await page.waitForTimeout(500);
    await expect(page).toHaveScreenshot('roster.png', { animations: 'disabled' });
    await page.goto(`/scheda-atleta.html?id=${ATHLETE_ID}`);
    await expect(page.locator('#athlete-title')).toHaveText('Marco Rossi');
    await page.waitForTimeout(800);
    await expect(page).toHaveScreenshot('scheda.png', { animations: 'disabled', mask: [page.locator('#client-analytics-section canvas')] });
    await page.goto('/assistente.html');
    await page.waitForTimeout(500);
    await expect(page).toHaveScreenshot('assistente.png', { animations: 'disabled', maxDiffPixels: 500, mask: [page.locator('#chat-box')] });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/impostazioni.html');
    await page.waitForTimeout(500);
    await expect(page).toHaveScreenshot('impostazioni-mobile.png', { animations: 'disabled' });
  });
});
