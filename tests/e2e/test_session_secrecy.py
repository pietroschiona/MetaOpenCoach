"""E2E: sessions.json non deve esporre token ne' DEK utilizzabili.

Minaccia: chi legge ``sessions.json`` (backup, cartella sincronizzata, disco
non cifrato) trova il token di sessione come chiave e la DEK del database in
esadecimale. Con quei due valori apre ``database.json``. I permessi 0600 non
proteggono una copia del file.

Copre:
1. il file non contiene il token, la DEK in chiaro ne' un campo ``dek``;
2. il formato legacy (chiave = token, DEK hex) viene migrato al primo avvio e
   il vecchio token continua ad autenticare;
3. un record non decifrabile produce 401 e viene rimosso, senza fallback a una
   DEK in chiaro e senza crash del server.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"
STATE_FILES = ("database.json", "database.json.tmp", "auth.json", "sessions.json")
PASSWORD = "password123"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _reset_state(app: Path) -> None:
    for name in STATE_FILES:
        (app / name).unlink(missing_ok=True)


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


@contextlib.contextmanager
def running_server(app: Path, seed=None):
    """Avvia server.js sull'app generata; ``seed(app)`` scrive lo stato prima."""
    _reset_state(app)
    if seed is not None:
        seed(app)
    port = free_port()
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["NODE_PATH"] = str(NODE_MODULES)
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
        yield app, url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


@pytest.fixture(scope="module")
def api():
    with sync_playwright() as pw:
        context = pw.request.new_context()
        yield context
        context.dispose()


