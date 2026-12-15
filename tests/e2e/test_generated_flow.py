"""E2E sull'app generata davvero: server, login, comandi, scheda, stampa."""

from __future__ import annotations

import os
import re
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
NODE_MODULES = ROOT / "template_core" / "metaopencoach_base" / "node_modules"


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
        pytest.fail("server non risponde su /api/auth/status entro 60s")

    yield url

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def is_real_js_error(message: str) -> bool:
    # Il browser logga i 401 come "Failed to load resource": non e' un console.error.
    return not message.startswith("Failed to load resource")


def test_generated_app_flow(server, generated, cfg) -> None:
    app, _ = generated
    console_errors: list[str] = []

    with sync_playwright() as pw:
        # Chromium bundled di Playwright: su Linux non c'è Chrome di sistema.
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: console_errors.append(str(err)))

        page.goto(server + "/")
        page.wait_for_url("**/onboarding.html")

        expect(page.locator("h1")).to_have_text(re.compile(r"\S"), timeout=5000)

        page.locator("#modal-api-form button[type='submit']").click()
        expect(page.locator("#register-form")).to_be_visible(timeout=10000)
        page.fill("#register-username", "coach")
        page.fill("#register-password", "password123")
        page.locator("#register-form button[type='submit']").click()
        page.wait_for_url("**/assistente.html", timeout=20000)
        expect(page.locator("main.auth-gated.auth-visible")).to_be_visible(timeout=20000)

        page.goto(server + "/assistente.html")
        expect(page.locator("main.auth-gated.auth-visible")).to_be_visible(timeout=20000)
        expect(page.locator("#prompt-buttons .prompt-btn")).to_have_count(15)

        response = page.request.get(server + "/css/app.css")
        assert response.status == 200, f"/css/app.css: {response.status}"

        # L'iframe di stampa usa gli href presenti in assistant.js generato.
        assistant_js = (app / "public" / "js" / "assistant.js").read_text(encoding="utf-8")
        hrefs = re.findall(r'<link rel="stylesheet" href="([^"]+)"', assistant_js)
        assert hrefs, "nessun foglio di stile nell'iframe di stampa"
        loaded = page.evaluate(
            """(hrefs) => new Promise((resolve) => {
                const frame = document.createElement('iframe');
                document.body.appendChild(frame);
                const doc = frame.contentWindow.document;
                doc.write('<html><head>' + hrefs.map(h => '<link rel="stylesheet" href="' + h + '">').join('') + '</head><body>x</body></html>');
                doc.close();
                setTimeout(() => {
                    resolve([...doc.querySelectorAll('link')].map(link => Boolean(link.sheet)));
                    frame.remove();
                }, 800);
            })""",
            hrefs,
        )
        assert all(loaded), f"fogli di stampa non caricati: {dict(zip(hrefs, loaded))}"

        page.goto(server + "/scheda-atleta.html?new=1")
        fields = page.locator("#profile-fields-container")
        expect(fields).to_contain_text(cfg.CLIENTS_PROFILE_QUESTIONS[0]["title"])
        expect(fields).to_contain_text(cfg.CLIENTS_PROFILE_QUESTIONS[0]["question"])
        expect(fields).to_contain_text(cfg.CLIENTS_PROFILE_QUESTIONS[1]["title"])

        browser.close()

    real_errors = [message for message in console_errors if is_real_js_error(message)]
    assert not real_errors, f"console.error: {real_errors}"
