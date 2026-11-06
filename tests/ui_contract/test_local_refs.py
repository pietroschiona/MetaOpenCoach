"""Ogni src/href locale verso un asset deve puntare a un file che esiste."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
REF = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""")
SKIP_PREFIXES = ("http://", "https://", "//", "data:", "mailto:", "#", "javascript:")


def dead_refs(public: Path) -> list[str]:
    offenders = []
    for path in sorted(public.rglob("*")):
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        for raw in REF.findall(path.read_text(encoding="utf-8", errors="replace")):
            value = raw.strip()
            if not value or value.startswith(SKIP_PREFIXES):
                continue
            if "${" in value or "[" in value or "{" in value:
                continue
            clean = value.split("?")[0].split("#")[0]
            if not clean or clean.endswith(".html"):
                continue
            # JS/CSS referenze si risolvono dalla radice public (pagina che li carica).
            base = public if path.suffix in {".js", ".css"} else path.parent
            target = (base / clean.lstrip("/")).resolve()
            if not target.exists():
                offenders.append(f"{path.relative_to(public).as_posix()}: {value}")
    return offenders


def test_public_local_refs_exist() -> None:
    offenders = dead_refs(PUBLIC)
    assert not offenders, f"riferimenti locali morti: {offenders}"


def test_build_local_refs_exist() -> None:
    assert BUILD.exists(), "build/public assente"
    offenders = dead_refs(BUILD)
    assert not offenders, f"riferimenti locali morti in build: {offenders}"
