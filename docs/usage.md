# Usage

## Prerequisites

- Python 3.10+ (verified on 3.14.4)
- Node.js 18+ with npm (verified on 24.22.3)
- A display for the customtkinter builder, or a terminal for the orchestrator scripts
- An LLM provider only when generating a new app: API key for a cloud provider or base URL of
  a local OpenAI-compatible server

## Start the builder

The launchers create `.venv`, install Python dependencies and open the desktop UI:

```bash
./start_here_linux.sh        # Linux
./start_here_macos.command   # macOS
start_here_windows.bat       # Windows
```

Manual equivalent:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src_python/app_builder_ui.py
```

In the builder:

1. Pick the interface language and the methodology document.
2. Choose the AI provider and model; enter the base URL and API key if required.
3. Enter the app name and start generation.
4. The orchestrator writes the generated app to `generated_output/<AppName>/`, runs
   `npm install` and attempts packaging with `pkg` for the chosen `OS_TARGET` (default
   `windows`). The source folder is runnable with `npm start` even without packaging.

The orchestrator can also be run from the terminal:

```bash
.venv/bin/python src_python/orchestrator.py
```

Environment variables used during generation: `AI_PROVIDER`, `AI_MODEL`, `AI_BASE_URL`,
`AI_API_KEY`. Do not commit them or paste them into logs.

## Run the generated app

From `generated_output/<AppName>/`:

```bash
npm install --omit=dev
npm start
```

Then open the local URL printed by the server (default port `3000` unless `PORT` is set).

## Optional single-file executable

The generated `package.json` contains an `npm run build` script that uses `pkg`:

```bash
npm install
npm run build
```

This is optional and is left to the user: no `.exe` or installer is published in this
repository. The `npm run build` script targets Windows x64 only (it is fixed to
`pkg . --targets node18-win-x64 ... .exe`). For Linux or macOS use the orchestrator with
`OS_TARGET=linux` / `OS_TARGET=macos`, or invoke `pkg` with the matching target. Packaging
support depends on the target platform; Windows/macOS packaging has not been verified in the
latest Linux session.

## Tests

Install Node dependencies once for the template's Playwright tests, then:

```bash
cd template_core/metaopencoach_base && npm ci && cd ../..
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/promote_ui.py --check
```

## Demo data

`tools/generator-mock-*.py` scripts populate a generated app with sample athletes and check-ins
for local testing.

## Screenshots

`tools/shots_tabellone.py` captures the six pages served by `tools/e2e_env.py` in dark/light
theme at 1440 and 390 px:

```bash
.venv/bin/python tools/e2e_env.py --serve --port 3100 &
.venv/bin/python tools/shots_tabellone.py --out docs/assets/screenshots
```

Next: [Lifecycle](lifecycle.md) | [Deployment](deployment.md) | [Index](Documentation_Index.md)
