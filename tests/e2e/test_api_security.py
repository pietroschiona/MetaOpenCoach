"""E2E/unit per il bug unit E: sicurezza e correttezza delle API di server.js.

Copre:
1. /api/settings/test-ai richiede una sessione valida (niente SSRF anonimo).
2. test-ai rifiuta URL non http/https e URL con credenziali.
3. un provider locale (http://127.0.0.1:PORT) continua a funzionare.
4. il provider Anthropic usa /messages, x-api-key e anthropic-version.
5. la creazione di un cliente aggiorna la dashboard analytics.
6. PUT senza profile e POST progress senza progressData rispondono 4xx JSON.
7. il peso 0 viene persistito.
8. auth.json, sessions.json e database.json sono scritti con mode 0600.
9. il WebSocket rifiuta upgrade cross-origin e accetta same-origin.
"""

from __future__ import annotations

import base64
import json
import os
import socket
import stat
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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


@pytest.fixture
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


def _token(api, url) -> str:
    response = _register(api, url)
    assert response.status == 200, response.text()
    return response.json()["token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


class _OpenAIStub(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if body.get("model") != "good-model":
            payload = {"error": {"message": f"model '{body.get('model')}' does not exist"}}
            status = 404
        else:
            payload = {"choices": [{"message": {"content": "Pong"}, "finish_reason": "stop"}]}
            status = 200
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class _AnthropicStub(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length) or b"{}"
        self.server.captured.append(
            {
                "path": self.path,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": raw_body.decode("utf-8"),
            }
        )
        if self.path.endswith("/messages"):
            payload = {
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": "claude-test",
                "content": [{"type": "text", "text": "Pong"}],
                "stop_reason": "end_turn",
            }
            status = 200
        elif self.path.endswith("/embeddings"):
            payload = {"data": [{"embedding": [0.1, 0.2, 0.3]}]}
            status = 200
        else:
            payload = {"error": {"message": "not found"}}
            status = 404
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture
def openai_provider():
    stub = ThreadingHTTPServer(("127.0.0.1", 0), _OpenAIStub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{stub.server_address[1]}/v1"
    finally:
        stub.shutdown()
        stub.server_close()


@pytest.fixture
def anthropic_provider():
    stub = ThreadingHTTPServer(("127.0.0.1", 0), _AnthropicStub)
    stub.captured = []
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{stub.server_address[1]}/v1", stub.captured
    finally:
        stub.shutdown()
        stub.server_close()


def test_test_ai_requires_authentication(server, api):
    _, url = server
    _token(api, url)  # esistono utenti: la richiesta non e' piu' "first run"
    response = api.post(
        url + "/api/settings/test-ai",
        headers={"Content-Type": "application/json"},
        data=json.dumps(
            {
                "aiProvider": "custom",
                "aiBaseUrl": "http://127.0.0.1:9/v1",
                "aiModel": "whatever",
                "apiKey": "",
            }
        ),
    )
    assert response.status == 401, f"test-ai anonimo accettato: {response.status} {response.text()}"


def test_test_ai_rejects_non_http_and_credential_urls(server, api):
    _, url = server
    token = _token(api, url)
    for bad_url in (
        "file:///etc/passwd",
        "ftp://127.0.0.1/v1",
        "http://user:pass@127.0.0.1:9/v1",
    ):
        response = api.post(
            url + "/api/settings/test-ai",
            headers=_auth(token),
            data=json.dumps(
                {
                    "aiProvider": "custom",
                    "aiBaseUrl": bad_url,
                    "aiModel": "m",
                    "apiKey": "",
                }
            ),
        )
        assert response.status == 400, f"{bad_url} accettato: {response.status} {response.text()}"
        assert response.json().get("error")


def test_test_ai_localhost_provider_still_works(server, api, openai_provider):
    _, url = server
    token = _token(api, url)
    good = api.post(
        url + "/api/settings/test-ai",
        headers=_auth(token),
        data=json.dumps(
            {
                "aiProvider": "custom",
                "aiBaseUrl": openai_provider,
                "aiModel": "good-model",
                "apiKey": "",
            }
        ),
    )
    assert good.status == 200, good.text()
    assert "passed" in good.text().lower()

    bad = api.post(
        url + "/api/settings/test-ai",
        headers=_auth(token),
        data=json.dumps(
            {
                "aiProvider": "custom",
                "aiBaseUrl": openai_provider,
                "aiModel": "missing-model",
                "apiKey": "",
            }
        ),
    )
    assert bad.status >= 400, bad.text()


def test_anthropic_test_ai_request_shape_and_response(server, api, anthropic_provider):
    _, url = server
    token = _token(api, url)
    base_url, captured = anthropic_provider

    response = api.post(
        url + "/api/settings/test-ai",
        headers=_auth(token),
        data=json.dumps(
            {
                "aiProvider": "anthropic",
                "aiBaseUrl": base_url,
                "aiModel": "claude-test",
                "apiKey": "secret-key",
            }
        ),
    )
    assert response.status == 200, response.text()

    messages = [entry for entry in captured if entry["path"].endswith("/messages")]
    assert messages, f"nessuna richiesta a /messages: {[entry['path'] for entry in captured]}"
    entry = messages[-1]
    assert entry["headers"].get("x-api-key") == "secret-key"
    assert entry["headers"].get("anthropic-version") == "2023-06-01"
    assert "authorization" not in entry["headers"]
    body = json.loads(entry["body"])
    assert body["model"] == "claude-test"
    assert isinstance(body.get("max_tokens"), int)
    assert body["messages"] == [{"role": "user", "content": "Ping"}]


def test_anthropic_chat_uses_messages_endpoint(server, api, anthropic_provider):
    _, url = server
    token = _token(api, url)
    base_url, captured = anthropic_provider

    saved = api.post(
        url + "/api/settings/ai-config",
        headers=_auth(token),
        data=json.dumps(
            {
                "aiProvider": "anthropic",
                "aiBaseUrl": base_url,
                "aiModel": "claude-test",
                "apiKey": "secret-key",
            }
        ),
    )
    assert saved.status == 200, saved.text()

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps(
            {
                "id": "anthropic-athlete",
                "name": "Atleta Claude",
                "profile": {"1_nome": "Atleta Claude", "3_obiettivo_peso": "80"},
            }
        ),
    )
    assert created.status == 201, created.text()

    chat = api.post(
        url + "/api/chat",
        headers=_auth(token),
        data=json.dumps({"userId": "anthropic-athlete", "message": "Ciao coach"}),
    )
    assert chat.status == 200, chat.text()
    assert chat.json()["reply"] == "Pong"

    messages = [entry for entry in captured if entry["path"].endswith("/messages")]
    assert messages, "la chat non ha usato /messages"
    body = json.loads(messages[-1]["body"])
    assert body["messages"][-1] == {"role": "user", "content": "Ciao coach"}
    assert isinstance(body.get("system"), str) and body["system"], "system prompt non separato"


def test_create_client_updates_analytics_without_extra_event(server, api):
    _, url = server
    token = _token(api, url)

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps(
            {
                "id": "analytics-athlete",
                "name": "Atleta Analytics",
                "profile": {"1_nome": "Atleta Analytics", "3_obiettivo_peso": "70"},
            }
        ),
    )
    assert created.status == 201, created.text()

    deadline = time.time() + 15
    total = None
    while time.time() < deadline:
        dashboard = api.get(url + "/api/analytics/dashboard", headers=_auth(token))
        if dashboard.status == 200:
            total = dashboard.json().get("globalMetrics", {}).get("totalClients")
            if total == 1:
                break
        time.sleep(0.3)
    assert total == 1, f"totalClients non aggiornato: {total}"


def test_put_user_without_profile_returns_4xx(server, api):
    _, url = server
    token = _token(api, url)

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps({"id": "no-profile", "name": "Senza Profilo"}),
    )
    assert created.status == 201, created.text()

    response = api.put(
        url + "/api/users/no-profile",
        headers=_auth(token),
        data=json.dumps({"name": "Rinominato"}),
    )
    assert response.status in (400, 404), f"profile mancante: {response.status} {response.text()}"
    assert response.json().get("error")


