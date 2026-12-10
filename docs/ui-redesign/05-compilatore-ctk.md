# 05 · Compilatore in CustomTkinter

Questa è la specifica di traduzione: ogni frame del mockup diventa un widget concreto. Nessuna
modifica al codice esistente qui; le firme sono per l'implementazione successiva.

Font: `src_python/ui_theme.py` centralizza la famiglia (`FONT_FAMILY = "Atkinson Hyperlegible"`) e
la crea con `font(size, weight)`; `src_python/assets/theme-ctk.json` imposta colori e geometria.
`weight` accetta solo `"normal"` e `"bold"`: CustomTkinter non ha pesi intermedi. Il titolo della
finestra è `ui_theme.font(24, "bold")`, i titoli di sezione `ui_theme.font(16, "bold")`; corpo,
textbox e console usano `ui_theme.font(12)` e alcune etichette `ui_theme.font(13)`; i bottoni
`ui_theme.font(16, "bold")` e quelli principali `ui_theme.font(18, "bold")`. La console è Atkinson
come il resto: nessuna faccia monospaziata separata.

---

## 1. Finestra e griglia

```python
ctk.set_appearance_mode("dark")          # o "light"; stesso layout
ctk.set_default_color_theme("src_python/assets/theme-ctk.json")

root.geometry("1280x800")
root.minsize(1120, 720)
root.rowconfigure(0, weight=1)
root.columnconfigure(0, weight=0)        # passi: 200 px fissi
root.columnconfigure(1, weight=0)        # form: 480 px fissi
root.columnconfigure(2, weight=1)        # anteprima/coda/log: fluido
```

| Colonna | Larghezza | Widget radice | Scroll |
|---|---|---|---|
| Passi | 200 | `StepRail(CTkFrame)` | no |
| Form | 480 | `CTkScrollableFrame` | sì, verticale |
| Destra | fluido, min 420 | `CTkFrame` con tre blocchi | il log ha il suo scroll |

Altezza delle barre: header 56, barra inferiore di navigazione 72.

## 2. Classi riusate

Una sola definizione per ogni componente. Il codice attuale le ricrea a ogni card; qui si creano una
volta.

```python
class Section(ctk.CTkFrame):
    """Ex Card. Nessun raggio, nessuna ombra: titolo + regola 1px + contenuto."""
    def __init__(self, master, title: str, description: str | None = None): ...

class Field(ctk.CTkFrame):
    """label 13 + input 12 + help 13 + error 13 (error nascosto)."""
    def __init__(self, master, label: str, *, kind="entry", **kw): ...
    def set_error(self, message: str | None) -> None: ...
    # focus: bind("<FocusIn>") → border_color "#FF6A4A"; "<FocusOut>" → "#5A6874"

class StepRail(ctk.CTkFrame):
    """4 voci numerate; la voce attiva ha barra vermiglia 3px."""
    def __init__(self, master, steps: list[str], on_select): ...
    def set_active(self, index: int) -> None: ...

class QueueRow(ctk.CTkFrame):
    """numero + sport + file + [modifica][rimuovi]; altezza 48."""
    def __init__(self, master, index: int, sport: str, filename: str, on_edit, on_remove): ...

class PreviewTree(ctk.CTkTextbox):
    """Anteprima iniezione: testo Atkinson, sola lettura, 240 px."""
```

`Section` sostituisce `Card` (`app_builder_ui.py:180-230`) ma non usa `corner_radius`: le sezioni si
separano con una regola da 1px (`--line`). Il pannello `--surface` si usa solo per la colonna destra.

## 3. Passo 1 · Identità

| Riga | Widget | Note |
|---|---|---|
| Titolo | `CTkLabel` 24/700 | "Passo 1 · Identità" |
| Nome app | `Field(kind="entry")` | `textvariable=app_name_var`; obbligatorio |
| Sport | `Field(kind="entry")` | obbligatorio |
| Lingua contenuti | `Field(kind="combobox")` | Italiano, English, Español, Français, Deutsch |
| Documento | `Field` + `CTkButton("Scegli file")` + label file | dialog `askopenfilename`, stessi filtri di `app_builder_ui.py:858-867` |
| Azioni | `CTkButton` quiet "Indietro" + pieno "Avanti" | `Esc` = indietro, `Ctrl+Invio` = avanti |

Validazione inline: il `Field` chiama `set_error` e riceve il focus. Nessun `messagebox`
(`app_builder_ui.py:980-996`).

## 4. Passo 2 · Motore

| Riga | Widget | Note |
|---|---|---|
| Provider | `Field(kind="combobox")` | 7 provider + "Inserimento manuale" |
| Modello | `Field(kind="combobox")` | lista esistente + manuale |
| Chiave API | `Field(kind="entry", show="*")` | vuota ammessa per locale |
| Temperatura | `CTkSlider` 0-1 + valore meta | oppure `Field` numerico; il tooltip resta |
| Prova | `CTkButton` quiet "Prova connessione" | esito in `InlineFeedback` |
| Azioni | quiet "Indietro" + pieno "Avanti" | |

## 5. Passo 3 · Contenuti

Due sotto-colonne dentro la colonna form (480):

