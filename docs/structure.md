# Architecture

MetaOpenCoach has two runtimes: Python for generation, Node.js for the generated app.

```mermaid
flowchart TD
    UI[app_builder_ui.py<br/>customtkinter] --> OR[orchestrator.py]
    OR --> GC[generate_config.py]
    GC --> LLM[LLM provider<br/>OpenAI-compatible / Anthropic / Gemini]
    GC --> CFG[generated_output/config_*.py]
    CFG --> CI[config_inject.py]
    TP[template_core/metaopencoach_base] --> CI
    CI --> APP[generated_output/AppName]
    APP --> SRV[server.js + Express]
    SRV --> DB[(database.json<br/>AES-256-GCM)]
    SRV --> WEB[public/<br/>6 pages + JS/CSS]
```

## Generation side (Python)

| Module | Role |
|---|---|
| `src_python/app_builder_ui.py` | Desktop wizard: language, document, provider, app name, progress, output folder |
| `src_python/orchestrator.py` | Runs configuration generation with retries, then injection, then optional packaging |
| `src_python/generate_config.py` | Extracts text from PDF/DOCX/MD/TXT, calls the LLM provider and writes `config_*.py` |
| `src_python/config_inject.py` | Copies the template and injects prompts, questions, quick commands, labels and settings |

`config_inject.py` writes `.env` with the provider settings and a generated `package.json`.
Markers such as `..._START`/`..._END` in HTML and JS files delimit the injected blocks. If a
required marker or placeholder is missing or a generated JS file fails syntax validation, the
injection fails instead of producing a broken app.

## Runtime side (Node.js)

| File | Role |
|---|---|
| `template_core/metaopencoach_base/server.js` | Express API, static files, WebSocket updates, chat proxy, analytics |
| `server-auth.js` | Registration, login, session tokens, encrypted settings/profile storage |
| `db-crypto.js` | AES-256-GCM encryption and PBKDF2-HMAC-SHA512 key derivation |
| `rag_engine.js` | Optional embedding-based ranking of older chat messages |
| `public/` | Six app pages plus `index.html` (redirect) and `components.html` (style guide), CSS tokens, JS modules, bundled Chart.js, marked and fonts |

### HTTP API (main routes)

`/api/auth/*` (status, register, login, logout), `/api/users` and `/api/users/:id` (CRUD and
progress), `/api/analytics/dashboard`, `/api/settings/ai-config`, `/api/settings/test-ai`,
`/api/database` and `POST /api/chat`. WebSocket upgrades are origin-checked.

## UI single source of truth

The runtime web UI is authored in `docs/ui-redesign/build/public/` and copied mechanically to
`template_core/metaopencoach_base/public/` by `tools/promote_ui.py --apply`.
`tests/ui_contract/freeze.json` pins hashes and `tests/ui_contract/test_build_parity.py`
compares the two trees. Do not edit `template_core/metaopencoach_base/public/` by hand.

## Design system

- Tokens in `public/css/tokens.css`, components in `public/css/app.css`.
- Dark theme by default, light variant; text contrast AA and boundaries at least 3:1.
- Atkinson Hyperlegible 400/700 only, self-hosted; no CDN, no inline styles, no hex outside
  tokens.
- Responsive layouts checked at 390, 768 and 1440 px.

Next: [Usage](usage.md) | [Security](security.md) | [Index](Documentation_Index.md)