def test_progress_without_progress_data_returns_4xx(server, api):
    _, url = server
    token = _token(api, url)

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps(
            {
                "id": "no-progress",
                "name": "Senza Progressi",
                "profile": {"1_nome": "Senza Progressi", "3_obiettivo_peso": "70"},
            }
        ),
    )
    assert created.status == 201, created.text()

    # Forza progressData a null tramite PUT (il merge lo consente).
    nulled = api.put(
        url + "/api/users/no-progress",
        headers=_auth(token),
        data=json.dumps({"progressData": None}),
    )
    assert nulled.status == 200, nulled.text()

    response = api.post(
        url + "/api/users/no-progress/progress",
        headers=_auth(token),
        data=json.dumps({"weight": 75}),
    )
    assert response.status in (400, 404), f"progressData mancante: {response.status} {response.text()}"
    assert response.json().get("error")


def test_weight_zero_is_persisted(server, api):
    _, url = server
    token = _token(api, url)

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps(
            {
                "id": "zero-weight",
                "name": "Peso Zero",
                "profile": {"1_nome": "Peso Zero", "3_obiettivo_peso": "80"},
            }
        ),
    )
    assert created.status == 201, created.text()

    progress = api.post(
        url + "/api/users/zero-weight/progress",
        headers=_auth(token),
        data=json.dumps(
            {
                "weight": 0,
                "adherence": {
                    "workouts_completed": 3,
                    "workouts_planned": 4,
                    "sleepHours": 7,
                    "stressLevel": 4,
                },
            }
        ),
    )
    assert progress.status == 200, progress.text()

    fetched = api.get(url + "/api/users/zero-weight", headers=_auth(token))
    assert fetched.status == 200, fetched.text()
    history = fetched.json()["progressData"]["weightHistory"]
    assert len(history) == 1, f"peso 0 scartato: {history}"
    assert history[0]["weight"] == 0


