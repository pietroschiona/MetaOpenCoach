# STATUS · UI Tabellone

Aggiornato: 2026-12-10

## Fatto

- Fase 0: inventario bidirezionale, autoprove P1-P6, igiene pytest.
- Fase 1: `contract.json` con id, segnaposto, endpoint, hook, hash; test contratto e config inject.
- Fase 2: token Atkinson, `app.css`, `components.html`, test contrasto (39 pytest verdi).
- Fase 3: sei pagine in `docs/ui-redesign/build/public` (onboarding, assistente, roster, scheda, panoramica, impostazioni) + 1440/390 screenshot.
- Fase 4: JS legacy spostato in `js/`, colori tokenizzati; `test_scripts_moved.py` verde.
- Fase 5: `tools/e2e_env.py`, 12 test Playwright verdi (9 flussi + invarianti + base visiva + disclosure scheda).
- Fase 6: promozione eseguita, tag `ui-before-promotion`, parità build/public verde, 40 pytest verdi, 12 E2E verdi su `public`.

## Prossimo passo

Merge del branch `design/atkinson-contrast` su `main` dopo revisione.

```powershell
git log --oneline main..design/atkinson-contrast
python -m pytest tests -q
```

## Comandi

```powershell
python -m pytest tests/ui_contract -q
cd template_core/metaopencoach_base
.\node_modules\.bin\playwright.cmd test tests/ui.spec.js
```
