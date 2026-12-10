"""Congela contratto e sorgenti: una modifica senza manifest aggiornato è rossa."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
FREEZE = ROOT / "tests" / "ui_contract" / "freeze.json"


def sha(path: Path) -> str:
    # Byte normalizzati LF: stesso manifest su Windows (checkout CRLF) e Linux.
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def current() -> dict[str, str]:
    files = {"tests/ui_contract/contract.json": sha(ROOT / "tests" / "ui_contract" / "contract.json")}
    for path in sorted(PUBLIC.rglob("*")):
        if path.is_file():
            files[path.relative_to(ROOT).as_posix()] = sha(path)
    return files


def test_freeze_manifest_matches() -> None:
    saved = json.loads(FREEZE.read_text(encoding="utf-8"))
    assert saved == current(), (
        "contratto o sorgenti cambiati senza aggiornare freeze.json: "
        "esegui `python tools/freeze_ui.py`"
    )
