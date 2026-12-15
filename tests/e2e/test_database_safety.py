"""E2E sulle regressioni di sicurezza del database (bug unit B1).

1. La prima registrazione cifra il database. Una seconda registrazione senza
   token valido deve fallire con 401 e non deve riscrivere database.json; con il
   token della sessione esistente deve condividere lo stesso DEK e non toccare
   il file.
2. Un database corrotto mentre il server gira deve produrre 500 e non essere
   sovrascritto con dati di default.
3. Se il database non e' scrivibile la richiesta deve fallire con 5xx, non
   riportare un falso successo.
"""

from __future__ import annotations

import json
import os
import socket
import stat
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


@pytest.fixture
def server(generated):
    app, _ = generated
    _reset_state(app)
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


def _register(api, url, username, password=PASSWORD, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return api.post(
        url + "/api/auth/register",
        headers=headers,
        data=json.dumps({"username": username, "password": password}),
    )


def _login(api, url, username, password=PASSWORD):
    return api.post(
        url + "/api/auth/login",
        headers={"Content-Type": "application/json"},
        data=json.dumps({"username": username, "password": password}),
    )


def _create_client(api, url, token, client_id):
    return api.post(
        url + "/api/users",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        data=json.dumps(
            {
                "id": client_id,
                "name": "Atleta Uno",
                "profile": {"1_nome": "Atleta Uno", "3_obiettivo_peso": "78"},
            }
        ),
    )


def _users(api, url, token):
    return api.get(url + "/api/users", headers={"Authorization": f"Bearer {token}"})


DECRYPT_DB_SCRIPT = r"""
const crypto = require('crypto');
const fs = require('fs');
const auth = JSON.parse(fs.readFileSync('auth.json', 'utf8'));
const record = auth.users[process.argv[2]];
const kek = crypto.pbkdf2Sync(process.argv[1], Buffer.from(record.salt, 'hex'), 100000, 32, 'sha512');
const unwrap = crypto.createDecipheriv('aes-256-gcm', kek, Buffer.from(record.iv, 'hex'));
unwrap.setAuthTag(Buffer.from(record.authTag, 'hex'));
let dek = unwrap.update(record.wrappedDEK, 'hex', 'hex');
dek += unwrap.final('hex');
const payload = JSON.parse(fs.readFileSync('database.json', 'utf8'));
const decrypt = crypto.createDecipheriv('aes-256-gcm', Buffer.from(dek, 'hex'), Buffer.from(payload.iv, 'hex'));
decrypt.setAuthTag(Buffer.from(payload.authTag, 'hex'));
let out = decrypt.update(payload.data, 'hex', 'utf8');
out += decrypt.final('utf8');
process.stdout.write(out);
"""


def _decrypt_database(app: Path, username: str = "coach") -> dict:
    """Decifra database.json con la DEK avvolta in auth.json (prova reale)."""
    result = subprocess.run(
        ["node", "-e", DECRYPT_DB_SCRIPT, PASSWORD, username],
        cwd=str(app),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"decifratura database fallita: {result.stderr}"
    return json.loads(result.stdout)


def test_first_registration_initializes_db_and_second_requires_token(server, api):
    app, url = server
    db_path = app / "database.json"

    first = _register(api, url, "coach")
    assert first.status == 200, first.text()
    token1 = first.json()["token"]

    # Il database esiste ed e' cifrato: nessun campo in chiaro.
    raw = db_path.read_bytes()
    payload = json.loads(raw)
    assert {"iv", "data", "authTag"} <= payload.keys(), "database non cifrato"
    # Assert utile: il file cifrato si decifra davvero con la DEK dell'account.
    # ("coach" not in raw era vacuo: data/authTag sono esadecimali, non possono
    # contenere caratteri fuori da [0-9a-f].)
    assert _decrypt_database(app)["users"] == []

    created = _create_client(api, url, token1, "atleta-1")
    assert created.status == 201, created.text()

    # Il ricalcolo analytics e' debounced di 1.5s: attendere il timer rende il
    # baseline stabile (altrimenti la scrittura in background cambia il file e
    # i confronti successivi falliscono a intermittenza).
    time.sleep(2.0)
    baseline = db_path.read_bytes()
    assert [user["id"] for user in _decrypt_database(app)["users"]] == ["atleta-1"]

    # Seconda registrazione senza token: rifiutata, file intatto.
    without_token = _register(api, url, "intruso")
    assert without_token.status == 401, without_token.text()
    assert db_path.read_bytes() == baseline, "database sovrascritto senza token"

    # Seconda registrazione con il token della prima sessione: stesso DEK,
    # database non riscritto.
    with_token = _register(api, url, "secondo", password="password456", token=token1)
    assert with_token.status == 200, with_token.text()
    token2 = with_token.json()["token"]
    assert db_path.read_bytes() == baseline, "database riscritto dalla seconda registrazione"

    for username, password in (("coach", PASSWORD), ("secondo", "password456")):
        logged = _login(api, url, username, password)
        assert logged.status == 200, logged.text()
        users = _users(api, url, logged.json()["token"])
        assert users.status == 200, users.text()
        assert [user["id"] for user in users.json()] == ["atleta-1"], username

    shared = _users(api, url, token2)
    assert shared.status == 200, shared.text()
    assert [user["id"] for user in shared.json()] == ["atleta-1"]
    assert not (app / "database.json.tmp").exists(), "file temporaneo rimasto indietro"


def test_corrupt_database_returns_500_and_is_not_overwritten(server, api):
    app, url = server
    db_path = app / "database.json"

    first = _register(api, url, "coach")
    assert first.status == 200, first.text()
    token = first.json()["token"]
    assert _create_client(api, url, token, "atleta-1").status == 201

    corrupt = b"{ this is not a valid encrypted database"
    db_path.write_bytes(corrupt)

    response = _users(api, url, token)
    assert response.status == 500, f"database corrotto accettato: {response.status} {response.text()}"
    assert response.headers.get("content-type", "").startswith("application/json")
    assert response.json().get("error")

    assert db_path.read_bytes() == corrupt, "database corrotto sovrascritto con i default"
    assert not (app / "database.json.tmp").exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignora i permessi della directory")
def test_unwritable_directory_returns_5xx_and_keeps_db(server, api):
    app, url = server
    db_path = app / "database.json"

    first = _register(api, url, "coach")
    assert first.status == 200, first.text()
    token = first.json()["token"]
    baseline = db_path.read_bytes()

    original_mode = stat.S_IMODE(app.stat().st_mode)
    os.chmod(app, 0o555)
    try:
        failed = _create_client(api, url, token, "atleta-non-salvato")
        assert failed.status >= 500, f"scrittura fallita ma risposta {failed.status}: {failed.text()}"
        assert db_path.read_bytes() == baseline, "database modificato nonostante l'errore"
        assert not (app / "database.json.tmp").exists(), "file temporaneo rimasto indietro"
    finally:
        os.chmod(app, original_mode)

    # La coda delle scritture non resta avvelenata dopo un errore.
    recovered = _create_client(api, url, token, "atleta-2")
    assert recovered.status == 201, recovered.text()
    listed = _users(api, url, token)
    assert listed.status == 200, listed.text()
    assert [user["id"] for user in listed.json()] == ["atleta-2"]
