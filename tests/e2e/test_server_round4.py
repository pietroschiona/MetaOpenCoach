"""E2E round 4: difetti server residui.

Copre:
1. ALTO — la chiave in process.env.AI_API_KEY non viene inviata a un endpoint
   configurato diverso (ai-config con base nuova e apiKey vuoto). Resta invece
   usabile quando provider/base coincidono con quelli di ambiente.
2. ALTO — il database cifrato orfano non viene distrutto: senza marker di
   first-run la registrazione viene rifiutata e il file resta identico byte per
   byte; con il marker (crash prima della registrazione) il first-run riparte.
3. MEDIO — acquisizione atomica del lock: due processi lanciati insieme,
   esattamente uno acquisisce; il lock del vincitore non viene cancellato.
4. MEDIO — pid riuso: un lock con pid vivo ma non-node e' stale; pid
   inesistente e' stale; un lock appena creato valido viene rispettato.
5. MEDIO — test-ai con endpoint diverso e chiave vuota non risponde piu' 400:
   la richiesta parte senza Authorization.
6. LOW — initDb cifrato e atomico, cleanup dei .tmp orfani, write rifiutata su
   database.json symlink.

Nessun browser: solo HTTP/urllib e processi Node headless.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import stat
import subprocess
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"
STATE_FILES = (
    "database.json",
    "auth.json",
    "sessions.json",
    ".metaopencoach.lock",
    ".metaopencoach.firstrun",
)
PASSWORD = "password123"
MARKER = ".metaopencoach.firstrun"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _reset_state(app: Path) -> None:
    for name in STATE_FILES:
        path = app / name
        if path.is_symlink() or path.is_file():
            path.unlink(missing_ok=True)
    for pattern in ("database.json.*.tmp", ".metaopencoach.firstrun.*.tmp",
                    ".auth.json.*.tmp", ".sessions.json.*.tmp", ".metaopencoach.lock.*.tmp"):
        for leftover in app.glob(pattern):
            leftover.unlink(missing_ok=True)


def _wait_ready(url: str, proc: subprocess.Popen) -> None:
    deadline = time.time() + 60
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/api/auth/status", timeout=2) as response:
                if response.status == 200:
                    return
        except Exception:
            if proc.poll() is not None:
                output = proc.stdout.read() if proc.stdout else ""
                pytest.fail(f"server terminato: {output}")
            time.sleep(0.3)
    proc.kill()
    pytest.fail("server non risponde entro 60s")


def _stop(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def _launch(app: Path, port: int, extra_env: dict[str, str] | None = None) -> subprocess.Popen:
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["NODE_PATH"] = str(NODE_MODULES)
    env.pop("AI_API_KEY", None)
    env.update(extra_env or {})
    return subprocess.Popen(
        ["node", "server.js"],
        cwd=str(app),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


@contextmanager
def running_server(app: Path, extra_env: dict[str, str] | None = None):
    port = free_port()
    proc = _launch(app, port, extra_env)
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_ready(url, proc)
        yield url
    finally:
        _stop(proc)


def api(url: str, method: str, token: str | None = None, payload: dict | None = None) -> tuple[int, str]:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def register(url: str, username: str = "coach", password: str = PASSWORD) -> str:
    status, body = api(url + "/api/auth/register", "POST", None,
                       {"username": username, "password": password})
    assert status == 200, body
    return json.loads(body)["token"]


def create_user(url: str, token: str, user_id: str) -> None:
    status, body = api(
        url + "/api/users",
        "POST",
        token,
        {"id": user_id, "name": "Atleta", "profile": {"1_nome": "Atleta", "3_obiettivo_peso": "80"}},
    )
    assert status == 201, body


class _Stub(BaseHTTPRequestHandler):
    """Provider finto OpenAI-compatibile: registra path/header/body."""

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length) or b"{}"
        self.server.captured.append(
            {
                "path": self.path,
                "headers": {key.lower(): value for key, value in self.headers.items()},
                "body": raw_body.decode("utf-8"),
            }
        )
        if self.path.split("?", 1)[0].endswith("/embeddings"):
            payload = {"data": [{"embedding": [0.1, 0.2, 0.3]}]}
        else:
            payload = {"choices": [{"message": {"content": "Pong"}, "finish_reason": "stop"}]}
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@contextmanager
def stub_provider():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    server.captured = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1", server.captured
    finally:
        server.shutdown()
        server.server_close()


def _chat_completions(captured: list[dict]) -> list[dict]:
    return [entry for entry in captured if entry["path"].split("?", 1)[0].endswith("/chat/completions")]


# ---------------------------------------------------------------------------
# 1. ALTO — la chiave di ambiente non segue un endpoint riconfigurato.
# ---------------------------------------------------------------------------

def test_chat_and_test_ai_do_not_leak_env_key_to_new_endpoint(generated):
    app, _ = generated
    _reset_state(app)
    with stub_provider() as (base_url, captured), \
            running_server(app, {"AI_API_KEY": "env-secret"}) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        create_user(url, token, "env-leak")

        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "env-leak", "message": "Ciao"})
        assert status == 200, body

        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body

        completions = _chat_completions(captured)
        assert len(completions) == 2, [entry["path"] for entry in captured]
        for entry in completions:
            headers = entry["headers"]
            assert "authorization" not in headers, headers
            assert "env-secret" not in json.dumps(headers), headers
            assert "env-secret" not in entry["body"], entry["body"]


def test_env_key_is_used_for_matching_environment_endpoint(generated):
    app, _ = generated
    _reset_state(app)
    with stub_provider() as (base_url, captured), \
            running_server(
                app,
                {
                    "AI_API_KEY": "env-secret",
                    "AI_PROVIDER": "custom",
                    "AI_BASE_URL": base_url,
                    "AI_MODEL": "good-model",
                },
            ) as url:
        token = register(url)
        create_user(url, token, "env-match")
        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "env-match", "message": "Ciao"})
        assert status == 200, body
        completions = _chat_completions(captured)
        assert completions, [entry["path"] for entry in captured]
        assert completions[-1]["headers"].get("authorization") == "Bearer env-secret"


# ---------------------------------------------------------------------------
# 2. ALTO — marker di first-run: niente distruzione del DB cifrato orfano.
# ---------------------------------------------------------------------------

def test_first_run_marker_recovers_crash_before_registration(generated):
    app, _ = generated
    _reset_state(app)
    db_path = app / "database.json"
    marker_path = app / MARKER

    # Primo avvio: initDb crea un DB cifrato di default e il marker che lo
    # certifica. Poi il processo muore prima della registrazione.
    with running_server(app):
        pass
    assert db_path.exists()
    assert marker_path.exists()
    payload = json.loads(db_path.read_text(encoding="utf-8"))
    assert {"iv", "data", "authTag"} <= payload.keys(), "initDb non cifra il DB"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() in marker["hashes"]

    # Il first-run riparte: marker presente e DB corrispondente.
    with running_server(app) as url:
        token = register(url)
        status, body = api(url + "/api/users", "GET", token)
        assert status == 200, body
        assert json.loads(body) == []

    assert not marker_path.exists(), "marker rimasto dopo la registrazione"
    payload = json.loads(db_path.read_text(encoding="utf-8"))
    assert {"iv", "data", "authTag"} <= payload.keys()


def test_existing_encrypted_db_without_marker_refuses_registration(generated):
    app, _ = generated
    _reset_state(app)
    db_path = app / "database.json"
    marker_path = app / MARKER

    with running_server(app) as url:
        token = register(url)
        create_user(url, token, "atleta-reale")
    assert not marker_path.exists()
    (app / "auth.json").unlink()
    assert (app / "sessions.json").exists(), "sessioni perse: scenario non valido"
    baseline = db_path.read_bytes()

    with running_server(app) as url:
        status, body = api(url + "/api/auth/register", "POST", None,
                           {"username": "intruso", "password": PASSWORD})

    assert status >= 400, f"registrazione accettata su DB orfano: {status} {body}"
    error = json.loads(body).get("error", "")
    assert "database.json" in error, error
    assert "auth.json" in error or "backup" in error.lower(), error
    assert db_path.read_bytes() == baseline, "database cifrato sovrascritto"


# ---------------------------------------------------------------------------
# 3./4. MEDIO — lock di istanza atomico e pid riuso.
# ---------------------------------------------------------------------------

def _read_lock(app: Path) -> dict:
    return json.loads((app / ".metaopencoach.lock").read_text(encoding="utf-8"))


def test_two_instances_started_together_only_one_wins(generated):
    app, _ = generated
    _reset_state(app)
    port_a, port_b = free_port(), free_port()
    first = _launch(app, port_a)
    second = _launch(app, port_b)
    procs = {first: port_a, second: port_b}
    try:
        deadline = time.time() + 30
        while time.time() < deadline and first.poll() is None and second.poll() is None:
            time.sleep(0.1)
        exited = [proc for proc in procs if proc.poll() is not None]
        alive = [proc for proc in procs if proc.poll() is None]
        assert len(exited) == 1, (
            f"vincitori: {len(alive)}; output: "
            f"{[(proc.poll(), proc.stdout.read() if proc.poll() is not None else '') for proc in procs]}"
        )
        winner = alive[0]
        loser = exited[0]
        loser_output = loser.stdout.read() if loser.stdout else ""
        assert loser.returncode not in (0, None), loser_output
        assert "LOCK" in loser_output or "already running" in loser_output, loser_output

        url = f"http://127.0.0.1:{procs[winner]}"
        _wait_ready(url, winner)
        lock = _read_lock(app)
        assert lock["pid"] == winner.pid, lock
        assert (app / ".metaopencoach.lock").exists(), "il lock del vincitore e' sparito"
    finally:
        for proc in procs:
            if proc.poll() is None:
                _stop(proc)
            elif proc.stdout:
                proc.stdout.close()
    assert not (app / ".metaopencoach.lock").exists(), "lock non rilasciato dal vincitore"


def test_lock_with_live_non_node_pid_is_stale(generated):
    app, _ = generated
    _reset_state(app)
    sleeper = subprocess.Popen(["sleep", "120"])
    try:
        (app / ".metaopencoach.lock").write_text(
            json.dumps({"pid": sleeper.pid, "startedAt": "2026-01-01T00:00:00.000Z"}),
            encoding="utf-8",
        )
        with running_server(app) as url:
            with urllib.request.urlopen(url + "/api/auth/status", timeout=5) as response:
                assert response.status == 200
            lock = _read_lock(app)
            assert lock["pid"] != sleeper.pid, "lock stale non sostituito"
    finally:
        sleeper.terminate()
        sleeper.wait(timeout=10)


def test_lock_with_missing_pid_is_stale(generated):
    app, _ = generated
    _reset_state(app)
    (app / ".metaopencoach.lock").write_text(
        json.dumps({"pid": 2147483647, "startedAt": "2026-01-01T00:00:00.000Z"}),
        encoding="utf-8",
    )
    with running_server(app) as url:
        with urllib.request.urlopen(url + "/api/auth/status", timeout=5) as response:
            assert response.status == 200
    assert not (app / ".metaopencoach.lock").exists()


def test_fresh_empty_lock_is_not_stolen(generated):
    app, _ = generated
    _reset_state(app)
    lock_path = app / ".metaopencoach.lock"
    lock_path.write_text("", encoding="utf-8")
    proc = _launch(app, free_port())
    try:
        output, _ = proc.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        _stop(proc)
        pytest.fail("il server ha acquisito un lock vuoto appena creato")
    assert proc.returncode not in (0, None), output
    assert "LOCK" in output, output
    assert lock_path.exists(), "il lock di un altro processo e' stato cancellato"


def test_old_empty_lock_is_stale(generated):
    app, _ = generated
    _reset_state(app)
    lock_path = app / ".metaopencoach.lock"
    lock_path.write_text("", encoding="utf-8")
    old = time.time() - 120
    os.utime(lock_path, (old, old))
    with running_server(app) as url:
        with urllib.request.urlopen(url + "/api/auth/status", timeout=5) as response:
            assert response.status == 200


def test_release_does_not_delete_a_foreign_lock(generated):
    app, _ = generated
    _reset_state(app)
    sleeper = subprocess.Popen(["sleep", "120"])
    proc = _launch(app, free_port())
    try:
        # Attende il lock senza dipendere dalla porta: il file compare prima
        # che il server risponda.
        deadline = time.time() + 30
        lock_path = app / ".metaopencoach.lock"
        while time.time() < deadline and not lock_path.exists():
            if proc.poll() is not None:
                pytest.fail(f"server terminato: {proc.stdout.read() if proc.stdout else ''}")
            time.sleep(0.1)
        assert lock_path.exists(), "lock mai creato"
        # Un altro processo sostituisce il lock: il release non deve toccarlo.
        lock_path.write_text(
            json.dumps({"pid": sleeper.pid, "startedAt": "2026-01-01T00:00:00.000Z"}),
            encoding="utf-8",
        )
        _stop(proc)
        assert lock_path.exists(), "il release ha cancellato il lock di un altro pid"
        assert _read_lock(app)["pid"] == sleeper.pid
    finally:
        if proc.poll() is None:
            _stop(proc)
        sleeper.terminate()
        sleeper.wait(timeout=10)
        (app / ".metaopencoach.lock").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 6. LOW — initDb atomico/cifrato, cleanup .tmp, symlink rifiutato.
# ---------------------------------------------------------------------------

def test_orphan_tmp_files_are_cleaned_at_startup(generated):
    app, _ = generated
    _reset_state(app)
    orphan = app / "database.json.99999.deadbeef.tmp"
    marker_orphan = app / ".metaopencoach.firstrun.99999.deadbeef.tmp"
    orphan.write_text("partial", encoding="utf-8")
    marker_orphan.write_text("partial", encoding="utf-8")
    with running_server(app):
        pass
    assert not orphan.exists(), "database tmp orfano non rimosso"
    assert not marker_orphan.exists(), "marker tmp orfano non rimosso"
    assert not list(app.glob("database.json.*.tmp"))


@pytest.mark.skipif(os.name == "nt", reason="symlink non privilegiati su Windows")
def test_database_symlink_write_is_refused(generated):
    app, _ = generated
    _reset_state(app)
    db_path = app / "database.json"
    with running_server(app) as url:
        token = register(url)

    real = app / "real-database.json"
    db_path.rename(real)
    db_path.symlink_to(real)
    baseline = real.read_bytes()

    with running_server(app) as url:
        status, body = api(
            url + "/api/users",
            "POST",
            token,
            {"id": "symlink-target", "name": "X", "profile": {"1_nome": "X"}},
        )
    assert status >= 500, f"write su symlink accettata: {status} {body}"
    assert db_path.is_symlink(), "il symlink e' stato sostituito"
    assert real.read_bytes() == baseline, "il file puntato dal symlink e' stato modificato"


def test_init_db_is_atomic_and_not_plaintext(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app):
        pass
    db_path = app / "database.json"
    raw = db_path.read_text(encoding="utf-8")
    payload = json.loads(raw)
    assert {"iv", "data", "authTag"} <= payload.keys()
    assert "settings" not in payload, "DB di bootstrap scritto in chiaro"
    assert not list(app.glob("database.json.*.tmp"))


# ---------------------------------------------------------------------------
# 7. ALTO — anno ISO al confine: 31/12 e 1/1 sono la stessa settimana.
# ---------------------------------------------------------------------------

def test_iso_week_boundary_uses_iso_year_for_duplicate_check(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        create_user(url, token, "iso-boundary")

        # Check-in del 31/12/2026: ISO 2026-W53. La voce ha la data reale,
        # quindi il controllo duplicato deve usare la settimana della data.
        status, body = api(
            url + "/api/users/iso-boundary",
            "PUT",
            token,
            {
                "progressData": {
                    "weightHistory": [{"date": "2026-12-31", "weight": 80, "bodyFat": 20}],
                    "performanceHistory": [],
                    "adherenceHistory": [{
                        "week": "2026-W53",
                        "workouts_completed": 3,
                        "workouts_planned": 4,
                        "stressLevel": 5,
                        "sleepHours": 7,
                        "date": "2026-12-31",
                    }],
                }
            },
        )
        assert status == 200, body

        # 1/1/2027 e' ancora 2026-W53: il secondo check-in va rifiutato.
        status, body = api(
            url + "/api/users/iso-boundary/progress",
            "POST",
            token,
            {"weight": 81, "adherence": {
                "date": "2027-01-01",
                "workouts_completed": 4,
                "workouts_planned": 4,
            }},
        )
        assert status == 403, body

        # 4/1/2027 apre 2027-W01: accettato, e la settimana salvata usa
        # l'anno ISO (2027), non l'anno di calendario della data del server.
        status, body = api(
            url + "/api/users/iso-boundary/progress",
            "POST",
            token,
            {"weight": 81, "adherence": {
                "date": "2027-01-04",
                "workouts_completed": 4,
                "workouts_planned": 4,
            }},
        )
        assert status == 200, body

        status, body = api(url + "/api/users/iso-boundary", "GET", token)
        assert status == 200, body
        history = json.loads(body)["progressData"]["adherenceHistory"]
        assert history[-1]["week"] == "2027-W01", history
        assert history[-1]["date"] == "2027-01-04", history
