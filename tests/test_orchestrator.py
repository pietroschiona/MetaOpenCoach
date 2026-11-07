"""Regression tests for src_python/orchestrator.py.

Guards against the truncated-function defect: a botched edit deleted the body
of kill_exe_locks() and left an orphan code fragment, breaking the whole batch
pipeline with IndentationError before any generation could start.
"""
import importlib.util
from pathlib import Path

import pytest

ORCHESTRATOR_PATH = Path(__file__).resolve().parents[1] / "src_python" / "orchestrator.py"


def _load_orchestrator():
    spec = importlib.util.spec_from_file_location("orchestrator", ORCHESTRATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_orchestrator_source_compiles():
    """AC-1: the module must be syntactically valid (no IndentationError)."""
    source = ORCHESTRATOR_PATH.read_text(encoding="utf-8")
    compile(source, str(ORCHESTRATOR_PATH), "exec")


def test_kill_exe_locks_kills_node_and_sleeps(monkeypatch):
    """AC-2: kill_exe_locks() terminates node.exe on Windows, then waits."""
    orchestrator = _load_orchestrator()

    calls = []

    def fake_run(args, **kwargs):
        calls.append(("run", args))

    def fake_sleep(seconds):
        calls.append(("sleep", seconds))

    monkeypatch.setattr(orchestrator.sys, "platform", "win32")
    monkeypatch.setattr(orchestrator.subprocess, "run", fake_run)
    monkeypatch.setattr(orchestrator.time, "sleep", fake_sleep)

    orchestrator.kill_exe_locks()

    assert ("run", ["taskkill", "/F", "/IM", "node.exe", "/T"]) in calls
    assert ("sleep", 1) in calls


def test_kill_exe_locks_skips_taskkill_off_windows(monkeypatch):
    """AC-3: on non-Windows platforms only the release delay runs."""
    orchestrator = _load_orchestrator()

    calls = []

    def fake_run(args, **kwargs):
        calls.append(("run", args))

    monkeypatch.setattr(orchestrator.sys, "platform", "linux")
    monkeypatch.setattr(orchestrator.subprocess, "run", fake_run)
    monkeypatch.setattr(orchestrator.time, "sleep", lambda s: calls.append(("sleep", s)))

    orchestrator.kill_exe_locks()

    assert calls == [("sleep", 1)]


def test_build_executables_sequential_is_defined():
    """AC-4: the sequential build entry point used by __main__ still exists."""
    orchestrator = _load_orchestrator()
    assert callable(orchestrator.build_executables_sequential)
