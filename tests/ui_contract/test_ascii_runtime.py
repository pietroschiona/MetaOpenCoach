"""Gli asset web a runtime devono essere ASCII-only.

Requisito del cliente: pagine, script e CSS spediti non devono contenere emoji,
glifi decorativi o lettere accentate. L'utente vede solo testo ASCII, anche su
code page Windows e terminali che non rendono Unicode.

Il controllo guarda la fonte runtime (`docs/ui-redesign/build/public/`), non la
copia promossa: `tests/ui_contract/test_build_parity.py` verifica gia' che i due
alberi siano identici, quindi non lo ripetiamo qui.

Sono esclusi i vendor minificati (`marked.min.js`, `chart.min.js`) e per
costruzione i binari (font, immagini): si scansionano solo `.html`, `.js`, `.css`.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
SUFFIXES = {".html", ".js", ".css"}
EXCLUDED_NAMES = {"marked.min.js", "chart.min.js"}


def non_ascii_offenders() -> list[str]:
    offenders: list[str] = []
    for path in sorted(BUILD.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        if path.name in EXCLUDED_NAMES:
            continue
        text = path.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for column, char in enumerate(line, start=1):
                if ord(char) > 0x7F:
                    relative = path.relative_to(ROOT).as_posix()
                    offenders.append(
                        f"{relative}:{line_number}:{column}: "
                        f"U+{ord(char):04X} {char!r}"
                    )
    return offenders


def test_runtime_assets_are_ascii_only() -> None:
    offenders = non_ascii_offenders()
    assert not offenders, "caratteri non-ASCII negli asset runtime:\n" + "\n".join(
        offenders
    )
