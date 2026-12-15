"""Terza review sul server: findings MEDIUM/LOW server-side.

Copre:
1. test-ai non esfiltra la chiave salvata verso un endpoint diverso.
2. auth.json e sessions.json sono scritti in modo atomico e con mode 0600;
   un rename fallito lascia il file precedente intatto.
3. Il first run cifra il database PRIMA di creare l'account; un database noto
   corrotto con utenti presenti produce un 500 esplicito, mai un default muto.
4. Una seconda istanza sullo stesso baseDir viene rifiutata subito.
5. aiModel non string -> 400; base URL con query string conserva il path;
   adherence.date non ISO ricade sulla data reale; doppio check-in in race.

Nessun browser: solo HTTP/urllib e Node headless.
"""

from __future__ import annotations

import datetime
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
STATE_FILES = ("database.json", "auth.json", "sessions.json", ".metaopencoach.lock")
PASSWORD = "password123"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _reset_state(app: Path) -> None:
    for name in STATE_FILES:
        path = app / name
        if path.is_dir() and not path.is_symlink():
            for child in path.iterdir():
                child.unlink()
            path.rmdir()
        else:
            path.unlink(missing_ok=True)
    for leftover in app.glob("database.json.*.tmp"):
        if leftover.is_file():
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


@contextmanager
def running_server(app: Path, extra_env: dict[str, str] | None = None):
    port = free_port()
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["NODE_PATH"] = str(NODE_MODULES)
    env.pop("AI_API_KEY", None)
    env.update(extra_env or {})
    proc = subprocess.Popen(
        ["node", "server.js"],
        cwd=str(app),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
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


# ---------------------------------------------------------------------------
# Node helpers: auth files and encrypted database, no browser involved.
# ---------------------------------------------------------------------------

DECRYPT_DEK_SCRIPT = r"""
const crypto = require('crypto');
const fs = require('fs');
const auth = JSON.parse(fs.readFileSync('auth.json', 'utf8'));
const record = auth.users[process.argv[2] || 'coach'];
const kek = crypto.pbkdf2Sync(process.argv[1], Buffer.from(record.salt, 'hex'), 100000, 32, 'sha512');
const decipher = crypto.createDecipheriv('aes-256-gcm', kek, Buffer.from(record.iv, 'hex'));
decipher.setAuthTag(Buffer.from(record.authTag, 'hex'));
let dek = decipher.update(record.wrappedDEK, 'hex', 'hex');
dek += decipher.final('hex');
process.stdout.write(dek);
"""


def _decrypt_dek(app: Path, username: str = "coach") -> str:
    result = subprocess.run(
        ["node", "-e", DECRYPT_DEK_SCRIPT, PASSWORD, username],
        cwd=str(app),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"decifratura DEK fallita: {result.stderr}"
    return result.stdout.strip()


WRITE_DB_SCRIPT = r"""
const crypto = require('crypto');
const fs = require('fs');
const dek = Buffer.from(process.argv[1], 'hex');
const db = JSON.parse(process.argv[2]);
const iv = crypto.randomBytes(16);
const cipher = crypto.createCipheriv('aes-256-gcm', dek, iv);
let data = cipher.update(JSON.stringify(db), 'utf8', 'hex');
data += cipher.final('hex');
fs.writeFileSync('database.json', JSON.stringify({
  iv: iv.toString('hex'),
  data,
  authTag: cipher.getAuthTag().toString('hex')
}));
"""


def _write_db(app: Path, dek_hex: str, db: dict) -> None:
    result = subprocess.run(
        ["node", "-e", WRITE_DB_SCRIPT, dek_hex, json.dumps(db)],
        cwd=str(app),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"scrittura DB cifrato fallita: {result.stderr}"


ATOMIC_SUCCESS_SCRIPT = r"""
const fs = require('fs');
const path = require('path');
const auth = require(path.resolve('server-auth.js'));
(async () => {
  const first = await auth.registerUser('primo', 'password123');
  const second = await auth.verifyUser('primo', 'password123');
  if (!first.sessionToken || !second.sessionToken) throw new Error('missing token');
  console.log(JSON.stringify({ ok: true }));
  process.exit(0);
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""

ATOMIC_FAULT_SCRIPT = r"""
const fs = require('fs');
const path = require('path');
const auth = require(path.resolve('server-auth.js'));
(async () => {
  await auth.registerUser('primo', 'password123');
  const authBefore = fs.readFileSync('auth.json', 'utf8');
  const sessionsBefore = fs.readFileSync('sessions.json', 'utf8');

  const realRename = fs.renameSync;
  fs.renameSync = () => { throw new Error('injected rename failure'); };
  let failed = false;
  try {
    await auth.registerUser('secondo', 'password123');
  } catch (error) {
    failed = true;
  } finally {
    fs.renameSync = realRename;
  }
  if (!failed) throw new Error('second registration unexpectedly succeeded');

  if (fs.readFileSync('auth.json', 'utf8') !== authBefore) throw new Error('auth.json changed after failed write');
  if (fs.readFileSync('sessions.json', 'utf8') !== sessionsBefore) throw new Error('sessions.json changed after failed write');
  JSON.parse(authBefore);
  JSON.parse(sessionsBefore);
  const leftovers = fs.readdirSync('.').filter((name) => name.endsWith('.tmp'));
  if (leftovers.length) throw new Error('temp files left behind: ' + leftovers.join(','));
  console.log(JSON.stringify({ ok: true, failed: true }));
  process.exit(0);
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""


def _run_node(app: Path, source: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["NODE_PATH"] = str(NODE_MODULES)
    return subprocess.run(
        ["node", "-e", source],
        cwd=str(app),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


# ---------------------------------------------------------------------------
# 1. test-ai cross-endpoint: la chiave salvata non esce mai.
# ---------------------------------------------------------------------------

def test_test_ai_does_not_exfiltrate_saved_key(generated):
    app, _ = generated
    _reset_state(app)
    with stub_provider() as (first_url, first_captured), \
            stub_provider() as (second_url, second_captured), \
            running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": first_url,
             "aiModel": "good-model", "apiKey": "secret-key"},
        )
        assert status == 200, body

        # Chiave vuota + endpoint diverso: niente 400 (l'endpoint non richiede
        # una chiave per essere provato). La richiesta parte senza Authorization:
        # la chiave salvata non esce e quella di ambiente non viene ereditata.
        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": second_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, f"falso 400 su endpoint diverso senza chiave: {status} {body}"
        assert len(second_captured) == 1, f"richiesta non partita: {second_captured}"
        assert "authorization" not in second_captured[-1]["headers"], second_captured[-1]["headers"]

        # Con una chiave esplicita la richiesta parte, ma non e' quella salvata.
        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": second_url,
             "aiModel": "good-model", "apiKey": "own-key"},
        )
        assert status == 200, body
        assert len(second_captured) == 2, second_captured
        authorization = second_captured[-1]["headers"].get("authorization", "")
        assert authorization == "Bearer own-key", authorization
        assert "secret-key" not in authorization
        assert all("secret-key" not in entry["headers"].get("authorization", "")
                   for entry in first_captured + second_captured)


# ---------------------------------------------------------------------------
# 2. auth.json / sessions.json atomici e privati.
# ---------------------------------------------------------------------------

def test_auth_and_sessions_files_are_private_and_valid(generated):
    app, _ = generated
    _reset_state(app)
    result = _run_node(app, ATOMIC_SUCCESS_SCRIPT)
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"

    for name in ("auth.json", "sessions.json"):
        path = app / name
        assert path.exists(), f"{name} non scritto"
        json.loads(path.read_text(encoding="utf-8"))
        if os.name != "nt":
            assert _mode(path) == 0o600, f"{name} mode {oct(_mode(path))}"


def test_failed_auth_rename_keeps_previous_file_intact(generated):
    app, _ = generated
    _reset_state(app)
    result = _run_node(app, ATOMIC_FAULT_SCRIPT)
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload == {"ok": True, "failed": True}

    auth = json.loads((app / "auth.json").read_text(encoding="utf-8"))
    assert "primo" in auth["users"]
    assert "secondo" not in auth["users"]
    if os.name != "nt":
        assert _mode(app / "auth.json") == 0o600
        assert _mode(app / "sessions.json") == 0o600


# ---------------------------------------------------------------------------
# 3. First run: DB cifrato prima dell'account; DB corrotto -> 500 esplicito.
# ---------------------------------------------------------------------------

@pytest.mark.skipif(os.geteuid() == 0, reason="root ignora i permessi della directory")
def test_first_run_writes_db_before_account_and_recovers(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        db_path = app / "database.json"
        assert db_path.exists()
        bootstrap = db_path.read_bytes()
        assert {"iv", "data", "authTag"} <= json.loads(bootstrap).keys(), "initDb non cifra il DB"

        original_mode = stat.S_IMODE(app.stat().st_mode)
        os.chmod(app, 0o555)
        try:
            status, body = api(url + "/api/auth/register", "POST", None,
                               {"username": "coach", "password": PASSWORD})
            assert status >= 500, f"scrittura fallita ma risposta {status}: {body}"
        finally:
            os.chmod(app, original_mode)

        auth_path = app / "auth.json"
        if auth_path.exists():
            assert "coach" not in json.loads(auth_path.read_text(encoding="utf-8")).get("users", {})
        assert db_path.read_bytes() == bootstrap, "il DB di bootstrap e' stato modificato dal tentativo fallito"

        token = register(url)
        payload = json.loads(db_path.read_text(encoding="utf-8"))
        assert {"iv", "data", "authTag"} <= payload.keys(), "database non cifrato dopo il retry"
        status, body = api(url + "/api/users", "GET", token)
        assert status == 200, body


def test_corrupt_database_with_users_is_explicit_500(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
    db_path = app / "database.json"
    original = db_path.read_bytes()

    # Plaintext database while an account exists: startup must flag it.
    db_path.write_bytes(b'{"users": [], "settings": {}}')
    with running_server(app) as url:
        status, body = api(url + "/api/users", "GET", token)
        assert status == 500, f"database in chiaro accettato: {status} {body}"
        error = json.loads(body).get("error", "")
        assert "database.json" in error, error
        assert "encrypted" in error or "backup" in error.lower(), error
        assert db_path.read_bytes() == b'{"users": [], "settings": {}}', "DB corrotto sovrascritto"

    # Struttura cifrata ma authTag sbagliato: decrypt fallisce, messaggio esplicito.
    tampered = json.loads(original)
    tampered["authTag"] = "00" * 16
    db_path.write_bytes(json.dumps(tampered).encode())
    with running_server(app) as url:
        status, body = api(url + "/api/users", "GET", token)
        assert status == 500, f"DB non decifrabile accettato: {status} {body}"
        error = json.loads(body).get("error", "")
        assert "decrypt" in error.lower(), error
        assert "database.json" in error, error
        assert json.loads(db_path.read_text(encoding="utf-8"))["authTag"] == "00" * 16


# ---------------------------------------------------------------------------
# 4. Seconda istanza sullo stesso baseDir.
# ---------------------------------------------------------------------------

def test_second_instance_same_directory_is_refused(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        db_path = app / "database.json"
        baseline = db_path.read_bytes()

        env = os.environ.copy()
        env["PORT"] = str(free_port())
        env["NODE_PATH"] = str(NODE_MODULES)
        second = subprocess.Popen(
            ["node", "server.js"],
            cwd=str(app),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            output, _ = second.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            second.kill()
            second.communicate()
            pytest.fail("la seconda istanza non e' uscita")
        assert second.returncode not in (0, None), f"seconda istanza avviata: rc={second.returncode}"
        assert "already running" in output or "LOCK" in output, output
        assert db_path.read_bytes() == baseline, "la seconda istanza ha toccato il database"

        status, body = api(url + "/api/users", "GET", token)
        assert status == 200, f"la prima istanza non risponde piu': {status} {body}"


# ---------------------------------------------------------------------------
# 5. LOW: aiModel, query string, date ISO, doppio check-in.
# ---------------------------------------------------------------------------

def test_ai_model_must_be_string_on_config_and_chat(generated):
    app, _ = generated
    _reset_state(app)
    with stub_provider() as (base_url, _captured), running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": 123, "apiKey": ""},
        )
        assert status == 400, f"aiModel numerico accettato su ai-config: {status} {body}"
        assert "aiModel" in json.loads(body).get("error", "")

        # Chat con aiModel numerico gia' presente nel DB: 400, non 500.
        dek = _decrypt_dek(app)
        _write_db(app, dek, {
            "settings": {"apiKey": "", "aiProvider": "custom", "aiBaseUrl": base_url,
                         "aiModel": 123, "configDone": True},
            "users": [{
                "id": "num-model", "name": "Num", "profile": {},
                "chatHistory": [], "longTermSummary": "",
                "progressData": {"weightHistory": [], "performanceHistory": [], "adherenceHistory": []},
            }],
            "analytics": {"lastCalculation": None, "globalMetrics": {}, "patterns": {}, "benchmarks": {}},
        })
        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "num-model", "message": "Ciao"})
        assert status == 400, f"aiModel numerico accettato su chat: {status} {body}"
        assert "aiModel" in json.loads(body).get("error", "")


def test_base_url_query_string_keeps_request_path(generated):
    app, _ = generated
    _reset_state(app)
    with stub_provider() as (base_url, captured), running_server(app) as url:
        token = register(url)
        with_query = base_url + "?tenant=abc"
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": with_query,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body

        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": with_query,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        assert captured, "nessuna richiesta al provider"
        assert captured[-1]["path"] == "/v1/chat/completions?tenant=abc", captured[-1]["path"]


def test_adherence_date_must_be_valid_iso(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        create_user(url, token, "date-bad")
        create_user(url, token, "date-good")
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()

        for user_id, sent in (("date-bad", "2026-02-30"), ("date-good", "2026-01-02")):
            status, body = api(
                url + f"/api/users/{user_id}/progress",
                "POST",
                token,
                {"adherence": {"workouts_completed": 2, "workouts_planned": 3,
                               "stressLevel": 5, "sleepHours": 7, "date": sent}},
            )
            assert status == 200, body

        for user_id, expected in (("date-bad", today), ("date-good", "2026-01-02")):
            status, body = api(url + f"/api/users/{user_id}", "GET", token)
            assert status == 200, body
            history = json.loads(body)["progressData"]["adherenceHistory"]
            assert history[-1]["date"] == expected, (user_id, history[-1])


def test_concurrent_double_checkin_only_one_wins(generated):
    app, _ = generated
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        create_user(url, token, "race-checkin")

        barrier = threading.Barrier(2)
        results: list[tuple[int, str] | None] = [None, None]

        def worker(index: int):
            barrier.wait()
            results[index] = api(
                url + "/api/users/race-checkin/progress",
                "POST",
                token,
                {"adherence": {"workouts_completed": 1, "workouts_planned": 2,
                               "stressLevel": 4, "sleepHours": 8}},
            )

        threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        assert all(result is not None for result in results), results

        statuses = sorted(result[0] for result in results)
        assert statuses == [200, 403], results

        status, body = api(url + "/api/users/race-checkin", "GET", token)
        assert status == 200, body
        history = json.loads(body)["progressData"]["adherenceHistory"]
        assert len(history) == 1, f"doppio check-in persistito: {history}"
