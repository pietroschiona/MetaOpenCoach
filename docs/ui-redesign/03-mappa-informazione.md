# 03 · Mappa dell'informazione

## 1. Struttura

```mermaid
flowchart LR
  Rail[Rail: identità + roster] --> R[Roster]
  Rail --> P[Panoramica]
  Rail --> A[Assistente]
  Rail --> S[Impostazioni]
  R --> Sheet[Scheda atleta]
  Sheet --> A
  A --> C[Comandi rapidi]
  S --> S1[Motore AI]
  S --> S2[Account]
  S --> S3[Dati]
  F[Primo avvio] -.riusa.-> S1
```

<!-- Rail = navigazione persistente, sempre visibile; il roster nel rail permette di cambiare atleta da qualsiasi schermata -->

Tre livelli, non di più:

1. **Destinazione** — quattro, sempre nel rail: Roster, Panoramica, Assistente, Impostazioni.
2. **Scheda** — un solo livello sotto una destinazione: la scheda atleta sotto Roster, le tre tab
   sotto Impostazioni. Nessun terzo livello di navigazione.
3. **Pannello** — il form di comando rapido, il modal di conferma. Non è una pagina: non cambia URL.

Regola: se una cosa ha bisogno di un terzo livello, si trasforma in una sezione del foglio, non in
una nuova pagina. Questo è il limite che il progetto attuale supera con modali e pagine sostitutive.

## 2. Nome-link = nome-pagina

| Voce nel rail | Titolo `<h1>` della pagina | `<title>` del documento | Verifica |
|---|---|---|---|
| **Roster** | Roster | `Roster · [APP]` | `04-schermate.md §Roster` |
| **Panoramica** | Panoramica | `Panoramica · [APP]` | `04-schermate.md §Panoramica` |
| **Assistente** | Assistente | `Assistente · [APP]` | `04-schermate.md §Assistente` |
| **Impostazioni** | Impostazioni | `Impostazioni · [APP]` | `04-schermate.md §Impostazioni` |

La scheda atleta è l'unica pagina con un nome che non è nel rail: si raggiunge dal roster e mostra
il nome dell'atleta in `<h1>`, con "Roster" come padre nel breadcrumb testuale (`Roster / Marco R.`).
Il nome nel breadcrumb è lo stesso del rail, quindi il contratto resta rispettato.

Tab di Impostazioni: `Motore AI`, `Account`, `Dati`. Il titolo `<h1>` resta "Impostazioni" in tutte
e tre le tab; la tab attiva è comunicata dalla barra vermiglia e da `aria-selected`, non da un
secondo `h1`. Le sezioni interne usano `h2`.

## 3. Regole di navigazione

| Regola | Motivazione | Prova |
|---|---|---|
| Il rail è presente in tutte le schermate web, anche a 390px (come barra inferiore). | Identità e "sei qui" sempre disponibili | `01 §8` |
| La voce attiva ha barra vermiglia 3px + `aria-current="page"`. | Stato riconoscibile senza colore | `01 §3` |
| Il roster vive nel rail, sotto le destinazioni, con filtro locale. | Cambiare atleta senza perdere la schermata | inventory W25-W28 |
| Il pulsante "indietro" del browser funziona su ogni destinazione. | Le persone arrivano da link profondi | `01 §3` |
| Nessun modal di primo avvio dopo il primo uso: la configurazione mancante diventa un banner con azione. | Un modal bloccante non deve ricomparire | inventory W19 |
| I link interni non aprono nuove schede. | Aspettativa standard | `01 §5` |
| Le tab di Impostazioni aggiornano l'URL (`#motore-ai`, `#account`, `#dati`). | Condivisibile e ricaricabile | — |

Mappa URL → file (implementazione):

| URL | File futuro | Da oggi |
|---|---|---|
| `/` | `panoramica.html` | `dashboard.html` |
| `/roster` | `roster.html` | `clients.html` (parte lista) |
| `/roster/:id` | `scheda-atleta.html` | `clients.html` (parte form) |
| `/assistente` | `assistente.html` | `index.html` |
| `/impostazioni#motore-ai` | `impostazioni.html` | `settings.html` (sezione AI) |
| `/impostazioni#account` | `impostazioni.html` | `settings.html` (sezione auth) |
| `/impostazioni#dati` | `impostazioni.html` | `settings.html` (sezione database) |

`/` diventa la Panoramica, non la chat: la home deve dire cosa trovi (`01 §6`). L'assistente resta a
un clic e diventa anche l'azione principale della Panoramica.

## 4. Responsive

| Larghezza | Rail | Roster nel rail | Foglio | Tabella roster |
|---|---|---|---|---|
| ≥1200 | fisso 232 | visibile, 8 atleti + "Vedi tutti" | 1120 max, gutter 44 | 4 colonne |
| 900–1199 | fisso 200 | visibile, 6 atleti | fluido, gutter 24 | 4 colonne |
| 640–899 | barra superiore, 4 parole | spostato in fondo al foglio | fluido, gutter 24 | 3 colonne (niente emoji) |
| <640 | barra inferiore 4 voci 56px | in cima al Roster | gutter 16 | righe impilate |

A 390px il foglio è una colonna: titolo, azioni, contenuto. Le metriche passano a 2 colonne, la
tabella roster diventa elenco di righe alte 64 con nome sopra e stato sotto.

## 5. Relazioni tra schermate

| Da | Azione | A |
|---|---|---|
| Roster | clic su riga/atleta | Scheda atleta (stesso atleta nel rail) |
| Scheda atleta | "Scrivi all'assistente" | Assistente con atleta già selezionato |
| Panoramica | "Apri il roster" / "Vai all'atleta" | Roster / Scheda atleta |
| Panoramica | "Scrivi all'assistente" | Assistente |
| Assistente | comando rapido | Pannello comando, poi messaggio nel thread |
| Primo avvio | "Salva e apri l'Assistente" | Assistente (o Panoramica se arriva da `/`) |
| Impostazioni · Motore AI | "Prova connessione" | resta, esito inline |
| Qualsiasi schermata | errore di configurazione | banner con link a `#motore-ai` |

## 6. Decisioni e perché

| Decisione | Perché |
|---|---|
| Panoramica a `/` invece della chat | Krug, home page: deve dire cosa trovi e cosa puoi fare. `01 §6` |
| Roster nel rail | Oggi per cambiare atleta si va in chat e si usa un `<select>` (W28). Il dato più usato deve essere raggiungibile da ovunque. |
| Impostazioni in tre tab e non una pagina lunga | Oggi tre `<h2>` di pari peso in 482 righe: account, motore AI, database. Sono tre lavori diversi (`01 §5`). |
| Compilatore a passi numerati | Qui la sequenza è reale: identità → motore → contenuti → export. La numerazione informa, non decora. |
| Nessun menu a scomparsa | Quattro destinazioni: un menu che le nasconde aggiunge un clic senza risparmiare spazio. |
| Il database grezzo resta, ma marcato "diagnostico" | Serve al coach per verificare cosa è stato salvato (W107-W116). Non è una schermata di lavoro. |
