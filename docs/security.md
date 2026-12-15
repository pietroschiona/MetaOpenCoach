# Security and Privacy

MetaOpenCoach is built for local-first use: the data created by the generated coaching app
stays on the machine where the app runs. This page describes what the code actually does and
where the limits are.

## Data at rest

- The generated app stores athletes, check-ins and settings in a local JSON database.
- The database is encrypted with **AES-256-GCM** (`db-crypto.js`).
- Keys are derived with **PBKDF2-HMAC-SHA512** at 100,000 iterations.
- First run creates the key material; subsequent runs unlock it with the user's credentials.
- Database, auth and session writes are atomic (temporary file + rename) and guarded by a
  single-instance lock with stale-PID handling.

## Authentication and sessions

- Passwords are never stored in clear text; the auth module derives and wraps keys as
  described in `server-auth.js`.
- Session tokens are random 256-bit values; the server stores only a SHA-256 hash of each token
  and verifies it on every request.
- Logout revokes the session token.

## Network and AI provider

- The console is served locally. Chart.js, marked and fonts are bundled in `public/`; there are
  no external CDNs, analytics or telemetry.
- WebSocket upgrades reject cross-origin requests.
- Prompts sent to an external AI provider pass through the built-in **PII redaction** layer
  (`redact-pii`) before being forwarded. If you use a local OpenAI-compatible server (for
  example LM Studio or Ollama), prompts never leave your machine.
- The AI provider key is stored in the generated app's `.env` (gitignored) and in the local
  settings store. Protect access to the machine and never commit `.env`.

## Input handling

- Generated UI pages escape user-controlled values before inserting them into the DOM; stored
  XSS regressions are covered by tests.
- Markers and placeholders missing during injection abort the build instead of producing a
  partially configured app.
- Generated JavaScript is syntax-checked before the app is declared ready.

## Limits and known residuals

- The generated app targets a single user or a small trusted network. It is not hardened as an
  internet-facing multi-tenant service; use a TLS reverse proxy and additional controls if you
  expose it beyond localhost.
- The single-instance lock does not cover shared network filesystems (NFS).
- Session metadata stored on disk (not token values) remains readable by local users with
  filesystem access.
- PDF/DOCX parsing runs during generation, not at runtime; treat untrusted input documents as
  you would any local file.
- No security audit or penetration test has been performed on this repository. Tests cover
  the regressions listed in `tests/e2e/` and `tests/ui_contract/`, not every possible threat.

## Reporting

Please report a potential vulnerability privately through GitHub's security advisory flow on
this repository rather than opening a public issue with exploit details.
