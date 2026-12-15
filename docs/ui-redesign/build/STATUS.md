# STATUS · UI Tabellone

Aggiornato: 2026-12-15

## Fatto

- Fase 0: inventario bidirezionale, autoprove P1-P6, igiene pytest.
- Fase 1: `contract.json` con id, segnaposto, endpoint, hook, hash; test contratto e config inject.
- Fase 2: token Atkinson, `app.css`, `components.html`, test contrasto.
- Fase 3: sei pagine in `docs/ui-redesign/build/public` (onboarding, assistente, roster, scheda, panoramica, impostazioni) + screenshot 1440/390.
- Fase 4: JS legacy spostato in `js/`, colori tokenizzati; `test_scripts_moved.py` verde.
- Fase 5: `tools/e2e_env.py`, test Playwright di flusso, invarianti, base visiva e disclosure scheda.
- Fase 6: promozione eseguita, parità build/public verde; `design/atkinson-contrast` unito e pubblicato su `main` (commit `6deba20` del 2026-12-15).
- Fase 7 (2026-12-15): nuovi screenshot reali delle 24 viste in `docs/assets/screenshots/` e galleria in `docs/gallery.md`; `promote_ui.py --check` verde con 51 test Playwright.

## Comandi

```bash
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/promote_ui.py --check
```

Per rigenerare gli screenshot (server demo su porta 3100):

```bash
.venv/bin/python tools/e2e_env.py --serve --port 3100 &
.venv/bin/python tools/shots_tabellone.py --out docs/assets/screenshots
```
