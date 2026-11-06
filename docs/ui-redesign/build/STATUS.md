# STATUS · UI Tabellone

Aggiornato: 2026-11-06

## Fatto

- Fase 0: inventario bidirezionale, autoprove P1-P6, igiene pytest.
- Fase 1: `contract.json` con id, segnaposto, endpoint, hook, hash; test contratto e config inject.
- Fase 2: token Atkinson/Barlow Condensed, `app.css`, `components.html`, test contrasto (39 pytest verdi).
- Fase 3: sei pagine in `docs/ui-redesign/build/public` (onboarding, assistente, roster, scheda, panoramica, impostazioni) + 1440/390 screenshot.
- Fase 4: JS legacy spostato in `js/`, colori tokenizzati; `test_scripts_moved.py` verde.
- Fase 5: `tools/e2e_env.py`, 11 test Playwright verdi (9 flussi + invarianti + base visiva).
- Fase 6: pronto `tools/promote_ui.py`, tag `ui-before-promotion` da creare, promozione da eseguire.

## Prossimo passo

Eseguire la promozione, poi la parità:

```powershell
git tag ui-before-promotion
python tools/promote_ui.py --check
python tools/promote_ui.py --apply
python -m pytest tests/test_parity.py -q
```

## Comandi

```powershell
python -m pytest tests/ui_contract -q
cd template_core/metaopencoach_base
.\node_modules\.bin\playwright.cmd test tests/ui.spec.js
```
