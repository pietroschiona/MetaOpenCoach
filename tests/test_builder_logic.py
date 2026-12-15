"""Unit tests for the pure logic extracted from the desktop builder.

The GUI itself cannot run headless (no display), so every rule that used to
live inside Tk callbacks is factored into ``src_python/builder_logic.py``:
name sanitisation, worker environment construction, child-process targeting,
validation and path helpers. These tests pin the behaviour without Tk.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOGIC_PATH = ROOT / "src_python" / "builder_logic.py"
INJECT_PATH = ROOT / "src_python" / "config_inject.py"
BUILDER_PATH = ROOT / "src_python" / "app_builder_ui.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def logic():
    return _load("builder_logic", LOGIC_PATH)


# ---------------------------------------------------------------------------
# Name sanitisation (must match config_inject, which owns the real output path)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "name",
    ["MenteD", "My App!", "  spaced  ", "a/b\\c", "Café", "___", ""],
)
def test_sanitize_app_name_matches_config_inject(logic, name):
    inject = _load("config_inject_sanitize", INJECT_PATH)
    expected = inject.sanitize_app_name_for_path(name, "")
    assert logic.sanitize_app_name(name) == expected


def test_sanitize_app_name_fallback_is_generated_app(logic):
    assert logic.sanitize_app_name("!!!") == "generated_app"


# ---------------------------------------------------------------------------
# Worker environment: the App Name override must reach the backend
# ---------------------------------------------------------------------------

def _settings(**overrides):
    settings = {
        "sport": "MMA",
        "app_name": "MenteD",
        "url": "http://localhost:1234/v1",
        "key": "secret",
        "model": "qwen",
        "provider": "lmstudio",
        "temperature": "0.4",
        "os_key": "linux",
        "app_language": "Italiano",
        "primary_goal": "weight",
        "module_modes": {"system_prompt": "manual"},
        "module_contents": {"system_prompt": "MY PROMPT"},
    }
    settings.update(overrides)
    return settings


def test_build_worker_env_forwards_app_name_override(logic):
    env = logic.build_worker_env({"PATH": "/bin"}, _settings())
    assert env["APP_NAME"] == "MenteD"
    assert env["SPORT_NAME"] == "MMA"
    assert env["AI_BASE_URL"] == "http://localhost:1234/v1"
    assert env["OS_TARGET"] == "linux"
    assert env["APP_LANGUAGE"] == "Italiano"


def test_build_worker_env_injects_manual_module(logic):
    env = logic.build_worker_env({}, _settings())
    assert env["MANUAL_SYSTEM_PROMPT"] == "MY PROMPT"


def test_build_worker_env_removes_stale_manual_module(logic):
    base = {"MANUAL_SYSTEM_PROMPT": "STALE", "PATH": "/bin"}
    settings = _settings(module_modes={"system_prompt": "auto"})
    env = logic.build_worker_env(base, settings)
    assert "MANUAL_SYSTEM_PROMPT" not in env


def test_build_worker_env_does_not_mutate_base(logic):
    base = {"PATH": "/bin"}
    logic.build_worker_env(base, _settings())
    assert base == {"PATH": "/bin"}


# ---------------------------------------------------------------------------
# Defect 1: the manual progress module must reach config_inject as
# PROGRESS_MODE=manual, and manual without HTML must fail loudly.
# ---------------------------------------------------------------------------

def test_build_worker_env_sets_progress_mode_manual(logic):
    html = '<div class="field-row"><input id="prova-field"></div>'
    settings = _settings(
        progress_mode="manual",
        custom_progress_html=html,
        module_modes={"metrics": "manual"},
        module_contents={"metrics": html},
    )
    env = logic.build_worker_env({}, settings)
    assert env["PROGRESS_MODE"] == "manual"
    assert env["CUSTOM_PROGRESS_HTML"] == html


def test_build_worker_env_sets_progress_mode_auto(logic):
    settings = _settings(progress_mode="auto")
    env = logic.build_worker_env({"CUSTOM_PROGRESS_HTML": "STALE"}, settings)
    assert env["PROGRESS_MODE"] == "auto"
    assert "CUSTOM_PROGRESS_HTML" not in env


def test_build_worker_env_infers_progress_mode_from_metrics_module(logic):
    html = '<div class="field-row"></div>'
    settings = _settings(
        module_modes={"metrics": "manual"}, module_contents={"metrics": html}
    )
    settings.pop("progress_mode", None)
    env = logic.build_worker_env({}, settings)
    assert env["PROGRESS_MODE"] == "manual"
    assert env["CUSTOM_PROGRESS_HTML"] == html


def test_build_worker_env_rejects_manual_progress_without_html(logic):
    settings = _settings(
        progress_mode="manual",
        custom_progress_html="",
        module_modes={"metrics": "manual"},
        module_contents={},
    )
    with pytest.raises(ValueError, match="CUSTOM_PROGRESS_HTML"):
        logic.build_worker_env({}, settings)


# ---------------------------------------------------------------------------
# Child-process targeting: never kill every Node process on the machine
# ---------------------------------------------------------------------------

class _FakeProcess:
    def __init__(self, pid: int, wait_error=None):
        self.pid = pid
        self._wait_error = wait_error

    def wait(self, timeout=None):
        if self._wait_error is not None:
            raise self._wait_error
        return 0


def test_terminate_windows_targets_pid_only(logic):
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    logic.terminate_process_tree(
        _FakeProcess(1234), "win32", run=fake_run, sleep=lambda _s: None
    )

    assert calls == [["taskkill", "/F", "/T", "/PID", "1234"]]
    flat = " ".join(" ".join(c) for c in calls)
    assert "/IM" not in flat
    assert "node.exe" not in flat


def test_terminate_posix_uses_process_group(logic):
    signals = []

    def fake_killpg(pgid, sig):
        signals.append((pgid, sig))

    logic.terminate_process_tree(
        _FakeProcess(4321),
        "linux",
        getpgid=lambda pid: 4321,
        killpg=fake_killpg,
        sleep=lambda _s: None,
    )

    assert signals == [(4321, logic.signal.SIGTERM)]


def test_terminate_posix_escalates_to_sigkill(logic):
    signals = []
    proc = _FakeProcess(4321, wait_error=subprocess.TimeoutExpired("x", 3))

    logic.terminate_process_tree(
        proc,
        "linux",
        getpgid=lambda pid: 999,
        killpg=lambda pgid, sig: signals.append((pgid, sig)),
        sleep=lambda _s: None,
    )

    assert signals == [(999, logic.signal.SIGTERM), (999, logic.signal.SIGKILL)]


def test_builder_has_no_system_wide_kill(tmp_path):
    source = BUILDER_PATH.read_text(encoding="utf-8")
    assert "pkill" not in source
    assert '"/IM"' not in source
    assert "kill_zombies" not in source


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [("0.6", 0.6), ("0", 0.0), ("1", 1.0), ("0.25", 0.25)])
def test_parse_temperature_accepts_range(logic, raw, expected):
    ok, value = logic.parse_temperature(raw)
    assert ok is True
    assert value == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["", "abc", "-0.1", "1.1", "nan", "inf", "0,6", None])
def test_parse_temperature_rejects_invalid(logic, raw):
    assert logic.parse_temperature(raw) == (False, None)


@pytest.mark.parametrize(
    "url,valid",
    [
        ("https://example.com/v1", True),
        ("http://localhost:1234/v1", True),
        ("https://", False),
        ("localhost:1234", False),
        ("ftp://example.com", False),
        ("http://exa mple.com", False),
        ("", False),
    ],
)
def test_is_valid_base_url(logic, url, valid):
    assert logic.is_valid_base_url(url) is valid


@pytest.mark.parametrize(
    "path,valid",
    [
        ("doc.pdf", True),
        ("DOC.DOCX", True),
        ("notes.md", True),
        ("notes.txt", True),
        ("virus.exe", False),
        ("no_extension", False),
    ],
)
def test_is_supported_document(logic, path, valid):
    assert logic.is_supported_document(path) is valid


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

def test_unique_destination_avoids_collision(logic, tmp_path):
    original = tmp_path / "plan.pdf"
    original.write_text("x", encoding="utf-8")
    first = logic.unique_destination(str(tmp_path), "plan.pdf")
    assert Path(first).name == "plan_1.pdf"
    Path(first).write_text("x", encoding="utf-8")
    second = logic.unique_destination(str(tmp_path), "plan.pdf")
    assert Path(second).name == "plan_2.pdf"


def test_unique_destination_keeps_free_name(logic, tmp_path):
    target = logic.unique_destination(str(tmp_path), "plan.pdf")
    assert Path(target).name == "plan.pdf"


# ---------------------------------------------------------------------------
# Window geometry: never larger than the screen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "screen,expected_max",
    [((1366, 768), (1366, 768)), ((1920, 1080), (1280, 860)), ((800, 600), (800, 600))],
)
def test_compute_window_geometry_fits_screen(logic, screen, expected_max):
    width, height = logic.compute_window_geometry(*screen)
    assert 0 < width <= expected_max[0]
    assert 0 < height <= expected_max[1]


# ---------------------------------------------------------------------------
# Localized provider / OS options and canonical round-trips
# ---------------------------------------------------------------------------

def test_default_os_key(logic):
    assert logic.default_os_key("linux") == "linux"
    assert logic.default_os_key("darwin") == "macos"
    assert logic.default_os_key("win32") == "windows"


@pytest.mark.parametrize("lang", ["IT", "EN"])
def test_provider_label_round_trip(logic, lang):
    for key in logic.PROVIDER_URLS:
        label = logic.provider_label(key, lang)
        assert logic.canonical_provider(label, lang) == key
    manual = logic.provider_label("manual", lang)
    assert logic.canonical_provider(manual, lang) == "manual"


@pytest.mark.parametrize("lang", ["IT", "EN"])
def test_os_label_round_trip(logic, lang):
    for key in ("windows", "linux", "macos", "all"):
        label = logic.os_label(key, lang)
        assert logic.canonical_os(label, lang) == key


# ---------------------------------------------------------------------------
# Backend output parsing and OS actions
# ---------------------------------------------------------------------------

def test_parse_output_folder_and_artifact(logic):
    folder = logic.parse_output_folder("  Files are located in folder: '/tmp/out/MenteD'")
    assert folder == "/tmp/out/MenteD"
    artifact = logic.parse_artifact_path("  [OK] Artifact ready: /tmp/out/MenteD/dist/MenteD")
    assert artifact == "/tmp/out/MenteD/dist/MenteD"
    assert logic.parse_output_folder("noise") is None
    assert logic.parse_artifact_path("noise") is None


def test_parse_output_folder_keeps_apostrophes(logic):
    """Defect 6: '/tmp/o'brien' must not be cut at the inner quote."""
    line = "  Files are located in folder: '/tmp/o'brien/AppDiProva'"
    assert logic.parse_output_folder(line) == "/tmp/o'brien/AppDiProva"


