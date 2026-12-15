# Contributing

Thanks for considering a contribution. This project is licensed under AGPL-3.0; by
contributing you agree that your changes are released under the same license.

## Development setup

```bash
git clone https://github.com/pietroschiona/MetaOpenCoach.git
cd MetaOpenCoach
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd template_core/metaopencoach_base && npm ci && cd ../..
```

## Before opening a pull request

Run the full Python suite and the UI contract check:

```bash
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/promote_ui.py --check
```

For JavaScript changes, run `node --check` on the touched files.

## Rules that keep the build honest

- **TDD:** write a failing test first, then the smallest fix. Every bug fix needs a regression
  test.
- **UI single source of truth:** edit `docs/ui-redesign/build/public/`, then run
  `.venv/bin/python tools/promote_ui.py --apply`. Never edit
  `template_core/metaopencoach_base/public/` directly. Use `tools/freeze_ui.py` only when the
  contract hashes intentionally change.
- **Tokens and contrast:** add colors to `public/css/tokens.css` or
  `src_python/ui_theme.py` (`PALETTE`) before using them; do not hardcode hex values outside
  tokens. `tests/test_ui_theme.py` checks contrast pairs.
- **Fonts:** only Atkinson Hyperlegible 400/700 are bundled. Do not add weights or families.
- **ASCII output:** builder and console strings must stay ASCII-only
  (`tests/test_ascii_output.py`); runtime web assets are also checked (`tests/ui_contract/`).
- **No binaries in git:** do not commit `.exe`, installers, `dist/`, `.env`, `database.json`,
  `auth.json` or `sessions.json`.
- **Builds:** no prebuilt executables are distributed. `pkg` packaging is left to the user.

## Pull request checklist

- Tests added/updated and passing with the commands above.
- `git diff` contains no secrets, debug prints or generated artifacts.
- Docs updated when behavior or commands change (`README.md`, `README.it.md`, `docs/`).
- `CLAUDE.md` is updated for changes to structure, commands or state.

## Reporting issues

Open a GitHub issue with the command you ran, the expected result and the actual output. For
security issues, use GitHub's private security advisory flow (see [security.md](security.md)).

Next: [Index](Documentation_Index.md)
