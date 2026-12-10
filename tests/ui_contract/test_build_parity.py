"""Build e template devono restare identici: ogni divergenza e' rossa.

`freeze.json` congela il solo template e i test DOM/token leggono il build per
conto proprio: senza questo confronto una divergenza build/public passerebbe
verde. Il confronto usa la stessa normalizzazione LF del congelatore, cosi' un
checkout Windows non sembra una divergenza, e confronta anche l'elenco file.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"


def sha(path: Path) -> str:
    # Stessa normalizzazione di tools/freeze_ui.py: CRLF e LF congelano uguale.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): sha(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def mismatches(build: Path, public: Path) -> list[str]:
    left = manifest(build)
    right = manifest(public)
    problems = [
        f"solo in build: {name}" for name in sorted(left.keys() - right.keys())
    ]
    problems.extend(
        f"solo in public: {name}" for name in sorted(right.keys() - left.keys())
    )
    problems.extend(
        f"contenuto diverso: {name}"
        for name in sorted(left.keys() & right.keys())
        if left[name] != right[name]
    )
    return problems


def test_build_and_public_match_file_by_file() -> None:
    problems = mismatches(BUILD, PUBLIC)
    assert not problems, (
        "build/public e template_core/metaopencoach_base/public divergono; "
        "esegui `python tools/promote_ui.py --apply`:\n" + "\n".join(problems)
    )