# ---------------------------------------------------------------------------
# Defect 2: "Avvia app" must never pick an artifact from another app/OS.
# ---------------------------------------------------------------------------

def _make_app(tmp_path, folder_name, package_name, artifacts):
    folder = tmp_path / folder_name
    dist = folder / "dist"
    dist.mkdir(parents=True)
    (folder / "package.json").write_text(
        json.dumps({"name": package_name}), encoding="utf-8"
    )
    for name in artifacts:
        (dist / name).write_text("", encoding="utf-8")
    return folder


def test_parse_artifact_path_filters_expected_folder(logic, tmp_path):
    folder = _make_app(tmp_path, "AppA", "appa", ["appa-linux-x64"])
    other = _make_app(tmp_path, "AppB", "appb", ["appb-linux-x64"])

    good = folder / "dist" / "appa-linux-x64"
    foreign = other / "dist" / "appb-linux-x64"
    assert (
        logic.parse_artifact_path(
            f"[OK] Artifact ready: {foreign}", folder=str(folder), os_key="linux"
        )
        is None
    )
    assert (
        logic.parse_artifact_path(
            f"[OK] Artifact ready: {good}", folder=str(folder), os_key="linux"
        )
        == str(good)
    )


def test_parse_artifact_path_picks_current_os_when_all(logic, tmp_path):
    folder = _make_app(
        tmp_path,
        "AppA",
        "appa",
        ["appa-win.exe", "appa-linux", "appa-macos"],
    )
    dist = folder / "dist"
    assert (
        logic.parse_artifact_path(
            f"[OK] Artifact ready: {dist / 'appa-win.exe'}",
            folder=str(folder),
            os_key="all",
            platform="linux",
        )
        is None
    )
    assert (
        logic.parse_artifact_path(
            f"[OK] Artifact ready: {dist / 'appa-linux'}",
            folder=str(folder),
            os_key="all",
            platform="linux",
        )
        == str(dist / "appa-linux")
    )


