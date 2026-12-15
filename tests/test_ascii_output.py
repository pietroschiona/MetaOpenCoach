"""Client requirement: builder and console output are ASCII only.

Every user-visible or console string in the builder pipeline must avoid
emoji and non-ASCII symbols (Windows code pages, CI logs, terminal fonts).
The test walks the AST so comments are ignored, and skips docstrings so
internal documentation can stay in Italian.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "src_python" / "app_builder_ui.py",
    ROOT / "src_python" / "orchestrator.py",
    ROOT / "src_python" / "generate_config.py",
]


def _docstring_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            body = getattr(node, "body", [])
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                ids.add(id(body[0].value))
    return ids


def _non_ascii_literals(path: Path) -> list[tuple[int, str]]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    skip = _docstring_ids(tree)
    offenders: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if id(node) in skip:
            continue
        bad = sorted({ch for ch in node.value if ord(ch) > 127})
        if bad:
            offenders.append((node.lineno, "".join(bad)))
    return offenders


@pytest.mark.parametrize("path", TARGETS, ids=lambda p: p.name)
def test_python_string_literals_are_ascii(path):
    offenders = _non_ascii_literals(path)
    message = ", ".join(f"line {line}: {chars!r}" for line, chars in offenders)
    assert not offenders, f"non-ASCII string literals in {path.name}: {message}"


def test_launch_scripts_are_ascii():
    for name in ("start_here_linux.sh", "start_here_macos.command", "start_here_windows.bat"):
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        assert all(ord(ch) < 128 for ch in text), f"non-ASCII bytes in {name}"


def test_launch_scripts_are_robust():
    """Launchers must work from any cwd, use a venv and check the toolchain."""
    posix = {
        "start_here_linux.sh": ROOT / "start_here_linux.sh",
        "start_here_macos.command": ROOT / "start_here_macos.command",
    }
    for name, path in posix.items():
        text = path.read_text(encoding="utf-8")
        assert 'cd "$SCRIPT_DIR"' in text, f"{name}: non entra nella propria cartella"
        assert ".venv" in text, f"{name}: nessun ambiente virtuale"
        assert "command -v python3" in text, f"{name}: nessun controllo di python3"
        assert "command -v node" in text, f"{name}: nessun controllo di node"
        assert "pause_on_error" in text, f"{name}: gli errori chiudono il terminale"

    windows = (ROOT / "start_here_windows.bat").read_text(encoding="utf-8")
    assert "cd /d \"%~dp0\"" in windows, "windows: non entra nella propria cartella"
    assert ".venv" in windows, "windows: nessun ambiente virtuale"
    assert "where python" in windows, "windows: nessun controllo di python"
    assert "where node" in windows, "windows: nessun controllo di node"
    assert ":error" in windows and "pause" in windows, "windows: nessuna pausa sugli errori"


@pytest.mark.skipif(os.name != "posix", reason="permessi POSIX")
def test_posix_launchers_are_executable():
    for name in ("start_here_linux.sh", "start_here_macos.command"):
        mode = (ROOT / name).stat().st_mode
        assert mode & 0o111, f"{name}: bit eseguibile assente"
