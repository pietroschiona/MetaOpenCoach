# 02 · Design system "Tabellone"

Un solo sistema per due superfici: app web generata (HTML/CSS) e compilatore (CustomTkinter). Gli
stessi nomi di token valgono in `tokens.css` e in `src_python/assets/theme-ctk.json`; cambia solo il formato.

Perché "Tabellone": il coach lavora su numeri, nomi e stati. Il tabellone da palestra è grafite,
gesso, un solo colore che segnala il pericolo. Il tema chiaro è lo stesso tabellone stampato su carta.

---

## 1. Colore

### 1.1 Ruoli, non sfumature

| Ruolo | Token | Regola d'uso |
|---|---|---|
| Canvas | `--bg` | Fondo del foglio |
| Pannello | `--surface` | Modal, rail mobile, pannello anteprima |
| Rilievo | `--raised` | Campi, riga selezionata, dropdown |
| Testo primario | `--ink` | Titoli, valori, etichette |
| Testo secondario | `--ink-2` | Descrizioni, unità di misura, aiuto |
| Testo meta | `--ink-3` | Timestamp, contatori, note |
| Separatore | `--line` | Regola da 1px tra sezioni. **Mai confine unico di un controllo** |
| Bordo controllo | `--line-strong` | Campo, chip, asse del grafico |
| Focus | `--line-focus` | Anello di 2px, offset 2px |
| Segnale | `--signal` | Marchio, serie grafica, punto di rischio (solo grafica, non testo) |
| Azione piena | `--signal-fill` | Fondo del bottone primario |
| Segnale testuale | `--signal-ink` | Link e testo vermiglio |
| Successo/Attenzione/Pericolo | `--success` / `--warning` / `--danger` | Testo di badge e feedback, oltre ai colori delle serie dei grafici |

Il vermiglio di marca è `#E22F10`: il bianco sopra dà 4.52:1, appena sopra AA. Due derivati sono
obbligatori per contrasto, non per gusto: `--signal-fill` `#D9350F` (il bianco dà 4.70:1) per i
bottoni pieni e `--signal-ink` (`#FF6A4A` su scuro, `#A8270D` su chiaro) per il vermiglio come
testo, 6.30:1 sul canvas scuro e 6.23:1 su quello chiaro. Stessa tinta, stesso ruolo, valori
misurati.

### 1.2 Contrasto calcolato (WCAG 2.1, formula ufficiale, non a occhio)

Tema scuro:

| Tema | Coppia | FG | BG | Rapporto | Usata per | AA |
|---|---|---|---|---|---|---|
| Scuro | ink su bg | `#F2F0EB` | `#14181C` | **15.66:1** | testo | PASS |
| Scuro | ink su surface | `#F2F0EB` | `#1C2228` | **14.09:1** | testo | PASS |
| Scuro | ink su raised | `#F2F0EB` | `#26303A` | **11.77:1** | testo | PASS |
| Scuro | ink-2 su bg | `#A8B0B8` | `#14181C` | **8.13:1** | testo | PASS |
| Scuro | ink-2 su surface | `#A8B0B8` | `#1C2228` | **7.31:1** | testo | PASS |
| Scuro | ink-2 su raised | `#A8B0B8` | `#26303A` | **6.11:1** | testo | PASS |
| Scuro | ink-3 su bg | `#8C97A2` | `#14181C` | **6.00:1** | testo | PASS |
| Scuro | ink-3 su surface | `#8C97A2` | `#1C2228` | **5.40:1** | testo | PASS |
| Scuro | ink-3 su raised | `#8C97A2` | `#26303A` | **4.51:1** | testo | PASS |
| Scuro | bianco su signal-fill | `#FFFFFF` | `#D9350F` | **4.70:1** | testo | PASS |
| Scuro | signal-ink su bg | `#FF6A4A` | `#14181C` | **6.30:1** | testo/icona | PASS |
| Scuro | signal-ink su surface | `#FF6A4A` | `#1C2228` | **5.66:1** | testo/icona | PASS |
| Scuro | signal su bg | `#E22F10` | `#14181C` | **3.95:1** | grafica | PASS (≥3) |
| Scuro | line-strong su bg | `#5A6874` | `#14181C` | **3.12:1** | bordo | PASS (≥3) |
| Scuro | line su bg | `#33404C` | `#14181C` | **1.68:1** | separatore | esente: decorativo |
| Scuro | success su success-soft | `#2FBF71` | `#16301F` | **5.97:1** | badge | PASS |
| Scuro | warning su warning-soft | `#F2B01E` | `#33270A` | **7.67:1** | badge | PASS |
| Scuro | danger su danger-soft | `#FF8E75` | `#3A1710` | **7.16:1** | badge | PASS |
| Scuro | line-focus su bg | `#FF6A4A` | `#14181C` | **6.30:1** | focus | PASS |

