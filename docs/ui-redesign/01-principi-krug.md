# 01 · Principi di Krug applicati al ridisegno

Fonte citata: `Krug-Steve_Don_t_Make_Me_Think_Revisited_-A_Common_Sense_Approach_to_Web_Usability.txt`,
indice di chunk TurboVec. Formato: `file#chunk-N`. Ogni principio diventa una regola concreta e
verificabile, e la violazione che corregge.

---

## 1. Le persone non leggono, scansionano

**Citazione** — `Krug…txt#chunk-12`: *"they will revert to reading—but even then, they're often
alternating between reading and scanning… We're usually on a mission."*

**Violazione oggi** — `index.html:76-95`: quindici bottoni numerati con etichette lunghe, tutti
identici visivamente. Il numero non informa nulla: non è una sequenza. `clients.html:34`: titolo
"Client List" sopra una lista che è già ovvia.

**Regola** — Testo di scansione, non di lettura: ogni riga comincia con la parola che identifica
l'oggetto (nome atleta, nome comando). Niente numeri decorativi sulle azioni parallele. I quindici
comandi diventano tre gruppi di cinque, con etichetta di gruppo (`SESSIONE`, `PROGRAMMA`,
`COMUNICAZIONE`) e righe che si leggono solo per la prima parola.

**Verifica** — In `04-schermate.md §Assistente` i comandi rapidi hanno la prima parola del comando
allineata a sinistra su una griglia; nessun numero.

---

## 2. La gerarchia visiva decide cosa guardo prima

**Citazione** — `Krug…txt#chunk-18`: *"Create effective visual hierarchies … make sure that the
appearance of the things on the page accurately portray the relationships between them."*

**Violazione oggi** — `clients.html:26-42`: toggle laterale, filtri, titolo, ricerca, ordinamento e
lista hanno tutti lo stesso peso; `dashboard.html:25-42` quattro card identiche anche se una è una
metrica di rischio. `style.css` usa ombre e bordi su quasi ogni contenitore.

**Regola** — Un solo livello di rilievo per schermata: titolo in Atkinson Hyperlegible 32/700,
numeri in Atkinson 40/700 tabulare, corpo 16/400. Le sezioni si separano con una regola da 1px, non con una
card. Un solo bottone pieno vermiglio per schermata; tutti gli altri sono testo o contorno. Ombra
solo su strati sovrapposti (modal, dropdown).

**Verifica** — Conteggio in `04-schermate.md`: una occorrenza di `.btn-primary` per schermata,
verificata riga per riga nella tabella "gerarchia".

---

## 3. Il nome del link deve essere il nome della pagina

**Citazione** — `Krug…txt#chunk-35`: *"the page name should appear to be framing the content that
is unique to this page."* E `#chunk-38`: *"it's tempting to think that people will reach them by
starting at the Home page and following the nice, neat paths"* — non succede.

