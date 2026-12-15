# MetaOpenCoach

**Turn a professional's methodology document into a local-first coaching web app.**

MetaOpenCoach is a methodology-to-software generator. A Python desktop builder reads a
methodology document (PDF, DOCX, Markdown or TXT), asks an LLM provider for a structured
configuration, and injects it into a Node.js/Express template. The result is a standalone,
local-first application with six web pages, an encrypted local database and no mandatory cloud
dependency.

English is the canonical language of this repository; an Italian mirror of this page is in
[README.it.md](README.it.md).

![MetaOpenCoach dashboard](docs/assets/screenshots/panoramica-1440-dark.png)

## Screenshots

Real screenshots captured from the promoted template with Chromium headless and seeded demo
data. The UI in these images is in Italian. Full gallery: [docs/gallery.md](docs/gallery.md).

| Roster | Athlete card |
|:---:|:---:|
| ![Roster](docs/assets/screenshots/roster-1440-dark.png) | ![Athlete card](docs/assets/screenshots/scheda-atleta-1440-dark.png) |
| **Assistant** | **Settings (light)** |
| ![Assistant](docs/assets/screenshots/assistente-1440-dark.png) | ![Settings](docs/assets/screenshots/impostazioni-1440-light.png) |
| **Onboarding** | **Mobile dashboard** |
| ![Onboarding](docs/assets/screenshots/onboarding-1440-dark.png) | <img src="docs/assets/screenshots/panoramica-390-dark.png" alt="Mobile dashboard" width="220"> |

## How it works

```mermaid
flowchart LR
    A[Methodology document] --> B[Python builder<br/>generate_config.py]
    B --> C[config_*.py<br/>prompts, questions, labels]
    C --> D[config_inject.py]
    T[template_core<br/>Node.js + Express] --> D
    D --> E[generated_output/AppName<br/>server + 6 pages + .env]
    E --> F[Local web app<br/>encrypted JSON database]
```

- **Input:** a document in `data_input/` or chosen in the builder UI (`.pdf`, `.docx`, `.md`, `.txt`).
- **Generation:** `src_python/generate_config.py` calls an LLM provider (OpenAI-compatible
  endpoints, Anthropic or Gemini; local servers such as LM Studio or Ollama work through an
  OpenAI-compatible base URL) and produces a `config_*.py` file.
- **Injection:** `src_python/config_inject.py` copies `template_core/metaopencoach_base/`,
  replaces prompts, profile questions, quick commands, labels and placeholders, and writes
  `package.json` and `.env` into `generated_output/<AppName>/`.
- **Runtime:** the generated app is a Node.js server with an encrypted local JSON database;
  the browser UI has six pages: onboarding, assistant, roster, athlete card, dashboard and
  settings.

## Features

- **Desktop builder (`src_python/app_builder_ui.py`):** guided customtkinter interface that
  runs the orchestrator, shows progress and opens the generated app folder.
- **Six-page web app:** onboarding, AI assistant, athlete roster, athlete card with check-ins
  and charts, dashboard with risk/adherence indicators, and settings. Light and dark themes,
  responsive down to 390 px, Atkinson Hyperlegible bundled locally.
- **Local data:** athletes, check-ins and settings live in a local JSON database encrypted with
  AES-256-GCM; keys are derived with PBKDF2-HMAC-SHA512 (100,000 iterations).
- **Privacy controls:** authentication, revocable sessions, atomic writes, single-instance lock,
  and PII redaction before prompts are sent to the configured AI provider.
- **No external CDNs:** Chart.js, marked and fonts are served from the app itself.
- **Chat history search:** older messages can be ranked with embeddings through the configured
  provider (optional; the app also works without it). Methodology documents are read at
  generation time, not ingested into a document store at runtime.
- **Any OpenAI-compatible provider:** connect a local model or a cloud provider; the key is
  stored in the generated app's `.env`, which is gitignored.

## Requirements

- Python 3.10+ (verified on Python 3.14.4)
- Node.js 18+ and npm (verified on Node 24.22.3)
- An API key or a local OpenAI-compatible server only when you want to generate an app

## Quick start

```bash
git clone https://github.com/pietroschiona/MetaOpenCoach.git
cd MetaOpenCoach
./start_here_linux.sh        # Linux
# start_here_macos.command   # macOS
# start_here_windows.bat     # Windows
```

The launcher creates `.venv`, installs `requirements.txt` and opens the builder UI. Manual
start:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src_python/app_builder_ui.py
```

1. Choose the language and the methodology document.
2. Configure your AI provider and model.
3. Enter the app name and start the build.
4. The generated source app is written to `generated_output/<AppName>/`; the orchestrator then
   runs `npm install` and attempts packaging with `pkg` for the selected `OS_TARGET` (default
   `windows`). You can also run the generated folder directly from source:

```bash
npm install --omit=dev
npm start
```

No prebuilt `.exe` or installer is published in this repository: every build output is
produced locally on your machine and is gitignored. The generated `package.json` also exposes
an optional packaging step as `npm run build`, but that script is fixed to Windows x64
(`pkg . --targets node18-win-x64 ... .exe`). For Linux or macOS use the orchestrator with
`OS_TARGET=linux` / `OS_TARGET=macos`, or invoke `pkg` with the matching target yourself.

## Run the tests

```bash
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/promote_ui.py --check   # UI contract + Playwright (needs Chromium)
```

Last verified on Linux on 2026-12-15: `pytest tests` 329 passed, `promote_ui.py --check` exit 0
with 51 Playwright tests, `node --check` clean on touched JS files.

## Repository layout

| Path | What it contains |
|---|---|
| `src_python/` | Builder UI, orchestrator, configuration generation and injection |
| `template_core/metaopencoach_base/` | Node.js/Express template, public pages, tests |
| `docs/` | Architecture, usage, security, deployment and design documentation |
| `docs/assets/screenshots/` | Current screenshots of the six pages (dark/light, 1440/390) |
| `examples/` | Example generated configs and methodology documents |
| `prompts/` | Hierarchical metaprompts used during configuration generation |
| `tools/` | UI promotion/parity, screenshot capture and mock data generators |
| `tests/` | Python unit, contract and end-to-end tests |

## Documentation

- [Documentation index](docs/Documentation_Index.md)
- [Overview](docs/overview.md)
- [Architecture](docs/structure.md)
- [Usage and generation lifecycle](docs/usage.md)
- [Lifecycle](docs/lifecycle.md)
- [Security and privacy](docs/security.md)
- [Deployment](docs/deployment.md)
- [Contributing](docs/contributing.md)

## Status and limitations

- Tested and verified on Linux. Windows and macOS launch scripts are included, but Windows
  process locking, taskkill and multi-OS `pkg` naming were not re-verified in the last session.
- The customtkinter builder needs a graphical display; headless environments can run the
  orchestrator and tests but not the desktop window.
- Live generation requires your own provider credentials; no keys are included.
- The generated app is designed for local or trusted-network use. It is not hardened as a
  multi-tenant internet-facing service.
- The screenshots contain demo data; they are not real athlete records.

## License and credits

- License: [AGPL-3.0](LICENSE).
- Font: Atkinson Hyperlegible, SIL Open Font License 1.1.
- UI direction inspired by [wandb/openui](https://github.com/wandb/openui) (Apache-2.0). No
  OpenUI source code is bundled; the console is built with vanilla HTML, CSS and JavaScript.
