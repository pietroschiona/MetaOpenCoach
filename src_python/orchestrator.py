import json
import os
import subprocess
import shutil
import time
import sys
import re
import signal
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- FIX ENCODING ON WINDOWS ---
encoding = getattr(sys.stdout, "encoding", None)
# pylint: disable=no-member
if encoding is None or not hasattr(encoding, "lower") or encoding.lower() != "utf-8":
    # pylint: enable=no-member
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # pylint: disable=broad-exception-caught
        pass

# --- PATH CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GECO5_SCRIPT_PATH = os.path.join(BASE_DIR, "src_python", "generate_config.py")
GECO5_OUTPUT_DIR = os.path.join(BASE_DIR, "generated_output")
CONFIG_DIR = os.path.join(BASE_DIR, "generated_output")
GA18_SCRIPT_PATH = os.path.join(BASE_DIR, "src_python", "config_inject.py")
WEBAPP_BASE_DIR = os.path.join(BASE_DIR, "generated_output")
# Maximum number of builds to run in parallel. Adjust based on your CPU.
MAX_WORKERS = 4


# --- SIGNAL MANAGEMENT ---
CURRENT_SUBPROCESS = None

def signal_handler(sig, frame):
    """Gestisce l'interruzione (Ctrl+C) terminando in modo pulito i processi figli."""
    global CURRENT_SUBPROCESS
    print("\n\n[!] INTERRUPT DETECTED (SIGINT/Ctrl+C). Cleaning up...")
    
    if CURRENT_SUBPROCESS:
        try:
            print(f"  -> Terminating active subprocess (PID: {CURRENT_SUBPROCESS.pid})...")
            if sys.platform == "win32":
                # Forziamo la chiusura dell'albero dei processi su Windows
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(CURRENT_SUBPROCESS.pid)], capture_output=True)
            else:
                CURRENT_SUBPROCESS.terminate()
        except Exception:
            pass
            
    print("  -> Cleanup complete. Exiting orchestrator.")
    sys.exit(0)

# Registrazione immediata del segnale
signal.signal(signal.SIGINT, signal_handler)


def clean_workspace(config_dir):
    """Removes stale config .py files to prepare for regeneration.
    Does NOT remove generated app folders to preserve concurrent/iterative builds."""
    print(f"\n--- [PHASE] Cleaning stale config files: {config_dir} ---")
    if os.path.isdir(config_dir):
        # Remove config_*.py and geco_*.py files only
        removed_files = 0
        for item in os.listdir(config_dir):
            item_path = os.path.join(config_dir, item)

            if os.path.isfile(item_path) and (
                item.endswith(".py")
                and (item.startswith("config_") or item.startswith("geco_"))
            ):
                try:
                    os.remove(item_path)
                    removed_files += 1
                except Exception:
                    pass

        # Remove specific __pycache__ folders
        pycache = os.path.join(config_dir, "__pycache__")
        if os.path.exists(pycache):
            try:
                shutil.rmtree(pycache)
            except Exception:
                pass

        print(
            f"  -> Cleanup completed: {removed_files} stale config files removed."
        )


def run_script(script_path, script_name, error_log):
    """Executes a Python script, captures output and logs any errors."""
    print(f"\n--- [PHASE] Starting script: {script_name} ---")
    if not os.path.exists(script_path):
        error_message = f"Script '{script_name}' not found at path: {script_path}"
        print(f"CRITICAL ERROR: {error_message}")
        error_log.append(f"SCRIPT EXECUTION ERROR: {error_message}")
        return False

    try:
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=os.environ,
            check=False,  # We manually handle returncode below
        )

        # Always print stdout (contains execution logs)
        if result.stdout:
            print(result.stdout)

        if result.returncode != 0:
            # If stderr is empty, the real Python error is at the end of stdout
            errore_reale = result.stderr if result.stderr else result.stdout
            print(
                f"\n[!] CRITICAL STOP: {script_name} failed (exit code {result.returncode})."
            )
            print(f"--- ERROR DETAIL ---\n{errore_reale}\n------------------------")
            error_log.append(f"SCRIPT EXECUTION ERROR ({script_name}):\n{errore_reale}")
            print(f"[ERR] Pipeline aborted due to errors in '{script_name}'.")
            return False

        print(f"--- Script {script_name} completed successfully. ---")
        return True
    except Exception as e:  # pylint: disable=broad-exception-caught
        error_message = f"Unexpected exception during execution of '{script_name}': {e}"
        print(f"CRITICAL ERROR: {error_message}")
        error_log.append(error_message)
        return False


