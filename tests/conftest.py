"""Harness condiviso: esegue src_python/config_inject.py reale dentro tmp_path."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FIXTURE = ROOT / "tests" / "fixtures" / "generation" / "config_test.py"


def _load_fixture():
    spec = importlib.util.spec_from_file_location("config_test_fixture", CONFIG_FIXTURE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def cfg():
    return _load_fixture()


def _generate(
    base: Path,
    env_extra: dict[str, str],
    config_text: str | None = None,
    mutate=None,
    require_app: bool = True,
):
    work = base / "work"
    (work / "src_python").mkdir(parents=True)
    shutil.copy2(ROOT / "src_python" / "config_inject.py", work / "src_python" / "config_inject.py")
    shutil.copytree(
        ROOT / "template_core" / "metaopencoach_base",
        work / "template_core" / "metaopencoach_base",
        ignore=shutil.ignore_patterns("node_modules", ".git", "test-results"),
    )
    out = work / "generated_output"
    out.mkdir()
    if config_text is None:
        shutil.copy2(CONFIG_FIXTURE, out / "config_test.py")
    else:
        (out / "config_test.py").write_text(config_text, encoding="utf-8")

    if mutate is not None:
        mutate(work)

    env = os.environ.copy()
    env.pop("CUSTOM_PROGRESS_HTML", None)
    env["PROGRESS_MODE"] = "auto"
    env.update(env_extra)

    proc = subprocess.run(
        [sys.executable, str(work / "src_python" / "config_inject.py"), "--file", "config_test.py"],
        cwd=str(work),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    app_dirs = [p for p in out.iterdir() if p.is_dir() and p.name != "__pycache__"]
    if require_app:
        assert len(app_dirs) == 1, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        return app_dirs[0], proc
    return (app_dirs[0] if len(app_dirs) == 1 else None), proc


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    return _generate(tmp_path_factory.mktemp("generation-auto"), {"PRIMARY_GOAL_KEY": "1rm"})


@pytest.fixture(scope="module")
def manual_generated(tmp_path_factory, cfg):
    return _generate(
        tmp_path_factory.mktemp("generation-manual"),
        {"PROGRESS_MODE": "manual", "CUSTOM_PROGRESS_HTML": cfg.CUSTOM_PROGRESS_HTML},
    )


@pytest.fixture
def generate_app(tmp_path):
    """Factory to build an app with a custom config, env, or mutated template."""
    counter = {"n": 0}

    def _build(env_extra=None, config_text=None, mutate=None, require_app=True):
        counter["n"] += 1
        return _generate(
            tmp_path / f"case{counter['n']}",
            env_extra or {},
            config_text=config_text,
            mutate=mutate,
            require_app=require_app,
        )

    return _build
