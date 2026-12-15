"""Gli asset pkg non devono includere .env: finirebbe dentro l'eseguibile."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PKG = ROOT / "template_core" / "metaopencoach_base" / "package.json"


def _pkg_assets(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("pkg", {}).get("assets", [])


def test_template_pkg_assets_exclude_dotenv() -> None:
    assets = _pkg_assets(TEMPLATE_PKG)
    assert "public/**/*" in assets
    assert not any(".env" in asset for asset in assets)


def test_generated_pkg_assets_exclude_dotenv(generated) -> None:
    app, _ = generated
    assets = _pkg_assets(app / "package.json")
    assert "public/**/*" in assets
    assert not any(".env" in asset for asset in assets)
