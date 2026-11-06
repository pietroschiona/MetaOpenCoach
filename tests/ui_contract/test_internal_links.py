"""Ogni pagina .html citata da href o da stringhe JS deve esistere in public/."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
HREF = re.compile(r"""href\s*=\s*["']([^"']+)["']""")
JS_STRING = re.compile(r"""(["'])([\w./-]+\.html(?:\?[^"']*)?)\1""")
EXCEPTIONS: set[str] = set()
MINIFIED = {"chart.min.js", "marked.min.js"}


def html_targets(text: str) -> list[str]:
    return [
        value.split("?")[0].split("#")[0]
        for value in HREF.findall(text)
        if ".html" in value and not value.startswith(("http://", "https://", "//"))
    ]


def js_targets(text: str) -> list[str]:
    return [
        match.group(2).split("?")[0].split("#")[0]
        for match in JS_STRING.finditer(text)
        if not match.group(2).startswith(("http://", "https://", "//"))
    ]


def broken(public: Path) -> list[str]:
    problems = []
    for path in sorted(public.rglob("*")):
        if path.suffix not in {".html", ".js"} or path.name in MINIFIED:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        targets = html_targets(text) if path.suffix == ".html" else js_targets(text)
        base = public if path.suffix == ".js" else path.parent
        for target in targets:
            if not target or target in EXCEPTIONS:
                continue
            if not (base / target.lstrip("/")).exists():
                problems.append(f"{path.relative_to(public).as_posix()}: {target}")
    return problems


def test_public_internal_links_exist() -> None:
    problems = broken(PUBLIC)
    assert not problems, f"link interni rotti: {problems}"


def test_build_internal_links_exist() -> None:
    assert BUILD.exists(), "build/public assente"
    problems = broken(BUILD)
    assert not problems, f"link interni rotti in build: {problems}"
