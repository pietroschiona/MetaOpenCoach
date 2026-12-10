"""Scrive il manifest sha256 di contratto e pubblici attuali."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
OUT = ROOT / "tests" / "ui_contract" / "freeze.json"


def sha(path: Path) -> str:
    # Hash sui byte normalizzati LF: lo stesso file deve congelare uguale
    # su Windows (checkout CRLF) e su Linux.
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    files = {"tests/ui_contract/contract.json": sha(ROOT / "tests" / "ui_contract" / "contract.json")}
    for path in sorted(PUBLIC.rglob("*")):
        if path.is_file():
            files[path.relative_to(ROOT).as_posix()] = sha(path)
    OUT.write_text(json.dumps(files, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"freeze.json: {len(files)} file")


if __name__ == "__main__":
    main()