Tema chiaro:

| Tema | Coppia | FG | BG | Rapporto | Usata per | AA |
|---|---|---|---|---|---|---|
| Chiaro | ink su bg | `#14181C` | `#F2F0EB` | **15.66:1** | testo | PASS |
| Chiaro | ink su surface | `#14181C` | `#FFFFFF` | **17.84:1** | testo | PASS |
| Chiaro | ink su raised | `#14181C` | `#E7E3DA` | **13.93:1** | testo | PASS |
| Chiaro | ink-2 su bg | `#4A545C` | `#F2F0EB` | **6.79:1** | testo | PASS |
| Chiaro | ink-2 su surface | `#4A545C` | `#FFFFFF` | **7.74:1** | testo | PASS |
| Chiaro | ink-2 su raised | `#4A545C` | `#E7E3DA` | **6.04:1** | testo | PASS |
| Chiaro | ink-3 su bg | `#55606A` | `#F2F0EB` | **5.64:1** | testo | PASS |
| Chiaro | ink-3 su surface | `#55606A` | `#FFFFFF` | **6.43:1** | testo | PASS |
| Chiaro | ink-3 su raised | `#55606A` | `#E7E3DA` | **5.02:1** | testo | PASS |
| Chiaro | bianco su signal-fill | `#FFFFFF` | `#D9350F` | **4.70:1** | testo | PASS |
| Chiaro | signal-ink su bg | `#A8270D` | `#F2F0EB` | **6.23:1** | testo/icona | PASS |
| Chiaro | signal-ink su surface | `#A8270D` | `#FFFFFF` | **7.09:1** | testo/icona | PASS |
| Chiaro | signal su bg | `#E22F10` | `#F2F0EB` | **3.97:1** | grafica | PASS (≥3) |
| Chiaro | line-strong su bg | `#8A8478` | `#F2F0EB` | **3.26:1** | bordo | PASS (≥3) |
| Chiaro | line su bg | `#C9C3B8` | `#F2F0EB` | **1.54:1** | separatore | esente: decorativo |
| Chiaro | success su success-soft | `#17663F` | `#DFEAE4` | **5.66:1** | badge | PASS |
| Chiaro | warning su warning-soft | `#8A5A00` | `#EFE8DB` | **4.86:1** | badge | PASS |
| Chiaro | danger su danger-soft | `#A8270D` | `#F3E1DD` | **5.61:1** | badge | PASS |
| Chiaro | line-focus su bg | `#A8270D` | `#F2F0EB` | **6.23:1** | focus | PASS |

Unico valore sotto soglia: `--line`, che è un separatore e non identifica alcun controllo
(1.4.11 non si applica). Ogni campo e ogni chip usa `--line-strong`.

### 1.3 Dati e grafici

- Le serie non si distinguono solo per colore: la prima è vermiglia piena, la seconda gesso
  tratteggiata, la terza `--ink-2` punteggiata, la quarta verde. Ogni serie ha etichetta diretta
  accanto all'ultimo punto.
- Assi e griglie: `--line-strong` per l'asse, `--line` per la griglia orizzontale.
- Il rischio usa testo (`Alto`, `Medio`, `Basso`), non solo il colore del badge.
- Nessun grafico parte da zero se i dati sono percentuali? Sì per aderenza (0-100 obbligatorio),
  no per peso (dominio dai dati, con etichetta del minimo e del massimo).

---

## 2. Tipografia

Una sola famiglia, Atkinson Hyperlegible. Titoli, numeri e corpo cambiano peso e dimensione, non
faccia. Nessuna seconda famiglia, nemmeno per la console.

