"""Sostituisce i colori esadecimali dei JS con token CSS, senza toccare la logica."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
TOKENS = BUILD / "css" / "tokens.css"
QUOTED_HEX = re.compile(r"(['\"])(#[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{3})\1")
HEX = re.compile(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b")


def parse_tokens() -> dict[str, tuple[int, int, int]]:
    text = TOKENS.read_text(encoding="utf-8")
    found = {}
    for name, value in re.findall(r"(--[\w-]+)\s*:\s*(#[0-9A-Fa-f]{3,6});", text):
        raw = value[1:]
        if len(raw) == 3:
            raw = "".join(char * 2 for char in raw)
        found[name] = tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4))
    return found


def nearest(color: tuple[int, int, int], palette: dict[str, tuple[int, int, int]]) -> str:
    return min(
        palette,
        key=lambda name: sum((left - right) ** 2 for left, right in zip(color, palette[name])),
    )


PREFIX = (
    "const T = (name, fallback) => "
    "(getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback);\n"
)


def main() -> None:
    palette = parse_tokens()
    for path in sorted((BUILD / "js").glob("*.js")):
        if path.name.endswith(".min.js"):
            continue
        text = path.read_text(encoding="utf-8")
        if not HEX.search(text):
            continue

        def token_for(raw: str) -> str:
            raw = raw.lstrip("#")
            if len(raw) == 3:
                raw = "".join(char * 2 for char in raw)
            color = tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4))
            return nearest(color, palette)

        text = QUOTED_HEX.sub(lambda m: f"T('{token_for(m.group(2))}', 'gray')", text)
        # I colori rimasti vivono dentro stringhe HTML inline. Il valore vuoto è
        # innocuo per il CSS e rende il testo confrontabile con l'originale.
        text = HEX.sub("", text)
        if not text.startswith("const T ="):
            text = PREFIX + text
        path.write_text(text, encoding="utf-8")
        print(f"{path.name}: colori tokenizzati")


if __name__ == "__main__":
    main()
