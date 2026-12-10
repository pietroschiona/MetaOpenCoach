# 06 · Piano di implementazione

Questo documento non modifica codice. Fissa l'ordine dei lavori, i rischi e i criteri con cui si
dirà che il ridisegno è finito.

## 0. Perimetro

| Dentro | Fuori |
|---|---|
| `template_core/metaopencoach_base/public/*` (HTML, CSS, JS di presentazione) | Logica server (`server.js`), auth di rete, API |
| `src_python/app_builder_ui.py` (costruzione widget) | `config_inject.py`, `generate_config.py`, `orchestrator.py` |
| Nuovi file CSS/JS solo dove servono a realizzare il sistema | Nuove dipendenze, nuovi framework, build step |

Nessun elemento dell'inventario viene rimosso. Se un elemento non è collocabile senza rompere un
flusso, il lavoro si ferma e si riporta.

## 1. Fasi

Ogni fase si chiude con una verifica eseguibile. Nessuna fase inizia prima che la precedente sia
verde.

### F0 · Fondamenta (2-3 ore)

1. `tokens.css` → sostituire il blocco `:root` di `style.css:2-27`, aggiungere il blocco chiaro,
   mantenere `body.light-mode` come alias.
2. Caricare Atkinson Hyperlegible come `@font-face` da file locali (`public/fonts/`), con
   `font-display: swap` e fallback di sistema.
3. Creare `chrome.css`: rail, page header, section, table, badge, button, field, tabs, empty state,
   banner, toast. Nessuna pagina usa più stili inline per questi elementi.
4. Creare `rail.js`: render del rail da un array di destinazioni, evidenziazione della voce attiva,
   lista atleti dal roster, filtro locale.

**Verifica F0:** aprire una pagina qualsiasi con il solo rail e verificare trunk test 5/5; nessuna
regola CSS con colore letterale fuori da `tokens.css` (`Select-String -Pattern '#[0-9A-Fa-f]{6}'`
sui file nuovi).

### F1 · Assistente (4-6 ore)

`index.html` → `assistente.html`. Riusare il markup del thread e `marked`; eliminare il modal,
sostituito da redirect a `#motore-ai` se il motore non è configurato. Pannello comandi con form per i
14 campi dichiarati in `04 §Comandi rapidi`. Riscrivere la mappa `bindPrompt` sulle etichette vere.

**Verifica F1:** per ognuno dei 15 comandi, aprire il pannello, compilare i campi, inviare, e
controllare che il testo nel thread contenga il contenuto del prompt indicato (nessun `[DURATION]`
letterale). Stato vuoto, errore modello, errore server e disconnessione provati con DevTools
(offline + risposta 500 forzata).

### F2 · Roster e scheda atleta (6-8 ore)

`clients.html` → `roster.html` + `scheda-atleta.html`. Mantenere il JS di caricamento dati e il
`localStorage`; cambiare solo la resa. La scheda atleta incorpora il check-in e gli insight già
esistenti.

**Verifica F2:** 12 atleti di prova; griglia/lista/recenti devono mostrare gli stessi 12 in ordini
diversi; il filtro restituisce lo stesso insieme in tutte le viste; un atleta senza dati mostra lo
stato vuoto; un check-in salva e i grafici si aggiornano senza ricaricare.

### F3 · Panoramica (3-4 ore)

`dashboard.html` → `panoramica.html`, spostata a `/`. Quattro metriche, due grafici, due elenchi,
tre azioni. Riusare il calcolo esistente; rimuovere il plugin "no data" in favore dello stato vuoto
del `ChartFrame`.

**Verifica F3:** con 0 atleti, con 12 atleti e con dati parziali; i numeri devono coincidere con
quelli del file `database.json` usato dai test (calcolo indipendente, non confronto con se stesso).

### F4 · Impostazioni (4-5 ore)

`settings.html` → `impostazioni.html` con tre tab ancorate. La form del motore AI diventa il
componente condiviso con il primo avvio (`motore-ai.js`), non una copia. Il visualizzatore database
resta, marcato diagnostico.

**Verifica F4:** stessa form nei due punti (un solo file sorgente); cambio tab aggiorna l'hash e il
refresh riapre la tab giusta; test connessione mostra i tre esiti (ok, 401, timeout).

