"""Fase 4: il JS delle pagine è stato spostato senza perdere logica.

Il confronto normalizza spazi e commenti. Le uniche differenze ammesse sono l'aspetto
(i colori: il legacy usava esadecimali, il build usa token tramite `T('--token', …)`;
i percorsi dei fogli di stile) e il fix "nessun atleta in roster" dentro `assistant.js`,
che viene annullato prima del confronto e verificato a parte da
`test_assistant_js_contains_the_documented_fix`.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
LEGACY = (
    Path(__file__).resolve().parent
    / "legacy"
    / "template_core"
    / "metaopencoach_base"
    / "public"
)
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
TARGETS = {
    "index.html": "assistant.js",
    "clients.html": "clients.js",
    "dashboard.html": "dashboard.js",
    "settings.html": "settings.js",
}


def biggest_script(page: str) -> str:
    text = (LEGACY / page).read_text(encoding="utf-8", errors="replace")
    blocks = [
        match.group(1)
        for match in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", text, re.DOTALL)
        if match.group(1).strip()
    ]
    return max(blocks, key=len).strip()


def normalise(source: str) -> str:
    source = re.sub(r"//.*$", "", source, flags=re.MULTILINE)
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    source = re.sub(r"#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b", "", source)
    source = re.sub(r"\bT\([^)]*\)", "''", source)
    source = re.sub(r'href="[^"]*"', "", source)
    source = re.sub(r"\s+", "", source)
    return source


def undo_documented_fix(source: str) -> str:
    """Rimuove il solo fix "nessun atleta in roster" da `assistant.js`."""
    source = re.sub(
        r"\n\s*const chatHint = document\.getElementById\('chat-hint'\);", "", source
    )
    source = re.sub(
        r"\n\s*function setChatHint\(text\) \{.*?\n\s*\}", "", source, flags=re.DOTALL
    )
    source = re.sub(
        r"\n\s*if \(allUsers\.length === 0\) \{.*?setChatHint\(''\);\s*\}",
        "",
        source,
        flags=re.DOTALL,
    )
    source = re.sub(
        r"if \(!msg\) return;\s*if \(!uid\) \{.*?return;\s*\}\s*setChatHint\(''\);",
        "if (!msg || !uid) return;",
        source,
        flags=re.DOTALL,
    )
    return source


def test_scripts_moved_verbatim_except_colors() -> None:
    for page, name in TARGETS.items():
        original = normalise(biggest_script(page))
        moved_text = (BUILD / "js" / name).read_text(encoding="utf-8", errors="replace")
        moved_text = re.sub(r"^const T = .*?\n", "", moved_text, count=1)
        if name == "assistant.js":
            moved_text = undo_documented_fix(moved_text)
        moved = normalise(moved_text)
        assert moved == original, f"{name}: logica diversa dal blocco originale di {page}"


def test_assistant_js_contains_the_documented_fix() -> None:
    moved = (BUILD / "js" / "assistant.js").read_text(encoding="utf-8", errors="replace")
    assert "function setChatHint(text)" in moved, "assistant.js: manca setChatHint"
    assert "Nessun atleta in roster" in moved, "assistant.js: manca l'avviso roster vuoto"
    assert "Nessun atleta selezionato" in moved, "assistant.js: manca l'avviso di invio bloccato"


def test_static_assets_are_unchanged() -> None:
    for name in ("chart.min.js", "marked.min.js"):
        source = PUBLIC / name
        built = BUILD / name
        assert built.exists(), f"{name} assente dal build"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == hashlib.sha256(
            built.read_bytes()
        ).hexdigest(), f"{name} modificato"


def test_e2e_suite_exists() -> None:
    assert (ROOT / "template_core" / "metaopencoach_base" / "tests" / "ui.spec.js").exists()
