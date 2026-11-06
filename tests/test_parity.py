"""Dopo la promozione, build e public devono essere identici per sha256."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
MARKER = ROOT / "docs" / "ui-redesign" / "build" / "PROMOTED"


def hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.mark.skipif(not MARKER.exists(), reason="promozione non ancora eseguita")
def test_build_and_public_are_identical() -> None:
    assert hashes(BUILD) == hashes(PUBLIC)
