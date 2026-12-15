# Deployment

MetaOpenCoach generates local applications; there is no hosted MetaOpenCoach server to deploy.
This page covers running a generated app and where its files live.

## Run the generated app locally

From `generated_output/<AppName>/`:

```bash
npm install --omit=dev
npm start
```

The server listens on `PORT` (default `3000`). Open the local URL in a browser.

## Configuration

The generated folder contains a `.env` written during injection with the provider settings
(`AI_PROVIDER`, `AI_BASE_URL`, `AI_MODEL`, `AI_API_KEY`). The file is gitignored and must never
be committed or shared. Keep it next to `server.js`; changing provider settings in the app's
settings page updates the runtime settings store.

## Single-file executable (optional)

The builder's orchestrator runs `npm install` and `pkg` for the selected `OS_TARGET` (default
`windows`) after injection. You can also build manually from the generated folder:

```bash
npm install
npm run build
```

Output goes to `dist/`. No binaries are published in this repository; build them on the
machine that will run them. Note that `npm run build` targets Windows x64 only (the script is
fixed to `pkg . --targets node18-win-x64 ... .exe`); for Linux or macOS use the orchestrator
with `OS_TARGET=linux` / `OS_TARGET=macos`, or invoke `pkg` with the matching target.
Packaging support depends on the target platform and was not re-verified on Windows/macOS in
the latest Linux session.

## Backups

The generated app keeps its state in the app folder:

- `database.json` (encrypted athlete data)
- `auth.json` (encrypted key material / credentials)
- `sessions.json` (encrypted session records)

Back up the whole folder while the app is stopped, or keep consistent snapshots of these
three files. Losing the auth/key files makes the encrypted database unreadable, so treat the
folder as the unit of backup.

## Exposing beyond localhost

If you need access from another device, put the app behind a TLS reverse proxy (for example
Caddy or NGINX) on a trusted network. The app was not tested as an internet-facing,
multi-tenant service. Keep it bound to localhost or a trusted LAN unless you add the missing
hardening yourself.

## What was not verified

- Native rendering of the customtkinter builder on Wayland without a display.
- Real Windows `taskkill`, lock behavior and multi-OS `pkg` artifact names (simulated on
  Linux only).
- Playwright visual baselines for Windows (`*-chromium-win32.png`) are stale.