| Token | Famiglia | Peso | Dimensione / interlinea | Uso |
|---|---|---|---|---|
| `--text-display` | Atkinson Hyperlegible | 700 | 32 / 1.15 | Titolo pagina (una per schermata) |
| `--text-h2` | Atkinson Hyperlegible | 700 | 23 / 1.15 | Titolo di sezione |
| `--text-h3` | Atkinson Hyperlegible | 700 | 17 / 1.35 | Titolo di blocco, nome atleta in tabella |
| `--text-body` | Atkinson Hyperlegible | 400 | 16 / 1.55 | Paragrafi, chat, descrizioni |
| `--text-small` | Atkinson Hyperlegible | 400 | 15 / 1.55 | Etichette di campo, voci di navigazione |
| `--text-meta` | Atkinson Hyperlegible | 400 | 13 / 1.55 | Unità, timestamp, aiuto |
| `--text-micro` | Atkinson Hyperlegible | 700 | 12 / 1.15, tracking `.08em`, maiuscolo | Etichetta di sezione, colonna di tabella |
| `--text-number-xl` | Atkinson Hyperlegible | 700 | 40 / 1, tabular | Numero metrico |
| `--text-number-l` | Atkinson Hyperlegible | 700 | 26 / 1, tabular | Numero in tabella |

Numeri sempre `font-variant-numeric: tabular-nums` quando stanno in colonna. Maiuscolo solo per le
micro-etichette: mai per titoli o bottoni.

Larghezza di lettura: massimo 72 caratteri per il testo corrente; nelle chat 66.

---

## 3. Spazio e griglia

Base 4. Scala: 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64. Nessun valore fuori scala.

| Elemento | Regola |
|---|---|
| Rail | larghezza fissa 232, padding 16 orizzontale, voci alte 44 |
| Foglio | larghezza massima 1120, gutter 44 da rail e dal bordo |
| Titolo pagina | margine superiore 48, inferiore 24, regola sotto a piena larghezza |
| Sezione | padding verticale 32, separatore 1px sopra (tranne la prima) |
| Griglia metriche | 4 colonne a 1440, 2 a 768, 1 a 390, gap 32 con regola verticale, non card |
| Tabella roster | riga alta 56, colonne 1fr 120 120 96 |
| Campi | altezza 40 (48 per il primario), gap 16 tra campo e campo |

Responsive:

| Larghezza | Comportamento |
|---|---|
| ≥1200 | rail fisso + foglio 1120 |
| 900–1199 | rail 200 + foglio fluido, gutter 24 |
| 640–899 | rail collassato in barra superiore con le 4 parole; roster in fondo al foglio |
| <640 | rail = barra inferiore a 4 voci da 56px; foglio a tutta larghezza, gutter 16 |

Nessun overflow orizzontale a 200% di zoom. Le tabelle diventano elenchi di righe con etichetta a
sinistra sotto 640.

---

## 4. Forma, bordo, elevazione

- Raggi: `4px` per controlli, `6px` per modali e pannelli sovrapposti, `999px` solo per badge e
  pallini di stato. Le sezioni non hanno raggio: sono separatori.
- Bordi: `1px` con `--line`, `1px` con `--line-strong` su controlli.
- Elevazione: solo modal e dropdown. `--shadow-modal`, `--shadow-pop`. Nessuna ombra su card o
  sezioni: è il difetto principale dell'interfaccia attuale.
- Icone: 16px di tratto, solo dove la parola non basta (chiusura, invio, elimina). Le destinazioni
  primarie non usano icone: usano parole.

---

## 5. Stati

Ogni controllo interattivo deve definire questi stati, in quest'ordine di implementazione.

| Stato | Visivo |
|---|---|
| default | fondo `--surface`, testo `--ink`, bordo `--line-strong` |
| hover | fondo `--raised` (leggero cambio, nessuna scala) |
| active/presso | fondo `--raised` + spostamento 1px, durata 120ms |
| focus-visible | anello 2px `--line-focus`, offset 2px. Mai rimosso |
| selected (voce rail) | barra vermiglia 3px a sinistra, testo `--ink`, fondo `--rail` |
| disabled | testo `--ink-3`, fondo invariato, `cursor: not-allowed`, nessun hover |
| loading | testo sostituito da "…" + `aria-busy="true"`, forma invariata |
| errore | bordo `--danger`, testo di aiuto `--danger` sotto il campo |
| successo | bordo `--success` per 2s, poi ritorno, messaggio inline |
| vuoto | componente `EmptyState` (sotto) |

`EmptyState`: titolo 17/600, una riga di motivo 16/400 `--ink-2`, un'azione testuale vermiglia.
Sempre le stesse tre parti. Mai un'emoji da sola.

---

## 6. Movimento

| Cosa | Durata | Curva |
|---|---|---|
| Pressione bottone | 120ms | `--ease` |
| Hover, cambio tab | 180ms | `--ease` |
| Apertura modal/pannello | 240ms | `--ease` |

Solo `opacity` e `transform`. Nessuna animazione al caricamento della pagina, nessun parallasse,
nessun skeleton animato: uno stato "Caricamento…" scritto è più chiaro. Con
`prefers-reduced-motion: reduce` tutte le durate diventano 1ms.