def test_select_artifact_accepts_real_multi_os_dist(logic, tmp_path):
    """pkg multi-OS emits <name>-win.exe / <name>-linux / <name>-macos."""
    folder = _make_app(
        tmp_path,
        "AppA",
        "appa",
        ["appa-win.exe", "appa-linux", "appa-macos"],
    )

    selected = logic.select_artifact(str(folder), "all", platform="linux")

    assert selected is not None
    assert Path(selected).name == "appa-linux"


def test_artifact_candidates_match_real_pkg_output(logic, tmp_path):
    folder = _make_app(tmp_path, "AppA", "appa", [])

    assert logic.artifact_candidates(str(folder), "windows") == [
        "appa-win.exe",
        "appa-win-x64.exe",
        "appa-win-arm64.exe",
        "appa.exe",
    ]
    assert logic.artifact_candidates(str(folder), "linux") == [
        "appa-linux",
        "appa-linux-x64",
        "appa-linux-arm64",
        "appa",
    ]
    assert logic.artifact_candidates(str(folder), "macos") == [
        "appa-macos",
        "appa-macos-x64",
        "appa-macos-arm64",
        "appa",
    ]


def test_select_artifact_returns_none_when_missing(logic, tmp_path):
    folder = _make_app(tmp_path, "AppA", "appa", [])
    assert logic.select_artifact(str(folder), "linux") is None


