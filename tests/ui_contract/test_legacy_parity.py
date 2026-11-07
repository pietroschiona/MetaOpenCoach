"""Parità bidirezionale: ogni controllo dell'UI originale ha una casa nella nuova.

L'UI originale (quattro pagine legacy) è stata riscritta in pagine nuove con etichette
in italiano. Il confronto quindi non guarda i testi, ma gli identificatori stabili:
gli `id` degli elementi e i `value` delle `<option>`. Un controllo legacy può sparire
solo se è elencato in `legacy_removed.json` con una motivazione.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
LEGACY = HERE / "legacy" / "template_core" / "metaopencoach_base" / "public"
REMOVED = HERE / "legacy_removed.json"

# Pagine legacy -> pagine che oggi ne ospitano le funzioni.
MAPPING = {
    "index.html": ("assistente.html",),
    "clients.html": ("roster.html", "scheda-atleta.html"),
    "dashboard.html": ("panoramica.html",),
    "settings.html": ("impostazioni.html",),
}


class Controls(HTMLParser):
    """Raccoglie id degli elementi e i value delle option, per select."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.selects: dict[str, set[str]] = {}
        self._open_select: str | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        element_id = attributes.get("id")
        if element_id:
            self.ids.append(element_id)
        if tag == "select":
            self._open_select = element_id
            if element_id:
                self.selects.setdefault(element_id, set())
        elif tag == "option" and self._open_select:
            self.selects[self._open_select].add(attributes.get("value") or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._open_select = None


def scan(path: Path) -> Controls:
    parser = Controls()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    return parser


def new_ui() -> tuple[set[str], dict[str, set[str]]]:
    ids: set[str] = set()
    selects: dict[str, set[str]] = {}
    for page in sorted(PUBLIC.glob("*.html")):
        scanned = scan(page)
        ids.update(scanned.ids)
        for select_id, values in scanned.selects.items():
            selects.setdefault(select_id, set()).update(values)
    return ids, selects


def removed() -> dict[str, str]:
    return json.loads(REMOVED.read_text(encoding="utf-8"))


def test_every_legacy_control_has_a_home() -> None:
    new_ids, _ = new_ui()
    justified = removed()
    orphans: list[str] = []
    for page in MAPPING:
        for element_id in scan(LEGACY / page).ids:
            if element_id.startswith("${"):
                continue  # id generati a runtime dal JS legacy
            if element_id not in new_ids and element_id not in justified:
                orphans.append(f"{page}: #{element_id}")
    assert not orphans, "controlli legacy spariti senza motivazione: " + ", ".join(orphans)


def test_every_declared_removal_is_justified_and_real() -> None:
    new_ids, _ = new_ui()
    justified = removed()
    for element_id, reason in justified.items():
        assert reason.strip(), f"#{element_id}: manca la motivazione"
        assert element_id not in new_ids, f"#{element_id}: dichiarato rimosso ma esiste ancora"


def test_select_options_survive_the_rewrite() -> None:
    """Ogni pagina che ospita una select deve offrire tutte le opzioni che il legacy offriva."""
    losses: list[str] = []
    pages = {p.name: scan(p) for p in sorted(PUBLIC.glob("*.html"))}
    for page in MAPPING:
        for select_id, values in scan(LEGACY / page).selects.items():
            for new_page, scanned in pages.items():
                if select_id not in scanned.selects:
                    continue
                lost = {v for v in values - scanned.selects[select_id] if v}
                if lost:
                    losses.append(f"{new_page}: #{select_id} ha perso {sorted(lost)}")
    assert not losses, "opzioni perse nella riscrittura: " + "; ".join(losses)


def test_no_page_repeats_an_id() -> None:
    duplicates: list[str] = []
    for path in sorted(PUBLIC.glob("*.html")):
        ids = scan(path).ids
        repeated = sorted({i for i in ids if ids.count(i) > 1})
        if repeated:
            duplicates.append(f"{path.name}: {repeated}")
    assert not duplicates, "id ripetuti nella stessa pagina: " + "; ".join(duplicates)


def test_athlete_page_has_no_hidden_duplicate_list() -> None:
    """La scheda atleta non deve tenere un elenco nascosto solo per far girare il vecchio script."""
    markup = (PUBLIC / "scheda-atleta.html").read_text(encoding="utf-8", errors="replace")
    assert "client-list-container" not in markup, (
        "scheda-atleta.html contiene ancora il blocco elenco nascosto: "
        "togliere il blocco e rendere clients.js tollerante alla sua assenza"
    )


def test_pages_are_reachable_from_the_rail() -> None:
    nav = (PUBLIC / "js" / "rail.js").read_text(encoding="utf-8", errors="replace")
    for page in {"roster.html", "panoramica.html", "assistente.html", "impostazioni.html"}:
        assert page in nav or all(
            page in (PUBLIC / html).read_text(encoding="utf-8", errors="replace")
            for html in ("roster.html", "panoramica.html", "assistente.html", "impostazioni.html")
        ), f"{page} non è raggiungibile"


def test_filter_toggle_is_wired() -> None:
    """`#sidebar-toggle` esiste nel roster: deve avere un gestore, non essere un pulsante morto."""
    markup = (PUBLIC / "roster.html").read_text(encoding="utf-8", errors="replace")
    assert 'id="sidebar-toggle"' in markup, "roster.html: manca il pulsante filtri"
    script = (PUBLIC / "js" / "roster.js").read_text(encoding="utf-8", errors="replace")
    assert "sidebar-toggle" in script, "roster.js: il pulsante filtri non ha un gestore"