```
┌ MODULI (180) ──────┬ EDITOR (300) ────────────┐
│ Personalità      •  │ Generato con AI | Scrivo io │
│ Onboarding          │ ┌───────────────────────┐ │
│ Profilo cliente     │ │ (editor, se manuale)  │ │
│ Contesto RAG        │ └───────────────────────┘ │
│ Logica bottoni      │                           │
│ Variabili           │                           │
│ Metriche            │                           │
│ Obiettivo primario  │                           │
└─────────────────────┴───────────────────────────┘
```

| Widget | Note |
|---|---|
| `CTkFrame` + 8 `CTkButton` quiet allineati a sinistra | l'attivo ha barra vermiglia a sinistra |
| `CTkSegmentedButton(["Genera con AI", "Scrivo io"])` | sostituisce i 7 segmented identici |
| `CTkTextbox` altezza 200, Atkinson 12 | visibile solo in "Scrivo io" |
| `CTkLabel` meta con conteggio caratteri | 13px `--ink-3` |
| `Field` obiettivo primario | in fondo, dentro la stessa sezione |

Il widget del modulo cambia senza ricreare la schermata: un solo editor riutilizzato, contenuto
salvato in un dizionario `module_contents[id]` al cambio. Oggi `_build_module_card` crea 7 textbox
sempre presenti (`app_builder_ui.py:377-384`): qui se ne crea uno.

## 6. Passo 4 · Export

Colonna form:

| Riga | Widget | Note |
|---|---|---|
| Sistema | `Field(kind="combobox")` | Windows / Linux / macOS / Tutti |
| Coda | `CTkScrollableFrame` con `QueueRow` | altezza 160, vuoto → `CTkLabel` "Nessun job in coda." |
| Aggiungi | `CTkButton` quiet "Aggiungi alla coda" | non pieno |
| Avvia | `CTkButton` pieno "Genera" | disabilitato durante la generazione |
| Interrompi | `CTkButton` quiet danger "Interrompi" | attivo solo durante |
| Avanzamento | `CTkProgressBar` determinata 0-1 + "3 di 12" | nuovo (C40) |
| Log | `CTkSwitch` "Log" + `CTkTextbox` 400 | il log resta nella colonna destra, non sotto il form |

Colonna destra, dall'alto:

| Blocco | Altezza | Contenuto |
|---|---|---|
| Anteprima iniezione | 240 | `PreviewTree` sola lettura: coppie chiave/valore di ciò che verrà scritto |
| Coda compatta | 160 | numero, sport, file, stato (in attesa / in corso / fatto / errore) |
| Log | resto | console Atkinson con scroll, autoscroll solo se l'utente è in fondo |

## 7. Threading e stato

- La generazione resta su un thread separato (come oggi). Le scritture UI passano da `self.after(0, …)`.
- `QueueRow` ha uno stato per job, usato dalla barra: `pending | running | done | error | cancelled`.
  Oggi lo stato esiste solo nel log.
- `Interrompi` imposta un `threading.Event`; la riga corrente diventa `cancelled` e la coda resta.
- `Genera` disabilitato = `CTkButton(state="disabled")` con testo "Generazione 3/12…". Il testo è
  l'unico indicatore: nessuna finestra modale.

## 8. Tastiera

| Tasto | Azione |
|---|---|
| `Tab` / `Shift+Tab` | passi → campi → azioni; ordine di creazione dei widget = ordine visivo |
| `Ctrl+Invio` | passo successivo |
| `Esc` | passo precedente, o annulla la modifica del campo attivo |
| `F5` | Genera |
| `Shift+F5` | Interrompi |
| `Fleccia su/giù` | cambia voce nell'indice moduli del passo 3 |

`CTkEntry` non ha focus nativo configurabile: il bordo di focus si applica con `bind` in `Field`
(vedi §2). Il focus ring deve essere visibile anche quando il campo è dentro un frame scrollabile.

## 9. Errori, senza modali

| Errore | Dove |
|---|---|
| Campo obbligatorio | sotto il campo, `--danger`, il campo riceve focus |
| File non leggibile | sotto il bottone "Scegli file" |
| Provider non raggiungibile | riga di esito della prova connessione |
| Job fallito | riga della coda in stato `error` + riga nel log con l'ultima riga di stack |
| Coda vuota | stato vuoto della sezione coda con azione "Vai al passo 1" |
| Generazione in corso | bottone disabilitato + barra, nessun avviso |

Sostituisce i `messagebox` a `app_builder_ui.py:980, 985, 994, 1077, 1143, 1149, 1312, 1324`.

## 10. Dimensioni e scala

| Elemento | Altezza | Font |
|---|---|---|
| Header | 56 | 24/700 |
| Voce del rail passi | 44 | 13/400 |
| Campo (input) | 40 | 12/400 |
| Etichetta campo | 20 | 12/400 |
| Riga coda | 48 | 12/400 + 16/700 per il numero |
| Bottone | 40 (primario 44) | 16/700 (primario 18/700) |
| Console | 400 | 12 Atkinson |

Padding: 16 orizzontale nel form, 12 tra campi, 24 tra sezioni. Nessun `pady=15` sparso: le costanti
vivono in un dizionario `SPACE = {1:4, 2:8, 3:12, 4:16, 5:24, 6:32}`.

## 11. Cosa resta identico

Logica di generazione, `config_inject.py`, `generate_config.py`, i valori predefiniti dei moduli
(`_DEFAULT_CONTENTS`), i filtri del file dialog, gli ID di localizzazione EN/IT. Il ridisegno tocca
solo la costruzione dei widget e i punti di feedback.
