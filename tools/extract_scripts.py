"""Estrae i blocchi script inline delle pagine legacy nei moduli js/ del build."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
OUT = ROOT / "docs" / "ui-redesign" / "build" / "public" / "js"

TARGETS = {
    "index.html": "assistant.js",
    "clients.html": "clients.js",
    "dashboard.html": "dashboard.js",
    "settings.html": "settings.js",
}


def blocks(source: str) -> list[str]:
    return [
        match.group(1)
        for match in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", source, re.DOTALL)
        if match.group(1).strip()
    ]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for page, name in TARGETS.items():
        source = (PUBLIC / page).read_text(encoding="utf-8", errors="replace")
        found = blocks(source)
        if not found:
            raise SystemExit(f"{page}: nessuno script inline")
        biggest = max(found, key=len)
        (OUT / name).write_text(biggest.strip() + "\n", encoding="utf-8")
        print(f"{name}: {len(biggest.splitlines())} righe")


if __name__ == "__main__":
    main()
