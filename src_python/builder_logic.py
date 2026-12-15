"""Pure helpers for the desktop builder (unit D).

The Tk window cannot be driven headless, so every deterministic rule lives
here: name sanitisation, worker environment construction, child-process
targeting, input validation and OS actions. Nothing in this module imports a
GUI toolkit or touches a live Tk object.
"""

import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from urllib.parse import urlparse

# module_id -> environment variable handed to generate_config.py
MODULE_ENV_MAP = {
    "system_prompt": "MANUAL_SYSTEM_PROMPT",
    "profile_questions": "MANUAL_PROFILE_QUESTIONS",
    "clients_profile_questions": "MANUAL_CLIENTS_PROFILE_QUESTIONS",
    "personalized_context": "MANUAL_PERSONALIZED_CONTEXT",
    "button_logic": "MANUAL_BUTTON_LOGIC",
    "variables": "MANUAL_VARIABLES",
    "metrics": "CUSTOM_PROGRESS_HTML",
}
MODULE_IDS = tuple(MODULE_ENV_MAP)

DOCUMENT_EXTENSIONS = (".pdf", ".docx", ".md", ".txt")

MIN_TEMPERATURE = 0.0
MAX_TEMPERATURE = 1.0

PROVIDER_URLS = {
    "lmstudio": "http://localhost:1234/v1",
    "ollama": "http://localhost:11434/v1",
    "openai": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "anthropic": "https://api.anthropic.com/v1",
}
PROVIDER_BACKENDS = {
    "lmstudio": "lmstudio",
    "ollama": "ollama",
    "openai": "openai",
    "groq": "groq",
    "gemini": "gemini",
    "anthropic": "anthropic",
    "manual": "openai",
}
PROVIDER_LABELS = {
    "IT": {
        "lmstudio": "LM Studio (locale)",
        "ollama": "Ollama (locale sul PC)",
        "openai": "OpenAI (cloud predefinito)",
        "groq": "Groq (cloud veloce)",
        "gemini": "Gemini (Google)",
        "anthropic": "Anthropic (Claude)",
        "manual": "Inserimento manuale...",
    },
    "EN": {
        "lmstudio": "LM Studio (local)",
        "ollama": "Ollama (local)",
        "openai": "OpenAI (cloud, default)",
        "groq": "Groq (fast cloud)",
        "gemini": "Gemini (Google)",
        "anthropic": "Anthropic (Claude)",
        "manual": "Manual entry...",
    },
}
OS_LABELS = {
    "IT": {
        "windows": "Windows (.exe)",
        "linux": "Linux (binario)",
        "macos": "macOS (binario)",
        "all": "Tutti e 3 (multi-OS)",
    },
    "EN": {
        "windows": "Windows (.exe)",
        "linux": "Linux (binary)",
        "macos": "macOS (binary)",
        "all": "All 3 (multi-OS)",
    },
}
STATE_LABELS = {
    "IT": {
        "pending": "in attesa",
        "running": "in corso",
        "done": "fatto",
        "error": "errore",
        "cancelled": "annullato",
    },
    "EN": {
        "pending": "pending",
        "running": "running",
        "done": "done",
        "error": "error",
        "cancelled": "cancelled",
    },
}


@dataclass
class QueueItem:
    """One job in the work queue, shared between worker and main thread."""

    sport: str
    doc_path: str
    settings: dict = field(default_factory=dict)
    state: str = "pending"
    output_dir: str = ""
    artifact: str = ""

    @property
    def app_name(self) -> str:
        return self.settings.get("app_name") or self.sport


@dataclass
class BatchGuard:
    """Epoch counter that keeps late events of an old batch out of the new one."""

    current: int = 0

    def start(self) -> int:
        self.current += 1
        return self.current

    def is_current(self, batch_id) -> bool:
        return batch_id == self.current


def apply_batch_event(guard: BatchGuard, queue_items, batch_id, kind: str) -> bool:
    """Apply a worker event only when it belongs to the current batch.

    Returns ``True`` when the event was accepted. A stale ``batch_end`` is
    ignored, so it can no longer clear the queue of the batch that replaced it.
    """
    if not guard.is_current(batch_id):
        return False
    if kind == "batch_end":
        queue_items.clear()
    return True


# ---------------------------------------------------------------------------
# Display-path helpers (must agree with config_inject)
# ---------------------------------------------------------------------------

