# MetaOpenCoach

**Trasforma il documento di metodo di un professionista in un'app web di coaching local-first.**

MetaOpenCoach e' un generatore metodo-software. Un builder desktop in Python legge un documento
di metodologia (PDF, DOCX, Markdown o TXT), chiede a un provider LLM una configurazione
strutturata e la inietta in un template Node.js/Express. Il risultato e' un'applicazione
standalone e local-first con sei pagine web, database locale cifrato e nessuna dipendenza
obbligatoria dal cloud.

La lingua canonica del repository e' l'inglese; questo file e' lo specchio italiano di
[README.md](README.md). La documentazione tecnica in `docs/` e' in inglese.

![Dashboard di MetaOpenCoach](docs/assets/screenshots/panoramica-1440-dark.png)

## Screenshot

Screenshot reali catturati dal template promosso con Chromium headless e dati demo. L'interfaccia
mostrata e' in italiano. Galleria completa: [docs/gallery.md](docs/gallery.md).

| Roster | Scheda atleta |
|:---:|:---:|
| ![Roster](docs/assets/screenshots/roster-1440-dark.png) | ![Scheda atleta](docs/assets/screenshots/scheda-atleta-1440-dark.png) |
| **Assistente** | **Impostazioni (tema chiaro)** |
| ![Assistente](docs/assets/screenshots/assistente-1440-dark.png) | ![Impostazioni](docs/assets/screenshots/impostazioni-1440-light.png) |
| **Onboarding** | **Dashboard mobile** |
| ![Onboarding](docs/assets/screenshots/onboarding-1440-dark.png) | <img src="docs/assets/screenshots/panoramica-390-dark.png" alt="Dashboard mobile" width="220"> |

## Come funziona

```mermaid
flowchart LR
    A[Documento di metodologia] --> B[Builder Python<br/>generate_config.py]
    B --> C[config_*.py<br/>prompt, domande, etichette]
    C --> D[config_inject.py]
    T[template_core<br/>Node.js + Express] --> D
    D --> E[generated_output/NomeApp<br/>server + 6 pagine + .env]
    E --> F[Web app locale<br/>database JSON cifrato]
```

- **Input:** un documento in `data_input/` o scelto dalla UI del builder (`.pdf`, `.docx`, `.md`, `.txt`).
- **Generazione:** `src_python/generate_config.py` chiama un provider LLM (endpoint compatibili
  OpenAI, Anthropic o Gemini; server locali come LM Studio o Ollama tramite base URL compatibile
  OpenAI) e produce un file `config_*.py`.
- **Iniezione:** `src_python/config_inject.py` copia `template_core/metaopencoach_base/`,
  sostituisce prompt, domande del profilo, comandi rapidi, etichette e segnaposto, e scrive
  `package.json` e `.env` in `generated_output/<NomeApp>/`.
- **Runtime:** l'app generata e' un server Node.js con database JSON locale cifrato; la UI ha
  sei pagine: onboarding, assistente, roster, scheda atleta, panoramica e impostazioni.

## Funzionalita'

- **Builder desktop (`src_python/app_builder_ui.py`):** interfaccia guidata customtkinter che
  avvia l'orchestratore, mostra l'avanzamento e apre la cartella dell'app generata.
- **App web a sei pagine:** onboarding, assistente AI, roster atleti, scheda atleta con check-in
  e grafici, panoramica con indicatori di rischio/aderenza e impostazioni. Tema chiaro e scuro,
  responsive fino a 390 px, font Atkinson Hyperlegible incluso localmente.
- **Dati locali:** atleti, check-in e impostazioni stanno in un database JSON locale cifrato con
  AES-256-GCM; le chiavi derivano da PBKDF2-HMAC-SHA512 (100.000 iterazioni).
- **Privacy:** autenticazione, sessioni revocabili, scritture atomiche, lock di singola istanza
  e redazione PII prima di inviare i prompt al provider AI configurato.
- **Nessuna CDN esterna:** Chart.js, marked e i font sono serviti dall'app stessa.
- **Ricerca nello storico chat:** i messaggi vecchi possono essere ordinati per similarita' con
  embedding del provider configurato (opzionale). I documenti di metodologia vengono letti in
  fase di generazione, non caricati in un archivio documentale a runtime.
