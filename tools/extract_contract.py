"""Estrae il contratto DOM dal codice attuale e scrive `contract.json`.

Il contratto è congelato: descrive gli id, i segnaposto, gli endpoint e gli hook di classe
che le pagine nuove devono conservare. Non legge `build/`.
"""

from __future__ import annotations

import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
OUT = ROOT / "tests" / "ui_contract" / "contract.json"

PAGES = {
    "assistente.html": "index.html",
    "roster.html": "clients.html",
    "scheda-atleta.html": "clients.html",
    "panoramica.html": "dashboard.html",
    "impostazioni.html": "settings.html",
    "onboarding.html": "index.html",
}

ROSTER_IDS = {
    "sidebar-toggle",
    "btn-view-grid",
    "btn-view-names",
    "btn-view-recent",
    "client-search",
    "client-sort",
    "client-list",
    "add-new-client-btn",
    "view-filter-btn",
}
ONBOARDING_IDS = {
    "api-key-modal",
    "modal-api-form",
    "modal-ai-provider",
    "modal-api-key",
    "modal-ai-url",
    "modal-ai-model",
    "modal-url-group",
    "modal-model-group",
    "modal-feedback",
    "key-help",
}
REF_PATTERNS = [
    re.compile(r"getElementById\(\s*['\"]([^'\"]+)['\"]"),
    re.compile(r"querySelector(?:All)?\(\s*['\"]#([^'\".,\s]+)"),
    re.compile(r"document\.forms\[\s*['\"]([^'\"]+)['\"]"),
]
NAME_PATTERN = re.compile(
    r"<(?:input|select|textarea|form)\b[^>]*\bname=[\"']([^\"']+)[\"']", re.IGNORECASE
)
FETCH = re.compile(r"fetch\(\s*[`'\"]([^`'\"]+)[`'\"]", re.DOTALL)
METHOD = re.compile(r"method\s*:\s*['\"](\w+)['\"]")


class _Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self._inside = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self._inside = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._inside:
            self.blocks.append("".join(self._buf))
            self._inside = False

    def handle_data(self, data: str) -> None:
        if self._inside:
            self._buf.append(data)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self.blocks.append("")


def referenced_ids(source: str) -> list[str]:
    found: set[str] = set()
    for pattern in REF_PATTERNS:
        found.update(pattern.findall(source))
    found.update(NAME_PATTERN.findall(source))
    return sorted(ident for ident in found if not ident.endswith("-") and ident != "viewport")


def classify(page: str, ident: str) -> str:
    if page == "index.html":
        return "onboarding.html" if ident in ONBOARDING_IDS else "assistente.html"
    if page == "clients.html":
        return "roster.html" if ident in ROSTER_IDS else "scheda-atleta.html"
    return {
        "dashboard.html": "panoramica.html",
        "settings.html": "impostazioni.html",
    }[page]


def script_hashes(source: str) -> dict[str, str]:
    parser = _Scripts()
    parser.feed(source)
    return {
        f"script-{index}": hashlib.sha256(text.encode("utf-8")).hexdigest()
        for index, text in enumerate(parser.blocks, 1)
    }


def main() -> None:
    ids = {target: set() for target in PAGES}
    endpoints = {target: [] for target in PAGES}
    classes = set()
    placeholders: dict[str, int] = {}
    sentinels = []

    for target, source_page in PAGES.items():
        source = (PUBLIC / source_page).read_text(encoding="utf-8", errors="replace")
        for ident in referenced_ids(source):
            ids[classify(source_page, ident)].add(ident)
        for match in FETCH.finditer(source):
            window = source[match.end() : match.end() + 300]
            method = METHOD.search(window)
            endpoints[target].append(
                {
                    "url": match.group(1),
                    "method": method.group(1).upper() if method else "GET",
                }
            )
        for hook in re.findall(r"class=[\"']([^\"']+)", source):
            classes.update(part for part in hook.split() if part.startswith(("auth-", "theme-", "feedback")))
        for token in ("[APP_NAME]", "CaliCoach1.0_LANG", "[PRIMARY_GOAL_KEY]"):
            placeholders[token] = placeholders.get(token, 0) + source.count(token)
        for marker in (
            "PROFILE_QUESTIONS_START",
            "PROFILE_QUESTIONS_END",
            "PRIMARY_GOAL_KEY_START",
            "PRIMARY_GOAL_KEY_END",
            "PRIMARY_GOAL_KEY_RAW",
        ):
            if marker in source and marker not in sentinels:
                sentinels.append(marker)

    extra_hooks = [
        ".auth-gated",
        ".auth-visible",
        ".theme-toggle",
        "#toast-container",
        ".feedback",
        ".prompt-btn",
        ".view-filter-btn",
        ".section-title",
    ]
    contract = {
        "version": 1,
        "ids_referenced": {target: sorted(values) for target, values in ids.items()},
        "extra_ids": {
            "onboarding.html": ["first-run-form"],
            "assistente.html": ["chat-title"],
            "roster.html": [],
            "scheda-atleta.html": ["athlete-title", "chart-table"],
            "panoramica.html": [],
            "impostazioni.html": ["settings-tabs", "login-remember", "tab-engine", "tab-account", "tab-data"],
        },
        "sentinels": sentinels,
        "placeholders": placeholders,
        "endpoints": {
            target: [
                item
                for item in values
                if item["url"].startswith("/api/")
                and (
                    target != "onboarding.html"
                    or item["url"].startswith(("/api/settings/ai-config", "/api/auth"))
                )
            ]
            for target, values in endpoints.items()
        },
        "class_hooks": extra_hooks,
        "files": [
            "onboarding.html",
            "assistente.html",
            "roster.html",
            "scheda-atleta.html",
            "panoramica.html",
            "impostazioni.html",
            "css/tokens.css",
            "css/app.css",
            "components.html",
        ],
        "script_hash": {
            target: script_hashes(
                (PUBLIC / source_page).read_text(encoding="utf-8", errors="replace")
            )
            for target, source_page in PAGES.items()
        },
    }
    OUT.write_text(json.dumps(contract, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"contract.json: {sum(len(v) for v in ids.values())} id, {len(contract['endpoints'])} pagine")


if __name__ == "__main__":
    main()