**Violazione oggi** — `clients.html:18-20` e `dashboard.html:15-17`: le destinazioni sono emoji
(`📊`, `💬`, `⚙️`, `👥`) e i titoli delle pagine sono altre parole ("Client Management", "Dashboard
Analytics", "Settings"). Chi arriva da un link o da un preferito non sa dove si trova. Contratto
nome-link/nome-pagina rotto in 4 casi su 4.

**Regola** — Quattro destinazioni, ognuna con una parola che compare identica nel rail e nel titolo:

| Parola nel rail | Titolo della pagina | File futuro |
|---|---|---|
| Roster | Roster | `roster` |
| Panoramica | Panoramica | `panoramica` |
| Assistente | Assistente | `assistente` |
| Impostazioni | Impostazioni | `impostazioni` |

Nessuna emoji come unica etichetta di navigazione. Le emoji restano solo come dato dell'atleta
(`clients.html:59-60`), dove significano qualcosa.

**Verifica** — Tabella ripetuta in `03-mappa-informazione.md §Nome-link = nome-pagina` con la
colonna "esito" e la prova della pagina.

---

## 4. Etichette che dicono la verità

**Citazione** — `Krug…txt#chunk-18`: *"slightly inconsistent, choose in favor of clarity."* Il
principio è più forte nel capitolo sul naming; il chunk diretto sul naming non è emerso dalla
ricerca, quindi la regola si appoggia al criterio di chiarezza.

**Violazione oggi** — `index.html:79-95` contro `index.html:347-361` (le righe si intendono di
`template_core/metaopencoach_base/public/index.html`, come dichiarato in `00 §Le due UI`). La mappa bottone→prompt è
sbagliata. Verifica una per una:

| # | Etichetta del bottone (`index.html:79-95`) | Cosa inietta davvero (`index.html:347-361`) | Esito |
|---|---|---|---|
| 1 | Adaptive Session Builder | sessione adattiva con durata/obiettivo | corrisponde |
| 2 | Session Intensity Randomizer | 3 varianti Light/Standard/Shock | **non corrisponde** (non è casuale) |
| 3 | Progressive Overload Cue | blocco di peaking con taper | **non corrisponde** |
| 4 | Short-Term Peaking Block | sequenza di tentativi del test day | **non corrisponde** |
| 5 | Skill Attempt Sequencer | protocollo prehab & mobility | **non corrisponde** |
| 6 | Prehab & Mobility | flowchart per dolore acuto | **non corrisponde** |
| 7 | Recovery Strategy | mobilità leggera e idratazione post-sessione | corrisponde |
| 8 | Time-Saver Program | versione da 30 minuti | corrisponde |
| 9 | Mind-Body Integration | brief settimanale KPI coach-atleta | **non corrisponde** |
| 10 | Injury Management | checklist A4 della sessione | **non corrisponde** |
| 11 | Variations & Alternatives | libreria di progressioni | corrisponde |
| 12 | Cycle Optimization | script di mental prep | **non corrisponde** |
| 13 | Pre-Event Routine | 7 micro-routine mentali | ambiguo (ambito giusto, oggetto diverso) |
| 14 | Body Comp Strategy | piano alimentare settimanale | corrisponde |
| 15 | Daily Checklist | 8 template di messaggi di accountability | **non corrisponde** |

**Totale: 6 corrispondenti, 1 ambiguo, 8 non corrispondenti.** La stima di piano ("10 su 15") era
prudente: la divergenza reale è 8 certe più 1 ambigua.

**Regola** — La nuova mappa (in `04-schermate.md §Comandi rapidi`) usa per ogni comando il nome
dell'output, non la tecnica: "Sessione adattiva", "Tre varianti di intensità", "Blocco di peaking",
"Sequenza tentativi", "Prehab e mobilità", "Dolore acuto", "Recupero", "Sessione da 30 minuti",
"Brief settimanale", "Checklist sessione", "Progressioni", "Preparazione mentale", "Routine pre-gara",
"Piano alimentare", "Messaggi di accountability". Il prompt iniettato è quello che l'etichetta
promette; i prompt esistenti vengono riassegnati, non riscritti.

**Verifica** — Tabella in `04-schermate.md` con colonne "etichetta nuova", "prompt usato" e
`file:riga` del prompt riusato.

---

## 5. Le convenzioni non si inventano

**Citazione** — `Krug…txt#chunk-34`: *"there's a tendency to think that by the time people get that
far it just doesn't seem that important. (After all, how important can it be? It's not primary. It's
not even secondary.)"* — cioè: gli elementi secondari vengono trascurati e diventano illeggibili.

**Violazione oggi** — `dashboard.html:57-68`: due blocchi "risk alerts" senza intestazione di
sezione, con testi vuoti diversi ("No at-risk client data." / "No data on inactive clients.").
`settings.html:24` e `settings.html:39`: due `<h2>` di pari livello che sono in realtà due pagine
diverse (account e motore AI) più una terza (database) senza titolo coerente.

**Regola** — Stati vuoti con la stessa forma ovunque: cosa manca, perché, un'azione. Un solo
componente `EmptyState` (vedi `02-design-system.md`). I tre blocchi di Impostazioni diventano tre
tab con un solo `<h2>` ciascuna.

**Verifica** — `04-schermate.md` elenca lo stato vuoto di ogni schermata; tutti usano le stesse tre
parti (titolo, motivo, azione).

---

## 6. La home page dice cosa trovo e cosa posso fare

