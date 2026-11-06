# 04 · Schermate

Convenzioni dei wireframe: `│` rail, `═` regola da 1px, `▓` bottone pieno, `░` campo, `•` voce
attiva. Ogni schermata ha stati, tabella di tracciamento (ID dell'inventario) e percorso da tastiera.

Costanti: rail 232, foglio 1120, gutter 44, altezza desktop 900, mobile 390×844.

Le schermate del compilatore sono descritte in forma estesa in `05-compilatore-ctk.md`; qui hanno il
wireframe e gli stati.

---

## 1. Primo avvio · Motore AI

Scopo: rendere l'app usabile al primo lancio senza un modal che sparisce e non torna. Riusa la stessa
form di Impostazioni · Motore AI (un solo posto per la configurazione, `01 §4`).

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   PRIMO AVVIO                                              │
│ Console del coach            │   Configura il motore AI                                    │
│                              │   ══════════════════════════════════════════════════════    │
│ • Roster                     │   Due passaggi. Puoi cambiarli quando vuoi da Impostazioni. │
│   Panoramica                 │                                                            │
│   Assistente                 │   ● Motore AI        ○ Account                              │
│   Impostazioni               │                                                            │
│                              │   Provider                    Chiave API                   │
│ ═══════════════════          │   ┌───────────────────────┐   ┌─────────────────────────┐  │
│ ROSTER                       │   │ LM Studio (locale)  ▾ │   │ ••••••••••              │  │
│ ┌──────────────────────────┐ │   └───────────────────────┘   └─────────────────────────┘  │
│ │ Cerca atleta…            │ │   Base URL                    Modello                      │
│ └──────────────────────────┘ │   ┌───────────────────────┐   ┌─────────────────────────┐  │
│  Marco R.        ● Alto      │   │ http://localhost:1234 │   │ qwen3.5-2b            ▾ │  │
│  Giulia B.       ● Basso     │   └───────────────────────┘   └─────────────────────────┘  │
│  Luca P.         ● Medio     │   Il modello locale non richiede chiave.                    │
│  Sara M.         ● Basso     │                                                            │
│  Davide C.       ● Alto      │   ══════════════════════════════════════════════════════    │
│  Elisa F.        ● Basso     │   Stato: non configurato.                                   │
│                              │                                                            │
│ ═══════════════════          │   [ Prova connessione ]   ▓ Salva e continua ▓             │
│ Chiaro / Scuro               │                                                            │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

Passaggio Account (stessa schermata, secondo passo): nome utente, password, "Crea account del coach".
Il bottone primario diventa `Salva e apri l'Assistente`.

**Vecchio → nuovo:** W19, W20, W21, W22, W23, W24, W09, W26; app name assente.
**Gerarchia:** un solo bottone pieno (`Salva e continua`).
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| vuoto | tutti i campi vuoti tranne Base URL/Modello precompilati del provider scelto; "Stato: non configurato" |
| caricamento | "Stato: verifica in corso…" accanto a Prova connessione, `aria-busy` |
| errore provider | bordo `--danger` sul campo colpevole, riga sotto: "Connessione rifiutata su localhost:1234. Avvia LM Studio e riprova." |
| errore account | "Password troppo corta (minimo 8 caratteri)." sotto il campo |
| successo | "Motore pronto." inline, poi cambio schermata |
| senza rete | banner: "Nessuna rete: i modelli locali funzionano, i cloud no." |

**Tastiera:** `Tab` Provider → Chiave → Base URL → Modello → Prova connessione → Salva. `Invio` su
Provider apre l'elenco; `Esc` lo chiude. Nessun focus trap: la pagina non è un modal.

---

## 2. Assistente

Scopo: chiedere un programma per l'atleta selezionato. Due colonne nel foglio: thread a sinistra,
comandi a destra.

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   ASSISTENTE                     [ Nuova conversazione ]    │
│ Console del coach            │   Marco R. · 10 messaggi                                  │
│                              │   ══════════════════════════════════════════════════════    │
│   Roster                     │                                                            │
│   Panoramica                 │   ┌──────────────────────────────────┬─────────────────┐   │
│ • Assistente                 │   │  TU · 14:02                       │ COMANDI RAPIDI  │   │
│   Impostazioni               │   │  Programma 4 settimane di forza   │                 │   │
│                              │   │                                   │ SESSIONE        │   │
│ ═══════════════════          │   │  ASSISTENTE · 14:02                │ Sessione adattiva│  │
│ ROSTER                       │   │  Settimana 1 …                    │ Tre varianti    │   │
│ ┌──────────────────────────┐ │   │  [ Copia ] [ Stampa ]             │ Recupero        │   │
│ │ Cerca atleta…            │ │   │                                   │                 │   │
│ └──────────────────────────┘ │   │  TU · 14:05                       │ PROGRAMMA       │   │
│ •Marco R.        ● Alto      │   │  Aggiungi un giorno di scarico    │ Blocco peaking  │   │
│  Giulia B.       ● Basso     │   │                                   │ Sequenza tenta. │   │
│  Luca P.         ● Medio     │   │                                   │ Sessione 30 min │   │
│  Sara M.         ● Basso     │   │                                   │                 │   │
│  Davide C.       ● Alto      │   │                                   │ CORPO           │   │
│  Elisa F.        ● Basso     │   │                                   │ Piano alimentare│   │
│                              │   ├───────────────────────────────────┤ Progressioni    │   │
│ ═══════════════════          │   │ Chiedi qualcosa a Marco…      ▓Invio▓│ Prehab e mobilità│  │
│ Chiaro / Scuro               │   └───────────────────────────────────┴─────────────────┘   │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

**Stato vuoto:** il thread mostra "Nessun messaggio con Marco." + tre suggerimenti cliccabili
("Sessione di oggi", "Rivedi la settimana", "Perché l'aderenza è calata?") e la colonna comandi resta.

**Vecchio → nuovo:** W25-W43 (vedi `00-inventario-elementi.md §A2`).
**Gerarchia:** nessun bottone pieno nel thread; il pieno è `Invio`.
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| vuoto | messaggio di invito + 3 suggerimenti |
| caricamento | riga "Assistente sta scrivendo…" con tre punti statici, input disabilitato |
| errore modello | messaggio dentro il thread, testo `--danger`, bottone "Riprova" sulla stessa richiesta |
| errore server | banner in cima: "Il server non risponde da 12s. L'ultimo salvataggio è delle 14:05." + Riprova |
| disconnesso | il thread resta leggibile e scrollabile; si può copiare e stampare |
| atleta senza cronologia | stato vuoto, il rail mostra l'atleta selezionato |

**Tastiera:** `Tab` rail → titolo → thread → input → comandi. `Invio` invia (Shift+Invio va a capo).
`Ctrl+Enter` invia da qualunque punto del thread. `Esc` chiude il pannello comando. Frecce su/giù nei
comandi rapidi, `Invio` apre il pannello.

---

## 3. Roster

Scopo: trovare un atleta in meno di 5 secondi e capire chi richiede attenzione.

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   ROSTER                                        ▓ Nuovo atleta ▓
│ Console del coach            │   12 atleti · 2 a rischio · 3 senza check-in               │
│                              │   ══════════════════════════════════════════════════════    │
│   Roster  •                  │   [ Griglia ][ Lista ][ Recenti ]   ░Cerca░   ░Ordina ▾░     │
│   Panoramica                 │   ══════════════════════════════════════════════════════    │
│   Assistente                 │   ATLETA            STATO          ADERENZA   ULTIMO CHECK-IN│
│   Impostazioni               │   👤 Marco R.        ● Alto          62%       6 giorni fa   │
│                              │   👤 Giulia B.       ● Basso         91%       ieri          │
│ ═══════════════════          │   👤 Luca P.         ● Medio         74%       3 giorni fa   │
│ ROSTER                       │   👤 Sara M.         ● Basso         88%       oggi          │
│ ┌──────────────────────────┐ │   👤 Davide C.       ● Alto          55%       9 giorni fa   │
│ │ Cerca atleta…            │ │   👤 Elisa F.        ● Basso         95%       ieri          │
│ └──────────────────────────┘ │   ══════════════════════════════════════════════════════    │
│ •Marco R.        ● Alto      │   Riga selezionata = fondo --raised, nessun bordo.           │
│  Giulia B.       ● Basso     │                                                            │
│  Luca P.         ● Medio     │                                                            │
│  Sara M.         ● Basso     │                                                            │
│  Davide C.       ● Alto      │                                                            │
│  Elisa F.        ● Basso     │                                                            │
│                              │                                                            │
│ ═══════════════════          │                                                            │
│ Chiaro / Scuro               │                                                            │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

La vista "Griglia" dispone le stesse informazioni in 3 colonne (1440) con emoji 28px, nome, stato,
aderenza; "Recenti" ordina per ultima modifica e mostra il tempo relativo.

**Vecchio → nuovo:** W44-W55.
**Gerarchia:** un solo bottone pieno (`Nuovo atleta`).
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| vuoto (nessun atleta) | "Nessun atleta nel roster." / "Aggiungi il primo per iniziare." / azione `Nuovo atleta` |
| vuoto (filtro) | "Nessun atleta per «luca»." / "Il filtro cerca solo nome e cognome." / `Azzera filtro` |
| caricamento | intestazione tabella + 5 righe con "—", `aria-busy` |
| errore | banner: "Non riesco a leggere il roster: il server ha risposto 500." + `Riprova` |
| senza check-in | badge testuale `Check-in mancante` accanto allo stato, non solo un puntino |

**Tastiera:** `Tab` rail → titolo → Nuovo atleta → segmented → ricerca → ordinamento → righe.
Frecce su/giù tra le righe, `Invio` apre la scheda, `Alt+N` nuovo atleta, `/` porta il focus alla
ricerca.

---

## 4. Scheda atleta

Scopo: un solo foglio che contiene anagrafica, numeri, check-in. È la pagina più densa: la si
percorre dall'alto in basso, non a tab.

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   Roster / Marco R.                                        │
│ Console del coach            │   Marco R.              [ Scrivi all'assistente ] ▓ Salva ▓ │
│                              │   Ultimo check-in 6 giorni fa · Alto rischio               │
│   Roster                     │   ══════════════════════════════════════════════════════    │
│   Panoramica                 │   ANDAMENTO                                                 │
│   Assistente                 │   PESO      GRASSO     ADERENZA    SONNO       STRESS     OBIETTIVO % │
│   Impostazioni               │   78,4 kg   16,2 %     62 %        6,5 h      7 / 10      74 %        │
│                              │   −1,2 kg   −0,8 pt    −12 pt      −0,5 h     +2          +6 pt       │
│ ═══════════════════          │   ══════════════════════════════════════════════════════    │
│ ROSTER                       │   ADERENZA (12 SETTIMANE)                                   │
│ ┌──────────────────────────┐ │   ●────────────────────────────●────────●───────────●       │
│ │ Cerca atleta…            │ │   ══════════════════════════════════════════════════════    │
│ └──────────────────────────┘ │   PROFILO                                                   │
│ •Marco R.        ● Alto      │   Nome completo   ░Marco Rossi░░         Emoji ░🏋░           │
│  Giulia B.       ● Basso     │   Esperienza      ░6 anni░░            Obiettivo  ░10 trazioni░│
│  Luca P.         ● Medio     │   Salute          ░nessuna limitazione░░                    │
│  Sara M.         ● Basso     │   ══════════════════════════════════════════════════════    │
│  Davide C.       ● Alto      │   CHECK-IN SETTIMANALE                                      │
│  Elisa F.        ● Basso     │   Peso ░░░  Grasso ░░░  Stress ░░░  Sonno ░░░                │
│                              │   Completati ░░░  Previsti ░4░  RPE ░░░                      │
│ ═══════════════════          │   [ Salva check-in ]                                        │
│ Chiaro / Scuro               │   ══════════════════════════════════════════════════════    │
│                              │   Zona distruttiva: [ Elimina atleta ]                      │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

Sei metriche: Peso, Grasso, Aderenza, Sonno, Stress e **Obiettivo %**. Quattro grafici:
multi-parametrico, radar del profilo, correlazioni comportamentali e composizione corporea. Stanno
in due righe da due colonne sotto le metriche; gli insight (punti di forza, da tenere d'occhio,
prossimo passo) in una riga da 3 colonne dopo i grafici. Il wireframe li omette per leggibilità; i
mockup li mostrano.

**Vecchio → nuovo:** W56-W83, W120-W122.
**Gerarchia:** un solo bottone pieno (`Salva`); `Salva check-in` è quiet perché secondario.
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| nuovo atleta | titolo "Nuovo atleta", metriche e grafici nascosti, solo Profilo + CTA `Crea atleta` |
| vuoto (grafici) | "Nessun dato ancora." / "Il primo check-in crea i grafici." / `Vai al check-in` (ancora) |
| caricamento | metriche "—", grafico con asse disegnato e messaggio "Caricamento…" |
| errore salvataggio | feedback sopra il bottone: "Non salvato: risposta 500. Il testo è ancora nel form." |
| errore dati | banner in cima: "Dati di Marco non disponibili." + `Riprova` |
| check-in parziale | campi vuoti ammessi, errore solo su valori fuori intervallo (stress/RPE 1-10) |
| elimina | conferma inline: campo con il nome da riscrivere + `Elimina definitivamente` |

**Tastiera:** `Tab` nell'ordine del foglio: breadcrumb → azioni → metriche (non focusabili) → grafici
(non focusabili, ma con tabella dati accessibile via "Mostra tabella") → profilo → check-in → elimina.
`Invio` salva il campo in modifica, `Esc` annulla la modifica del campo. `Ctrl+S` salva la scheda.

---

## 5. Panoramica

Scopo: rispondere a "cosa trovo qui / cosa posso fare" e mostrare dove intervenire.

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   PANORAMICA                         Aggiornato alle 09:12    │
│ Console del coach            │   Cosa c'è nel roster, cosa richiede attenzione            │
│                              │   ══════════════════════════════════════════════════════    │
│   Roster                     │   12          9           81 %         17 %                 │
│ • Panoramica                 │   ATLETI      ATTIVI      ADERENZA     A RISCHIO            │
│   Assistente                 │   ══════════════════════════════════════════════════════    │
│   Impostazioni               │   COSA PUOI FARE ADESSO                                     │
│                              │   Apri il roster  →     Scrivi all'assistente  →           │
│ ═══════════════════          │   Salva un check-in per 3 atleti  →                          │
│ ROSTER                       │   ══════════════════════════════════════════════════════    │
│ ┌──────────────────────────┐ │   ANDAMENTO ADERENZA (26 SETTIMANE)                          │
│ │ Cerca atleta…            │ │   ●────●────────●──────────●────────●────────────●          │
│ └──────────────────────────┘ │   ══════════════════════════════════════════════════════    │
│  Marco R.        ● Alto      │   DA RICHIAMARE              CHECK-IN MANCANTI              │
│  Giulia B.       ● Basso     │   Marco R.    6 giorni       Davide C.   9 giorni           │
│  Luca P.         ● Medio     │   Davide C.   9 giorni       Marco R.    6 giorni           │
│  Sara M.         ● Basso     │   Nessun altro               Elisa F.    8 giorni           │
│  Elisa F.        ● Basso     │                                                            │
│                              │                                                            │
│ ═══════════════════          │                                                            │
│ Chiaro / Scuro               │                                                            │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

Nessun bottone pieno: le tre azioni sono link testuali vermigli con freccia. La Panoramica è una
pagina di orientamento, non di comando.

**Vecchio → nuovo:** W84-W94.
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| vuoto (nessun atleta) | "Il roster è vuoto." / "I numeri compaiono con il primo atleta." / `Crea il primo atleta` |
| vuoto (sezione) | nei due elenchi: "Nessuno" — mai una frase di scusa |
| caricamento | numeri "—", grafico con asse vuoto, testo "Caricamento…" |
| errore | banner in cima con la causa e `Riprova`; i numeri restano "—" |
| dati vecchi | se l'ultimo aggiornamento è >24h, la data diventa `--warning` e dice "dati di ieri" |

**Tastiera:** `Tab` titolo → 3 azioni → tabella dati dei grafici → righe delle due liste. Le righe
delle liste portano alla scheda con `Invio`.

---

## 6. Impostazioni · Motore AI

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   IMPOSTAZIONI                                             │
│ Console del coach            │   Motore AI   Account   Dati                               │
│                              │   ══════ (barra 3px sotto la tab attiva) ══════════════    │
│   Roster                     │   MOTORE                                                     │
│   Panoramica                 │   Provider                     Chiave API                   │
│   Assistente                 │   ┌───────────────────────┐   ┌─────────────────────────┐  │
│ • Impostazioni               │   │ Anthropic (Claude)  ▾ │   │ ••••••••••              │  │
│                              │   └───────────────────────┘   └─────────────────────────┘  │
│ ═══════════════════          │   Base URL                    Modello                      │
│ ROSTER                       │   ┌───────────────────────┐   ┌─────────────────────────┐  │
│ ┌──────────────────────────┐ │   │ https://api.anthropic │   │ claude-3-5-sonnet     ▾ │  │
│ │ Cerca atleta…            │ │   └───────────────────────┘   └─────────────────────────┘  │
│ └──────────────────────────┘ │   ══════════════════════════════════════════════════════    │
│  Marco R.        ● Alto      │   [ Prova connessione ]        ▓ Salva motore ▓             │
│  Giulia B.       ● Basso     │   Esito: 240 ms · modello disponibile                       │
│  Luca P.         ● Medio     │                                                            │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

**Vecchio → nuovo:** W99-W106, W16.
**Gerarchia:** un solo pieno (`Salva motore`).
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| caricamento config | campi disabilitati, "Lettura della configurazione…" |
| nessuna config | campi vuoti, "Nessun motore configurato. Compila e salva." |
| prova in corso | bottone "Prova…", `aria-busy`, input bloccati |
| prova ok | "240 ms · modello disponibile" in `--success` |
| prova fallita | "401: chiave non valida. Rigenerala dal provider." in `--danger` |
| salvataggio | "Motore salvato." inline per 4s, nessun toast |

**Tastiera:** `Tab` tab → provider → chiave → URL → modello → prova → salva. Frecce sinistra/destra
cambiano tab. `Invio` nella tab selezionata conferma.

---

## 7. Impostazioni · Account

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   IMPOSTAZIONI                                             │
│ Console del coach            │   Motore AI   Account   Dati                               │
│                              │   ══════════════════════════════════════════════════       │
│   Roster                     │   ACCOUNT DEL COACH                                        │
│   Panoramica                 │   Nome utente    ░pietr░░         [ Esci ]                 │
│   Assistente                 │   Sessione attiva da 09:12 · locale                        │
│                              │   [✓] Ricordami (la sessione resta dopo la chiusura)       │
│ • Impostazioni               │   ══════════════════════════════════════════════════════    │
│                              │   ACCESSI                                                  │
│ ═══════════════════          │   pietr           amministratore                           │
│ ROSTER                       │   marco           coach                                   │
│ ┌──────────────────────────┐ │   ══════════════════════════════════════════════════════    │
│ │ Cerca atleta…            │ │   NUOVO ACCESSO                                            │
│ └──────────────────────────┘ │   Nome utente ░░░                Password ░░░               │
│  Marco R.        ● Alto      │   [ Crea account ]                                         │
│  Giulia B.       ● Basso     │   ══════════════════════════════════════════════════════    │
│  Luca P.         ● Medio     │   PREFERENZE                                               │
│                              │   Tema  [ Chiaro ][ Scuro ]      Schermo intero  [ ○ ]      │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

**Vecchio → nuovo:** W08, W10, W11, W15, W16, W07, W95-W98, W117, W118.
**Gerarchia:** `Esci` è pericoloso ma testuale, non pieno. `Crea account` è quiet.
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| primo accesso | nessun accesso elencato, "Crea il primo account per proteggere i dati." |
| caricamento | due righe "…" al posto della lista accessi, "Leggo gli accessi…" |
| account duplicato | "«marco» esiste già. Scegli un altro nome." sotto il campo |
| password corta | "Minimo 8 caratteri. Attuale: 5." sotto il campo |
| logout | conferma inline "Uscire? La sessione locale si chiude." + `Esci` |
| errore server | banner "Non riesco a creare l'account: 500." |

**Tastiera:** `Tab` tab → nome → esci → lista accessi → nuovo nome → password → crea → tema → schermo
intero. `Esc` annulla la conferma di uscita.

---

## 8. Impostazioni · Dati

Strumento diagnostico, dichiarato come tale. Non è una schermata di lavoro quotidiano.

```
┌──────────────────────────────┬────────────────────────────────────────────────────────────┐
│ MetaOpenCoach                │   IMPOSTAZIONI                                             │
│ Console del coach            │   Motore AI   Account   Dati                               │
│                              │   ══════════════════════════════════════════════════       │
│   Roster                     │   DATI                                                      │
│   Panoramica                 │   Strumento diagnostico: mostra database.json come è        │
│   Assistente                 │   salvato. Modifiche qui non sono supportate.               │
│ • Impostazioni               │   Ordinamento ░Nome A-Z ▾░   Filtro ░cerca░  [ Azzera ]      │
│                              │   Clienti: [✓ Marco] [✓ Giulia] [ Luca] [ Sara]             │
│ ═══════════════════          │   ══════════════════════════════════════════════════════    │
│ ROSTER                       │   id    name        adherence   lastCheckin    risk         │
│ ┌──────────────────────────┐ │   1     Marco R.    62          2026-10-31     alto         │
│ │ Cerca atleta…            │ │   2     Giulia B.   91          2026-11-05     basso        │
│ └──────────────────────────┘ │   4     Sara M.     88          2026-11-06     basso        │
│  Marco R.        ● Alto      │   ══════════════════════════════════════════════════════    │
│  Giulia B.       ● Basso     │   [ Copia JSON ]   [ Stampa vista ]                         │
│  Luca P.         ● Medio     │                                                            │
└──────────────────────────────┴────────────────────────────────────────────────────────────┘
```

**Vecchio → nuovo:** W107-W116.
**Stati**

| Stato | Cosa vede l'utente |
|---|---|
| vuoto (nessun utente) | "Il database non contiene atleti." |
| nessun risultato filtro | "Nessuna riga per i filtri scelti." + `Azzera` |
| caricamento | tabella con intestazione e 3 righe "…" |
| errore | "Impossibile leggere database.json: <messaggio del server>." + `Riprova` |
| copia ok | "Copiato negli appunti (JSON, 12 righe)." |
| stampa | foglio di stampa con solo la tabella filtrata |

**Tastiera:** `Tab` tab → ordinamento → filtro → azzera → checkbox clienti → tabella → copia → stampa.
Frecce cambiano riga; `Ctrl+C` copia la selezione.

---

## 9-12. Compilatore (passi 1-4)

Il compilatore è un'app desktop CustomTkinter, finestra 1280×800. Tre colonne fisse:
**passi** 200, **form** 480, **anteprima/coda/log** 600. Vedi `05-compilatore-ctk.md` per widget e
griglie.

```
┌─────────────┬──────────────────────────────┬──────────────────────────────────────────┐
│ COMPILATORE │ PASSO 1 · IDENTITÀ           │ ANTEPRIMA INIEZIONE                      │
│             │ ════════════════════════════ │ app_name: "IronCoach"                    │
│ • 1 Identità│ Nome app *                   │ sport: "MMA"                             │
│   2 Motore  │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░  │ lang: "Italiano"                         │
│   3 Contenuti│ Sport *                     │ reference: base.pdf                      │
│   4 Export  │ ░░░░░░░░░░░░░░░░░░░░░░░░░░░  │                                          │
│             │ Lingua dei contenuti         │ ══════════════════════════════════════   │
│ ═══════════ │ ░Italiano ▾░░░░░░░░░░░░░░░░  │ CODA (0)                                 │
│ 12 moduli   │ Documento di riferimento *    │ Nessun job in coda.                      │
│ 4 in coda   │ [ Scegli file ]  ✓ base.pdf   │                                          │
│             │ ════════════════════════════ │ ══════════════════════════════════════   │
│             │ [ Indietro ]   ▓ Avanti ▓     │ Genera     Interrompi                    │
└─────────────┴──────────────────────────────┴──────────────────────────────────────────┘
```

Passo 2 · Motore: provider, modello, chiave, temperatura, "Prova connessione".
Passo 3 · Contenuti: indice dei moduli (Personalità, Onboarding, Profilo cliente, Contesto RAG,
Logica bottoni, Variabili, Metriche, Obiettivo primario), per ognuno `Genera con AI / Scrivo io` e
l'editor; il passo si chiude con `Avanti`.
Passo 4 · Export: sistema operativo, `Aggiungi alla coda`, elenco dei job con modifica/rimozione,
`Genera` / `Interrompi`, barra di avanzamento determinata, switch `Log`, console.

**Vecchio → nuovo:** C01-C42.
**Stati**

| Stato | Passo | Cosa vede l'utente |
|---|---|---|
| campo invalido | 1 | bordo `--danger` sul campo + riga "Serve un nome: diventa il nome della cartella." |
| modulo in AI | 3 | editor nascosto, riga "Generato al momento dell'export" |
| modulo manuale | 3 | editor visibile, conteggio caratteri |
| coda vuota | 4 | "Nessun job in coda." + "Aggiungi il primo dal passo 1." |
| generazione | 4 | `Genera` disabilitato con testo "Generazione 3/12…", `Interrompi` attivo, barra determinata |
| errore job | 4 | riga rossa nella console + banner sopra la coda, `Riprova` solo su quel job |
| completato | 4 | "12 job: 10 riusciti, 2 errori" letto dalla barra e dal log, nessun modal |
| annullato | 4 | "Interrotto al job 3 di 12." nel log, coda intatta |

**Tastiera:** `Tab` passi → campi → indietro/avanti; `Ctrl+Invio` avanti; `Esc` annulla la modifica
del campo; `F5` genera; `Shift+F5` interrompe. Nessun `messagebox` bloccante.

---

## Comandi rapidi (mappa corretta)

Colonna "prompt riusato" = la stringa già presente in `index.html:347-361`, riassegnata all'etichetta
giusta. Nessun prompt nuovo.

| Gruppo | Etichetta nuova | Prompt riusato (riga) | Campi del pannello |
|---|---|---|---|
| Sessione | Sessione adattiva | `index.html:347` | durata (min), obiettivo (elenco), priorità tecnica |
| Sessione | Tre varianti di intensità | `index.html:348` | descrizione sessione (testo) |
| Sessione | Recupero | `index.html:353` | nessuno (usa l'ultima sessione) |
| Programma | Blocco di peaking | `index.html:349` | giorni (7-10), test, data |
| Programma | Sequenza tentativi | `index.html:350` | skill (testo) |
| Programma | Sessione da 30 minuti | `index.html:354` | nessuno |
| Programma | Checklist sessione | `index.html:358` | data, tipo sessione |
| Corpo | Piano alimentare | `index.html:360` | nessuno (legge il profilo) |
| Corpo | Progressioni | `index.html:355` | attrezzo (testo) |
| Corpo | Prehab e mobilità | `index.html:351` | durata (min), area, giorni, livello |
| Corpo | Dolore acuto | `index.html:352` | zona, intensità 1-10, esordio, gonfiore |
| Testa | Brief settimanale | `index.html:357` | nessuno (legge i KPI) |
| Testa | Preparazione mentale | `index.html:356` | durata (s), skill, intento |
| Testa | Routine pre-gara | `index.html:359` | nessuno |
| Testa | Messaggi di accountability | `index.html:361` | nessuno |

Il comando "Body Comp Strategy" e "Daily Checklist" cambiano etichetta in "Piano alimentare" e
"Messaggi di accountability": l'output è quello, il nome deve dirlo (`01 §4`).

---

## Test del tronco

Cinque domande, cinque secondi, su ogni schermata desktop:

| Domanda | Risposta data da |
|---|---|
| Che sito è questo? | Nome in cima al rail, sempre |
| Che pagina sto guardando? | `<h1>` = parola del rail, voce attiva con barra vermiglia |
| Quali sono le sezioni principali? | Le quattro parole del rail |
| Dove sono in questa struttura? | Voce attiva + breadcrumb sulla scheda atleta |
| Come cerco? | Campo "Cerca atleta…" nel rail, sempre visibile |

Esito atteso: 5/5 su tutte le schermate web. Oggi: 1/5 (solo il nome dell'app nella chat).
