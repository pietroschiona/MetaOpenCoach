"""Bug unit C2a: stored XSS via innerHTML + API key exposure.

Difetti coperti:
1. impostazioni.html non deve eseguire HTML iniettato da nome/profilo/chat/risk
   factors di un database ostile.
2. panoramica.html non deve eseguire HTML iniettato da nome/id/predictedChurnDate
   di un cliente a rischio.
3. assistente.html non deve eseguire HTML iniettato in un messaggio di chat
   (markdown con HTML grezzo).
4. GET /api/settings/ai-config non deve restituire la chiave salvata; un POST
   con chiave vuota deve conservare quella esistente e test-ai deve usarla.

Il payload ostile imposta window.__xss: se compare, il test e' rosso.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"
COACH = ("coach", "password123")
XSS = '<img src=x onerror="window.__xss=1">'
XSS_TEXT = "<img src=x"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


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


def api(url: str, method: str, token: str | None, payload: dict | None = None) -> tuple[int, str]:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


@pytest.fixture(scope="module")
def server(generated):
    app, _ = generated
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
        yield url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="module")
def coach(server):
    status, body = api(
        server + "/api/auth/register",
        "POST",
        None,
        {"username": COACH[0], "password": COACH[1]},
    )
    if status != 200:
        status, body = api(
            server + "/api/auth/login",
            "POST",
            None,
            {"username": COACH[0], "password": COACH[1]},
        )
    assert status == 200, body
    return json.loads(body)["token"]


@pytest.fixture(scope="module")
def configured(server, coach):
    """ai-config valida: sblocca assistente/impostazioni come in un'installazione vera."""
    status, body = api(
        server + "/api/settings/ai-config",
        "POST",
        coach,
        {
            "aiProvider": "custom",
            "aiBaseUrl": "http://127.0.0.1:9/v1",
            "aiModel": "unused-model",
            "apiKey": "",
        },
    )
    assert status == 200, body
    return coach


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        yield browser
        browser.close()


def _context_with_token(browser, token: str):
    context = browser.new_context()
    context.add_init_script(
        "window.__xss = undefined; try { localStorage.setItem('authToken', %s); } catch (e) {}"
        % json.dumps(token)
    )
    return context


def _create_user(server, token, user_id, name, profile):
    status, body = api(
        server + "/api/users",
        "POST",
        token,
        {"id": user_id, "name": name, "profile": profile},
    )
    assert status == 201, body


def _update_user(server, token, user_id, fields):
    quoted = urllib.parse.quote(user_id, safe="")
    status, body = api(server + f"/api/users/{quoted}", "PUT", token, fields)
    assert status == 200, body


def _settle_recalc():
    """Il server ricalcola le analytics 1.5s dopo una scrittura: attende il timer."""
    time.sleep(2.0)


def _seed_hostile(server, token, user_id, fields):
    """Crea l'utente, lascia scattare il ricalcolo analytics, poi applica i campi ostili.

    Il PUT non pianifica un ricalcolo, quindi i riskFactors ostili restano in DB
    fino alla richiesta della pagina.
    """
    _create_user(server, token, user_id, "seed", {"1_nome": "seed", "3_obiettivo_peso": "80"})
    _settle_recalc()
    _update_user(server, token, user_id, fields)


def _assert_no_dom_injection(page) -> None:
    # L'HTML ostile non deve creare nodi: l'onerror e' gia' bloccato dal CSP
    # (script-src-attr 'none'), quindi il discriminante vero e' il DOM.
    assert page.evaluate("() => document.querySelector('img[src=\"x\"]')") is None


def test_settings_page_does_not_execute_user_data(server, configured, browser):
    user_id = "settings-xss"
    _seed_hostile(
        server,
        configured,
        user_id,
        {
            "name": f"Settings {XSS}",
            "profile": {"1_nome": XSS, f"key-{XSS}": XSS},
            "chatHistory": [
                {"role": "user", "content": f"user {XSS}"},
                {"role": "assistant", "content": f"ai {XSS}"},
            ],
            "riskFactors": {
                "riskLevel": "high",
                "predictedChurnDate": XSS,
                "lastUpdate": None,
                f"factor-{XSS}": XSS,
            },
        },
    )
    context = _context_with_token(browser, configured)
    page = context.new_page()
    try:
        page.goto(server + "/impostazioni.html")
        expect(page.locator(".db-user-card").first).to_be_attached(timeout=20000)
        page.wait_for_timeout(700)
        assert page.evaluate("() => window.__xss") is None
        _assert_no_dom_injection(page)
        assert XSS_TEXT in page.evaluate(
            "() => document.getElementById('db-content-wrapper').textContent"
        )
        assert XSS_TEXT in page.evaluate(
            "() => document.getElementById('db-client-checklist').textContent"
        )
    finally:
        context.close()