def _register(api, url, username="coach", password=PASSWORD):
    return api.post(
        url + "/api/auth/register",
        headers={"Content-Type": "application/json"},
        data=json.dumps({"username": username, "password": password}),
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _users(api, url, token):
    return api.get(url + "/api/users", headers={"Authorization": f"Bearer {token}"})


def _decrypt_dek(app: Path) -> str:
    """Recupera la DEK in chiaro da auth.json con la password, via Node."""
    script = """
const crypto = require('crypto');
const fs = require('fs');
const auth = JSON.parse(fs.readFileSync('auth.json', 'utf8'));
const record = auth.users['coach'];
const kek = crypto.pbkdf2Sync(process.argv[1], Buffer.from(record.salt, 'hex'), 100000, 32, 'sha512');
const decipher = crypto.createDecipheriv('aes-256-gcm', kek, Buffer.from(record.iv, 'hex'));
decipher.setAuthTag(Buffer.from(record.authTag, 'hex'));
let dek = decipher.update(record.wrappedDEK, 'hex', 'hex');
dek += decipher.final('hex');
process.stdout.write(dek);
"""
    result = subprocess.run(
        ["node", "-e", script, PASSWORD],
        cwd=str(app),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"decifratura DEK fallita: {result.stderr}"
    return result.stdout.strip()


def _write_encrypted_db(app: Path, dek_hex: str, users: list[dict]) -> None:
    """Scrive database.json cifrato con la DEK indicata, come farebbe il server."""
    script = """
const crypto = require('crypto');
const fs = require('fs');
const dek = Buffer.from(process.argv[1], 'hex');
const users = JSON.parse(process.argv[2]);
const db = {
  settings: { apiKey: '', aiProvider: 'lmstudio', aiBaseUrl: 'http://localhost:1234/v1', aiModel: 'm', configDone: false },
  users,
  analytics: { lastCalculation: null, globalMetrics: {}, patterns: {}, benchmarks: {} }
};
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
    result = subprocess.run(
        ["node", "-e", script, dek_hex, json.dumps(users)],
        cwd=str(app),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"scrittura database cifrato fallita: {result.stderr}"


def test_sessions_file_does_not_leak_token_or_dek(generated, api):
    app, _ = generated
    with running_server(app) as (app, url):
        registered = _register(api, url)
        assert registered.status == 200, registered.text()
        token = registered.json()["token"]

        created = api.post(
            url + "/api/users",
            headers=_auth(token),
            data=json.dumps(
                {
                    "id": "privacy-athlete",
                    "name": "Privacy",
                    "profile": {"1_nome": "Privacy", "3_obiettivo_peso": "70"},
                }
            ),
        )
        assert created.status == 201, created.text()

        raw = (app / "sessions.json").read_text(encoding="utf-8")
        data = json.loads(raw)

        assert token not in raw, "il token di sessione e' scritto in sessions.json"
        assert all(token not in key for key in data), "una chiave di sessions.json e' il token"
        for record in data.values():
            assert "dek" not in record, "campo dek in chiaro in sessions.json"
            assert "token" not in record

        dek_hex = _decrypt_dek(app)
        assert dek_hex not in raw, "la DEK del database e' in chiaro in sessions.json"
        assert dek_hex not in json.dumps(data), "la DEK del database e' in chiaro in sessions.json"

        # Il token presentato continua a funzionare.
        users = _users(api, url, token)
        assert users.status == 200, users.text()


def test_legacy_sessions_file_is_migrated(generated, api):
    app, _ = generated
    token = "ab" * 32  # 64 hex: token legacy generato da randomBytes(32)
    dek = "cd" * 32  # 32 byte di DEK in esadecimale
    legacy = {
        token: {
            "username": "coach",
            "dek": dek,
            "expiresAt": int(time.time() * 1000) + 3_600_000,
        }
    }

    def seed(path: Path) -> None:
        (path / "sessions.json").write_text(json.dumps(legacy), encoding="utf-8")
        # Database reale cifrato con la stessa DEK: se la migrazione unwrappa
        # correttamente, il token legacy rilegge questi utenti.
        _write_encrypted_db(path, dek, [{"id": "legacy-athlete", "name": "Legacy"}])

    with running_server(app, seed=seed) as (app, url):
        raw = (app / "sessions.json").read_text(encoding="utf-8")
        data = json.loads(raw)

        assert token not in raw, "token legacy ancora in chiaro dopo la migrazione"
        assert token not in data, "chiave legacy ancora presente dopo la migrazione"
        assert dek not in raw, "DEK legacy ancora in chiaro dopo la migrazione"
        expected = hashlib.sha256(token.encode()).hexdigest()
        assert expected in data, "il record migrato non e' indicizzato per sha256(token)"
        assert len(data) == 1, f"record inattesi dopo la migrazione: {list(data)}"

        # Il vecchio token autentica ancora e decifra il database (migrazione
        # trasparente: la DEK unwrappata e' quella vera).
        users = _users(api, url, token)
        assert users.status == 200, users.text()
        assert [user["id"] for user in users.json()] == ["legacy-athlete"]


def test_corrupt_session_record_is_rejected_and_removed(generated, api):
    app, _ = generated
    token = "ef" * 32
    key = hashlib.sha256(token.encode()).hexdigest()
    corrupt = {
        key: {
            "username": "coach",
            "expiresAt": int(time.time() * 1000) + 3_600_000,
            "v": 2,
            "keyIv": "00" * 12,
            "keyData": "deadbeef",
            "keyTag": "00" * 16,
        }
    }

    def seed(path: Path) -> None:
        (path / "sessions.json").write_text(json.dumps(corrupt), encoding="utf-8")

    with running_server(app, seed=seed) as (app, url):
        rejected = _users(api, url, token)
        assert rejected.status == 401, (
            f"record non decifrabile accettato: {rejected.status} {rejected.text()}"
        )

        data = json.loads((app / "sessions.json").read_text(encoding="utf-8"))
        assert key not in data, "record non decifrabile non rimosso"

        # Il server resta vivo: nessun crash, nessun fallback a una DEK in chiaro.
        with urllib.request.urlopen(url + "/api/auth/status", timeout=5) as response:
            assert response.status == 200
