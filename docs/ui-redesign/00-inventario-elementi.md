# 00 · Inventario degli elementi esistenti

Scopo: nessun controllo, grafico, campo, modalità o flusso delle due UI va perso nel ridisegno.
Questo file elenca ogni elemento rintracciabile nel codice di oggi, la prova (`file:riga`), il suo
scopo e dove finisce nella nuova interfaccia.

Le due UI:

- **Web app generata** — `template_core/metaopencoach_base/public/*` (4 pagine + `auth.js`).
- **Compilatore** — `src_python/app_builder_ui.py` (CustomTkinter).

Legenda dei verdetti:

| Verdetto | Significato |
|---|---|
| `tieni` | Stesso controllo, stessa funzione, nuova veste. |
| `rinomina` | Stesso controllo, etichetta riscritta perché mentiva o era incomprensibile. |
| `fondi` | Due o più controlli diventano uno solo (es. due form motore AI identiche). |
| `sposta` | Stesso controllo, cambia schermata o regione. |
| `ricostruisci` | La funzione resta, il meccanismo cambia (es. segnaposto testuali → campi di form). |

Collocazioni:

| Sigla | Schermata nuova |
|---|---|
| N0 | Chrome condiviso (rail, bottoni, badge, feedback) — foglio componenti |
| N1 | Primo avvio · Motore AI |
| N2 | Assistente |
| N3 | Roster |
| N4 | Scheda atleta |
| N5 | Panoramica |
| N6 | Impostazioni · Motore AI |
| N7 | Impostazioni · Account |
| N8 | Impostazioni · Dati |
| N9 | Compilatore · Passo 1 Identità |
| N10 | Compilatore · Passo 2 Motore |
| N11 | Compilatore · Passo 3 Contenuti |
| N12 | Compilatore · Passo 4 Export |

---

## A. Web app generata

### A1. Chrome condiviso e autenticazione

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W01 | `<h1>[APP_NAME]</h1>` nel pannello sinistro | `index.html:52` | Identità del sito dentro la chat | rinomina | N0 (identità del rail: nome + "Console del coach") |
| W02 | Nav `📊` → dashboard (green) | `clients.html:18`, `index.html:55`, `settings.html:13` | Raggiungere la panoramica | ricostruisci | N0 ("Panoramica" nel rail) |
| W03 | Nav `💬` → chat (blue) | `clients.html:19`, `index.html:56`, `dashboard.html:16`, `settings.html:15` | Raggiungere l'assistente | ricostruisci | N0 ("Assistente" nel rail) |
| W04 | Nav `⚙️` → settings (gray) | `clients.html:20`, `index.html:57`, `dashboard.html:17`, `settings.html:14` | Raggiungere le impostazioni | ricostruisci | N0 ("Impostazioni" nel rail) |
| W05 | Nav `👥` → clients (red) | `dashboard.html:15` | Raggiungere il roster | ricostruisci | N0 ("Roster" nel rail) |
| W06 | Titolo pagina come `<h1>` e `<title>` del documento | `index.html:7`, `index.html:52`, `clients.html:7`, `clients.html:16`, `dashboard.html:6`, `dashboard.html:13`, `settings.html:6`, `settings.html:11` | Orientamento: dove sono | rinomina | N0 (titolo pagina = parola del rail) |
| W07 | Toggle schermo intero `⛶` | `clients.html:21`, `settings.html:18`, `dashboard.html:18`, `index.html:58` | Vista a tutto schermo | sposta | N7 ("Schermo intero" in Account) |
| W08 | Auth gate: `.auth-gated` → `.auth-visible` | `auth.js:33-37` | Non mostrare dati prima del login | tieni | N7 (meccanismo invariato) |
| W09 | Modal registrazione primo avvio | `auth.js:48-50` | Creare l'account locale iniziale | fondi | N1 (stessa form del Motore AI, passo account) |
| W10 | Modal login: campo utente, campo password, "ricordami", bottone di invio | `auth.js:63-90` | Rientrare in un'istanza esistente | tieni | N7 (blocco Account) |
| W11 | Logout (`logoutUser`) | `auth.js:147-154` | Chiudere la sessione | tieni | N7 |
| W12 | Override `fetch` con Bearer token | `auth.js:3-31` | Autorizzare le chiamate API | tieni | N0 (comportamento, nessuna UI) |
| W13 | Toast container | `clients.html:349-365` | Feedback non bloccante | tieni | N0 (componente Toast) |
| W14 | Feedback inline `.feedback.visible` | `clients.html:338-347`, `settings.html:73` | Esito di un salvataggio | tieni | N0 (componente Inline feedback) |
| W15 | Tema chiaro `body.light-mode` | `style.css:30` | Alternativa ai token scuri | tieni | N7 (preferenza "Tema") |
| W16 | Toggle tema `🌙` | `settings.html:17` | Cambiare tema | sposta | N7 (segmented Chiaro/Scuro) |
| W17 | Foglio di stile stampa | `index.html:10` | Programma stampabile | tieni | N2 (azione Stampa del messaggio) |
| W18 | Renderer Markdown (`marked`) | `index.html:6`, `clients.html:1174-1180` | Formattare le risposte AI | tieni | N2 |

