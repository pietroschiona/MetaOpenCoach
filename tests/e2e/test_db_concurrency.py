"""E2E: lost update su database.json sotto richieste concorrenti reali.

Bug: ogni route mutante fa read-modify-write in sequenza
``readDb()`` -> mutazione in memoria -> ``safeWriteDb()``. ``safeWriteDb``
serializza solo la scrittura finale, non l'intero ciclo: due richieste che
leggono lo stesso snapshot scrivono ciascuna la propria copia e l'ultima
sovrascrive le altre (lost update).

I test lanciano N richieste HTTP reali in parallelo (stesso processo server,
connessioni separate) e verificano che *tutte* le mutazioni siano persistite.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"
STATE_FILES = ("database.json", "database.json.tmp", "auth.json", "sessions.json")
PASSWORD = "password123"
REQUEST_TIMEOUT = 120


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


class _ProviderStub(BaseHTTPRequestHandler):
    """Provider OpenAI-compatibile locale: chat + embeddings."""

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length or 0)
        if self.path.endswith("/embeddings"):
            payload = {"data": [{"embedding": [0.01, 0.02, 0.03]}]}
        else:
            payload = {
                "choices": [
                    {"message": {"content": "Risposta del coach"}, "finish_reason": "stop"}
                ]
            }
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def provider_url():
    stub = ThreadingHTTPServer(("127.0.0.1", 0), _ProviderStub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{stub.server_address[1]}/v1"
    finally:
        stub.shutdown()
        stub.server_close()


def _request(url: str, method: str, path: str, payload=None, token=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Connection", "close")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def _register(url: str) -> str:
    status, body = _request(
        url,
        "POST",
        "/api/auth/register",
        {"username": "coach", "password": PASSWORD},
    )
    assert status == 200, f"register {status}: {body}"
    return json.loads(body)["token"]


def _get_json(url: str, path: str, token: str):
    status, body = _request(url, "GET", path, token=token)
    assert status == 200, f"GET {path} -> {status}: {body}"
    return json.loads(body)


def _fire_concurrently(url: str, token: str, calls):
    """Invia tutte le chiamate insieme; restituisce [(status, body)] in ordine."""
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)

    def worker(index: int, method: str, path: str, payload):
        barrier.wait()
        results[index] = _request(url, method, path, payload, token)

    threads = [
        threading.Thread(target=worker, args=(i, *call), daemon=True)
        for i, call in enumerate(calls)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=REQUEST_TIMEOUT + 30)
    assert all(result is not None for result in results), "richiesta concorrente non conclusa"
    return results


def _assert_no_5xx(results, label: str) -> None:
    server_errors = [r for r in results if r[0] >= 500]
    assert not server_errors, f"{label}: risposte 5xx sotto concorrenza: {server_errors}"


def test_concurrent_user_creation_persists_every_mutation(server):
    _, url = server
    token = _register(url)

    total = 12
    calls = [
        (
            "POST",
            "/api/users",
            {
                "id": f"concurrent-athlete-{i}",
                "name": f"Atleta {i}",
                "profile": {"1_nome": f"Atleta {i}", "3_obiettivo_peso": "80"},
            },
        )
        for i in range(total)
    ]

    results = _fire_concurrently(url, token, calls)
    _assert_no_5xx(results, "creazione concorrente")
    statuses = [status for status, _ in results]
    assert all(status == 201 for status in statuses), (
        f"creazioni non tutte 201: {statuses}; body: {[body for _, body in results]}"
    )

    users = _get_json(url, "/api/users", token)
    ids = {user["id"] for user in users}
    missing = [call[2]["id"] for call in calls if call[2]["id"] not in ids]
    assert not missing, (
        f"lost update: {len(missing)}/{total} creazioni perse: {missing}; "
        f"utenti persistiti: {len(ids)}"
    )
    assert len(users) == total, f"attesi {total} utenti, persistiti {len(users)}"


def test_concurrent_chat_and_user_creation_do_not_clobber_each_other(
    server, provider_url
):
    _, url = server
    token = _register(url)

    configured = _request(
        url,
        "POST",
        "/api/settings/ai-config",
        {
            "aiProvider": "lmstudio",
            "aiBaseUrl": provider_url,
            "aiModel": "stub-model",
            "apiKey": "",
        },
        token,
    )
    assert configured[0] == 200, configured

    chat_user = "chat-athlete"
    created = _request(
        url,
        "POST",
        "/api/users",
        {
            "id": chat_user,
            "name": "Atleta Chat",
            "profile": {"1_nome": "Atleta Chat", "3_obiettivo_peso": "75"},
        },
        token,
    )
    assert created[0] == 201, created

    creations = 8
    chats = 4
    calls = [
        (
            "POST",
            "/api/users",
            {
                "id": f"mixed-athlete-{i}",
                "name": f"Misto {i}",
                "profile": {"1_nome": f"Misto {i}", "3_obiettivo_peso": "70"},
            },
        )
        for i in range(creations)
    ] + [
        (
            "POST",
            "/api/chat",
            {"userId": chat_user, "message": f"Messaggio {j}"},
        )
        for j in range(chats)
    ]

    results = _fire_concurrently(url, token, calls)
    _assert_no_5xx(results, "chat + creazione concorrenti")

    creation_results = results[:creations]
    chat_results = results[creations:]
    assert all(status == 201 for status, _ in creation_results), (
        f"creazioni non tutte 201: {[s for s, _ in creation_results]}"
    )
    assert all(status == 200 for status, _ in chat_results), (
        f"chat non tutte 200: {[s for s, _ in chat_results]}"
    )

    users = _get_json(url, "/api/users", token)
    ids = {user["id"] for user in users}
    missing = [call[2]["id"] for call in calls[:creations] if call[2]["id"] not in ids]
    assert not missing, f"lost update sulle creazioni miste: {missing}; utenti: {len(ids)}"
    assert chat_user in ids, "l'utente della chat e' stato cancellato dalla scrittura di un altro"

    chat_user_doc = _get_json(url, f"/api/users/{chat_user}", token)
    history = chat_user_doc["chatHistory"]
    assert len(history) == chats * 2, (
        f"lost update sulla chat: attesi {chats * 2} messaggi, persistiti {len(history)}"
    )