@pytest.mark.skipif(os.name == "nt", reason="permessi POSIX non applicabili su Windows")
def test_secret_files_are_mode_0600(server, api):
    app, url = server
    token = _token(api, url)

    created = api.post(
        url + "/api/users",
        headers=_auth(token),
        data=json.dumps(
            {
                "id": "perm-athlete",
                "name": "Perm",
                "profile": {"1_nome": "Perm", "3_obiettivo_peso": "70"},
            }
        ),
    )
    assert created.status == 201, created.text()

    for name in ("auth.json", "sessions.json", "database.json"):
        path = app / name
        assert path.exists(), f"{name} mancante"
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == 0o600, f"{name} ha mode {oct(mode)}, atteso 0o600"


def _ws_handshake(host: str, port: int, origin: str) -> bytes:
    key = base64.b64encode(os.urandom(16)).decode()
    request = (
        f"GET / HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n"
        f"Origin: {origin}\r\n\r\n"
    )
    with socket.create_connection((host, port), timeout=5) as conn:
        conn.sendall(request.encode())
        return conn.recv(4096)


def test_websocket_rejects_cross_origin_and_allows_same_origin(server):
    _, url = server
    host, port = "127.0.0.1", int(url.rsplit(":", 1)[1])

    cross = _ws_handshake(host, port, "http://evil.example")
    assert b" 101 " not in cross.split(b"\r\n", 1)[0], f"cross-origin accettato: {cross[:80]!r}"

    same = _ws_handshake(host, port, f"http://{host}:{port}")
    assert b" 101 " in same.split(b"\r\n", 1)[0], f"same-origin rifiutato: {same[:80]!r}"


def _csp_directive(header: str, name: str) -> str:
    for part in header.split(";"):
        part = part.strip()
        if part.startswith(name + " "):
            return part
    return ""


def test_csp_forbids_inline_and_eval_scripts(server):
    """Nessuno script inline ne' eval nei file spediti: script-src resta 'self'."""
    _, url = server
    with urllib.request.urlopen(url + "/panoramica.html") as response:
        header = response.headers.get("Content-Security-Policy", "")
    script_src = _csp_directive(header, "script-src")
    assert script_src, f"CSP assente o senza script-src: {header!r}"
    assert "'self'" in script_src
    assert "'unsafe-inline'" not in script_src
    assert "'unsafe-eval'" not in script_src