def run_script_with_args(args, script_name, error_log):
    """Sostituisce run_script permettendo il passaggio di argomenti CLI e gestione segnali."""
    print(f"\n--- [PHASE] Starting script: {script_name} ---")
    global CURRENT_SUBPROCESS
    try:
        process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=os.environ,
            bufsize=1
        )
        CURRENT_SUBPROCESS = process
        stdout_acc = []
        for line in process.stdout:
            print(line, end='', flush=True)
            stdout_acc.append(line)

        process.wait()
        full_stdout = "".join(stdout_acc)

        if process.returncode != 0:
            print(f"\n[!] CRITICAL STOP: {script_name} failed (exit code {process.returncode}).")
            error_log.append(f"SCRIPT EXECUTION ERROR ({script_name}):\n{full_stdout}")
            return False, full_stdout

        print(f"--- Script {script_name} completed successfully. ---")
        return True, full_stdout
    except Exception as e:
        error_log.append(f"EXCEPTION in {script_name}: {e}")
        return False, str(e)


def copy_new_files(source_dir, dest_dir, error_log):
    """Copies only new files from source to destination."""
    print("\n--- [PHASE] Starting copy of new configuration files ---")
    if not os.path.isdir(source_dir):
        msg = f"Source folder '{source_dir}' does not exist. Skipping copy."
        print(f"ERROR: {msg}")
        error_log.append(f"FILE COPY ERROR: {msg}")
        return
    os.makedirs(dest_dir, exist_ok=True)

    copied_count, skipped_count = 0, 0
    for filename in os.listdir(source_dir):
        source_file = os.path.join(source_dir, filename)
        dest_file = os.path.join(dest_dir, filename)
        if os.path.isfile(source_file) and not os.path.exists(dest_file):
            try:
                shutil.copy2(source_file, dest_file)
                copied_count += 1
            except Exception as e:  # pylint: disable=broad-exception-caught
                msg = f"Unable to copy file '{filename}'. Details: {e}"
                print(f"  -> ERROR: {msg}")
                error_log.append(f"FILE COPY ERROR: {msg}")
        else:
            skipped_count += 1
    print(
        f"--- Copy completed: {copied_count} new files copied, {skipped_count} skipped. ---"
    )


_SAFE_EXE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# Image names shared by the whole machine: killing them by name would take
# down unrelated processes (a build tool, a browser, the shell). Only the
# app's own generated executable may be killed, so these are never targeted.
_SHARED_IMAGE_NAMES = frozenset(
    {
        "node",
        "nodejs",
        "npm",
        "npx",
        "python",
        "python3",
        "pythonw",
        "py",
        "chrome",
        "chromium",
        "msedge",
        "firefox",
        "explorer",
        "cmd",
        "powershell",
        "pwsh",
        "bash",
        "sh",
        "java",
        "javaw",
        "electron",
        "code",
        "git",
        "docker",
    }
)

# Windows system images that must never be killed by name: an app called
# "svchost" would otherwise taskkill the service host and take the machine
# down. Names are stored without the .exe suffix, matching _normalized_exe_name.
_CRITICAL_WINDOWS_IMAGES = frozenset(
    {
        "svchost",
        "lsass",
        "winlogon",
        "csrss",
        "services",
        "smss",
        "wininit",
        "explorer",
        "spoolsv",
        "dwm",
        "sihost",
        "taskhostw",
        "runtimebroker",
        "searchindexer",
    }
)


def _normalized_exe_name(exe_name):
    """Return the lower-case image stem, or '' when it is not a safe name."""
    name = str(exe_name or "").strip()
    if name.lower().endswith(".exe"):
        name = name[:-4]
    if not _SAFE_EXE_NAME.match(name):
        return ""
    return name.lower()


