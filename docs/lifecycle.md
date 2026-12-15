# Generation Lifecycle

A generated application moves through five phases.

1. **Document ingestion.** The builder or `generate_config.py` reads a methodology document
   from `data_input/` or the path chosen by the user. Supported formats: PDF (PyMuPDF), DOCX,
   Markdown, TXT. Scanned/empty PDFs and unreadable files fail with an explicit error.
2. **Configuration generation.** The text is sent to the configured LLM provider with the
   metaprompts in `prompts/`. The result is a Python configuration file under
   `generated_output/` describing system prompt, profile questions, quick commands, labels,
   metrics and app name. If the response is empty or invalid it is retried; fallbacks are
   logged.
3. **Injection.** `config_inject.py` copies `template_core/metaopencoach_base/` into
   `generated_output/<AppName>/`, replaces marked blocks and placeholders, writes
   `package.json` and `.env`, then validates generated JavaScript syntax. A missing marker or
   invalid JS aborts the injection.
4. **Build.** After injection the orchestrator runs `npm install` and invokes `pkg` for the
   selected `OS_TARGET` (default `windows`) to produce an executable in the generated app's
   `dist/` folder. Packaging artifacts are local and gitignored; no binaries are distributed
   in this repository. The generated source folder remains runnable with `npm start`.
5. **Run.** The generated app stores data locally in an encrypted JSON database and serves
   the six-page UI from the bundled assets.

Next: [Security](security.md) | [Usage](usage.md) | [Index](Documentation_Index.md)