def test_select_artifact_rejects_ambiguous_candidates(logic, tmp_path):
    folder = _make_app(
        tmp_path, "AppA", "appa", ["appa-linux-x64", "appa"]
    )
    with pytest.raises(ValueError, match="[Aa]mbiguous"):
        logic.select_artifact(str(folder), "linux")


# ---------------------------------------------------------------------------
# Defect 3: closing the window must wait for termination (bounded).
# ---------------------------------------------------------------------------

def test_shutdown_process_waits_for_termination(logic):
    done = []

    def terminate(process, platform):
        time.sleep(0.05)
        done.append("terminated")
        return True

    completed = logic.shutdown_process(
        object(), "linux", terminate=terminate, timeout=2.0
    )
    assert completed is True
    assert done == ["terminated"]


def test_shutdown_process_reports_timeout(logic):
    release = threading.Event()

    def terminate(process, platform):
        release.wait(1.0)

    try:
        completed = logic.shutdown_process(
            object(), "linux", terminate=terminate, timeout=0.1
        )
        assert completed is False
    finally:
        release.set()


def test_on_close_uses_bounded_synchronous_shutdown():
    source = BUILDER_PATH.read_text(encoding="utf-8")
    assert "logic.shutdown_process" in source


# ---------------------------------------------------------------------------
# Defect 4: a stale batch_end must not clear the queue of a newer batch.
# ---------------------------------------------------------------------------

