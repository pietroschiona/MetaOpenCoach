# Mockup

> Questi sono mockup di design, non screenshot dell'app in esecuzione. Gli screenshot reali e
> aggiornati delle sei pagine sono in [`docs/assets/screenshots/`](../../assets/screenshots/) e
> nella galleria [`docs/gallery.md`](../../gallery.md).

Venti PNG esportati da FigCraft, scala 1:1 sul desktop e 2× sul mobile. I file SVG che li hanno
generati vivono nella cartella temporanea della sessione: non sono versionati. La fonte di verità
resta `tokens.css` + `04-schermate.md`; se un PNG diverge da un documento, vince il documento.

## Schermate richieste

| File | Schermata | Sezione di `04-schermate.md` | Misura |
|---|---|---|---|
| `01-primo-avvio.png` | Primo avvio · Motore AI | 1 | 1440×900 |
| `02-assistente-vuoto.png` | Assistente, stato vuoto | 2 | 1440×900 |
| `03-assistente-conversazione.png` | Assistente, conversazione | 2 | 1440×900 |
| `04-roster-lista.png` | Roster, vista lista | 3 | 1440×900 |
| `07-scheda-atleta.png` | Scheda atleta | 4 | 1440×1000 |
| `08-panoramica.png` | Panoramica | 5 | 1440×900 |
| `12-compilatore-passo-1.png` | Compilatore, passo 1 | 9-12 | 1440×900 |
| `13-compilatore-passo-2.png` | Compilatore, passo 2 | 9-12 | 1440×900 |
| `14-compilatore-passo-3.png` | Compilatore, passo 3 | 9-12 | 1440×900 |
| `15-compilatore-passo-4.png` | Compilatore, passo 4 | 9-12 | 1440×900 |

Nota: `07`, `12-15` e `19` precedono W120-W122 e C41-C42. Il delta sta in `04-schermate.md`,
che resta la fonte di verità quando documento e PNG divergono.

## Varianti in più

| File | Cosa aggiunge |
|---|---|
| `05-roster-griglia.png` | Roster in griglia (≤ 9 atleti) |
| `06-roster-recenti.png` | Roster in "Recenti" |
| `09-impostazioni-motore.png` | Impostazioni · Motore AI (pannello isolato) |
| `10-impostazioni-account.png` | Impostazioni · Account |
| `11-impostazioni-dati.png` | Impostazioni · Dati |
| `16-componenti.png` | Foglio componenti: token, tipografia, controlli, badge |

## Mobile (390×844 a 2×)

| File | Schermata |
|---|---|
| `17-mobile-assistente.png` | Assistente |
| `18-mobile-roster.png` | Roster |
| `19-mobile-scheda.png` | Scheda atleta |
| `20-mobile-impostazioni.png` | Impostazioni |

## Verifica fatta sui PNG

- Tutti i frame sono 1440×900 (scheda 1000, componenti 1060); il mobile è 780×1688, cioè 390×844 a 2×.
- Testo dentro il frame: nessuna coordinata fuori tela, nessuna stima di overflow oltre il bordo destro.
- Import in FigCraft senza avvisi: si risolve solo Atkinson Hyperlegible (Regular e Bold), il fondo pagina
  è `#14181C` sul desktop e i token arrivano da `tokens.css`.