---

## 7. Accessibilità

- Contrasto: tabella §1.2. Nessuna eccezione oltre `--line`.
- Focus: sempre visibile, 2px, non coperto dal rail (offset interno nel rail).
- Tastiera: `Tab` attraversa rail → titolo → azioni → contenuto; `Invio` attiva; `Esc` chiude modal
  e annulla il campo in modifica; le frecce cambiano voce nel rail e nelle tab.
- Ordine di tabulazione = ordine visivo. Nessun `tabindex` positivo.
- Bersagli: minimo 44×44 px su touch, 40×40 su desktop.
- Il colore non è mai l'unico segnale: badge con parola, stato con parola.
- Form: `<label for>` sempre; errori con `aria-describedby`; il primo campo invalido riceve focus.
- Live region: un solo `aria-live="polite"` per i feedback; `role="status"` per il caricamento.
- Zoom 200% senza perdita di contenuto; nessun testo in un'immagine.

---

## 8. Componenti (nomi usati nei documenti successivi)

| Componente | Anatomia | Token |
|---|---|---|
| `Rail` | identità, 4 destinazioni, separatore, roster | `--rail`, `--line` |
| `PageHeader` | eyebrow micro, titolo display, azioni a destra, regola | `--text-display` |
| `Section` | micro-etichetta, contenuto, separatore 1px sopra | `--line` |
| `Metric` | micro-etichetta, numero XL, delta meta | `--text-number-xl` |
| `Table` | intestazione micro, riga 56, hover `--raised` | `--line`, `--raised` |
| `Badge` | parola + pallino 6px, fondo `*-soft` | `--success/warning/danger` |
| `Button primary` | fondo `--signal-fill`, testo bianco 15/700, altezza 40 | unico per schermata |
| `Button quiet` | testo `--ink`, bordo `--line-strong` | |
| `Button danger` | testo `--danger`, bordo `--danger` | solo azione distruttiva |
| `Field` | label 15/700, input 40, aiuto 13, errore 13 | `--line-strong` |
| `Segmented` | contenitore `--raised`, voce attiva `--surface` + sottolineatura | |
| `Tabs` | etichette 15/700, attiva con barra 3px vermiglia | `--signal` |
| `InlineFeedback` | una riga, icona di 4px, testo 15 | `--success/danger` |
| `Banner` | fondo `--raised`, bordo sinistro 3px di stato | |
| `EmptyState` | titolo, motivo, azione | |
| `Modal` | 480-560px, `--surface`, ombra, focus trap | `--shadow-modal` |
| `Toast` | in basso a destra, 320px, 6s | `--shadow-pop` |
| `ChartFrame` | titolo h3, canvas, legenda diretta, stato vuoto | `--line-strong` |

---

## 9. Come si traduce in CustomTkinter

`src_python/assets/theme-ctk.json` contiene gli stessi ruoli, caricato da `src_python/ui_theme.py`.
Note obbligatorie per l'implementazione:

1. CustomTkinter vuole coppie `[light, dark]`. Nel JSON il primo valore è sempre il chiaro.
2. `CTkFont` contiene solo la famiglia; dimensioni e pesi si passano per widget con
   `ui_theme.font(size, weight)`, che usa `FONT_FAMILY = "Atkinson Hyperlegible"` per ogni ruolo,
   titoli e console compresi.
3. Non esistono stati hover/focus configurabili per `CTkEntry`: il focus si rende con
   `bind("<FocusIn>", ...)` che cambia `border_color` a `--line-focus`. È l'unico modo e va fatto
   in `05-compilatore-ctk.md §Passo 1`.
4. `corner_radius=0` sulle sezioni: le sezioni non sono card.
5. `CTkScrollableFrame` non ha bordo: lo si aggiunge con un frame contenitore `--line`.
6. `state="disabled"` cambia solo il colore del testo, non il fondo: i bottoni si accendono e
   spengono con `ui_theme.set_button_enabled(widget, enabled, fill)`, che a spento applica il
   token `line_control` (`DISABLED_FILL`) e ad acceso ripristina il token del riempimento normale.

## 10. Cosa non si fa

- Niente gradienti, vetro, glow.
- Niente terza famiglia di caratteri.
- Niente card annidate: una sezione separata da 1px, al massimo un pannello `--surface` per schermata.
- Niente emoji come etichetta di navigazione.
- Niente ombra su elementi a riposo.
- Niente secondo bottone pieno nella stessa schermata.