**Citazione** — `Krug…txt#chunk-39`: *"The Home page has to give an overview of what the site has to
offer—both content ("What can I find here?") and features ("What can I do here?")—and how it…"*
E `#chunk-40`: *"the Home page is the waterfront property of the Web."*

**Violazione oggi** — `index.html:48-96`: la schermata iniziale è la chat con un elenco di atleti e
15 bottoni. Non dice cosa fa l'app né da dove cominciare; il primo avvio è un modal
(`index.html:14-46`) che sparisce e non torna.

**Regola** — La Panoramica è la home e risponde in tre blocchi: (1) "Cosa trovi qui" — quattro
numeri con etichetta; (2) "Cosa puoi fare adesso" — tre azioni nominate (apri il roster, scrivi
all'assistente, salva un check-in); (3) "Cosa richiede attenzione" — chi è a rischio, chi non ha
fatto il check-in. Nessun carosello, nessuna frase di benvenuto.

**Verifica** — `04-schermate.md §Panoramica`: ogni blocco ha il contenuto dichiarato; le tre azioni
puntano a destinazioni esistenti.

---

## 7. Gli errori dicono cosa è successo e cosa fare

**Citazione** — Il chunk specifico di Krug sugli errori non è emerso dalla ricerca su TurboVec, quindi
la regola deriva da `#chunk-18` (chiarezza prima di coerenza) e `#chunk-20` (il rumore visivo rende
illeggibile il resto). Dichiarato qui per non attribuire a Krug una citazione non verificata.

**Violazione oggi** — `index.html:423`: alla caduta del WebSocket l'intera pagina viene sostituita da
"Server Disconnected". Un errore non deve cancellare il lavoro. `app_builder_ui.py:980-996` e
`1143-1152`: `messagebox` modali per validazioni di campo che si possono mostrare accanto al campo.

**Regola** — Tre livelli, nessuno modale:

1. **Campo** — sotto il campo, 13px, con la causa e la correzione ("Nome app obbligatorio: serve a
   nominare la cartella di output").
2. **Azione** — banner sopra la sezione, con un bottone "Riprova".
3. **Sistema** — banner in cima al foglio, con lo stato della connessione e l'ora dell'ultimo dato
   buono. La pagina resta usabile; nessun `alert()`, nessuna sostituzione del documento.

**Verifica** — `04-schermate.md` ha una riga "errore" per ognuna delle 12 schermate; nessun
`messagebox` nel nuovo compilatore (`05-compilatore-ctk.md`).

---

## 8. L'identità del sito e il "sei qui" devono stare in ogni pagina

**Citazione** — `Krug…txt#chunk-42`: *"People will teleport into the depths of a site"* — non
arrivano dalla home. E `#chunk-35` sul nome pagina che incornicia il contenuto.

**Violazione oggi** — `index.html:52` è l'unica pagina che mostra il nome dell'app; `clients.html:16`,
`dashboard.html:13` e `settings.html:11` mostrano solo il nome della sezione. Non c'è alcun
indicatore di destinazione attiva: il nav ha quattro colori diversi (`style.css:15-18`) ma nessuno
stato "sei qui".

**Regola** — Rail fisso da 232px con: nome app in cima, sottotitolo "Console del coach", quattro
destinazioni con la voce attiva marcata da barra vermiglia da 3px e testo a pieno inchiostro,
roster sempre visibile sotto. Il trunk test deve passare in 5 secondi: sito, pagina, sezioni,
dove sono, come cerco.

**Verifica** — Il rail compare in tutti i mockup desktop; il test è descritto in
`04-schermate.md §Test del tronco` con le cinque domande e la risposta attesa.

---

## Tabella di tracciabilità principio → schermata

| Principio | Schermate in cui si verifica |
|---|---|
| 1 Scansione | Assistente, Roster, Panoramica |
| 2 Gerarchia | tutte le 12 |
| 3 Nome-link | Roster, Panoramica, Assistente, Impostazioni |
| 4 Etichette vere | Assistente (comandi), Impostazioni (tab) |
| 5 Convenzioni | Roster, Panoramica, Impostazioni |
| 6 Home | Panoramica |
| 7 Errori | tutte le 12, Compilatore |
| 8 Identità e "sei qui" | tutte le 12 |