### F5 · Compilatore (8-10 ore)

`app_builder_ui.py`: introdurre `Section`, `Field`, `StepRail`, `QueueRow`, `PreviewTree`; spostare
la costruzione in quattro metodi `_build_step_1..4`; sostituire i `messagebox`; aggiungere stato per
job e barra di avanzamento.

**Verifica F5:** avvio a finestra 1280×800 e 1120×720; i 4 passi si raggiungono da tastiera; i 7
moduli si modificano e il contenuto sopravvive al cambio passo; una coda di 3 job produce 3 cartelle
e la barra arriva a 3/3; interruzione al job 2 lascia il job 1 completo e la coda intatta.

### F6 · Chiusura (2 ore)

Rimuovere gli stili e i selettori non più usati; aggiornare `print.css` per il nuovo foglio;
verificare che nessun file contenga più `alert()` o sostituzioni di `document.body.innerHTML` per
errori.

## 2. Ordine e dipendenze

```mermaid
flowchart LR
  F0[F0 Fondamenta] --> F1[F1 Assistente]
  F0 --> F2[F2 Roster]
  F2 --> F3[F3 Panoramica]
  F1 --> F4[F4 Impostazioni]
  F0 --> F5[F5 Compilatore]
  F1 --> F6[F6 Chiusura]
  F2 --> F6
  F3 --> F6
  F4 --> F6
  F5 --> F6
```

F1 e F2 possono procedere in parallelo solo se nessuno tocca `tokens.css` e `chrome.css`; chi li
tocca aspetta F0 chiusa. F3 dipende da F2 per le liste "da richiamare" e "check-in mancanti".

## 3. Rischi

| Rischio | Impatto | Mitigazione |
|---|---|---|
| Atkinson assente sulla macchina | Testo su fallback, layout diverso | `@font-face` locale + `font-display: swap`; i due woff2 pesano ~34 KB in totale. Il sistema resta leggibile anche senza |
| `.fig` sperimentale di FigCraft | I sorgenti dei mockup non si riaprono | **Verificato in questo lavoro:** un file `.fig` con frame e testo è stato esportato e riaperto senza perdite. In ogni caso la fonte di verità è `tokens.css` + `04-schermate.md` + i PNG |
| `[APP_NAME]` è un segnaposto sostituito dal generatore | Mockup con nome sbagliato | I mockup usano "MetaOpenCoach" e la nota che il nome è sostituito in fase di build |
| Il JS attuale scrive `document.body.innerHTML` (index:423) | Il nuovo stato di errore richiede di non farlo | F1 include la sostituzione; test offline obbligatorio |
| Auth token in `localStorage` | Cambiare le pagine può rompere l'ordine di caricamento | `auth.js` resta invariato; le nuove pagine caricano `auth.js` prima di `rail.js` come oggi in `index.html:11` |
| Porting scheda atleta | Il form dinamico dipende da `profileQuestions` iniettato | Non riscrivere la generazione dei campi; cambiare solo contenitore e classi |
| 15 comandi con prompt mischiati | Un comando può inviare il prompt sbagliato | La tabella in `04 §Comandi rapidi` è la specifica: ogni etichetta ha la riga del prompt riusato |
| Tema chiaro | I colori chiari non sono mai stati progettati | Tutti i token chiari hanno contrasto calcolato in `02 §1.2`; il tema chiaro è opzionale ma completo |

## 4. Criteri di accettazione

Il lavoro è finito quando tutte queste righe sono vere e dimostrabili con un comando o uno
screenshot.