def sanitize_app_name(name: str) -> str:
    """Sanitize an app name exactly like config_inject.sanitize_app_name_for_path."""
    safe = re.sub(r"[^\w\s\-]", "", name or "").strip()
    safe = safe.replace(" ", "_")
    safe = re.sub(r"_+", "_", safe).strip("_")
    if not safe:
        safe = "generated_app"
    return safe


def unique_destination(directory: str, filename: str) -> str:
    """Return a collision-safe path inside ``directory`` for ``filename``."""
    candidate = os.path.join(directory, filename)
    if not os.path.exists(candidate):
        return candidate
    stem, ext = os.path.splitext(filename)
    counter = 1
    while True:
        candidate = os.path.join(directory, f"{stem}_{counter}{ext}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


# ---------------------------------------------------------------------------
# Worker environment
# ---------------------------------------------------------------------------

def build_worker_env(base_env: dict, settings: dict) -> dict:
    """Build the environment for one orchestrator run.

    ``settings`` uses the canonical keys stored in ``QueueItem.settings``.
    The App Name override is forwarded as ``APP_NAME`` so generate_config can
    honour it instead of overwriting it with the sport name.
    """
    env = dict(base_env)
    env.update(
        {
            "SPORT_NAME": settings.get("sport", ""),
            "APP_NAME": (settings.get("app_name") or "").strip(),
            "AI_BASE_URL": settings.get("url", ""),
            "AI_API_KEY": settings.get("key", ""),
            "AI_MODEL": settings.get("model", ""),
            "AI_PROVIDER": settings.get("provider", "openai"),
            "AI_TEMPERATURE": settings.get("temperature", "0.6"),
            "OS_TARGET": settings.get("os_key", "windows"),
            "APP_LANGUAGE": settings.get("app_language", "Italiano"),
            "PRIMARY_GOAL_KEY": settings.get("primary_goal", "weight"),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "PYTHONUNBUFFERED": "1",
        }
    )

    modes = settings.get("module_modes") or {}
    contents = settings.get("module_contents") or {}
    for module_id, env_key in MODULE_ENV_MAP.items():
        if modes.get(module_id) == "manual" and contents.get(module_id):
            env[env_key] = contents[module_id]
        else:
            # AI mode or empty content: never let a stale override leak in.
            env.pop(env_key, None)

    # config_inject reads PROGRESS_MODE/CUSTOM_PROGRESS_HTML as a pair: without
    # the mode it silently keeps the default charts and drops the manual HTML.
    progress_mode = settings.get("progress_mode")
    if progress_mode is None:
        progress_mode = "manual" if modes.get("metrics") == "manual" else "auto"
    progress_mode = str(progress_mode).strip().lower() or "auto"
    if progress_mode not in ("auto", "manual"):
        raise ValueError(
            f"Invalid progress_mode {progress_mode!r}: expected 'auto' or 'manual'."
        )
    if progress_mode == "manual":
        html = settings.get("custom_progress_html") or contents.get("metrics") or ""
        if not str(html).strip():
            raise ValueError(
                "progress_mode=manual requires CUSTOM_PROGRESS_HTML: "
                "the manual progress module has no HTML to inject."
            )
        env["PROGRESS_MODE"] = "manual"
        env["CUSTOM_PROGRESS_HTML"] = html
    else:
        env["PROGRESS_MODE"] = "auto"
        env.pop("CUSTOM_PROGRESS_HTML", None)
    return env


# ---------------------------------------------------------------------------
# Child-process targeting
# ---------------------------------------------------------------------------

def terminate_process_tree(
    process,
    platform: str | None = None,
    *,
    run=subprocess.run,
    killpg=os.killpg,
    getpgid=os.getpgid,
    sleep=None,
    grace: float = 3.0,
) -> bool:
    """Terminate only the child started by the builder, never every Node.

    POSIX: the child is started with ``start_new_session=True``, so its PID is
    also the process-group id. ``killpg`` reaches the child and its descendants
    (node, pkg) but no unrelated process. SIGTERM first, SIGKILL after ``grace``.
    Windows: ``taskkill /T /PID <pid>`` targets that tree only.
    """
    if process is None:
        return False
    pid = getattr(process, "pid", None)
    if not pid:
        return False

    platform = platform or sys.platform
    if platform == "win32":
        kwargs = {}
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, **kwargs)
        return True

    try:
        pgid = getpgid(pid)
    except ProcessLookupError:
        return False

    try:
        killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return False

    try:
        process.wait(timeout=grace)
    except Exception:
        try:
            killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return True