def app_exe_name(folder):
    """Executable name produced by pkg: package.json `name`, or '' if unknown."""
    try:
        with open(os.path.join(folder, "package.json"), encoding="utf-8") as handle:
            name = str(json.load(handle).get("name") or "").strip()
    except (OSError, ValueError, AttributeError):
        return ""
    return name if _SAFE_EXE_NAME.match(name) else ""


def kill_exe_locks(exe_name=None, os_target=None):
    """Terminate only the previously built app executable that may hold a lock
    on dist/<app>.exe during pkg rebuild. Never kills unrelated Node processes."""
    if sys.platform != "win32" or not exe_name:
        return
    stem = _normalized_exe_name(exe_name)
    if not stem:
        return
    if stem in _SHARED_IMAGE_NAMES or stem in _CRITICAL_WINDOWS_IMAGES:
        print(
            f"  -> Zombie Killer: '{exe_name}' is a shared/system process name; "
            "refusing to kill it."
        )
        return
    name = str(exe_name).strip()
    if name.lower().endswith(".exe"):
        name = name[:-4]
    # Single-target pkg emits <name>.exe; multi-target omits the default arch
    # and emits <name>-win.exe (plus explicit-arch variants for other builds).
    candidates = [f"{name}.exe"]
    target = (os_target or "").strip().lower()
    if "all" in target or "tutti" in target:
        candidates.extend(
            [
                f"{name}-win.exe",
                f"{name}-win-x64.exe",
                f"{name}-win-arm64.exe",
            ]
        )
    for exe_file in candidates:
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", exe_file, "/T"],
                capture_output=True,
                shell=True,
                check=False,
            )
            print(f"  -> Zombie Killer: {exe_file} terminated before build.")
        except OSError:
            pass


# Canonical OS_TARGET tokens sent by the builder, plus the legacy localized
# labels kept for jobs saved before the canonical token existed.
OS_TARGET_PKG = {
    "windows": "node18-win-x64",
    "linux": "node18-linux-x64",
    "macos": "node18-macos-x64",
    "all": "node18-win-x64,node18-linux-x64,node18-macos-x64",
}


def os_target_pkg_targets(os_target):
    """Map OS_TARGET to the pkg --targets value (canonical or legacy label)."""
    value = (os_target or "").strip().lower()
    if value in OS_TARGET_PKG:
        return OS_TARGET_PKG[value]
    if "linux" in value:
        return OS_TARGET_PKG["linux"]
    if "macos" in value or "darwin" in value:
        return OS_TARGET_PKG["macos"]
    if "tutti" in value or "all" in value:
        return OS_TARGET_PKG["all"]
    return OS_TARGET_PKG["windows"]


def _resolve_host_binary(name):
    """Resolve a build binary; a missing tool is a loud failure, not a mute app.

    POSIX: return the absolute path found by ``shutil.which`` so ``shell=False``
    can execute it. Windows: keep the bare name, because npm/node are .cmd
    shims resolved through cmd.exe (see ``_run_platform_command``).
    """
    if sys.platform == "win32":
        return name
    path = shutil.which(name)
    if not path:
        raise FileNotFoundError(
            f"Executable '{name}' not found on PATH: install Node.js and npm "
            "before building the app."
        )
    return path


def _run_platform_command(argv, cwd, platform=None, **kwargs):
    """Run ``argv`` preserving every argument on POSIX and Windows.

    POSIX uses the argv list with ``shell=False``: with ``shell=True`` Python
    runs only argv[0] and silently drops install/build flags. Windows joins the
    list into one command line with ``shell=True`` so .cmd shims such as
    npm.cmd resolve through cmd.exe.
    """
    platform = platform or sys.platform
    command = [str(part) for part in argv]
    if platform == "win32":
        return subprocess.run(
            subprocess.list2cmdline(command), cwd=cwd, shell=True, **kwargs
        )
    return subprocess.run(command, cwd=cwd, shell=False, **kwargs)


