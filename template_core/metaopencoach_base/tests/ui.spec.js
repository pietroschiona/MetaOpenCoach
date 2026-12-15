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
        '3_experience': '6 anni',
        '3_obiettivo_peso': '75'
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
    await page.locator('#client-sort').selectOption('alpha-desc');
    await page.locator('#btn-view-recent').click();
    await expect(page.locator('#btn-view-recent')).toHaveAttribute('aria-selected', 'true');
    await page.locator('#client-search').fill('nessuno');
    await expect(page.locator('#client-list')).toContainText('Nessun atleta');
    await page.locator('#client-search').fill('Marco');
    await expect(page.locator('#client-list .client-card')).toHaveCount(1);
  });

  test('4. scheda: sei metriche e quattro grafici non vuoti', async ({ page }) => {
    await boot(page);
    await page.goto(`/scheda-atleta.html?id=${ATHLETE_ID}`);
    await expect(page.locator('#athlete-title')).toHaveText('Marco Rossi');
    // Ogni metrica ha il suo formato: un "N/D" generico non deve passare per
    // un valore reale solo perche' diverso da "--".
    await expect(page.locator('#metric-weight-loss')).toHaveText(/^-?\d+(\.\d+)? kg$/);
    await expect(page.locator('#metric-bodyfat-loss')).toHaveText(/^-?\d+(\.\d+)? %$/);
    await expect(page.locator('#metric-adherence')).toHaveText(/^\d+%$/);
    await expect(page.locator('#metric-sleep')).toHaveText(/^\d+(\.\d+)? h$/);
    await expect(page.locator('#metric-stress')).toHaveText(/^\d+(\.\d+)?\/10$/);
    await expect(page.locator('#metric-goal-progress')).toHaveText(/^\d+ %$/);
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
    // Solo il messaggio di successo: il 403 "gia' salvato" non deve passare.
    await expect(page.locator('#progress-feedback')).toContainText('Check-in salvato.');
    await expect(page.locator('#progress-feedback')).not.toContainText(/gia'/);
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

    // L'iframe di stampa e' un frame figlio: si aggancia il suo print()
    // appena compare, prima che il timer lo rimuova, e si cattura il documento.
    await page.evaluate(() => {
      window.__printed = false;
      window.__printedDoc = '';
      const observer = new MutationObserver(() => {
        const frame = document.querySelector('iframe');
        if (!frame || !frame.contentWindow || frame.__printHooked) return;
        frame.__printHooked = true;
        frame.contentWindow.print = () => {
          window.__printed = true;
          window.__printedDoc = frame.contentWindow.document.documentElement.outerHTML;
        };
      });
      observer.observe(document.body, { childList: true });
    });
    const printButton = page.locator('#chat-box .message-actions button', { hasText: 'Stampa' }).last();
    await expect(printButton).toHaveCount(1);
    await printButton.click();
    await expect.poll(() => page.evaluate(() => window.__printed), { timeout: 5000 }).toBe(true);
    const printedDoc = await page.evaluate(() => window.__printedDoc);
    // Markdown reso, non solo il testo: la stampa contiene tag strutturali.
    expect(printedDoc).toContain('<strong>');
    expect(printedDoc).toContain('<li>');
    expect(printedDoc).toContain('Forza');
    expect(printedDoc).toContain('print.css');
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

  test('9. dati: copia e stampa con print.css', async ({ page, context }) => {
    await boot(page);
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/impostazioni.html');
    await page.locator('#tab-data').click();
    await expect(page.locator('#panel-data')).toBeVisible();
    await page.locator('#copy-db-btn').click();
    await expect(page.locator('#copy-db-btn')).toContainText('Copiato');

    // La stampa del DB deve caricare print.css, non solo app.css, e su carta
    // il testo deve essere nero su bianco. Si aggancia il print() dell'iframe
    // generato, cosi' il test legge il documento davvero scritto.
    await page.evaluate(() => {
      window.__printInfo = null;
      const observer = new MutationObserver(() => {
        const frame = document.querySelector('iframe');
        if (!frame || !frame.contentWindow || frame.__printHooked) return;
        frame.__printHooked = true;
        frame.contentWindow.print = () => {
          const doc = frame.contentWindow.document;
          const links = Array.from(doc.querySelectorAll('link'));
          window.__printInfo = {
            hrefs: links.map((link) => link.getAttribute('href')),
            loaded: links.map((link) => Boolean(link.sheet)),
            color: getComputedStyle(doc.body).color,
            background: getComputedStyle(doc.body).backgroundColor,
            text: doc.body.textContent || ''
          };
        };
      });
      observer.observe(document.body, { childList: true });
    });
    await page.locator('#print-db-btn').click();
    await expect.poll(() => page.evaluate(() => Boolean(window.__printInfo)), { timeout: 5000 }).toBe(true);
    const info = await page.evaluate(() => window.__printInfo);
    expect(info.hrefs).toContain('print.css');
    expect(info.hrefs).toContain('css/app.css');
    expect(info.loaded[info.hrefs.indexOf('print.css')]).toBe(true);
    expect(info.text).toContain('Vista database atleti');
    expect(info.color).toBe('rgb(0, 0, 0)');
    expect(info.background).toBe('rgb(255, 255, 255)');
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

  test('12. roster: aderenza calcolata e check-in reale', async ({ page, request }) => {
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'fix-adherence-e2e', name: 'Aderenza Test', emoji: 'A', profile: {} }
    });
    const progress = await request.post('/api/users/fix-adherence-e2e/progress', {
      headers: { Authorization: `Bearer ${token}` },
      data: { weight: 70, adherence: { workouts_completed: 2, workouts_planned: 3, stressLevel: 5, sleepHours: 7 } }
    });
    expect(progress.ok()).toBeTruthy();

    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'fix-oldcheck-e2e', name: 'Check Vecchio', emoji: 'B', profile: {} }
    });
    const oldProgress = await request.put('/api/users/fix-oldcheck-e2e', {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        progressData: {
          weightHistory: [{ date: '2020-01-15', weight: 80, bodyFat: 20 }],
          performanceHistory: [],
          adherenceHistory: [{ week: '2020-W03', workouts_completed: 1, workouts_planned: 2 }]
        }
      }
    });
    expect(oldProgress.ok()).toBeTruthy();

    await boot(page);
    await page.goto('/roster.html');
    await page.locator('#client-search').fill('Aderenza Test');
    await expect(page.locator('#client-list .client-card .adherence')).toHaveText('Aderenza 67%');
    // Il server salva il check-in con la data UTC di oggi: l'etichetta deve dire
    // "oggi" in ogni fuso orario, non "ieri" quando il fuso locale e' avanti.
    await expect(page.locator('#client-list .client-card .check')).toHaveText('Check-in oggi');
    await page.locator('#client-search').fill('Check Vecchio');
    await expect(page.locator('#client-list .client-card .check')).toHaveText(/Check-in .*giorni fa/);
    await expect(page.locator('#client-list .client-card .check')).not.toHaveText(/oggi/);
  });

  test('13. assistente: Invio invia, Shift+Invio va a capo', async ({ page }) => {
    await boot(page);
    await page.route('**/api/chat', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ reply: 'Risposta di prova' }) })
    );
    await page.goto('/assistente.html');
    await expect(page.locator('#user-select option')).not.toHaveCount(0);
    const input = page.locator('#message-input');
    await input.fill('Prima riga');
    await input.press('Shift+Enter');
    await expect(input).toHaveValue(/Prima riga\n$/);
    await input.fill('Messaggio inviato');
    await input.press('Enter');
    await expect(page.locator('#chat-box')).toContainText('Risposta di prova');
    await expect(input).toHaveValue('');
  });

  test('14. check-in: virgola decimale e niente doppio invio', async ({ page, request }) => {
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'fix-checkin-e2e', name: 'Check-in Test', emoji: 'C', profile: {} }
    });
    await boot(page);
    await page.goto('/scheda-atleta.html?id=fix-checkin-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Check-in Test');
    await page.locator('#current-weight').fill('75,5');
    await page.locator('#body-fat').fill('16,2');
    await page.locator('#workouts-completed').fill('3');
    await page.locator('#workouts-planned').fill('4');
    await page.locator('#update-progress-btn').click();
    await expect(page.locator('#progress-feedback')).toContainText(/saved|salvat|Check-in/i);
    await expect(page.locator('#update-progress-btn')).toBeDisabled();
    const saved = await request.get('/api/users/fix-checkin-e2e', { headers: { Authorization: `Bearer ${token}` } });
    const user = await saved.json();
    const weights = user.progressData.weightHistory;
    expect(weights[weights.length - 1].weight).toBe(75.5);
    const adherence = user.progressData.adherenceHistory;
    expect(adherence[adherence.length - 1].workouts_completed).toBe(3);
  });

  test('15. websocket: la caduta non distrugge la pagina', async ({ page }) => {
    await boot(page);
    await page.addInitScript(() => {
      window.WebSocket = class {
        constructor() {
          setTimeout(() => {
            if (typeof this.onclose === 'function') this.onclose();
          }, 50);
        }
        send() {}
        close() {}
      };
    });
    await page.goto('/panoramica.html');
    await expect(page.locator('#connection-banner')).toBeVisible();
    await expect(page.locator('#connection-banner')).toContainText('Connessione al server persa');
    await expect(page.locator('#connection-banner button')).toHaveText('Riprova');
    await expect(page.locator('main.sheet')).toBeVisible();
  });

  test('16. impostazioni: hash routing dei tab', async ({ page }) => {
    await boot(page);
    await page.goto('/impostazioni.html#dati');
    await expect(page.locator('#panel-data')).toBeVisible();
    await expect(page.locator('#tab-data')).toHaveAttribute('aria-selected', 'true');
    await page.locator('#tab-account').click();
    await expect(page).toHaveURL(/#account$/);
    await expect(page.locator('#panel-account')).toBeVisible();
    await page.reload();
    await expect(page.locator('#panel-account')).toBeVisible();
    await expect(page.locator('#tab-account')).toHaveAttribute('aria-selected', 'true');
  });

  test('17. primo avvio: index alla panoramica e stato vuoto a onboarding', async ({ page }) => {
    await boot(page);
    await page.goto('/');
    await expect(page).toHaveURL(/panoramica\.html$/);
    await page.route('**/api/auth/status', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hasUsers: false }) })
    );
    await page.goto('/panoramica.html');
    await expect(page).toHaveURL(/onboarding\.html$/);
  });

  test('18. impostazioni: Ricordami sposta il token', async ({ page }) => {
    await boot(page);
    await page.goto('/impostazioni.html#account');
    await expect(page.locator('#login-remember')).toBeChecked();
    await page.locator('#login-remember').uncheck();
    const stores = await page.evaluate(() => ({
      local: localStorage.getItem('authToken'),
      session: sessionStorage.getItem('authToken')
    }));
    expect(stores.local).toBeNull();
    expect(stores.session).not.toBeNull();
  });

  test('19. panoramica: orario aggiornato e retry su errore', async ({ page }) => {
    await boot(page);
    await page.goto('/panoramica.html');
    await expect(page.locator('#dashboard-updated')).toContainText(/Aggiornato alle \d{2}:\d{2}/);
    await page.route('**/api/analytics/dashboard', (route) =>
      route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'boom' }) })
    );
    await page.reload();
    await expect(page.locator('#dashboard-error')).toBeVisible();
    await expect(page.locator('#dashboard-error')).toContainText('Impossibile caricare i dati');
    await expect(page.locator('#dashboard-error button')).toHaveText('Riprova');
  });

  test('20. scheda: eliminazione con conferma inline', async ({ page, request }) => {
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'fix-delete-e2e', name: 'Da Eliminare', emoji: 'D', profile: {} }
    });
    await boot(page);
    await page.goto('/scheda-atleta.html?id=fix-delete-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Da Eliminare');
    await page.locator('#delete-btn').click();
    await expect(page.locator('#delete-confirm')).toBeVisible();
    await expect(page.locator('#delete-confirm')).toHaveAttribute('role', 'alertdialog');
    await expect(page.locator('#delete-confirm')).toHaveAttribute('aria-modal', 'true');
    await expect(page.locator('#delete-confirm-text')).toContainText('Da Eliminare');
    // Focus iniziale su Annulla; Tab resta dentro il dialogo; Escape annulla
    // e restituisce il focus a "Elimina atleta".
    await expect(page.locator('#delete-confirm-cancel')).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(page.locator('#delete-confirm-yes')).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(page.locator('#delete-confirm-cancel')).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(page.locator('#delete-confirm-yes')).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(page.locator('#delete-confirm')).toBeHidden();
    await expect(page.locator('#delete-btn')).toBeFocused();
    await page.locator('#delete-btn').click();
    await page.locator('#delete-confirm-yes').click();
    await expect(page).toHaveURL(/roster\.html$/);
  });

  test('21. assistente: etichette italiane, prompt iniettato intatto', async ({ page }) => {
    await boot(page);
    await page.goto('/assistente.html');
    const buttons = page.locator('.quick-commands .prompt-btn');
    await expect(buttons).toHaveCount(15);
    const attese = [
      'Sessione adattiva',
      'Tre varianti',
      'Blocco di picco',
      'Sequenza test',
      "Prehab e mobilita'",
      'Gestione dolore',
      "Recupero: mobilita' leggera",
      'Versione breve',
      'Brief settimanale',
      'Checklist seduta',
      'Libreria progressioni',
      'Preparazione mentale',
      'Microroutine pre-gara',
      'Piano alimentare',
      'Template messaggi'
    ];
    for (let i = 0; i < attese.length; i += 1) {
      const button = buttons.nth(i);
      const title = await button.getAttribute('title');
      const label = (await button.textContent()).trim();
      expect(label, `etichetta italiana mancante per il bottone ${i + 1}`).toBe(attese[i]);
      expect(title, `bottone ${i + 1} senza prompt`).toBeTruthy();
      expect(title.length, `prompt troppo corto per il bottone ${i + 1}`).toBeGreaterThan(20);
      // Il title resta il prompt inglese iniettato, non la traduzione.
      expect(title, `prompt tradotto per il bottone ${i + 1}`).not.toContain(attese[i]);
    }
    // Il prompt finale non e' tradotto: il testo iniettato arriva intero.
    const timeSaver = page.locator('#prompt-btn-time-saver');
    const prompt = await timeSaver.getAttribute('title');
    expect(prompt).toContain('Create a short');
    await timeSaver.click();
    await expect(page.locator('#message-input')).toHaveValue(prompt);
    await page.locator('#prompt-btn-full').click();
    const full = await page.locator('#message-input').inputValue();
    expect(full).toContain('Create an adaptive session of [DURATION_min] minutes');
    expect(full).not.toContain('Sessione adattiva');
  });

  test('22. impostazioni: un click cambia tema una sola volta', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.goto('/impostazioni.html');
    const state = () => page.evaluate(() => ({
      light: document.body.classList.contains('light-mode'),
      attr: document.documentElement.getAttribute('data-theme'),
      stored: localStorage.getItem('theme')
    }));
    expect((await state()).light).toBe(false);
    await page.locator('#theme-toggle').click();
    const afterFirst = await state();
    expect(afterFirst.light, 'il primo click deve accendere il tema chiaro').toBe(true);
    expect(afterFirst.stored).toBe('light');
    await page.locator('#theme-toggle').click();
    const afterSecond = await state();
    expect(afterSecond.light, 'il secondo click deve tornare al tema scuro').toBe(false);
    expect(afterSecond.stored).toBe('dark');
  });

  test('23. primo avvio: rail disabilitata, nessun rimbalzo', async ({ page }) => {
    await page.route('**/api/auth/status', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hasUsers: false }) })
    );
    await page.goto('/onboarding.html');
    await expect(page.locator('#modal-api-form')).toBeVisible();
    // Senza account la rail non deve portare a pagine che rimandano qui:
    // le voci sono disabilitate e la spiegazione e' visibile.
    const rosterLink = page.locator('.rail-link[data-page="roster.html"]');
    await expect(rosterLink).toHaveAttribute('aria-disabled', 'true');
    const note = page.locator('#rail-lock-note');
    await expect(note).toBeVisible();
    await expect(note).toContainText("Crea prima l'account");
    // force: l'ancora e' aria-disabled, quindi il click va forzato; il
    // preventDefault deve comunque impedire la navigazione.
    await rosterLink.click({ force: true });
    await expect(page).toHaveURL(/onboarding\.html$/);
    // Il flusso non deve offrire una scorciatoia verso una pagina che, senza
    // account, rimanda qui: sarebbe un loop senza progresso.
    // Il link di continuazione esiste solo dopo la creazione dell'account:
    // prima deve restare nascosto, altrimenti e' la stessa scorciatoia di prima.
    await expect(page.locator('main.sheet a[href="assistente.html"]:visible')).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Salta per ora' })).toHaveCount(0);
  });

  test('24. onboarding: messaggio veritiero ed errore config senza perdere account', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.goto('/onboarding.html');
    await page.locator('#modal-api-form button[type="submit"]').click();
    await expect(page.locator('#register-form')).toBeVisible();
    const message = await page.locator('#modal-feedback').textContent();
    expect(message).toMatch(/verra' salvato con l'account/i);
    expect(message).not.toMatch(/motore pronto/i);

    await page.route('**/api/settings/ai-config', (route) => {
      if (route.request().method() === 'POST') {
        return route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ error: 'chiave rifiutata dal provider' })
        });
      }
      return route.continue();
    });
    const username = 'onboard-fail-e2e';
    await page.locator('#register-username').fill(username);
    await page.locator('#register-password').fill('segretissimo');
    await page.locator('#register-form button[type="submit"]').click();
    const feedback = page.locator('#register-feedback');
    await expect(feedback).toBeVisible();
    await expect(feedback).toContainText('Account creato');
    await expect(feedback).toContainText('chiave rifiutata dal provider');
    await expect(page.locator('#register-continue')).toBeVisible();
    await expect(page.locator('#register-continue')).toHaveAttribute('href', 'assistente.html');

    // L'account resta valido anche se il salvataggio del motore fallisce.
    const loginAgain = await request.post('/api/auth/login', {
      data: { username, password: 'segretissimo' }
    });
    expect(loginAgain.ok()).toBeTruthy();
  });

  test('25. auth-modal: dialogo accessibile, focus trap, Escape non chiude', async ({ page }) => {
    await page.goto('/assistente.html');
    const modal = page.locator('#auth-modal');
    await expect(modal).toBeVisible();
    await expect(modal).toHaveAttribute('role', 'dialog');
    await expect(modal).toHaveAttribute('aria-modal', 'true');
    await expect(modal).toHaveAttribute('aria-labelledby', 'auth-title');
    await expect(page.locator('#auth-username')).toBeFocused();
    for (let i = 0; i < 10; i += 1) {
      await page.keyboard.press('Tab');
      const inside = await page.evaluate(() =>
        Boolean(document.activeElement && document.activeElement.closest('#auth-modal'))
      );
      expect(inside, `il focus e' uscito dal dialogo al Tab ${i + 1}`).toBe(true);
    }
    await page.keyboard.press('Escape');
    await expect(modal).toBeVisible();
  });

  test('26. api-key-modal: dialogo accessibile, trap ed Escape con focus restituito', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.route('**/api/settings/ai-config', async (route) => {
      if (route.request().method() === 'GET') {
        await new Promise((resolve) => setTimeout(resolve, 1200));
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ configDone: false, hasApiKey: false })
        });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
    });
    await page.goto('/assistente.html');
    await page.locator('#message-input').focus();
    const modal = page.locator('#api-key-modal');
    await expect(modal).toBeVisible();
    await expect(modal).toHaveAttribute('role', 'dialog');
    await expect(modal).toHaveAttribute('aria-modal', 'true');
    await expect(modal).toHaveAttribute('aria-labelledby', 'api-modal-title');
    await expect(page.locator('#modal-ai-provider')).toBeFocused();
    for (let i = 0; i < 12; i += 1) {
      await page.keyboard.press('Tab');
      const inside = await page.evaluate(() =>
        Boolean(document.activeElement && document.activeElement.closest('#api-key-modal'))
      );
      expect(inside, `il focus e' uscito dal dialogo al Tab ${i + 1}`).toBe(true);
    }
    await page.keyboard.press('Escape');
    await expect(modal).toBeHidden();
    await expect(page.locator('#message-input')).toBeFocused();
  });

  test('27. grafici: alternativa testuale e aria-label aggiornata ai dati', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    let adherence = 0.75;
    await page.route('**/api/analytics/dashboard', (route) => {
      const trend = adherence === 0.75 ? [0.5, 0.75] : [0.25, 0.5];
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          globalMetrics: { totalClients: 4, activeClients: 3, averageAdherence: adherence, churnRate: 0.25 },
          chartData: { riskDistribution: [2, 1, 1], adherenceTrend: { labels: ['W1', 'W2'], data: trend } },
          atRiskClients: [],
          clientsMissingCheckin: []
        })
      });
    });
    await page.goto('/panoramica.html');
    const adherenceChart = page.locator('#adherenceChart');
    const riskChart = page.locator('#riskDistributionChart');
    await expect(adherenceChart).toHaveAttribute('role', 'img');
    await expect(riskChart).toHaveAttribute('role', 'img');
    await expect(adherenceChart).toHaveAttribute('aria-label', /75/);
    await expect(riskChart).toHaveAttribute('aria-label', /2 basso, 1 medio, 1 alto/i);
    const table = page.locator('#dashboard-chart-table');
    await expect(table).toHaveCount(1);
    await expect(table.locator('tbody tr')).toHaveCount(2);
    await expect(table.locator('tbody')).toContainText('75%');

    adherence = 0.5;
    await page.reload();
    await expect(page.locator('#adherenceChart')).toHaveAttribute('aria-label', /50/);
    await expect(page.locator('#adherenceChart')).not.toHaveAttribute('aria-label', /75/);
    await expect(page.locator('#dashboard-chart-table tbody')).toContainText('50%');
  });

  test('28. scheda: grafici con aria-label e tabella dati popolata', async ({ page, request }) => {
    token = await login(request);
    // ID unico: un check-in per questo atleta non deve collidere con quelli
    // gia' registrati per ATHLETE_ID dai test precedenti nella stessa settimana.
    const chartAthleteId = 'chart-table-e2e';
    const created = await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        id: chartAthleteId,
        name: 'Marco Rossi',
        emoji: 'A',
        profile: { '1_primary_goal': '10 trazioni', '2_specific_goal': '10 trazioni', '3_experience': '6 anni' },
        benchmarkProfile: { initialWeight: 80, targetWeight: 75 }
      }
    });
    expect(created.ok()).toBeTruthy();
    const progress = await request.post(`/api/users/${chartAthleteId}/progress`, {
      headers: { Authorization: `Bearer ${token}` },
      data: {
        weight: 78.4,
        bodyFat: 16.2,
        adherence: { workouts_completed: 3, workouts_planned: 4, stressLevel: 7, sleepHours: 6.5, rpe: 7 }
      }
    });
    expect(progress.ok()).toBeTruthy();
    await boot(page);
    await page.goto(`/scheda-atleta.html?id=${chartAthleteId}`);
    await expect(page.locator('#athlete-title')).toHaveText('Marco Rossi');
    const canvases = ['#clientCompositeChart', '#clientRadarChart', '#clientBehavioralChart', '#clientBodyCompositionChart'];
    for (const selector of canvases) {
      await expect(page.locator(selector)).toHaveAttribute('role', 'img');
      const label = await page.locator(selector).getAttribute('aria-label');
      expect(label && label.trim().length, `${selector} senza aria-label`).toBeGreaterThan(10);
    }
    const rows = page.locator('#chart-table tbody tr');
    await expect(rows).not.toHaveCount(0);
    await expect(page.locator('#chart-table tbody')).toContainText('78.4');
    await expect(page.locator('#chart-table tbody')).toContainText('75%');
  });

  test('29. responsive 390: nessuna pagina scorre in orizzontale', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.route('**/api/settings/ai-config', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ configDone: true, hasApiKey: true }) })
    );
    await page.setViewportSize({ width: 390, height: 844 });
    const pages = ['/onboarding.html', '/panoramica.html', '/roster.html', `/scheda-atleta.html?id=${ATHLETE_ID}`, '/assistente.html', '/impostazioni.html'];
    for (const path of pages) {
      await page.goto(path);
      await page.waitForTimeout(600);
      const overflow = await page.evaluate(() => ({
        doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        body: document.body.scrollWidth - document.body.clientWidth
      }));
      expect(overflow.doc, `${path} supera il viewport (document)`).toBeLessThanOrEqual(0);
      expect(overflow.body, `${path} supera il viewport (body)`).toBeLessThanOrEqual(0);
    }
  });

  test('30. una sola azione primaria per schermata, niente account duplicato', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.route('**/api/settings/ai-config', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ configDone: true, hasApiKey: true }) })
    );
    const pages = ['/onboarding.html', '/panoramica.html', '/roster.html', `/scheda-atleta.html?id=${ATHLETE_ID}`, '/assistente.html', '/impostazioni.html'];
    for (const path of pages) {
      await page.goto(path);
      await page.waitForTimeout(400);
      const primaries = page.locator('.btn-primary:visible');
      expect(await primaries.count(), `${path}: piu' di un bottone primario`).toBeLessThanOrEqual(1);
    }
    await page.goto('/impostazioni.html#account');
    await expect(page.locator('#submit-new-user')).toHaveCount(1);
    await expect(page.locator('#add-user-btn')).toHaveCount(0);
  });

  test('31. pannello comandi: etichette umane, prompt finale invariato', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.route('**/api/settings/ai-config', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ configDone: true, hasApiKey: true }) })
    );
    await page.goto('/assistente.html');
    await page.locator('#prompt-btn-full').click();
    const panel = page.locator('#command-panel');
    await expect(panel).toBeVisible();
    const labels = await panel.locator('label').allTextContents();
    expect(labels.length).toBeGreaterThan(0);
    for (const label of labels) {
      expect(label, `etichetta grezza: ${label}`).not.toContain('_');
      expect(label, `token grezzo: ${label}`).not.toMatch(/DURATION|GOAL:/);
    }
    expect(labels.join(' ')).toMatch(/Durata/i);
    expect(labels.join(' ')).toMatch(/Obiettivo/i);
    await panel.locator('input').first().fill('45');
    await panel.locator('button', { hasText: 'Applica' }).click();
    await expect(page.locator('#command-panel')).toHaveCount(0);
    const value = await page.locator('#message-input').inputValue();
    expect(value).toContain('Create an adaptive session of 45 minutes');
    expect(value).not.toContain('[DURATION_min]');
  });

  test('32. roster vuoto: call to action primaria verso il flusso esistente', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.route('**/api/users', (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
      }
      return route.continue();
    });
    await page.goto('/roster.html');
    await expect(page.locator('#roster-empty')).toBeVisible();
    const cta = page.locator('#roster-empty .btn-primary');
    await expect(cta).toBeVisible();
    await cta.click();
    await expect(page).toHaveURL(/scheda-atleta\.html\?new=1$/);
  });

  test('33. roster: Recenti ordina per ultimo check-in e si chiama cosi', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    await request.post('/api/users', {
      headers: auth,
      data: { id: 'order-new-e2e', name: 'Ordinamento Nuovo', emoji: 'N', profile: {} }
    });
    const fresh = await request.post('/api/users/order-new-e2e/progress', {
      headers: auth,
      data: { weight: 70, adherence: { workouts_completed: 4, workouts_planned: 4, stressLevel: 4, sleepHours: 8 } }
    });
    expect(fresh.ok()).toBeTruthy();
    await new Promise((resolve) => setTimeout(resolve, 30));
    await request.post('/api/users', {
      headers: auth,
      data: { id: 'order-old-e2e', name: 'Ordinamento Vecchio', emoji: 'V', profile: {} }
    });
    const old = await request.put('/api/users/order-old-e2e', {
      headers: auth,
      data: {
        progressData: {
          weightHistory: [{ date: '2020-01-15', weight: 80, bodyFat: 20 }],
          performanceHistory: [],
          adherenceHistory: [{ week: '2020-W03', workouts_completed: 1, workouts_planned: 2 }]
        }
      }
    });
    expect(old.ok()).toBeTruthy();
    await boot(page);
    await page.goto('/roster.html');
    const recent = page.locator('#btn-view-recent');
    await expect(recent).toHaveText('Ultimo check-in');
    await recent.click();
    await page.locator('#client-search').fill('Ordinamento');
    const names = page.locator('#client-list .client-card .name');
    await expect(names).toHaveCount(2);
    await expect(names.first()).toHaveText('Ordinamento Nuovo');
    await expect(names.last()).toHaveText('Ordinamento Vecchio');
  });

  test('34. HTML statici senza stili inline', async () => {
    const fs = require('fs');
    const path = require('path');
    const build = path.resolve(__dirname, '../../../docs/ui-redesign/build/public');
    const pages = ['onboarding.html', 'panoramica.html', 'roster.html', 'scheda-atleta.html', 'assistente.html', 'impostazioni.html', 'components.html'];
    const offenders = [];
    for (const name of pages) {
      const text = fs.readFileSync(path.join(build, name), 'utf8');
      if (/\sstyle\s*=/i.test(text)) offenders.push(name);
    }
    expect(offenders, `style inline in: ${offenders.join(', ')}`).toEqual([]);
  });

  test('36. banner WebSocket non copre la rail mobile a 390', async ({ page }) => {
    token = await login(page.request);
    await boot(page);
    await page.addInitScript(() => {
      window.WebSocket = class {
        constructor() {
          setTimeout(() => {
            if (typeof this.onclose === 'function') this.onclose();
          }, 50);
        }
        send() {}
        close() {}
      };
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/panoramica.html');
    const banner = page.locator('#connection-banner');
    await expect(banner).toBeVisible();
    const geometry = await page.evaluate(() => {
      const bannerBox = document.getElementById('connection-banner').getBoundingClientRect();
      const railBox = document.querySelector('.rail').getBoundingClientRect();
      return { bannerBottom: bannerBox.bottom, railTop: railBox.top };
    });
    expect(geometry.bannerBottom).toBeLessThanOrEqual(geometry.railTop + 1);

    // Il link di navigazione resta cliccabile e porta alla pagina.
    await page.locator('.rail-link[data-page="roster.html"]').click({ timeout: 5000 });
    await expect(page).toHaveURL(/roster\.html$/);
  });

  test('37. check-in definitivo: bottone spento, nessuna seconda richiesta', async ({ page, request }) => {
    token = await login(request);
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'final-checkin-e2e', name: 'Check Definitivo', emoji: 'F', profile: {} }
    });
    await boot(page);
    await page.goto('/scheda-atleta.html?id=final-checkin-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Check Definitivo');
    await page.locator('#workouts-completed').fill('3');
    await page.locator('#update-progress-btn').click();
    await expect(page.locator('#progress-feedback')).toContainText(/Check-in salvato/i);
    await expect(page.locator('#update-progress-btn')).toBeDisabled();
    await expect(page.locator('#update-progress-btn')).toContainText(/gia.*salvato/i);

    let progressPosts = 0;
    page.on('request', (requestObject) => {
      if (requestObject.method() === 'POST' && /\/api\/users\/[^/]+\/progress$/.test(requestObject.url())) {
        progressPosts += 1;
      }
    });
    await page.locator('#current-weight').fill('77');
    await page.waitForTimeout(400);
    await expect(page.locator('#update-progress-btn')).toBeDisabled();
    await expect(page.locator('#update-progress-btn')).toContainText(/gia.*salvato/i);
    expect(progressPosts).toBe(0);
    await expect(page.locator('#progress-feedback')).not.toContainText(/already performed/i);
  });

  test('38. clipboard assente: nessun pageerror e messaggio italiano', async ({ page }) => {
    token = await login(page.request);
    await boot(page);
    await page.addInitScript(() => {
      try {
        Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true });
      } catch (error) {
        // Ambienti dove la proprieta' non e' riconfigurabile: il test resta valido.
      }
    });
    const pageErrors = [];
    page.on('pageerror', (error) => pageErrors.push(String(error)));
    await page.goto('/impostazioni.html');
    await page.locator('#tab-data').click();
    await expect(page.locator('#panel-data')).toBeVisible();
    await page.locator('#copy-db-btn').click();
    await expect(page.locator('#copy-db-btn')).toContainText(/Copia non disponibile|Copia non riuscita/);
    expect(pageErrors).toEqual([]);
  });

  test('35. focus visibile da tastiera su rail, card e bottoni', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    await request.post('/api/users', {
      headers: auth,
      data: { id: ATHLETE_ID, name: 'Marco Rossi', emoji: 'A', profile: {} }
    });
    await boot(page);
    await page.goto('/roster.html');
    await expect(page.locator('#client-list .client-card')).not.toHaveCount(0);
    const focusState = () => page.evaluate(() => {
      const active = document.activeElement;
      return {
        inRail: Boolean(active && active.closest('.rail')),
        isCard: Boolean(active && active.classList.contains('client-card')),
        tag: active ? active.tagName : '',
        outline: active ? getComputedStyle(active).outlineStyle : ''
      };
    });
    await page.keyboard.press('Tab');
    const first = await focusState();
    expect(first.inRail, 'il primo Tab deve arrivare al rail').toBe(true);
    expect(first.outline, 'focus senza outline sul rail').not.toBe('none');
    let card = null;
    for (let i = 0; i < 90 && !card; i += 1) {
      await page.keyboard.press('Tab');
      const state = await focusState();
      if (state.isCard) card = state;
    }
    expect(card, 'Tab non raggiunge una card cliccabile').not.toBeNull();
    expect(card.outline, 'focus senza outline sulla card').not.toBe('none');
  });

  test('39. profilo testuale: valori intatti, nessun campo svuotato', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    const created = await request.post('/api/users', {
      headers: auth,
      data: {
        id: 'profile-text-e2e',
        name: 'Profilo Testo',
        emoji: 'PT',
        profile: {
          '1_primary_goal': '10 trazioni',
          '2_specific_goal': '10 trazioni',
          '3_experience': '6 anni',
          '3_obiettivo_peso': '75'
        },
        benchmarkProfile: { initialWeight: 80, targetWeight: 75 }
      }
    });
    expect(created.ok()).toBeTruthy();
    await boot(page);
    await page.goto('/scheda-atleta.html?id=profile-text-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Profilo Testo');
    await expect(page.locator('[id="1_primary_goal"]')).toHaveValue('10 trazioni');
    await expect(page.locator('[id="3_experience"]')).toHaveValue('6 anni');
    const [put] = await Promise.all([
      page.waitForRequest((req) => req.method() === 'PUT' && /\/api\/users\/profile-text-e2e$/.test(req.url())),
      page.locator('.form-footer button[type="submit"]').click()
    ]);
    const payload = put.postDataJSON();
    expect(payload.profile['1_primary_goal']).toBe('10 trazioni');
    expect(payload.profile['3_experience']).toBe('6 anni');
    expect(payload.profile['3_obiettivo_peso']).toBe('75');
    await expect(page.locator('#profile-feedback')).toContainText('Profilo aggiornato');
    const saved = await request.get('/api/users/profile-text-e2e', { headers: auth });
    const user = await saved.json();
    expect(user.profile['1_primary_goal']).toBe('10 trazioni');
    expect(user.profile['3_experience']).toBe('6 anni');
  });

  test('40. check-in a vuoto: nessuna richiesta, poi una sola', async ({ page, request }) => {
    token = await login(request);
    await request.post('/api/users', {
      headers: { Authorization: `Bearer ${token}` },
      data: { id: 'empty-checkin-e2e', name: 'Check-in Vuoto', emoji: 'V', profile: {} }
    });
    await boot(page);
    await page.goto('/scheda-atleta.html?id=empty-checkin-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Check-in Vuoto');
    let posts = 0;
    page.on('request', (req) => {
      if (req.method() === 'POST' && /\/api\/users\/[^/]+\/progress$/.test(req.url())) posts += 1;
    });
    await page.locator('#update-progress-btn').click();
    await expect(page.locator('#progress-feedback')).toContainText('Compila almeno un campo');
    await expect(page.locator('#update-progress-btn')).toBeEnabled();
    expect(posts, 'un click a vuoto non deve inviare il check-in').toBe(0);
    await page.locator('#workouts-completed').fill('2');
    await page.locator('#update-progress-btn').click();
    await expect(page.locator('#progress-feedback')).toContainText('Check-in salvato.');
    await expect(page.locator('#update-progress-btn')).toBeDisabled();
    expect(posts, 'la compilazione deve inviare una sola richiesta').toBe(1);
  });

  test('41. cronologia: la settimana 2025-W52 resta visibile a gennaio 2026', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    const created = await request.post('/api/users', {
      headers: auth,
      data: { id: 'week-window-e2e', name: 'Settimana Confine', emoji: 'S', profile: {} }
    });
    expect(created.ok()).toBeTruthy();
    const put = await request.put('/api/users/week-window-e2e', {
      headers: auth,
      data: {
        progressData: {
          weightHistory: [{ date: '2025-12-24', weight: 80, bodyFat: 20 }],
          performanceHistory: [],
          // Due check-in della stessa settimana ISO 2025-W52, entrambi con
          // un campo week sbagliato: il grafico deve ricavare la settimana
          // dalla data e mostrare una sola riga W52.
          adherenceHistory: [{
            week: '2025-W53',
            workouts_completed: 3,
            workouts_planned: 4,
            stressLevel: 5,
            sleepHours: 7,
            date: '2025-12-24'
          }, {
            week: '2026-W53',
            workouts_completed: 3,
            workouts_planned: 4,
            stressLevel: 5,
            sleepHours: 7,
            date: '2025-12-25'
          }]
        }
      }
    });
    expect(put.ok()).toBeTruthy();
    await page.clock.setFixedTime(new Date('2026-01-05T12:00:00Z'));
    await boot(page);
    await page.goto('/scheda-atleta.html?id=week-window-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Settimana Confine');
    await expect(page.locator('#metric-adherence')).toHaveText('75%');
    await expect(page.locator('#metric-sleep')).toHaveText('7.0 h');
    await expect(page.locator('#metric-stress')).toHaveText('5.0/10');
    await expect(page.locator('#chart-table tbody')).toContainText('W52 2025');
    const weekCells = page.locator('#chart-table tbody td[data-label="Settimana"]');
    await expect(weekCells.filter({ hasText: 'W52' })).toHaveCount(1);
    await expect(page.locator('#chart-table tbody')).toContainText('80 kg');
    await expect(page.locator('#metric-weight-loss')).not.toHaveText('N/D');
  });

  test('42. nuovo atleta: doppio submit, un solo atleta e scheda aperta', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    let posts = 0;
    page.on('request', (req) => {
      if (req.method() === 'POST' && /\/api\/users$/.test(req.url())) posts += 1;
    });
    await page.route('**/api/users', async (route) => {
      if (route.request().method() === 'POST') {
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
      return route.continue();
    });
    await page.goto('/scheda-atleta.html?new=1');
    await page.locator('#client-name').fill('Doppio Invio');
    await page.evaluate(() => {
      const form = document.getElementById('client-form');
      form.requestSubmit();
      form.requestSubmit();
    });
    await expect(page).toHaveURL(/scheda-atleta\.html\?id=doppio_invio_/);
    await expect(page.locator('#athlete-title')).toHaveText('Doppio Invio');
    expect(posts, 'il doppio submit deve produrre una sola POST').toBe(1);
    const users = await (await request.get('/api/users', { headers: { Authorization: `Bearer ${token}` } })).json();
    expect(users.filter((user) => user.name === 'Doppio Invio')).toHaveLength(1);
  });

  test('43. crea account: doppio click, una richiesta e successo visibile', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    let posts = 0;
    await page.route('**/api/auth/register', async (route) => {
      if (route.request().method() === 'POST') {
        posts += 1;
        await new Promise((resolve) => setTimeout(resolve, 250));
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ message: 'User registered', token: 'account-e2e' })
        });
      }
      return route.continue();
    });
    await page.goto('/impostazioni.html#account');
    await page.locator('#new-username').fill('doppio-account-e2e');
    await page.locator('#new-password').fill('segretissimo');
    await page.evaluate(() => {
      const button = document.getElementById('submit-new-user');
      button.click();
      button.click();
    });
    await expect(page.locator('#new-user-feedback')).toContainText('Account creato');
    await expect(page.locator('#submit-new-user')).toBeEnabled();
    expect(posts, 'il doppio click deve produrre una sola richiesta').toBe(1);
  });

  test('44. impostazioni: DB vuoto, copy corretta e feedback live', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: () => Promise.resolve() },
        configurable: true
      });
    });
    await page.route('**/api/database', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ users: [], settings: {} }) })
    );
    await page.goto('/impostazioni.html#dati');
    await expect(page.locator('#panel-data')).toBeVisible();
    await expect(page.locator('#db-content-wrapper')).toContainText('Nessun atleta nel database');
    await expect(page.locator('#db-content-wrapper')).not.toContainText('Seleziona almeno un atleta');
    await expect(page.locator('#settings-feedback')).toHaveAttribute('role', 'status');
    // Il feedback della copia deve finire in una live region visibile, non
    // solo nel testo del bottone.
    await page.locator('#copy-db-btn').click();
    const live = page.locator('#toast-container');
    await expect(live).toBeVisible();
    await expect(live).toContainText('Copiato!');
  });

  test('45. roster: la vista Ultimo check-in non mostra un ordina inerte', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.goto('/roster.html');
    await expect(page.locator('#client-sort')).toBeVisible();
    await page.locator('#btn-view-recent').click();
    await expect(page.locator('#client-sort')).toBeHidden();
    await page.locator('#btn-view-grid').click();
    await expect(page.locator('#client-sort')).toBeVisible();
  });

  test('46. toast mobile sopra la rail, come il banner di connessione', async ({ page, request }) => {
    token = await login(request);
    await boot(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/roster.html');
    await page.evaluate(() => window.showTabelloneToast('Prova toast', 'success'));
    const geometry = await page.evaluate(() => {
      const toastBox = document.getElementById('toast-container').getBoundingClientRect();
      const railBox = document.querySelector('.rail').getBoundingClientRect();
      return { toastBottom: toastBox.bottom, railTop: railBox.top };
    });
    expect(geometry.toastBottom).toBeLessThanOrEqual(geometry.railTop + 1);
  });

  test('47. lock rail mobile: la nota resta sopra la barra fissa a 390', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route('**/api/auth/status', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hasUsers: false }) })
    );
    await page.goto('/onboarding.html');
    const note = page.locator('#rail-lock-note');
    await expect(note).toBeVisible();
    await expect(note).toContainText("Crea prima l'account");
    const geometry = await page.evaluate(() => {
      const noteBox = document.getElementById('rail-lock-note').getBoundingClientRect();
      const railBox = document.querySelector('.rail').getBoundingClientRect();
      const centerX = noteBox.left + noteBox.width / 2;
      const centerY = noteBox.top + noteBox.height / 2;
      const topElement = document.elementFromPoint(centerX, centerY);
      return {
        top: noteBox.top,
        bottom: noteBox.bottom,
        railTop: railBox.top,
        covered: !topElement || !topElement.closest('#rail-lock-note')
      };
    });
    expect(geometry.top).toBeGreaterThanOrEqual(0);
    expect(geometry.bottom).toBeLessThanOrEqual(geometry.railTop + 1);
    expect(geometry.covered, 'la nota di lock e coperta da un altro elemento').toBe(false);
  });

  test('48. lock rail: tasto centrale, menu contestuale e tastiera non navigano', async ({ page }) => {
    await page.route('**/api/auth/status', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ hasUsers: false }) })
    );
    await page.goto('/onboarding.html');
    const blocked = await page.evaluate(() => {
      const link = document.querySelector('.rail-link[data-page="roster.html"]');
      const fire = (type, init) => {
        const event = type === 'keydown'
          ? new KeyboardEvent(type, { bubbles: true, cancelable: true, ...init })
          : new MouseEvent(type, { bubbles: true, cancelable: true, ...init });
        return !link.dispatchEvent(event);
      };
      return {
        auxclick: fire('auxclick', { button: 1 }),
        contextmenu: fire('contextmenu', { button: 2 }),
        enter: fire('keydown', { key: 'Enter' }),
        space: fire('keydown', { key: ' ' })
      };
    });
    expect(blocked).toEqual({ auxclick: true, contextmenu: true, enter: true, space: true });
    await page.locator('.rail-link[data-page="roster.html"]').click({ button: 'middle', force: true }).catch(() => {});
    await page.waitForTimeout(200);
    await expect(page).toHaveURL(/onboarding\.html$/);
  });

  test('49. profilo select: un valore legacy fuori lista non viene azzerato', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    const created = await request.post('/api/users', {
      headers: auth,
      data: {
        id: 'select-legacy-e2e',
        name: 'Select Legacy',
        emoji: 'SL',
        profile: {
          '5_availability_time': 'Weekend only',
          '7_training_preference': 'Mix'
        }
      }
    });
    expect(created.ok()).toBeTruthy();
    await boot(page);
    await page.goto('/scheda-atleta.html?id=select-legacy-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Select Legacy');
    const select = page.locator('[id="5_availability_time"]');
    await expect(select).toHaveValue('Weekend only');
    const [put] = await Promise.all([
      page.waitForRequest((req) => req.method() === 'PUT' && /\/api\/users\/select-legacy-e2e$/.test(req.url())),
      page.locator('.form-footer button[type="submit"]').click()
    ]);
    const payload = put.postDataJSON();
    expect(payload.profile['5_availability_time']).toBe('Weekend only');
    expect(payload.profile['7_training_preference']).toBe('Mix');
    await expect(page.locator('#profile-feedback')).toContainText('Profilo aggiornato');
  });

  test('50. anno ISO: il check-in del 31/12 vale per la settimana ISO del 1/1', async ({ page, request }) => {
    token = await login(request);
    const auth = { Authorization: `Bearer ${token}` };
    const created = await request.post('/api/users', {
      headers: auth,
      data: { id: 'iso-week-ui-e2e', name: 'Anno ISO', emoji: 'AI', profile: {} }
    });
    expect(created.ok()).toBeTruthy();
    const put = await request.put('/api/users/iso-week-ui-e2e', {
      headers: auth,
      data: {
        progressData: {
          weightHistory: [{ date: '2026-12-31', weight: 80, bodyFat: 20 }],
          performanceHistory: [],
          adherenceHistory: [{
            // Il vecchio server salvava l'anno di calendario: 2027-W53.
            week: '2027-W53',
            workouts_completed: 3,
            workouts_planned: 4,
            stressLevel: 5,
            sleepHours: 7,
            date: '2026-12-31'
          }]
        }
      }
    });
    expect(put.ok()).toBeTruthy();
    await page.clock.setFixedTime(new Date('2027-01-01T12:00:00Z'));
    await boot(page);
    let posts = 0;
    page.on('request', (req) => {
      if (req.method() === 'POST' && /\/api\/users\/iso-week-ui-e2e\/progress$/.test(req.url())) posts += 1;
    });
    await page.goto('/scheda-atleta.html?id=iso-week-ui-e2e');
    await expect(page.locator('#athlete-title')).toHaveText('Anno ISO');
    await expect(page.locator('#update-progress-btn')).toBeDisabled();
    await expect(page.locator('#update-progress-btn')).toContainText("gia' salvato");
    await expect(page.locator('#metric-adherence')).toHaveText('75%');
    await expect(page.locator('#chart-table tbody')).toContainText('W53');
    await page.evaluate(() => document.getElementById('update-progress-btn').click());
    await page.waitForTimeout(300);
    expect(posts, 'il bottone disabilitato non deve inviare un secondo check-in').toBe(0);
  });
});
