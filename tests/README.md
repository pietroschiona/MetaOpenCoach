# Test UI

- `python -m pytest tests -q`: contratto UI, token, JS spostato e parità build/public.
- `python -m pytest tests/ui_contract/test_design_tokens.py -q`: token, contrasto, tipografia, raggi.
- `cd template_core/metaopencoach_base; .\node_modules\.bin\playwright.cmd test tests/ui.spec.js`: flussi end-to-end e base visiva sui file in `public/`.
- `python tools/promote_ui.py --check` poi `--apply`: promuove `docs/ui-redesign/build/public` in `template_core/metaopencoach_base/public`.