### A2. Assistente (`index.html`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W19 | Modal configurazione motore AI al primo avvio | `index.html:14-46` | Rendere l'app usabile subito | fondi | N1 |
| W20 | Provider AI (5 voci: Google, LM Studio, OpenAI, Ollama, Custom) | `index.html:21-27` | Scegliere il motore | fondi | N1 (8 voci, allineate a N6) |
| W21 | API Key | `index.html:30-33` | Autenticare il provider cloud | tieni | N1 |
| W22 | API Base URL | `index.html:35-37` | Puntare a un endpoint locale | tieni | N1 |
| W23 | Model ID | `index.html:39-41` | Scegliere il modello | tieni | N1 |
| W24 | "Save & Start" + feedback | `index.html:42-44` | Chiudere il primo avvio | rinomina | N1 ("Salva e apri l'Assistente") |
| W25 | Etichetta "Select Athlete" | `index.html:63` | Scegliere l'atleta della chat | ricostruisci | N2 (roster nel rail, sempre visibile) |
| W26 | Ricerca atleta | `index.html:65` | Trovare un atleta nella lista | sposta | N2 (filtro nel blocco roster del rail) |
| W27 | Ordinamento atleta (4 voci) | `index.html:66-71` | Ordinare la lista | sposta | N3 (un solo ordinamento per tutto il roster) |
| W28 | `<select id="user-select">` | `index.html:73` | Cambiare atleta attivo | ricostruisci | N2 (lista cliccabile nel rail) |
| W29 | Comandi rapidi: 15 bottoni numerati | `index.html:79-95` | Prompt pronti per il coach | rinomina | N2 (griglia "Comandi rapidi", etichette vere) |
| W30 | Prompt con segnaposto `[DURATION_min]`, `[GOAL…]` | `index.html:347` | Parametrizzare il comando | ricostruisci | N2 (form durata / obiettivo / data) |
| W31 | Mappa comando→prompt (`bindPrompt`) | `index.html:341-361` | Collegare bottone e prompt | ricostruisci | N2 (mappa corretta, vedi 01 §4) |
| W32 | Avviso "Quick command not yet configured" in console | `index.html:365-370` | Fallback per bottoni orfani | tieni | N2 (messaggio inline, non console) |
| W33 | Chat box cronologia | `index.html:110` | Leggere la conversazione | tieni | N2 |
| W34 | Indicatore di caricamento | `index.html:111` | Sapere che il modello sta rispondendo | tieni | N2 (stato "sto scrivendo") |
| W35 | Form messaggio | `index.html:116` | Inviare un prompt | tieni | N2 |
| W36 | Textarea che cresce fino a 180px | `index.html:460-474` | Scrivere prompt lunghi | tieni | N2 |
| W37 | Bottone invio | `index.html:119` | Inviare | tieni | N2 |
| W38 | Copia risposta | `index.html:247` | Riusare il testo | tieni | N2 |
| W39 | Stampa risposta + nome atleta nell'intestazione | `index.html:248`, `index.html:209-225` | Stampare il programma | tieni | N2 |
| W40 | Cronologia chat per atleta | `index.html:373-376` | Ritrovare la conversazione di quell'atleta | tieni | N2 |
| W41 | WebSocket di live reload | `index.html:422` | Ricaricare dopo modifiche | tieni | N0 (comportamento) |
| W42 | Pagina sostituita da "Server Disconnected" | `index.html:423` | Segnalare la caduta del server | ricostruisci | N0 (banner inline, la pagina resta) |
| W43 | Placeholder "Ask [APP_NAME] to create a program..." | `index.html:117` | Insegnare cosa scrivere | rinomina | N2 (segnaposto che cita l'atleta attivo) |

### A3. Roster (`clients.html`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W44 | Toggle `≡` del pannello lista | `clients.html:27` | Liberare spazio | sposta | N3 (il rail è fisso; il roster nello schermo ha una sola colonna) |
| W45 | Filtri vista Grid / List / Recent | `clients.html:29-31` | Cambiare rappresentazione | tieni | N3 (segmented "Griglia / Lista / Recenti") |
| W46 | Titolo "Client List" | `clients.html:34` | Orientamento | rinomina | N3 ("Roster" — stessa parola del rail) |
| W47 | Ricerca cliente | `clients.html:36` | Trovare un atleta | tieni | N3 |
| W48 | Ordinamento (A-Z, Z-A, recente, meno recente) | `clients.html:37-42` | Ordinare | tieni | N3 |
| W49 | Lista clienti | `clients.html:44` | Elenco | tieni | N3 |
| W50 | "+ Add New Client" | `clients.html:45-46` | Creare un atleta | rinomina | N3 ("Nuovo atleta", unico bottone pieno) |
| W51 | Card cliente: emoji | `clients.html:794-797` | Riconoscimento rapido | tieni | N3 |
| W52 | Card cliente: nome | `clients.html:803-804` | Identificare | tieni | N3 |
| W53 | Card cliente: badge rischio | `clients.html:805-812` | Vedere chi è a rischio | tieni | N3 (badge con testo, non solo colore) |
| W54 | Indicatore check-in mancante | `clients.html:818-821` | Vedere chi non ha aggiornato | rinomina | N3 ("Check-in mancante" testuale) |
| W55 | Stato "No client found." | `clients.html:786` | Vuoto dopo filtro | rinomina | N3 (stato vuoto con azione "Azzera filtro") |

### A4. Scheda atleta (`clients.html`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W56 | Intestazione form + id nascosto | `clients.html:50-52` | Sapere se creo o modifico | rinomina | N4 (titolo "Scheda atleta" + nome in H1) |
| W57 | Nome completo | `clients.html:55-56` | Anagrafica | tieni | N4 |
| W58 | Emoji atleta | `clients.html:59-60` | Riconoscimento | tieni | N4 |
| W59 | Campi profilo dinamici per sezione (Goals, Biometric, Health, …) | `clients.html:64-65`, `clients.html:223-260` | Raccolta dati tecnica | tieni | N4 (sezioni come gruppi con regole da 1px) |
| W60 | Titolo "INDIVIDUAL ANALYTICS DASHBOARD" | `clients.html:71` | Separare profilo e numeri | rinomina | N4 ("Andamento") |
| W61 | Metrica peso | `clients.html:75-77` | Progresso primario | tieni | N4 |
| W62 | Metrica grasso corporeo perso | `clients.html:78-80` | Composizione corporea | tieni | N4 |
| W63 | Metrica aderenza corrente | `clients.html:81-83` | Rispetto del piano | tieni | N4 |
| W64 | Metrica sonno medio settimana | `clients.html:84-86` | Recupero | tieni | N4 |
| W65 | Metrica stress medio settimana | `clients.html:87-89` | Recupero | tieni | N4 |
| W66 | "Integrated Multi-Parametric Analysis": grafico multi-parametrico (composito) | `clients.html:96-100` | Trend nel tempo | tieni | N4 |
| W67 | Grafico composizione corporea | `clients.html:113-115` | Trend peso/grasso | tieni | N4 |
| W68 | Grafico correlazioni comportamentali | `clients.html:107-115` | Mettere in relazione sonno/stress/aderenza | tieni | N4 |
| W69 | Placeholder "No data yet. Add your first Weekly Check-in" | `clients.html:543-551` | Stato vuoto grafici | rinomina | N4 (stato vuoto unico con CTA al check-in) |
| W70 | Insight: Strengths | `clients.html:121-124` | Cosa funziona | rinomina | N4 ("Punti di forza") |
| W71 | Insight: Areas of Attention | `clients.html:125-128` | Cosa peggiora | rinomina | N4 ("Da tenere d'occhio") |
| W72 | Insight: Next Objectives | `clients.html:129-132` | Cosa proporre | rinomina | N4 ("Prossimo passo") |
| W73 | Check-in: peso attuale (kg) | `clients.html:148-152` | Dato settimanale | tieni | N4 |
| W74 | Check-in: grasso corporeo (%) | `clients.html:153-157` | Dato settimanale | tieni | N4 |
| W75 | Check-in: stress (1-10) | `clients.html:158-162` | Dato settimanale | tieni | N4 |
| W76 | Check-in: ore di sonno | `clients.html:163-167` | Dato settimanale | tieni | N4 |
| W77 | Check-in: allenamenti completati | `clients.html:168-172` | Aderenza | tieni | N4 |
| W78 | Check-in: allenamenti previsti (default 4) | `clients.html:173-177` | Aderenza | tieni | N4 |
| W79 | Check-in: RPE medio | `clients.html:178-182` | Intensità percepita | tieni | N4 |
| W80 | "Update Weekly Data" + feedback | `clients.html:188-190` | Salvare il check-in | rinomina | N4 ("Salva check-in") |
| W81 | "Delete Client" + avviso irreversibile | `clients.html:196-199` | Rimuovere un atleta | tieni | N4 (zona distruttiva in fondo, con conferma scritta) |
| W82 | "Save Profile" | `clients.html:204` | Salvare l'anagrafica | tieni | N4 (bottone pieno della schermata) |
| W83 | Feedback profilo | `clients.html:205` | Esito salvataggio | tieni | N0 |

### A5. Panoramica (`dashboard.html`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W84 | Banner errore dashboard | `dashboard.html:23` | Dire che i dati non sono caricabili | tieni | N5 (inline, in cima al foglio) |
| W85 | Metrica Total Clients | `dashboard.html:26-29` | Dimensione del roster | rinomina | N5 ("Atleti in roster") |
| W86 | Metrica Active Clients | `dashboard.html:30-33` | Quanti sono attivi | rinomina | N5 ("Attivi") |
| W87 | Metrica Average Adherence | `dashboard.html:34-37` | Salute media del roster | rinomina | N5 ("Aderenza media") |
| W88 | Metrica Risk Rate | `dashboard.html:38-41` | Quota a rischio | rinomina | N5 ("A rischio") |
| W89 | Grafico "Overall Adherence Trend (26 weeks)" | `dashboard.html:46-49` | Trend | tieni | N5 |
| W90 | Grafico "Client Risk Distribution" | `dashboard.html:50-53` | Composizione del rischio | tieni | N5 |
| W91 | "Clients with High Churn Risk" + griglia alert | `dashboard.html:57-61` | Agire prima della perdita | rinomina | N5 ("Da richiamare") |
| W92 | "Clients with Missing Weekly Check-in" + griglia | `dashboard.html:62-68` | Recuperare i dati mancanti | rinomina | N5 ("Check-in mancanti") |
| W93 | Fallback `N/D` + messaggi "Data not available" | `dashboard.html:193-199` | Errore dati | tieni | N5 |
| W94 | Plugin "no data" sui grafici | `dashboard.html:75-...` | Evitare grafici vuoti muti | tieni | N5 |

### A6. Impostazioni (`settings.html`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| W95 | Titolo "Auth Settings (Local Level)" | `settings.html:24` | Separare account locale | rinomina | N7 ("Account") |
| W96 | Form nuovo utente locale: username | `settings.html:28-29` | Creare un accesso | tieni | N7 |
| W97 | Password | `settings.html:31-33` | Proteggere l'accesso | tieni | N7 |
| W98 | "Create Account" + feedback | `settings.html:35-36` | Creare | tieni | N7 |
| W99 | Provider AI (8 voci, incl. Anthropic/DeepSeek/Qwen) | `settings.html:43-53` | Motore | tieni | N6 (unica fonte) |
| W100 | API Base URL | `settings.html:56-57` | Endpoint | tieni | N6 |
| W101 | Model ID | `settings.html:60-61` | Modello | tieni | N6 |
| W102 | API Key | `settings.html:64-66` | Autenticazione | tieni | N6 |
| W103 | "Save Configuration" | `settings.html:69` | Salvare | rinomina | N6 ("Salva motore") |
| W104 | "Test Connection" | `settings.html:70` | Verificare prima di usare | tieni | N6 |
| W105 | Autofill preset provider | `settings.html:364-370` | Evitare errori di URL | tieni | N6 |
| W106 | Caricamento config esistente | `settings.html:348-362` | Mostrare lo stato attuale | tieni | N6 |
| W107 | "Database Viewer (database.json)" + descrizione | `settings.html:76-77` | Diagnostica | rinomina | N8 (marcato "strumento diagnostico") |
| W108 | DB: ordinamento (5 voci) | `settings.html:81-88` | Ordinare i dati grezzi | tieni | N8 |
| W109 | DB: ricerca cliente | `settings.html:91-93` | Filtrare | tieni | N8 |
| W110 | DB: "Deselect All" | `settings.html:94` | Azzerare i filtri | tieni | N8 |
| W111 | DB: checklist clienti | `settings.html:96-98` | Selezionare più atleti | tieni | N8 |
| W112 | DB: contenuto (tabella/JSON) | `settings.html:102-104` | Leggere i dati | tieni | N8 |
| W113 | DB: "Copy Filtered Data (JSON)" | `settings.html:107` | Incollare altrove | tieni | N8 |
| W114 | DB: "Print Current View" | `settings.html:108` | Archiviare | tieni | N8 |
| W115 | DB: stato "No users in database." | `settings.html:239` | Vuoto | tieni | N8 |
| W116 | DB: errore caricamento | `settings.html:243` | Errore | tieni | N8 |
| W117 | "Secure Logout" | `settings.html:114` | Uscire | tieni | N7 |
| W118 | "Register New User (Admin)" | `settings.html:115` | Aggiungere accessi | fondi | N7 (racchiuso nel blocco Account) |
| W119 | Divider a 2px tra config AI e azioni globali | `settings.html:113` | Separazione visiva | ricostruisci | N6/N7/N8 (tab separate) |
| W120 | "Current Profile (Radar)": grafico radar del profilo | `clients.html:101-104` | Profilo su più assi in un colpo d'occhio | tieni | N4 |
| W121 | Metrica "Goal Progress" `%` | `clients.html:90-93` | Avanzamento verso l'obiettivo | tieni | N4 |
| W122 | Intestazione "DYNAMIC DATA UPDATE SECTION" (`h3.section-title`) | `clients.html:139` | Separare andamento e inserimento dati | rinomina | N4 ("Aggiorna i dati") |

---

## B. Compilatore (`src_python/app_builder_ui.py`)

| ID | Elemento oggi | Prova | Scopo | Verdetto | Nuova |
|---|---|---|---|---|---|
| C01 | Selettore lingua `🌐 EN/IT` | `app_builder_ui.py:519-533` | Localizzare l'interfaccia | sposta | N12 (barra comandi in alto a destra, sempre visibile) |
| C02 | Titolo "App Batch Generator" | `app_builder_ui.py:544-550` | Orientamento | rinomina | N9 ("Compilatore" nel rail del compilatore) |
| C03 | Card "App Name (Override)" + entry | `app_builder_ui.py:551-568` | Nome cartella app | tieni | N9 |
| C04 | Descrizione obbligatorietà nome app | `app_builder_ui.py:558-568` | Prevenire l'errore | tieni | N9 |
| C05 | Card "Sport & Identity": sport | `app_builder_ui.py:569-578` | Dominio dell'app | tieni | N9 |
| C06 | Combo lingua contenuti (Italiano/English/Español/Français/Deutsch) | `app_builder_ui.py:579-588` | Lingua dell'app generata | tieni | N9 |
| C07 | "Load Reference Document" + label file | `app_builder_ui.py:590-601` | Base RAG | tieni | N9 |
| C08 | Dialog di selezione file (pdf/docx/md/txt) | `app_builder_ui.py:993-1008` | Caricare il documento | tieni | N9 |
| C09 | Card "AI Engine": provider | `app_builder_ui.py:603-626` | Motore per la generazione | tieni | N10 |
| C10 | Combo modello (9 voci + manuale) | `app_builder_ui.py:633-645` | Modello | tieni | N10 |
| C11 | API Key (mascherata) | `app_builder_ui.py:645-653` | Autenticazione | tieni | N10 |
| C12 | Label "Advanced Options" | `app_builder_ui.py:654-660` | Raggruppare | tieni | N10 |
| C13 | Temperatura + tooltip | `app_builder_ui.py:660-674` | Creatività | tieni | N10 |
| C14 | Card moduli generativi ×7 (Personality, Onboarding, Client Profile, RAG Context, Button Logic, Variables, Metrics) | `app_builder_ui.py:460-500`, `app_builder_ui.py:677-694` | Contenuti iniettati | tieni | N11 (un solo pannello con indice dei moduli) |
| C15 | Selettore Artificiale/Manuale per modulo | `app_builder_ui.py:468-480` | Scegliere come generare | rinomina | N11 ("Genera con AI" / "Scrivo io") |
| C16 | Textbox del modulo in modalità manuale | `app_builder_ui.py:481-495` | Scrivere il contenuto | tieni | N11 |
| C17 | Descrizione del modulo | `app_builder_ui.py:461-467` | Spiegare il campo | tieni | N11 |
| C18 | Card "Primary Goal" + hint + entry (default `weight`) | `app_builder_ui.py:696-711` | Metrica tracciata in % | tieni | N11 |
| C19 | Card "Export" + combo OS (Windows/Linux/macOS/Tutti) | `app_builder_ui.py:712-723` | Piattaforma di uscita | tieni | N12 |
| C20 | Bottone "Add to Queue" (verde) | `app_builder_ui.py:724-745` | Aggiungere un job | rinomina | N12 ("Aggiungi alla coda", colore segnale) |
| C21 | Card "Work Queue" | `app_builder_ui.py:763-769` | Elenco dei job | tieni | N12 |
| C22 | Riga coda: numero, sport, nome file | `app_builder_ui.py:1025-1047` | Identificare il job | tieni | N12 |
| C23 | Rimuovi dalla coda `🗑️` | `app_builder_ui.py:1048-1057` | Annullare un job | tieni | N12 |
| C24 | Modifica dalla coda `✏️` | `app_builder_ui.py:1058-1070` | Ricaricare i valori | tieni | N12 |
| C25 | Coda vuota (label grigia) | `app_builder_ui.py:1028-1035` | Stato vuoto | tieni | N12 |
| C26 | Card "Control Panel" | `app_builder_ui.py:770-776` | Avviare/fermare | tieni | N12 |
| C27 | "Generate" (grande) | `app_builder_ui.py:776-784` | Eseguire la coda | tieni | N12 (bottone pieno) |
| C28 | "STOP ALL" (rosso, disabled di default) | `app_builder_ui.py:785-797` | Interrompere | tieni | N12 |
| C29 | Switch "Show logs" | `app_builder_ui.py:811-820` | Nascondere il rumore | tieni | N12 |
| C30 | Console testo (Consolas 12, 400px) | `app_builder_ui.py:821-827` | Diagnostica | tieni | N12 |
| C31 | Warning: sport mancante | `app_builder_ui.py:1152-1158` | Prevenire job invalido | ricostruisci | N9 (errore inline sotto il campo) |
| C32 | Warning: file mancante | `app_builder_ui.py:1157-1161` | Prevenire RAG vuoto | ricostruisci | N9 (errore inline) |
| C33 | Warning: nome app mancante | `app_builder_ui.py:1161-1168` | Prevenire cartella senza nome | ricostruisci | N9 (errore inline) |
| C34 | Info "batch in progress" | `app_builder_ui.py:1275-1282` | Evitare doppio avvio | ricostruisci | N12 (bottone disabilitato + stato scritto) |
| C35 | Warning "coda vuota" | `app_builder_ui.py:1280-1288` | Evitare avvio a vuoto | ricostruisci | N12 (stato vuoto con CTA) |
| C36 | Error dialog di coda ("Queue Error") | `app_builder_ui.py:1265-1272` | Riportare l'errore | ricostruisci | N12 (riga rossa nel log + banner) |
| C41 | Dialogo "Interrupted" (batch interrotto) | `app_builder_ui.py:1706` | Confermare che la coda è stata azzerata | ricostruisci | N12 (stato scritto sopra la coda, nessun modal) |
| C42 | Dialogo "Batch Completed" (esito con conteggi) + finestra risultati (apri cartella / avvia app) | `app_builder_ui.py:1700-1720`, `app_builder_ui.py:1770-1793` | Sapere com'è andata la generazione | ricostruisci | N12 (riepilogo in fondo al log + conteggi nella barra) |
| C37 | Stato "Generating…" / "Stopping…" sui bottoni | `app_builder_ui.py:920-930`, `app_builder_ui.py:1291-1293`, `app_builder_ui.py:1325-1327` | Sapere cosa sta succedendo | tieni | N12 |
| C38 | Anteprima di ciò che verrà iniettato | — (non esiste) | Vedere prima di esportare | nuovo | N12 (pannello "Anteprima iniezione") |
| C39 | Indicatore passo corrente | — (non esiste) | Sapere quanto manca | nuovo | N9–N12 (rail dei passi numerati) |
| C40 | Progresso per job (es. "3/12") | `app_builder_ui.py:798-807` | Stima del tempo | nuovo | N12 (barra determinata sulla coda) |
| C43 | Esito batch: warning con elenco falliti, info se tutto ok | `app_builder_ui.py:1715-1722` | Sapere com'è andata la generazione | ricostruisci | N12 (riepilogo nel log + conteggi) |
| C44 | Errori apertura/avvio artefatto e artefatto mancante | `app_builder_ui.py:1798-1818` | Spiegare perché l'app non parte | ricostruisci | N12 (banner di errore) |

---

## Conteggi

Conteggio ricalcolato dal test, non a mano:
**166 elementi** (122 web + 44 compilatore), ognuno con una sola collocazione.

| Collocazione | Elementi |
|---|---|
| N0 Chrome condiviso | 12 |
| N1 Primo avvio | 7 |
| N2 Assistente | 18 |
| N3 Roster | 13 |
| N4 Scheda atleta | 30 |
| N5 Panoramica | 11 |
| N6 Impostazioni · Motore AI | 9 |
| N7 Impostazioni · Account | 12 |
| N8 Impostazioni · Dati | 10 |
| N9 Compilatore · Passo 1 | 11 |
| N10 Compilatore · Passo 2 | 5 |
| N11 Compilatore · Passo 3 | 5 |
| N12 Compilatore · Passo 4 | 23 |

Totale collocati: 166. Orfani: 0, duplicati: 0. Tabella, intestazione e righe sono confrontate da
`tests/ui_contract/test_inventory_coverage.py` (`test_counts_table_matches_rows`), che controlla
anche che ogni `file:riga` citato esista.

Ogni ID compare una volta sola; le collocazioni usate sono N0–N12. La verifica di unicità è
descritta in `06-piano-implementazione.md` §Verifica.

---

## Parità verificata con la UI legacy (`tests/ui_contract/test_legacy_parity.py`)

L'inventario dice dove va ogni elemento; il test di parità dice che niente è sparito per sbaglio.
Confronta la UI legacy congelata in `tests/ui_contract/legacy` con il nuovo albero e pretende che:
ogni `id` legacy esista ancora oppure sia motivato in `tests/ui_contract/legacy_removed.json`; ogni
`select` conservi tutte le `option` legacy; nessun `id` sia duplicato nella stessa pagina; ogni
pagina sia raggiungibile dal rail.

Quattro esiti del primo giro rosso, chiusi nel codice e non nel test:

- **Rinomine legittime**: `#prompt-editor`, `#chat-wrapper`, `#chat-container` non esistono più con
  quei nomi nella pagina Assistente; il motivo è scritto in `legacy_removed.json` insieme al nome
  nuovo che li sostituisce.
- **Interruttore filtri morto su Roster**: `#sidebar-toggle` esisteva nel markup ma il suo listener
  viveva in `clients.js`, che `roster.html` non carica. Il comando è ora `#roster-filters`, con
  `aria-controls`/`aria-expanded`, gestito da `roster.js`.
- **Parità finta nella Scheda atleta**: la pagina conteneva un elenco clienti nascosto solo per far
  girare `clients.js` (lista, ricerca, ordinamento, bottoni vista). Rimosso; `clients.js` ha ora i
  null-guard e un vero percorso di apertura: legge `?id=` (o il vecchio `?clientId=`) e chiama la
  selezione dell'atleta, che scrive titolo e breadcrumb.
- **Adapter eliminato**: lo script js/athlete-adapter.js serviva solo a cliccare una riga di
  quell'elenco fantasma. Senza l'elenco non aveva più senso, quindi è stato cancellato invece di
  essere riscritto: il testo è nel commit `dd3a66e`. Non è citato fra apici inversi apposta, perché
  l'inventario pretende che ogni file nominato con un'àncora esista ancora.

Restano nel contratto due controlli sui segnaposto: ogni `<option value>` legacy deve sopravvivere in
qualche pagina e ogni pagina con un `select` deve esistere nel nuovo albero.
