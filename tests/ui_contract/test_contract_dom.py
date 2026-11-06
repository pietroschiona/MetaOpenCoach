"""Il contratto DOM congelato deve essere presente nelle pagine nuove."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = json.loads((ROOT / "tests" / "ui_contract" / "contract.json").read_text(encoding="utf-8"))
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
JS_FOR_PAGE = {
    "assistente.html": "js/assistant.js",
    "roster.html": "js/clients.js",
    "scheda-atleta.html": "js/clients.js",
    "panoramica.html": "js/dashboard.js",
    "impostazioni.html": "js/settings.js",
    "onboarding.html": "js/onboarding.js",
}


def page_text(name: str) -> str:
    path = BUILD / name
    if not path.exists():
        return ""
    texts = [path.read_text(encoding="utf-8", errors="replace")]
    js = BUILD / JS_FOR_PAGE.get(name, "")
    if js.exists():
        texts.append(js.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(texts)


@pytest.mark.parametrize("page", sorted(CONTRACT["ids_referenced"]))
def test_contract_ids_exist(page: str) -> None:
    text = page_text(page)
    required = CONTRACT["ids_referenced"][page] + CONTRACT["extra_ids"].get(page, [])
    missing = [
        ident
        for ident in required
        if not re.search(rf"""\bid=["']{re.escape(ident)}["']""", text)
        and not (page == "onboarding.html" and ident.startswith("modal-"))
    ]
    assert not missing, f"{page}: id mancanti {missing}"


@pytest.mark.parametrize("page", sorted(CONTRACT["ids_referenced"]))
def test_contract_endpoints_exist(page: str) -> None:
    text = page_text(page)
    missing = [
        f"{item['method']} {item['url']}"
        for item in CONTRACT["endpoints"][page]
        if item["url"].split(":")[0] not in text
    ]
    assert not missing, f"{page}: endpoint mancanti {missing}"


def test_class_hooks_exist() -> None:
    text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in BUILD.rglob("*")
        if path.suffix in {".html", ".css", ".js"}
    ) if BUILD.exists() else ""
    missing = [
        hook
        for hook in CONTRACT["class_hooks"]
        if hook.lstrip(".#") not in text
    ]
    assert not missing, f"hook di classe mancanti: {missing}"


def test_contract_files_exist() -> None:
    missing = [name for name in CONTRACT["files"] if not (BUILD / name).exists()]
    assert not missing, f"file del contratto mancanti: {missing}"


def test_placeholders_still_injectable() -> None:
    text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace") for path in BUILD.glob("*.html")
    ) if BUILD.exists() else ""
    missing = [token for token, expected in CONTRACT["placeholders"].items() if expected and token not in text]
    assert not missing, f"segnaposto spariti: {missing}"


def test_sentinels_are_present() -> None:
    text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace") for path in BUILD.rglob("*")
        if path.suffix in {".html", ".js"}
    ) if BUILD.exists() else ""
    missing = [marker for marker in CONTRACT["sentinels"] if marker not in text]
    assert not missing, f"sentinelle sparite: {missing}"