| # | Criterio | Come si verifica |
|---|---|---|
| A1 | 164 elementi dell'inventario collocati, 0 orfani, 0 duplicati | `pytest tests/ui_contract -q` (§5.1) |
| A2 | Ogni schermata ha i quattro stati dichiarati | matrice §5.2 compilata con screenshot |
| A3 | Ogni coppia testo/sfondo dei due temi ≥ 4.5:1 (grafica ≥ 3:1) | script di contrasto (§5.3) |
| A4 | Nome-link = nome-pagina per 4 destinazioni | tabella `03 §2`, ispezione `<h1>` e `<title>` |
| A5 | Un solo bottone `.btn-primary` per schermata | `Select-String -Pattern "btn-primary" -Path *.html` → 1 per file |
| A6 | Nessun `alert()`, nessun `messagebox`, nessuna sostituzione di `document.body` | `Select-String -Pattern "alert\(|messagebox|body\.innerHTML"` |
| A7 | Percorso da tastiera completo su tutte le 12 schermate | §5.4 |
| A8 | Contrasto e bersagli 44px su mobile 390 | §5.5 |
| A9 | Compilatore senza perdita di funzioni | F5 con coda di 3 job |
| A10 | Nessuna dipendenza nuova | `package.json` invariato; nessun import aggiunto |

## 5. Verifica

### 5.1 Conteggio inventario e copertura

```powershell
python -m pytest tests/ui_contract -q
```

Il test non conta solo gli ID: estrae i controlli dal codice (`button`, `input`, `select`,
`textarea`, `canvas`, `h*.section-title`, `span#metric-*`, `ul#insights-*`, i widget CTk e i
`messagebox.show*` del compilatore, più i controlli del modal iniettato da `auth.js`) e pretende che
ognuno cada dentro una citazione `file:riga` dell'inventario. Verifica inoltre che la tabella dei
conteggi sommi quanto le righe e che ogni file citato esista.

Atteso: `3 passed`.

### 5.2 Matrice degli stati

Per ognuna delle 12 schermate: vuoto, caricamento, errore, percorso da tastiera. Una tabella
compilata a mano con la data della prova e il metodo (dati svuotati / rete spenta / risposta 500
forzata). Nessuna casella vuota.

### 5.3 Contrasto

Lo script usato per produrre `02 §1.2` è riproducibile: per ogni coppia
`(token_testo, token_fondo)` calcola la luminanza relativa WCAG e il rapporto. Le coppie sono quelle
della tabella. Atteso: nessun valore < 4.5 per il testo, nessun valore < 3 per grafica e bordi.
Unica eccezione dichiarata: `--line` come separatore decorativo.

### 5.4 Tastiera

Per ogni schermata: raggiungere tutti i controlli con `Tab`, attivare con `Invio`, chiudere con
`Esc`. Registrare l'ordine reale e confrontarlo con quello dichiarato in `04-schermate.md`. Un
controllo non raggiungibile è un difetto bloccante.

### 5.5 Mobile

Viewport 390×844: nessun overflow orizzontale (`document.documentElement.scrollWidth <= 390`), zoom
200% senza perdita di contenuto, bersagli ≥44px misurati nel DOM. Barra inferiore a 4 voci.

## 6. Stima e sequenza consigliata

| Fase | Ore | Dipende da |
|---|---|---|
| F0 | 2-3 | — |
| F1 | 4-6 | F0 |
| F2 | 6-8 | F0 |
| F3 | 3-4 | F2 |
| F4 | 4-5 | F1 (form condivisa) |
| F5 | 8-10 | F0 |
| F6 | 2 | tutte |
| **Totale** | **29-38** | |

Tre cicli brevi invece di uno lungo: F0+F5 (fondamenta e compilatore, indipendenti dal web),
F1+F2 (le due schermate più usate), F3+F4+F6 (orientamento, impostazioni, pulizia). Ogni ciclo
produce gli artefatti di verifica di §5 prima di chiudersi.

## 7. Documenti e file prodotti

| File | Ruolo |
|---|---|
| `00-inventario-elementi.md` | Prova che nulla si perde |
| `01-principi-krug.md` | Perché ogni regola esiste |
| `02-design-system.md` | Token, tipografia, stati, accessibilità |
| `tokens.css` | Implementazione dei token |
| `src_python/assets/theme-ctk.json` | Gli stessi token per CustomTkinter |
| `03-mappa-informazione.md` | IA, URL, responsive |
| `04-schermate.md` | Wireframe, tracciamento, stati, tastiera |
| `05-compilatore-ctk.md` | Traduzione in widget |
| `06-piano-implementazione.md` | Questo file |
| `mockups/*.png` | Riferimento visivo |

I mockup non sono la fonte di verità: se un PNG e un documento divergono, vince il documento.