def test_dashboard_page_does_not_execute_user_data(server, configured, browser):
    user_id = 'dash"><img src=x onerror="window.__xss=1">'
    _create_user(server, configured, user_id, "seed", {"1_nome": "seed", "3_obiettivo_peso": "80"})
    _settle_recalc()
    _update_user(
        server,
        configured,
        user_id,
        {
            "name": f"Dash {XSS}",
            "riskFactors": {
                "riskLevel": "high",
                "predictedChurnDate": XSS,
                "adherenceScore": 0.1,
            },
        },
    )
    context = _context_with_token(browser, configured)
    page = context.new_page()
    try:
        page.goto(server + "/panoramica.html")
        expect(page.locator("#risk-alerts-container .alert-card").first).to_be_visible(timeout=20000)
        page.wait_for_timeout(700)
        assert page.evaluate("() => window.__xss") is None
        _assert_no_dom_injection(page)
        assert XSS_TEXT in page.evaluate(
            "() => document.getElementById('risk-alerts-container').textContent"
        )
    finally:
        context.close()


def test_assistant_page_does_not_execute_chat_html(server, configured, browser):
    user_id = "assistant-xss"
    _seed_hostile(
        server,
        configured,
        user_id,
        {
            "name": "Chat Athlete",
            "chatHistory": [
                {"role": "user", "content": f"domanda {XSS}"},
                {"role": "assistant", "content": f"risposta {XSS}"},
            ],
        },
    )
    context = _context_with_token(browser, configured)
    page = context.new_page()
    try:
        page.goto(server + "/assistente.html")
        expect(page.locator(f'#user-select option[value="{user_id}"]')).to_be_attached(timeout=20000)
        page.select_option("#user-select", user_id)
        expect(page.locator("#chat-box")).to_contain_text("risposta", timeout=10000)
        page.wait_for_timeout(700)
        assert page.evaluate("() => window.__xss") is None
        _assert_no_dom_injection(page)
        assert XSS_TEXT in page.evaluate(
            "() => document.getElementById('chat-box').textContent"
        )
    finally:
        context.close()


class _CaptureStub(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) or b"{}"
        self.server.captured.append(
            {
                "path": self.path,
                "headers": {key.lower(): value for key, value in self.headers.items()},
                "body": body.decode("utf-8"),
            }
        )
        payload = {"choices": [{"message": {"content": "Pong"}, "finish_reason": "stop"}]}
        raw = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture()
def provider():
    stub = ThreadingHTTPServer(("127.0.0.1", 0), _CaptureStub)
    stub.captured = []
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{stub.server_address[1]}/v1", stub.captured
    finally:
        stub.shutdown()
        stub.server_close()


def test_ai_config_hides_key_and_empty_post_preserves_it(server, configured, provider):
    base_url, captured = provider
    saved = {
        "aiProvider": "custom",
        "aiBaseUrl": base_url,
        "aiModel": "good-model",
        "apiKey": "secret-key",
    }
    status, body = api(server + "/api/settings/ai-config", "POST", configured, saved)
    assert status == 200, body

    status, body = api(server + "/api/settings/ai-config", "GET", configured)
    assert status == 200, body
    assert "secret-key" not in body
    config = json.loads(body)
    assert config.get("apiKey") == ""
    assert config.get("hasApiKey") is True

    # Salvataggio con chiave vuota: deve conservare quella esistente.
    status, body = api(
        server + "/api/settings/ai-config",
        "POST",
        configured,
        {**saved, "apiKey": ""},
    )
    assert status == 200, body
    status, body = api(server + "/api/settings/ai-config", "GET", configured)
    assert status == 200, body
    assert "secret-key" not in body
    assert json.loads(body).get("hasApiKey") is True

    # test-ai con campo vuoto: il server usa la chiave salvata.
    status, body = api(
        server + "/api/settings/test-ai",
        "POST",
        configured,
        {
            "aiProvider": "custom",
            "aiBaseUrl": base_url,
            "aiModel": "good-model",
            "apiKey": "",
        },
    )
    assert status == 200, body
    assert captured, "il provider non ha ricevuto richieste"
    assert captured[-1]["headers"].get("authorization") == "Bearer secret-key"
