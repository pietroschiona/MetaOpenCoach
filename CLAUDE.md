# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Cos'e' questo progetto

MetaOpenCoach e' un generatore di applicazioni "sovrane" (AGPLv3): un orchestratore Python raccoglie la metodologia di un professionista (prompt gerarchici), la inietta in un template Node/Express e produce un'app standalone con server locale, database JSON cifrato e sei pagine web. Include un builder desktop Python (customtkinter) che guida la generazione e un tema grafico condiviso ("Tabellone").

## Struttura

- `src_python/` — orchestratore (`orchestrator.py`), iniezione configurazione (`config_inject.py`, `generate_config.py`), UI desktop (`app_builder_ui.py`, `ui_theme.py`), asset (`assets/theme-ctk.json`, `assets/fonts/`).
- `template_core/metaopencoach_base/` — template dell'app generata: `server.js`, `public/` (sei pagine, CSS, JS), `tests/ui.spec.js` (Playwright), `tests/` (unit).
- `tests/` — suite Python: `test_orchestrator.py`, `test_generate_config.py`, `test_ui_theme.py`, `test_parity.py`, `ui_contract/` (contratto DOM/token, freeze hash), `e2e/`.
- `tools/` — `promote_ui.py` (promozione UI), `freeze_ui.py` (hash di congelamento), `extract_contract.py`, `extract_scripts.py`, generatori mock (`generator-mock-*.py`).
- `docs/ui-redesign/` — design system, mockup, documenti; **non** e' codice a runtime.
- `examples/`, `prompts/` — esempi di output e prompt gerarchici di metodologia.

## Come funziona

- **Unica fonte runtime della UI web**: `docs/ui-redesign/build/public/` viene copiata meccanicamente in `template_core/metaopencoach_base/public/` da `tools/promote_ui.py`; `tests/ui_contract/freeze.json` pinna gli hash e `test_build_parity.py` confronta i due alberi file per file. Non esiste una seconda copia eseguibile: ogni modifica passa dalla build, poi dalla promozione.
- **Tema desktop**: `src_python/assets/theme-ctk.json` e' caricato da `ui_theme.apply_theme()` tramite `ThemeManager.load_theme`; ogni colore deve venire da `ui_theme.PALETTE` e le chiavi devono corrispondere al tema builtin `dark-blue`. `CTkFont` ha solo normal/bold; il font imbarcato e' solo Atkinson Hyperlegible 400/700.
- **Design system web**: token in `public/css/tokens.css` (tema scuro di default, variante chiara), componenti in `public/css/app.css`. Vincoli: niente CDN, niente stili inline, nessun hex fuori dai token, contrasto AA (4.5:1 testo, 3:1 confini), nessun overflow orizzontale a 390 px.
- **Iniezione**: `config_inject.py` sostituisce marker e segnaposto (`[APP_NAME]`, `[NOME_DELLO_SPORT]`) nel template; un marker mancante deve far fallire la build, non produrre un'app muta.

## Comandi

Tutti da `/home/pietro/metaopencoach`, con il venv locale.

- Suite Python completa: `.venv/bin/python -m pytest tests -q`
- Tema e contratto UI: `.venv/bin/python -m pytest tests/test_ui_theme.py tests/ui_contract -q`
- Promuovere la UI build → template: `.venv/bin/python tools/promote_ui.py --apply`
- Verifica promozione (pytest + Playwright): `.venv/bin/python tools/promote_ui.py --check`
- Ricalcolare gli hash di congelamento: `.venv/bin/python tools/freeze_ui.py`
- Playwright (da `template_core/metaopencoach_base/`): `npx playwright test`
- Sintassi JS: `node --check <file.js>`

## Stato al 2026-12-11

- Branch corrente `design/atkinson-contrast`, 45 commit; ultimo `27d2183`. Il branch non e' stato unito ne' pubblicato.
- Design pass chiuso: sei pagine web + builder Python con Atkinson Hyperlegible self-hosted (OFL 1.1), contrasto AA verificato da test, tema chiaro/scuro, responsive 390/768/1440.
- Verifiche dichiarate dall'ultimo run: `pytest tests -q` verde, `promote_ui.py --check` exit 0 (pytest ui_contract + 12 Playwright), `node --check` pulito, nessun segreto nel diff.
- Non verificato in questa sessione: rendering reale della UI customtkinter (ambiente Wayland senza display utilizzabile); i baseline Playwright `*-chromium-win32.png` sono stantii e vanno rigenerati su Windows.
- Noto e fuori perimetro: `public/js/settings.js` inietta nome utente, profilo e chat con `innerHTML` senza escape (stored XSS se il database importato e' ostile). Richiede un pass di hardening separato.

## Regole e rischi

- Non modificare `template_core/metaopencoach_base/public/` a mano: si modifica `docs/ui-redesign/build/public/`, poi si promuove; `promote_ui.py --check` deve restare verde.
- Non aggiungere pesi o famiglie di font: i file spediti sono Atkinson 400/700; documentazione e CSS devono dichiarare solo cio' che esiste.
- `tests/test_ui_theme.py` verifica coppie di contrasto e chiavi del tema: un colore nuovo va prima nei token/PALETTE, non come letterale.
- Segreti: `.env`, `auth.json`, `sessions.json`, `database.json` sono in `.gitignore`; non vanno mai committati ne' citati con valori.
- Il repo e' pubblico e AGPLv3: cambiare licenza o aggiungere dipendenze e' una decisione di Pietro, non dell'agente.

## Dove guardare

- Design system e motivazioni: `docs/ui-redesign/02-design-system.md`, `05-specifica-builder-ctk.md`.
- Contratto dell'interfaccia: `tests/ui_contract/contract.json`, `00-inventario-elementi.md`.
- Promozione e freeze: `tools/promote_ui.py`, `tools/freeze_ui.py`, `tests/ui_contract/freeze.json`.
- Tema desktop: `src_python/ui_theme.py`, `src_python/assets/theme-ctk.json`, `src_python/app_builder_ui.py`.