def test_batch_guard_stale_batch_end_keeps_current_queue(logic):
    guard = logic.BatchGuard()
    first = guard.start()
    queue_a = ["A"]
    assert logic.apply_batch_event(guard, queue_a, first, "batch_end") is True
    assert queue_a == []

    second = guard.start()
    queue_b = ["B"]
    assert logic.apply_batch_event(guard, queue_b, first, "batch_end") is False
    assert queue_b == ["B"]
    assert logic.apply_batch_event(guard, queue_b, second, "batch_end") is True
    assert queue_b == []


def test_batch_guard_ignores_stale_non_terminal_events(logic):
    guard = logic.BatchGuard()
    first = guard.start()
    second = guard.start()
    queue_b = ["B"]
    assert logic.apply_batch_event(guard, queue_b, first, "item_state") is False
    assert queue_b == ["B"]
    assert logic.apply_batch_event(guard, queue_b, second, "item_state") is True
    assert queue_b == ["B"]


@pytest.mark.parametrize(
    "platform,expected",
    [
        ("linux", ["xdg-open", "/tmp/app"]),
        ("darwin", ["open", "/tmp/app"]),
        ("win32", ["cmd", "/c", "start", "", "/tmp/app"]),
    ],
)
def test_open_path_command(logic, platform, expected):
    assert logic.open_path_command("/tmp/app", platform) == expected


def test_launch_app_command(logic):
    assert logic.launch_app_command("/tmp/app", "linux") == ["/tmp/app"]
    assert logic.launch_app_command("/tmp/app", "darwin") == ["open", "/tmp/app"]
    assert logic.launch_app_command("/tmp/app", "win32") == ["/tmp/app"]


def test_queue_item_uses_app_name_override(logic):
    item = logic.QueueItem("MMA", "/tmp/doc.pdf", {"app_name": "MenteD"})
    assert item.app_name == "MenteD"
    assert item.state == "pending"
    empty = logic.QueueItem("MMA", "/tmp/doc.pdf", {})
    assert empty.app_name == "MMA"


# ---------------------------------------------------------------------------
# Defect 2: one invalid app must not abort the whole batch nor lie about it.
# The worker loop is driven directly (no Tk instance, no display).
# ---------------------------------------------------------------------------

def _load_builder_module():
    """Import app_builder_ui so its unbound worker methods can be exercised."""
    src = str(ROOT / "src_python")
    inserted = src not in sys.path
    if inserted:
        sys.path.insert(0, src)
    try:
        return _load("app_builder_ui_under_test", BUILDER_PATH)
    finally:
        if inserted:
            sys.path.remove(src)


class _FakeButton:
    def __init__(self):
        self.options = []

    def configure(self, **kwargs):
        self.options.append(kwargs)


class _FakeBuildProcess:
    def __init__(self):
        self.returncode = 0
        self.stdout = iter(["[OK] fake build output\n"])

    def wait(self):
        return 0

    def poll(self):
        return self.returncode


class _FakeWorkerUI:
    """Minimal object exposing only what process_queue_worker touches."""

    def __init__(self, module, items, guard):
        self.module = module
        self.generation_queue = items
        self.is_cancelled = False
        self.current_process = None
        self._batch_guard = guard
        self._start_lock = threading.Lock()
        self.btn_generate = _FakeButton()
        self.events = []

    def _batch_cancelled(self, batch_id):
        return self.module.AppBuilderUI._batch_cancelled(self, batch_id)

    def _worker_emit(self, batch_id, kind, payload=None):
        data = dict(payload or {})
        data["batch_id"] = batch_id
        self.events.append((kind, data))