def build_executables_sequential(base_dir, error_log, target_folder=None):
    """Executes build for each valid subfolder sequentially to avoid npm concurrency issues."""
    if not os.path.isdir(base_dir):
        msg = f"Base directory '{base_dir}' does not exist."
        print(f"ERROR: {msg}")
        error_log.append(f"BUILD ERROR: {msg}")
        return

    # Filter only folders that are valid Node.js projects
    if target_folder:
        # If target_folder is just a name, make it absolute
        if not os.path.isabs(target_folder):
            target_path = os.path.join(base_dir, target_folder)
        else:
            target_path = target_folder
        
        if os.path.exists(os.path.join(target_path, "package.json")):
            app_folders = [target_path]
            print(f"  -> Targeting specific build folder: {os.path.basename(target_path)}")
        else:
            print(f"  -> WARNING: Target folder {target_folder} does not contain package.json. Falling back to scan.")
            app_folders = [
                f.path
                for f in os.scandir(base_dir)
                if f.is_dir() and os.path.exists(os.path.join(f.path, "package.json"))
            ]
    else:
        app_folders = [
            f.path
            for f in os.scandir(base_dir)
            if f.is_dir() and os.path.exists(os.path.join(f.path, "package.json"))
        ]

    invalid_folders = [
        f.name
        for f in os.scandir(base_dir)
        if f.is_dir() and not os.path.exists(os.path.join(f.path, "package.json"))
    ]

    if invalid_folders:
        print(
            f"INFO: The following folders will be skipped because they don't contain 'package.json': {', '.join(invalid_folders)}"
        )

    if not app_folders:
        print("INFO: No valid projects found to build.")
        return

    print(f"--- [PHASE] Starting sequential build process for {len(app_folders)} apps ---")
    results = []

    for index, folder in enumerate(app_folders):
        print(f"\n[{index + 1}/{len(app_folders)}] Building '{os.path.basename(folder)}'...")
        try:
            npm_bin = _resolve_host_binary("npm")
            node_bin = _resolve_host_binary("node")
            print("  -> Running 'npm install'...")
            install_process = _run_platform_command(
                [npm_bin, "install", "--no-audit", "--no-fund"],
                cwd=folder,
                capture_output=True,
                text=True,
            )
            
            if install_process.returncode != 0:
                print(f"  -> [ERR] FAILED at 'npm install'.\nLog:\n{install_process.stderr}")
                results.append((folder, False))
                error_log.append(f"NPM INSTALL ERROR ({os.path.basename(folder)}):\n{install_process.stderr}")
                continue
                
            print("  -> Running build command (pkg)...")
            # Replacement: pkg command logic from original run_build_task
            folder_name = os.path.basename(folder)
            os_target = os.environ.get("OS_TARGET", "windows")
            pkg_targets = os_target_pkg_targets(os_target)
            
            dist_dir = os.path.join(folder, "dist")
            os.makedirs(dist_dir, exist_ok=True)
            kill_exe_locks(exe_name=app_exe_name(folder), os_target=os_target)
            pkg_bin_path = os.path.join(folder, "node_modules", "pkg", "lib-es5", "bin.js")
            
            if not os.path.exists(pkg_bin_path):
                print(f"  -> [ERR] ERROR: pkg binary not found.")
                results.append((folder, False))
                error_log.append(f"BUILD ERROR ({folder_name}): pkg binary not found")
                continue

            build_process = _run_platform_command(
                [
                    node_bin,
                    pkg_bin_path,
                    ".",
                    "--targets",
                    pkg_targets,
                    "--out-path",
                    "dist/",
                    "--no-bytecode",
                    "--public",
                ],
                cwd=folder,
                capture_output=True,
                text=True,
                errors="replace",
            )
            
            if build_process.returncode != 0:
                print(f"  -> [ERR] FAILED at build.\nLog:\n{build_process.stderr}")
                results.append((folder, False))
                error_log.append(f"BUILD ERROR ({folder_name}):\n{build_process.stderr}")
            else:
                print("  -> [OK] Completed successfully.")
                results.append((folder, True))
                
        except Exception as e:
            print(f"  -> [ERR] ERROR: {str(e)}")
            results.append((folder, False))
            error_log.append(f"UNEXPECTED ERROR ({os.path.basename(folder)}): {str(e)}")

    successes = sum(1 for r in results if r[1])
    print(f"\n--- Build process completed. Successful builds: {successes}/{len(app_folders)} ---")