def shutdown_process(
    process,
    platform: str | None = None,
    *,
    terminate=None,
    timeout: float = 5.0,
) -> bool:
    """Terminate the worker tree before the window is destroyed.

    The termination runs in a non-daemon thread and is joined for ``timeout``
    seconds, so an interpreter exit cannot kill it halfway. Returns ``True``
    only when termination completed; ``False`` means the caller must report a
    timeout instead of pretending the process is gone.
    """
    if process is None:
        return True
    terminate = terminate or terminate_process_tree
    state = {"done": False, "ok": False}

    def _run():
        try:
            terminate(process, platform)
            state["ok"] = True
        except Exception:  # pylint: disable=broad-exception-caught
            state["ok"] = False
        finally:
            state["done"] = True

    worker = threading.Thread(target=_run, name="builder-shutdown", daemon=False)
    worker.start()
    worker.join(timeout)
    return bool(state["done"] and state["ok"] and not worker.is_alive())


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def parse_temperature(raw) -> tuple[bool, float | None]:
    """Return ``(True, value)`` for a finite number in [0, 1], else ``(False, None)``."""
    if raw is None:
        return False, None
    text = str(raw).strip()
    if not text:
        return False, None
    try:
        value = float(text)
    except (TypeError, ValueError):
        return False, None
    if not math.isfinite(value):
        return False, None
    if value < MIN_TEMPERATURE or value > MAX_TEMPERATURE:
        return False, None
    return True, value


def is_valid_base_url(url: str) -> bool:
    """True for an absolute http(s) URL with a host and no whitespace."""
    if not url or any(ch.isspace() for ch in url):
        return False
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    return bool(parsed.netloc)


def is_supported_document(path: str) -> bool:
    """True when the reference document has a supported extension."""
    return os.path.splitext(path or "")[1].lower() in DOCUMENT_EXTENSIONS


# ---------------------------------------------------------------------------
# Window geometry
# ---------------------------------------------------------------------------

def compute_window_geometry(
    screen_width: int,
    screen_height: int,
    *,
    max_width: int = 1280,
    max_height: int = 860,
    min_width: int = 1000,
    min_height: int = 700,
    margin: int = 80,
) -> tuple[int, int]:
    """Return a window size that never exceeds the actual screen."""
    width = min(screen_width, max_width, max(min_width, screen_width - margin))
    height = min(screen_height, max_height, max(min_height, screen_height - margin))
    return max(1, int(width)), max(1, int(height))


# ---------------------------------------------------------------------------
# Localized options
# ---------------------------------------------------------------------------

def provider_label(key: str, lang: str) -> str:
    return PROVIDER_LABELS.get(lang, PROVIDER_LABELS["EN"]).get(key, key)


def canonical_provider(label: str, lang: str) -> str:
    labels = PROVIDER_LABELS.get(lang, PROVIDER_LABELS["EN"])
    for key, value in labels.items():
        if value == label:
            return key
    return label


def os_label(key: str, lang: str) -> str:
    return OS_LABELS.get(lang, OS_LABELS["EN"]).get(key, key)


def canonical_os(label: str, lang: str) -> str:
    labels = OS_LABELS.get(lang, OS_LABELS["EN"])
    for key, value in labels.items():
        if value == label:
            return key
    return label


def default_os_key(platform: str | None = None) -> str:
    platform = platform or sys.platform
    if platform == "win32":
        return "windows"
    if platform == "darwin":
        return "macos"
    return "linux"


def state_label(state: str, lang: str) -> str:
    return STATE_LABELS.get(lang, STATE_LABELS["EN"]).get(state, state)


# ---------------------------------------------------------------------------
# Backend output parsing
# ---------------------------------------------------------------------------

_OUTPUT_FOLDER_RE = re.compile(
    r"Files are located in folder:\s*'(.*)'\s*$", re.MULTILINE
)
_ARTIFACT_RE = re.compile(r"Artifact ready:\s*(.+?)\s*$")

_ARTIFACT_NAMES = {
    "windows": (
        "{base}-win.exe",
        "{base}-win-x64.exe",
        "{base}-win-arm64.exe",
        "{base}.exe",
    ),
    "linux": (
        "{base}-linux",
        "{base}-linux-x64",
        "{base}-linux-arm64",
        "{base}",
    ),
    "macos": (
        "{base}-macos",
        "{base}-macos-x64",
        "{base}-macos-arm64",
        "{base}",
    ),
}
_SAFE_PACKAGE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def parse_output_folder(line: str) -> str | None:
    match = _OUTPUT_FOLDER_RE.search(line or "")
    return match.group(1) if match else None