def test_worker_isolates_invalid_app_and_reports_real_counts(tmp_path, monkeypatch):
    """Defect 2: 3 queued apps, the first is invalid -> 2 built, errors=1."""
    builder = _load_builder_module()
    logic_mod = builder.logic
    monkeypatch.setattr(builder, "DATA_INPUT_DIR", str(tmp_path / "data_input"))

    popens = []

    def fake_popen(args, **kwargs):
        process = _FakeBuildProcess()
        popens.append(process)
        return process

    monkeypatch.setattr(builder.subprocess, "Popen", fake_popen)

    docs = []
    for index in range(3):
        doc = tmp_path / f"doc{index}.txt"
        doc.write_text("contenuto", encoding="utf-8")
        docs.append(str(doc))

    invalid = {
        "os_key": "linux",
        "progress_mode": "manual",
        "custom_progress_html": "",
        "module_modes": {"metrics": "manual"},
        "module_contents": {},
    }
    valid = {"os_key": "linux", "progress_mode": "auto"}

    guard = logic_mod.BatchGuard()
    batch_id = guard.start()
    items = [
        logic_mod.QueueItem("SportUno", docs[0], dict(invalid)),
        logic_mod.QueueItem("SportDue", docs[1], dict(valid)),
        logic_mod.QueueItem("SportTre", docs[2], dict(valid)),
    ]
    ui = _FakeWorkerUI(builder, items, guard)

    builder.AppBuilderUI.process_queue_worker(ui, batch_id)

    batch_end = [data for kind, data in ui.events if kind == "batch_end"]
    assert len(batch_end) == 1
    payload = batch_end[0]
    assert payload["success"] == 2
    assert payload["errors"] == 1
    assert payload["total"] == 3
    assert len(payload["results"]) == 3
    assert payload["results"][0]["ok"] is False
    assert [r["ok"] for r in payload["results"][1:]] == [True, True]
    assert len(popens) == 2
    assert items[0].state == "error"
    assert [item.state for item in items[1:]] == ["done", "done"]


class _FakeOutputProcess:
    """Fake orchestrator process printing the lines of a multi-OS build."""

    def __init__(self, lines):
        self.returncode = 0
        self.stdout = iter(lines)

    def wait(self):
        return 0

    def poll(self):
        return self.returncode


def test_worker_reports_real_multi_os_artifact_as_done(tmp_path, monkeypatch):
    """A real pkg multi-OS dist must land in results as done, not error."""
    builder = _load_builder_module()
    logic_mod = builder.logic
    monkeypatch.setattr(builder, "DATA_INPUT_DIR", str(tmp_path / "data_input"))
    app_dir = tmp_path / "AppA"
    (app_dir / "dist").mkdir(parents=True)
    (app_dir / "package.json").write_text(
        json.dumps({"name": "appa"}), encoding="utf-8"
    )
    artifact = app_dir / "dist" / "appa-linux"
    artifact.write_text("", encoding="utf-8")

    lines = [
        f"  Files are located in folder: '{app_dir}'\n",
        f"  [OK] Artifact ready: {artifact}\n",
    ]
    monkeypatch.setattr(
        builder.subprocess, "Popen", lambda args, **kwargs: _FakeOutputProcess(lines)
    )

    doc = tmp_path / "doc.txt"
    doc.write_text("contenuto", encoding="utf-8")

    guard = logic_mod.BatchGuard()
    batch_id = guard.start()
    items = [
        logic_mod.QueueItem("SportUno", str(doc), {"os_key": "all", "progress_mode": "auto"})
    ]
    ui = _FakeWorkerUI(builder, items, guard)

    builder.AppBuilderUI.process_queue_worker(ui, batch_id)

    payload = [data for kind, data in ui.events if kind == "batch_end"][0]
    assert payload["success"] == 1
    assert payload["errors"] == 0
    assert payload["results"][0]["ok"] is True
    assert payload["results"][0]["artifact"].endswith("appa-linux")
    assert items[0].state == "done"


# ---------------------------------------------------------------------------
# Defect 5: the STOP watchdog must not fake idle while the process lives.
# ---------------------------------------------------------------------------

class _LongLivedProcess:
    def __init__(self):
        self.returncode = None

    def poll(self):
        return self.returncode


class _FakeWorkerThread:
    def __init__(self, alive=True):
        self.alive = alive

    def is_alive(self):
        return self.alive


