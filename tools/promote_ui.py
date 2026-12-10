"""Promozione del build UI nel template.

    python tools/promote_ui.py --check
    python tools/promote_ui.py --apply

`--check` esegue pytest e Playwright. `--apply` copia build/public sopra
template_core/metaopencoach_base/public e riscrive freeze.json.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "template_core" / "metaopencoach_base"
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
PUBLIC = APP / "public"
MARKER = ROOT / "docs" / "ui-redesign" / "build" / "PROMOTED"


def run(command: list[str], cwd: Path) -> int:
    print("+", " ".join(command))
    return subprocess.call(command, cwd=cwd)


def check() -> int:
    pytest = run([sys.executable, "-m", "pytest", "tests/ui_contract", "-q"], ROOT)
    if pytest:
        return pytest
    # Su Windows il launcher si chiama playwright.cmd, su Linux/macOS playwright.
    launcher = "playwright.cmd" if os.name == "nt" else "playwright"
    return run(
        [str(APP / "node_modules" / ".bin" / launcher), "test", "tests/ui.spec.js", "--reporter=line"],
        APP,
    )


def apply() -> None:
    if not BUILD.exists():
        raise SystemExit("build/public assente")
    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    shutil.copytree(BUILD, PUBLIC)
    subprocess.check_call([sys.executable, str(ROOT / "tools" / "freeze_ui.py")], cwd=ROOT)
    MARKER.write_text("promoted\n", encoding="utf-8")
    files = sum(1 for path in PUBLIC.rglob("*") if path.is_file())
    print(f"promossi {files} file da {BUILD.relative_to(ROOT)} a {PUBLIC.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.check:
        raise SystemExit(check())
    apply()


if __name__ == "__main__":
    main()