- **Qualsiasi provider compatibile OpenAI:** collega un modello locale o un provider cloud; la
  chiave sta nel `.env` dell'app generata, che e' in `.gitignore`.

## Requisiti

- Python 3.10+ (verificato su Python 3.14.4)
- Node.js 18+ e npm (verificato su Node 24.22.3)
- Una chiave API o un server locale compatibile OpenAI solo quando vuoi generare un'app

## Avvio rapido

```bash
git clone https://github.com/pietroschiona/MetaOpenCoach.git
cd MetaOpenCoach
./start_here_linux.sh        # Linux
# start_here_macos.command   # macOS
# start_here_windows.bat     # Windows
```

Il launcher crea `.venv`, installa `requirements.txt` e apre la UI del builder. Avvio manuale:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src_python/app_builder_ui.py
```

1. Scegli la lingua e il documento di metodologia.
2. Configura provider e modello AI.
3. Inserisci il nome dell'app e avvia la build.
4. L'app sorgente generata viene scritta in `generated_output/<NomeApp>/`; l'orchestratore
   esegue poi `npm install` e tenta il packaging con `pkg` per l'`OS_TARGET` scelto (default
   `windows`). Puoi anche eseguire la cartella generata direttamente dal sorgente:

```bash
npm install --omit=dev
npm start
```

In questo repository non sono pubblicati `.exe` o installer precompilati: ogni artefatto di
build viene prodotto in locale sulla tua macchina ed e' escluso da git. Il `package.json`
generato espone un passaggio di packaging opzionale come `npm run build`, ma quello script e'
fisso su Windows x64 (`pkg . --targets node18-win-x64 ... .exe`). Per Linux o macOS usa
l'orchestratore con `OS_TARGET=linux` / `OS_TARGET=macos`, oppure invoca `pkg` con il target
corrispondente.

## Eseguire i test

```bash
.venv/bin/python -m pytest tests -q
.venv/bin/python tools/promote_ui.py --check   # contratto UI + Playwright (serve Chromium)
```

Ultima verifica su Linux, 2026-12-15: `pytest tests` 329 passati, `promote_ui.py --check` exit 0
con 51 test Playwright, `node --check` pulito sui file JS toccati.

## Struttura del repository

| Percorso | Contenuto |
|---|---|
| `src_python/` | UI del builder, orchestratore, generazione e iniezione configurazione |
| `template_core/metaopencoach_base/` | Template Node.js/Express, pagine pubbliche, test |
| `docs/` | Documentazione di architettura, uso, sicurezza, deploy e design |
| `docs/assets/screenshots/` | Screenshot correnti delle sei pagine (scuro/chiaro, 1440/390) |
| `examples/` | Configurazioni generate di esempio e documenti di metodologia |
| `prompts/` | Metaprompt gerarchici usati nella generazione della configurazione |
| `tools/` | Promozione/parita' UI, cattura screenshot e generatori di dati mock |
| `tests/` | Test Python unitari, di contratto ed end-to-end |

## Documentazione

- [Indice della documentazione](docs/Documentation_Index.md)
- [Panoramica](docs/overview.md)
- [Architettura](docs/structure.md)
- [Uso e ciclo di generazione](docs/usage.md)
- [Ciclo di vita](docs/lifecycle.md)
- [Sicurezza e privacy](docs/security.md)
- [Deployment](docs/deployment.md)
- [Contribuire](docs/contributing.md)

## Stato e limiti

- Testato e verificato su Linux. Gli script di avvio Windows e macOS sono inclusi, ma lock di
  processo, taskkill e nomi multi-OS di `pkg` su Windows non sono stati riverificati nell'ultima
  sessione.
- Il builder customtkinter richiede un display grafico; ambienti headless possono eseguire
  orchestratore e test ma non la finestra desktop.
- La generazione live richiede credenziali del provider; nessuna chiave e' inclusa.
- L'app generata e' pensata per uso locale o su rete fidata, non come servizio internet
  multi-tenant esposto.
- Gli screenshot contengono dati demo, non record reali di atleti.

## Licenza e crediti

- Licenza: [AGPL-3.0](LICENSE).
- Font: Atkinson Hyperlegible, SIL Open Font License 1.1.
- Direzione UI ispirata a [wandb/openui](https://github.com/wandb/openui) (Apache-2.0). Nessun
  codice OpenUI e' incluso; la console usa solo HTML, CSS e JavaScript.
