"""Ambiente E2E isolato: copia l'app in una cartella temporanea e avvia il server.

Uso:
    python tools/e2e_env.py --serve --port 3100
    python tools/e2e_env.py --print
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "template_core" / "metaopencoach_base"
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
FILES = ["server.js", "server-auth.js", "db-crypto.js", "analytics-engine.js", "rag_engine.js", "package.json"]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


REPLACEMENTS = {
    "__PERSONALIZED_CONTEXT_PLACEHOLDER__": "{}",
    "__VARIABLES_TO_EXTRACT_PLACEHOLDER__": "[]",
    "__PROFILE_QUESTIONS_PLACEHOLDER__": "[]",
    "__SYSTEM_PROMPT_PLACEHOLDER__": "Sei un coach. Rispondi in italiano.",
    "[APP_NAME]": "MetaOpenCoach",
    "[NOME_DELLO_SPORT]": "Fitness",
    "[SPORT_NAME]": "Fitness",
    "[PRIMARY_GOAL_KEY]": "weight",
    "CaliCoach1.0_LANG": "it",
}


def inject(path: Path) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    for token, value in REPLACEMENTS.items():
        text = text.replace(token, value)
    path.write_text(text, encoding="utf-8")


def prepare(public: Path | None = None) -> tuple[Path, int]:
    work = Path(tempfile.mkdtemp(prefix="moc-e2e-"))
    for name in FILES:
        source = APP / name
        if source.exists():
            shutil.copy2(source, work / name)
    shutil.copytree(public or BUILD, work / "public")
    for path in work.rglob("*"):
        if path.suffix in {".html", ".js", ".css"}:
            inject(path)
    inject(work / "server.js")
    server = work / "server.js"
    source = server.read_text(encoding="utf-8")
    source = source.replace(
        "app.use(cors());",
        'app.use(cors());\napp.use((req, res, next) => { res.removeHeader("Content-Security-Policy"); next(); });',
        1,
    )
    server.write_text(source, encoding="utf-8")
    (work / "database.json").unlink(missing_ok=True)
    return work, free_port()


def start(public: Path | None = None, port: int | None = None) -> tuple[subprocess.Popen, str, Path]:
    work, free = prepare(public)
    chosen = port or free
    env = os.environ.copy()
    env.update(
        {
            "PORT": str(chosen),
            "NODE_PATH": str(APP / "node_modules"),
            "NODE_ENV": "test",
            "AI_PROVIDER": "custom",
            "AI_BASE_URL": "http://127.0.0.1:9/v1",
            "AI_MODEL": "test-model",
            "AI_API_KEY": "test-key",
        }
    )
    process = subprocess.Popen(
        ["node", "server.js"],
        cwd=work,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    url = f"http://127.0.0.1:{chosen}"
    deadline = time.time() + 20
    while time.time() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise RuntimeError(f"server terminato: {output}")
        try:
            with urllib.request.urlopen(url + "/api/auth/status", timeout=1) as response:
                if response.status == 200:
                    return process, url, work
        except Exception:
            time.sleep(0.2)
    process.terminate()
    raise RuntimeError("server non pronto entro 20 secondi")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int)
    parser.add_argument("--print", action="store_true")
    args = parser.parse_args()
    if args.print:
        print(BUILD)
        return
    process, url, work = start(port=args.port)
    print(f"URL={url} WORK={work}", flush=True)
    try:
        process.wait()
    except KeyboardInterrupt:
        process.terminate()
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