def clean_generated_configs(config_dir):
    """Removes generated .py files from output folder to allow a clean retry."""
    removed = 0
    if os.path.isdir(config_dir):
        for f in os.listdir(config_dir):
            if f.endswith(".py") and f.startswith("config_"):
                try:
                    os.remove(os.path.join(config_dir, f))
                    removed += 1
                except Exception:  # pylint: disable=broad-exception-caught
                    pass
    print(f"  -> Output folder cleanup: {removed} files removed for retry.")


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


def _artifact_target(os_target=None):
    """Resolve OS_TARGET; 'all'/empty means the current machine's OS."""
    value = (os_target or "").strip().lower()
    if "win" in value or value.endswith(".exe"):
        return "windows"
    if "linux" in value:
        return "linux"
    if "macos" in value or "darwin" in value:
        return "macos"
    return {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")


def _artifact_candidates(folder, os_target=None):
    target = _artifact_target(os_target)
    base = app_exe_name(folder) or os.path.basename(os.path.normpath(folder))
    # pkg omits the arch when it is the target's default, so multi-OS builds
    # emit <name>-win.exe / <name>-linux / <name>-macos without a suffix.
    return [pattern.format(base=base) for pattern in _ARTIFACT_NAMES[target]]


def select_build_artifact(folder, os_target=None, exists=os.path.isfile):
    """Pick the one artifact for this app folder and OS target.

    Multi-OS builds prefer the suffixed name pkg emits; single-target builds
    prefer the plain name. Two matching files raise instead of guessing.
    """
    key = (os_target or "").strip().lower()
    multi = not key or "all" in key or "tutti" in key
    candidates = _artifact_candidates(folder, os_target)
    ordered = candidates if multi else list(reversed(candidates))
    dist = os.path.join(folder, "dist")
    found = [os.path.join(dist, name) for name in ordered if exists(os.path.join(dist, name))]
    if len(found) > 1:
        raise ValueError(
            f"Ambiguous artifact for '{os.path.basename(folder)}': {found}"
        )
    return found[0] if found else None


def verify_build_artifacts(base_dir, error_log, target_folder=None, os_target=None):
    """Verifies the artifact of the app just built, not every old dist/ folder."""
    print("\n--- [PHASE] Verifying build artifacts ---")
    if not os.path.isdir(base_dir):
        return

    if target_folder:
        folder = (
            target_folder
            if os.path.isabs(target_folder)
            else os.path.join(base_dir, target_folder)
        )
        folders = [folder] if os.path.isdir(folder) else []
    else:
        folders = [
            entry.path
            for entry in os.scandir(base_dir)
            if entry.is_dir() and os.path.isdir(os.path.join(entry.path, "dist"))
        ]

    if not folders:
        msg = f"No app folder with a dist/ directory under '{base_dir}'."
        print(f"  [WARN] {msg}")
        error_log.append(f"INCOMPLETE BUILD: {msg}")
        return

    for folder in folders:
        name = os.path.basename(folder)
        try:
            artifact = select_build_artifact(folder, os_target)
        except ValueError as exc:
            print(f"  [ERR] {exc}")
            error_log.append(f"INCOMPLETE BUILD ({name}): {exc}")
            continue
        if artifact:
            print(f"  [OK] Artifact ready: {artifact}")
        else:
            expected = ", ".join(_artifact_candidates(folder, os_target))
            msg = f"No artifact found in '{os.path.join(folder, 'dist')}' (expected: {expected})."
            print(f"  [WARN] {msg}")
            error_log.append(f"INCOMPLETE BUILD ({name}): {msg}")


# The generated paths are single-quoted on their own line. Matching to the end
# of the line (greedy) keeps apostrophes inside the path, e.g. /tmp/o'brien.
_SAVED_CONFIG_RE = re.compile(r"Saved to:\s*'(.*)'\s*$")
_OUTPUT_FOLDER_RE = re.compile(
    r"Files are located in folder:\s*'(.*)'\s*$", re.MULTILINE
)


def parse_saved_config_path(line):
    """Extract the config path from a ``Saved to: '...'`` line."""
    match = _SAVED_CONFIG_RE.search(line or "")
    return match.group(1) if match else None


def parse_output_folder_output(text):
    """Extract the generated app folder from config_inject's stdout."""
    match = _OUTPUT_FOLDER_RE.search(text or "")
    return match.group(1).strip() if match else None


if __name__ == "__main__":
    start_time = time.time()
    error_summary = []

    print("=" * 60)
    print("========= BUILD ORCHESTRATOR STARTED (v2.2) =========")
    print(f"Start time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # --- PHASE 0: WORKSPACE CLEANUP ---
    # FIX: Config files are no longer deleted to preserve debugging and scalability.
    # clean_workspace(GECO5_OUTPUT_DIR)

    # --- SELF-HEALING LOOP: max 3 attempts for geco ---
    GECO_MAX_RETRIES = 3
    geco_ok = False
    for attempt in range(1, GECO_MAX_RETRIES + 1):
        print(f"\n[GECO] Attempt {attempt}/{GECO_MAX_RETRIES}...")
        
        # --- [PHASE] Running configuration generation ---
        process_config = subprocess.Popen(
            [sys.executable, "-u", GECO5_SCRIPT_PATH],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        CURRENT_SUBPROCESS = process_config
        output_config_file = None
        for line in process_config.stdout:
            print(line, end='', flush=True)
            # Catch the generated filename: "Saved to: '...'"
            if "Saved to:" in line:
                parsed = parse_saved_config_path(line)
                if parsed:
                    output_config_file = parsed

        process_config.wait()

        if process_config.returncode == 0:
            geco_ok = True
            break
        else:
            print(f"[ERR] ERROR: Configuration generation failed (Attempt {attempt}).")
            if attempt < GECO_MAX_RETRIES:
                print("[GECO] Retrying generation...")
            else:
                error_summary.append(
                    f"PROCESS ABORTED: generate_config.py failed after {GECO_MAX_RETRIES} attempts."
                )

    if geco_ok:
        # We find the specific app folder created by looking at the config in output_config_file
        # or by looking at the most recent folder in generated_output.
        # But wait, config_inject.py knows what it's doing.
        
        inject_args = [sys.executable, GA18_SCRIPT_PATH]
        if output_config_file:
            inject_args.extend(["--file", output_config_file])
            print(f"  -> Atomic Injection: {os.path.basename(output_config_file)}")

        success, inject_stdout = run_script_with_args(inject_args, "config_inject.py", error_summary)
        if success:
            # Extract target app name/folder from config_inject's output
            # Look for: "Files are located in folder: '...'"
            target_build_folder = parse_output_folder_output(inject_stdout)
            if target_build_folder:
                print(f"  -> Targeted Build Folder Identified: {os.path.basename(target_build_folder)}")

            build_executables_sequential(WEBAPP_BASE_DIR, error_summary, target_folder=target_build_folder)
            verify_build_artifacts(
                WEBAPP_BASE_DIR,
                error_summary,
                target_folder=target_build_folder,
                os_target=os.environ.get("OS_TARGET", "windows"),
            )
        else:
            print("\nconfig_inject.py execution failed. Build process will not be started.")
            error_summary.append(
                "PROCESS ABORTED: config_inject.py failed, cannot proceed with build."
            )
    else:
        print(
            "\nCRITICAL ERROR: generate_config.py execution failed after all attempts. Process aborted."
        )

    end_time = time.time()
    minutes, seconds = divmod(end_time - start_time, 60)

    print("\n\n" + "=" * 60)
    print("============ BUILD PROCESS COMPLETED ============")
    print("=" * 60)

    if not error_summary:
        print("\n[OK] Process completed with no recorded errors.")
    else:
        print(
            f"\n[ERR] WARNING: {len(error_summary)} errors were encountered during the process."
        )
        print("-" * 60)
        print("---------------- ERROR SUMMARY ----------------")
        for i, error in enumerate(error_summary, 1):
            print(f"\n--- ERROR #{i} ---\n{error}")
        print("\n" + "-" * 60)

    print(f"\nTotal execution time: {int(minutes)} minutes and {seconds:.2f} seconds.")
    print("=" * 60)

    if error_summary:
        sys.exit(1)
    else:
        sys.exit(0)
