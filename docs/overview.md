# Project Overview

MetaOpenCoach is a local-first application generator for professionals who work with a
methodology (for example coaches, trainers and consultants). It turns a methodology document
into a working web application that keeps its data on the local machine.

## What it does

1. Reads a methodology document: PDF, DOCX, Markdown or plain text.
2. Uses an LLM provider to turn the document into a structured configuration: system prompt,
   profile questions, quick commands, labels and suggested metrics.
3. Copies the bundled Node.js/Express template, injects that configuration and writes a
   ready-to-run application under `generated_output/<AppName>/`.

The bundled template is a coaching console with six pages: onboarding, AI assistant, athlete
roster, athlete card (check-ins and charts), dashboard and settings. The generated application
can also be forked and adapted to other domains, but the coaching app is the shipped example.

## What you get

- A desktop builder (`src_python/app_builder_ui.py`) for non-technical users.
- A generated Node.js server with a local JSON database encrypted at rest.
- A browser UI with dark/light themes, responsive layouts and bundled assets (no CDN).
- An optional single-file executable you can build locally with `pkg`. No prebuilt binaries
  are distributed in this repository.

## Repository map

| Path | Purpose |
|---|---|
| `src_python/` | Builder UI, orchestrator, configuration generation and injection |
| `template_core/metaopencoach_base/` | Base web app: server, UI, local tests |
| `docs/` | Technical documentation, design records and screenshots |
| `examples/` | Example generated configs and methodology documents |
| `prompts/` | Hierarchical metaprompts used to build the configuration |
| `tools/` | UI promotion, screenshot capture, mock data and contract tools |
| `tests/` | Python unit, contract, generation and end-to-end tests |

## Scope and limits

- The project targets single-user or small trusted deployments. It is not a multi-tenant
  hosted service.
- PDF/DOCX documents are read during generation; the running app does not ingest arbitrary
  documents.
- The assistant needs an external LLM endpoint (local or cloud) to answer; the rest of the app
  works without it.
- See [Status and limitations](../README.md#status-and-limitations) for what was verified.

Next: [Architecture](structure.md) | [Usage](usage.md) | [Index](Documentation_Index.md)
