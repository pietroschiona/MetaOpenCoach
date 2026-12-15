"""Fase 4: il JS delle pagine è stato spostato senza perdere logica.

Il confronto guarda la logica, non i byte: dal blocco `<script>` originale di ogni pagina
si estraggono i simboli che contano (funzioni dichiarate, id consultati, eventi ascoltati,
endpoint chiamati, selettori usati) e si verifica che il file spostato li contenga ancora
tutti. Le etichette, i colori e i token di tema possono cambiare; un simbolo no.

Il confronto letterale usato durante la migrazione è stato sostituito perché la UI ora
riceve correzioni vere (guardie sugli elementi, apertura della scheda atleta da URL) e
ogni correzione andava registrata come eccezione una per una.
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
LEGACY = HERE / "legacy" / "template_core" / "metaopencoach_base" / "public"
TARGETS = {
    "index.html": "assistant.js",
    "clients.html": "clients.js",
    "dashboard.html": "dashboard.js",
    "settings.html": "settings.js",
}
# Il tema non vive piu' in settings.js: un solo listener in rail.js per tutte
# le pagine (difetto: doppio listener). Il pannello admin duplicato e' stato
# rimosso: la creazione account passa da un solo flusso (difetto: azioni duplicate).
SHARED_SOURCES = {"settings.js": ("rail.js",)}
REMOVED_ON_PURPOSE = {
    "settings.js": {"id:add-user-btn", "id:add-user-modal"},
}


def biggest_script(page: str) -> str:
    text = (LEGACY / page).read_text(encoding="utf-8", errors="replace")
    blocks = [
        match.group(1)
        for match in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", text, re.DOTALL)
        if match.group(1).strip()
    ]
    return max(blocks, key=len).strip()


def logic_tokens(source: str) -> set[str]:
    tokens: set[str] = set()
    for match in re.finditer(r"function\s+(\w+)", source):
        tokens.add("function:" + match.group(1))
    for match in re.finditer(r"getElementById\(\s*['\"]([\w-]+)['\"]\s*\)", source):
        tokens.add("id:" + match.group(1))
    for match in re.finditer(r"addEventListener\(\s*['\"](\w+)", source):
        tokens.add("event:" + match.group(1))
    for match in re.finditer(r"['\"](/api/[\w/:-]+)['\"]", source):
        tokens.add("api:" + match.group(1))
    for match in re.finditer(r"querySelector(?:All)?\(\s*['\"]([^'\"]+)['\"]\s*\)", source):
        tokens.add("selector:" + match.group(1))
    return tokens


def test_no_logic_is_lost_in_the_move() -> None:
    for page, name in TARGETS.items():
        legacy = logic_tokens(biggest_script(page))
        moved = logic_tokens((BUILD / "js" / name).read_text(encoding="utf-8", errors="replace"))
        for shared in SHARED_SOURCES.get(name, ()):
            moved |= logic_tokens((BUILD / "js" / shared).read_text(encoding="utf-8", errors="replace"))
        lost = {
            token
            for token in legacy - moved
            if "${" not in token and token not in REMOVED_ON_PURPOSE.get(name, set())
        }
        assert not lost, f"{name}: logica del blocco originale di {page} non più presente: {sorted(lost)}"


def test_assistant_js_contains_the_documented_fix() -> None:
    moved = (BUILD / "js" / "assistant.js").read_text(encoding="utf-8", errors="replace")
    assert "function setChatHint(text)" in moved, "assistant.js: manca setChatHint"
    assert "Nessun atleta in roster" in moved, "assistant.js: manca l'avviso roster vuoto"
    assert "Nessun atleta selezionato" in moved, "assistant.js: manca l'avviso di invio bloccato"


def test_athlete_page_opens_the_athlete_from_the_url() -> None:
    """La scheda atleta si apre da `?id=`, senza passare da un elenco nascosto."""
    moved = (BUILD / "js" / "clients.js").read_text(encoding="utf-8", errors="replace")
    assert "urlParams.get('id')" in moved, "clients.js: non legge ?id="
    assert not (BUILD / "js" / "athlete-adapter.js").exists(), (
        "athlete-adapter.js non serve più: la scheda atleta si apre da sola"
    )