def current_os_key(os_key: str | None = None, platform: str | None = None) -> str:
    """Resolve a canonical OS key; ``all``/empty means the current platform."""
    key = (os_key or "").strip().lower()
    if key in _ARTIFACT_NAMES:
        return key
    if "win" in key:
        return "windows"
    if "linux" in key:
        return "linux"
    if "macos" in key or "darwin" in key:
        return "macos"
    platform = platform or sys.platform
    return {"win32": "windows", "darwin": "macos"}.get(platform, "linux")


def artifact_base_name(folder: str) -> str:
    """Executable base name: pkg uses package.json ``name``, else the folder."""
    package_path = os.path.join(folder, "package.json")
    try:
        with open(package_path, encoding="utf-8") as handle:
            name = str(json.load(handle).get("name") or "").strip()
        if name and _SAFE_PACKAGE_NAME.match(name):
            return name
    except (OSError, ValueError, AttributeError):
        pass
    return os.path.basename(os.path.normpath(folder))


def artifact_candidates(
    folder: str, os_key: str | None = None, platform: str | None = None
) -> list[str]:
    """File names pkg can produce for ``folder`` and the requested OS.

    pkg omits the arch when it is the target's default: a multi-OS build emits
    ``<base>-win.exe`` / ``<base>-linux`` / ``<base>-macos``, while a single
    target emits the plain ``<base>`` (``<base>.exe`` on Windows).
    """
    target = current_os_key(os_key, platform)
    base = artifact_base_name(folder)
    return [pattern.format(base=base) for pattern in _ARTIFACT_NAMES[target]]


def select_artifact(
    folder: str,
    os_key: str | None = None,
    platform: str | None = None,
    exists=os.path.isfile,
) -> str | None:
    """Return the one artifact for ``folder`` and the current target.

    Multi-OS builds prefer the suffixed name (``<base>-linux-x64``); single
    target builds prefer the plain name pkg emits. Two matching files are
    ambiguous and raise instead of guessing.
    """
    target = current_os_key(os_key, platform)
    key = (os_key or "").strip().lower()
    multi = "all" in key or "tutti" in key or not key
    candidates = artifact_candidates(folder, target, platform)
    ordered = candidates if multi else list(reversed(candidates))
    dist = os.path.join(folder, "dist")
    found = [
        os.path.join(dist, name)
        for name in ordered
        if exists(os.path.join(dist, name))
    ]
    if len(found) > 1:
        raise ValueError(
            f"Ambiguous artifact for '{os.path.basename(folder)}': {found}"
        )
    return found[0] if found else None


def parse_artifact_path(
    line: str,
    folder: str | None = None,
    os_key: str | None = None,
    platform: str | None = None,
) -> str | None:
    """Parse an ``Artifact ready:`` line, optionally constrained to one app/OS.

    Without ``folder``/``os_key`` the raw path is returned (legacy callers).
    With them, only a file inside ``<folder>/dist`` whose name matches the
    current target survives; anything else is ignored, never guessed.
    """
    match = _ARTIFACT_RE.search(line or "")
    if not match:
        return None
    raw = match.group(1)
    if folder is None and os_key is None:
        return raw

    candidate = os.path.normpath(os.path.abspath(raw))
    if folder is not None:
        folder_abs = os.path.normpath(os.path.abspath(folder))
        dist = os.path.join(folder_abs, "dist")
        try:
            inside = os.path.commonpath([candidate, dist]) == dist
        except ValueError:
            inside = False
        if not inside or os.path.dirname(candidate) != dist:
            return None
    else:
        folder_abs = os.path.dirname(os.path.dirname(candidate))

    if os_key is not None:
        names = artifact_candidates(folder_abs, os_key, platform)
        if os.path.basename(candidate) not in names:
            return None
    return raw


# ---------------------------------------------------------------------------
# OS actions
# ---------------------------------------------------------------------------

def open_path_command(path: str, platform: str | None = None) -> list[str]:
    platform = platform or sys.platform
    if platform == "win32":
        return ["cmd", "/c", "start", "", path]
    if platform == "darwin":
        return ["open", path]
    return ["xdg-open", path]


def launch_app_command(path: str, platform: str | None = None) -> list[str]:
    platform = platform or sys.platform
    if platform == "darwin":
        return ["open", path]
    return [path]
