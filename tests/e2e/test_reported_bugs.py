"""E2E sui quattro difetti segnalati sulla UI.

Bug 1: assistente, "Invia" senza atleti in roster non dà alcun riscontro.
Bug 2: impostazioni, "Prova connessione" passa anche con un modello inesistente.
Bug 3: panoramica, il grafico "Aderenza complessiva" cresce fino a far crashare la pagina.
Bug 4: scheda-atleta, "Key Performance Trend (Normalized)" ha lo stesso difetto.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"

COACH = ("coach", "password123")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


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
    deadline = time.time() + 60
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/api/auth/status", timeout=2) as response:
                if response.status == 200:
                    break
        except Exception:
            if proc.poll() is not None:
                pytest.fail(f"server terminato: {proc.stdout.read() if proc.stdout else ''}")
            time.sleep(0.3)
    else:
        proc.kill()
        pytest.fail("server non risponde entro 60s")

    yield url

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        # Chromium bundled di Playwright: su Linux non c'è Chrome di sistema.
        browser = pw.chromium.launch(headless=True)
        yield browser
        browser.close()


def _login(page, server: str) -> None:
    """Primo avvio: onboarding (motore AI, poi account), come farebbe il coach."""
    page.goto(server + "/")
    page.wait_for_selector("#modal-api-form, #auth-modal", state="visible", timeout=20000)
    if page.locator("#modal-api-form").count():
        page.locator("#modal-api-form button[type='submit']").click()
        expect(page.locator("#register-form")).to_be_visible(timeout=10000)
        page.fill("#register-username", COACH[0])
        page.fill("#register-password", COACH[1])
        page.locator("#register-form button[type='submit']").click()
        page.wait_for_url("**/assistente.html", timeout=20000)
    else:
        expect(page.locator("#auth-modal")).to_be_visible(timeout=10000)
        page.fill("#auth-username", COACH[0])
        page.fill("#auth-password", COACH[1])
        page.click("#auth-submit-btn")
    expect(page.locator("main.auth-gated.auth-visible")).to_be_visible(timeout=20000)


def _auth_headers(page):
    token = page.evaluate(
        "() => sessionStorage.getItem('authToken') || localStorage.getItem('authToken')"
    )
    return {"Authorization": f"Bearer {token}"}


def _canvas_height(page, selector: str) -> float:
    return page.evaluate(
        "(sel) => document.querySelector(sel).getBoundingClientRect().height", selector
    )


class _ProviderStub(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if body.get("model") != "good-model":
            payload = {"error": {"message": f"model '{body.get('model')}' does not exist"}}
            raw = json.dumps(payload).encode()
            self.send_response(404)
        else:
            payload = {
                "choices": [
                    {"message": {"content": "Pong"}, "finish_reason": "stop"}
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
    yield f"http://127.0.0.1:{stub.server_address[1]}/v1"
    stub.shutdown()
    stub.server_close()


def test_bug1_assistente_explains_missing_athlete(server, browser):
    context = browser.new_context()
    page = context.new_page()
    try:
        _login(page, server)
        headers = _auth_headers(page)
        headers["Content-Type"] = "application/json"
        page.request.post(
            server + "/api/settings/ai-config",
            headers=headers,
            data=json.dumps(
                {
                    "aiProvider": "lmstudio",
                    "aiBaseUrl": "http://127.0.0.1:9/v1",
                    "aiModel": "unused-model",
                    "apiKey": "",
                }
            ),
        )
        page.goto(server + "/assistente.html")
        expect(page.locator("#api-key-modal")).to_be_hidden(timeout=10000)
        assert page.locator("#user-select option").count() == 0

        page.fill("#message-input", "Prepara una seduta di forza")
        page.click('#chat-form button[type="submit"]')

        expect(page.locator("#chat-hint")).to_contain_text("atleta", timeout=3000)
        assert page.input_value("#message-input") == "Prepara una seduta di forza"
    finally:
        context.close()


def _api_token(request, server_url: str) -> str:
    """Login (or register on a fresh DB) so test-ai can authenticate."""
    payload = json.dumps({"username": COACH[0], "password": COACH[1]})
    login = request.post(
        server_url + "/api/auth/login",
        headers={"Content-Type": "application/json"},
        data=payload,
    )
    if login.status == 200:
        return login.json()["token"]
    registered = request.post(
        server_url + "/api/auth/register",
        headers={"Content-Type": "application/json"},
        data=payload,
    )
    assert registered.status == 200, registered.text()
    return registered.json()["token"]


def test_bug2_test_ai_rejects_unknown_model(server, provider_url, browser):
    context = browser.new_context()
    try:
        request = context.request
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {_api_token(request, server)}",
        }

        bad = request.post(
            server + "/api/settings/test-ai",
            headers=headers,
            data=json.dumps(
                {
                    "aiProvider": "custom",
                    "aiBaseUrl": provider_url,
                    "aiModel": "model-that-does-not-exist",
                    "apiKey": "",
                }
            ),
        )
        assert bad.status >= 400, f"modello inesistente accettato: {bad.status} {bad.text()}"

        good = request.post(
            server + "/api/settings/test-ai",
            headers=headers,
            data=json.dumps(
                {
                    "aiProvider": "custom",
                    "aiBaseUrl": provider_url,
                    "aiModel": "good-model",
                    "apiKey": "",
                }
            ),
        )
        assert good.status == 200, good.text()
        assert "passed" in good.text().lower()
    finally:
        context.close()


def test_bug3_dashboard_adherence_chart_stays_bounded(server, browser):
    context = browser.new_context()
    page = context.new_page()
    try:
        _login(page, server)
        page.goto(server + "/panoramica.html")
        canvas = page.locator("#adherenceChart")
        expect(canvas).to_be_visible(timeout=15000)
        page.wait_for_timeout(700)
        first = _canvas_height(page, "#adherenceChart")
        page.wait_for_timeout(1200)
        second = _canvas_height(page, "#adherenceChart")
        assert first > 100, f"grafico non disegnato: {first}px"
        assert abs(second - first) <= 2, f"il grafico cresce: {first}px -> {second}px"
    finally:
        context.close()


def test_bug4_athlete_chart_stays_bounded(server, browser):
    context = browser.new_context()
    page = context.new_page()
    try:
        _login(page, server)
        headers = _auth_headers(page)
        headers["Content-Type"] = "application/json"
        created = page.request.post(
            server + "/api/users",
            headers=headers,
            data=json.dumps(
                {
                    "id": "chart-athlete",
                    "name": "Atleta Grafico",
                    "emoji": "🏋️",
                    "profile": {"1_nome": "Atleta Grafico", "3_obiettivo_peso": "78"},
                }
            ),
        )
        assert created.status in (200, 201), created.text()
        progress = page.request.post(
            server + "/api/users/chart-athlete/progress",
            headers=headers,
            data=json.dumps(
                {
                    "weight": "80",
                    "bodyFat": "15",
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

        page.goto(server + "/scheda-atleta.html?id=chart-athlete")
        canvas = page.locator("#clientCompositeChart")
        expect(canvas).to_be_visible(timeout=20000)
        page.wait_for_function(
            """() => {
                const el = document.getElementById('clientCompositeChart');
                const chart = window.Chart && Chart.getChart && Chart.getChart(el);
                return !!(chart && chart.data.datasets.length && chart.data.datasets[0].data.length);
            }""",
            timeout=20000,
        )
        page.wait_for_timeout(700)
        first = _canvas_height(page, "#clientCompositeChart")
        page.wait_for_timeout(1200)
        second = _canvas_height(page, "#clientCompositeChart")
        assert first > 100, f"grafico non disegnato: {first}px"
        assert abs(second - first) <= 2, f"il grafico cresce: {first}px -> {second}px"
    finally:
        context.close()