class _FakeWatchdogUI:
    def __init__(self, module, process, guard):
        self.module = module
        self.is_processing = True
        self.is_cancelled = False
        self._blocked = False
        self.current_process = process
        self._batch_guard = guard
        self._start_lock = threading.Lock()
        self._worker_thread = _FakeWorkerThread(True)
        self.btn_generate = _FakeButton()
        self.after_callbacks = []
        self.reset_calls = 0
        self.logs = []

    def append_log(self, text):
        self.logs.append(text)

    def _S(self, key):
        return key

    def after(self, _ms, callback):
        self.after_callbacks.append(callback)

    def _reset_controls(self):
        self.reset_calls += 1

    def _recheck_blocked(self, process):
        return self.module.AppBuilderUI._recheck_blocked(self, process)


def test_watchdog_blocks_until_process_is_really_dead(monkeypatch):
    """Defect 5: expired STOP stays blocked, kills the tree, only then idles."""
    builder = _load_builder_module()
    process = _LongLivedProcess()
    guard = builder.logic.BatchGuard()
    guard.start()
    ui = _FakeWatchdogUI(builder, process, guard)
    killed = []
    monkeypatch.setattr(
        builder.logic,
        "terminate_process_tree",
        lambda proc, _platform: killed.append(proc),
    )

    builder.AppBuilderUI._cancel_watchdog(ui, guard.current)

    assert ui._blocked is True
    assert ui.is_processing is True
    assert ui.current_process is process
    assert killed == [process]
    assert guard.current == 2  # bumped: late events of the stuck batch are stale
    assert ui.after_callbacks, "watchdog must re-check instead of declaring idle"
    assert ui.reset_calls == 0
    assert any(opt.get("state") == "disabled" for opt in ui.btn_generate.options)

    # The process dies but its worker thread lingers: still blocked.
    process.returncode = 1
    ui.after_callbacks[0]()
    assert ui._blocked is True
    assert ui.is_processing is True
    assert ui.reset_calls == 0

    # Worker joins: only now may the UI leave the blocked state.
    ui._worker_thread.alive = False
    ui.after_callbacks[1]()

    assert ui._blocked is False
    assert ui.is_processing is False
    assert ui.current_process is None
    assert ui.reset_calls == 1


def test_watchdog_blocks_when_process_is_none_but_worker_lives(monkeypatch):
    """Defect 4: copy stuck with no child process must not fake idle."""
    builder = _load_builder_module()
    guard = builder.logic.BatchGuard()
    guard.start()
    ui = _FakeWatchdogUI(builder, None, guard)
    killed = []
    monkeypatch.setattr(
        builder.logic,
        "terminate_process_tree",
        lambda proc, _platform: killed.append(proc),
    )

    builder.AppBuilderUI._cancel_watchdog(ui, guard.current)

    assert ui._blocked is True
    assert ui.is_processing is True
    assert ui.current_process is None
    assert killed == []
    assert guard.current == 2
    assert ui.after_callbacks, "watchdog must re-check instead of declaring idle"
    assert ui.reset_calls == 0
    assert any(opt.get("state") == "disabled" for opt in ui.btn_generate.options)

    # Worker still alive: remain blocked.
    ui.after_callbacks[0]()
    assert ui._blocked is True
    assert ui.is_processing is True
    assert ui.reset_calls == 0
    assert len(ui.after_callbacks) == 2

    # Worker finished: only now leave the blocked state.
    ui._worker_thread.alive = False
    ui.after_callbacks[1]()

    assert ui._blocked is False
    assert ui.is_processing is False
    assert ui.current_process is None
    assert ui.reset_calls == 1


def test_on_close_shuts_down_process_even_when_not_processing(monkeypatch):
    """Defect 5: closing always terminates a live child, not only mid-batch."""
    builder = _load_builder_module()
    process = object()
    shutdowns = []
    monkeypatch.setattr(
        builder.logic,
        "shutdown_process",
        lambda proc, _platform: shutdowns.append(proc) or True,
    )
    ui = SimpleNamespace(
        is_processing=False,
        current_process=process,
        _closing=False,
        _poll_after_id=None,
        append_log=lambda _text: None,
        after_cancel=lambda _after_id: None,
        destroy=lambda: None,
    )

    builder.AppBuilderUI._on_close(ui)

    assert shutdowns == [process]
    assert ui.current_process is None
