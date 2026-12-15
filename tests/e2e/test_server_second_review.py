"""Seconda review sul server: finding high/medium e low adiacenti.

Copre:
1. HIGH finestra Anthropic: uno storico che inizia con un messaggio assistant
   viene normalizzato (il payload /messages parte da user) e la chat risponde.
2. MEDIUM "Crea account" da Impostazioni: la richiesta porta il Bearer e crea
   davvero il secondo account.
3. MEDIUM ai-config: una chiave vuota non viene riusata quando provider o base
   URL cambiano.
4. MEDIUM GET /api/database: la chiave salvata non esce nella risposta.
5. MEDIUM registrazione iniziale: se la scrittura cifrata del DB fallisce,
   l'utente/sessione vengono compensati e un retry pulito riesce.
6. LOW validateAiBaseUrl anche su ai-config e chat.
7. LOW chatLength calcolato prima del troncamento a 40.
8. LOW errore di persistenza della chat distinto dall'errore LLM.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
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
from playwright.sync_api import expect, sync_playwright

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
        path = app / name
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)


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


@contextmanager
def running_server(app: Path, extra_env: dict[str, str] | None = None):
    port = free_port()
    env = os.environ.copy()
    env["PORT"] = str(port)
    env["NODE_PATH"] = str(NODE_MODULES)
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
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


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
    """Provider finto: registra path/header/body e risponde in formato OpenAI o Anthropic."""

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
        if self.path.endswith("/embeddings"):
            payload = {"data": [{"embedding": [0.1, 0.2, 0.3]}]}
        elif self.path.endswith("/messages"):
            payload = {
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": "claude-test",
                "content": [{"type": "text", "text": "Pong"}],
                "stop_reason": "end_turn",
            }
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


@pytest.fixture(scope="module")
def app(generated):
    app_dir, _ = generated
    return app_dir


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        yield browser
        browser.close()


def _chat_completions(captured):
    return [entry for entry in captured if entry["path"].endswith("/chat/completions")]


# 1. HIGH — finestra Anthropic normalizzata
def test_anthropic_window_starting_with_assistant_is_normalized(app):
    _reset_state(app)
    with stub_provider() as (base_url, captured), running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "anthropic", "aiBaseUrl": base_url,
             "aiModel": "claude-test", "apiKey": "secret-key"},
        )
        assert status == 200, body
        create_user(url, token, "odd-history")

        history = [
            {"role": "assistant", "content": "vecchio", "timestamp": 1},
            {"role": "user", "content": "domanda", "timestamp": 2},
            {"role": "assistant", "content": "risposta", "timestamp": 3},
        ]
        status, body = api(url + "/api/users/odd-history", "PUT", token, {"chatHistory": history})
        assert status == 200, body

        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "odd-history", "message": "nuova"})
        assert status == 200, body
        assert json.loads(body)["reply"] == "Pong"

        messages = [entry for entry in captured if entry["path"].endswith("/messages")]
        assert messages, "la chat non ha chiamato /messages"
        sent = json.loads(messages[-1]["body"])["messages"]
        assert sent[0]["role"] == "user", f"payload Anthropic inizia con {sent[0]['role']}: {sent}"
        assert [message["content"] for message in sent] == ["domanda", "risposta", "nuova"]


# 2. MEDIUM — Crea account da Impostazioni invia il Bearer
def test_settings_create_account_sends_bearer(app, browser):
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        context = browser.new_context()
        context.add_init_script(
            "try { localStorage.setItem('authToken', %s); } catch (e) {}" % json.dumps(token)
        )
        page = context.new_page()
        try:
            page.goto(url + "/impostazioni.html#account")
            page.fill("#new-username", "secondo-ui")
            page.fill("#new-password", "password456")
            page.click("#submit-new-user")
            expect(page.locator("#new-user-feedback")).to_contain_text(
                "Account creato", timeout=15000
            )
        finally:
            context.close()

        status, body = api(
            url + "/api/auth/login", "POST", None,
            {"username": "secondo-ui", "password": "password456"},
        )
        assert status == 200, f"account non creato dalla UI: {body}"

        # Nessuna regressione: la sessione del coach resta valida.
        status, body = api(url + "/api/users", "GET", token)
        assert status == 200, body


# 3. MEDIUM — chiave non riusata quando provider/base URL cambiano
def test_ai_config_empty_key_not_reused_after_endpoint_change(app):
    _reset_state(app)
    with stub_provider() as (first_url, first_captured), \
            stub_provider() as (second_url, second_captured), \
            running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "openai", "aiBaseUrl": first_url,
             "aiModel": "good-model", "apiKey": "secret-key"},
        )
        assert status == 200, body

        # Prova che la chiave e' davvero salvata (test-ai con campo vuoto).
        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "openai", "aiBaseUrl": first_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        assert first_captured[-1]["headers"].get("authorization") == "Bearer secret-key"

        # Cambio provider e base URL con chiave vuota: la vecchia chiave non
        # deve essere riusata per il nuovo servizio.
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": second_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        assert json.loads(body).get("hasApiKey") is False

        status, body = api(url + "/api/settings/ai-config", "GET", token)
        assert status == 200, body
        assert json.loads(body).get("hasApiKey") is False

        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": second_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        authorization = second_captured[-1]["headers"].get("authorization", "")
        assert "secret-key" not in authorization, f"chiave del vecchio provider riusata: {authorization!r}"


# 4. MEDIUM — GET /api/database non espone la chiave
def test_database_endpoint_redacts_api_key(app):
    _reset_state(app)
    with stub_provider() as (base_url, captured), running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": "secret-key"},
        )
        assert status == 200, body

        status, body = api(url + "/api/database", "GET", token)
        assert status == 200, body
        assert "secret-key" not in body, "GET /api/database espone la chiave"
        database = json.loads(body)
        assert database["settings"]["apiKey"] == ""
        assert database["settings"]["hasApiKey"] is True

        # Il dato salvato conserva la chiave: test-ai con campo vuoto la usa.
        status, body = api(
            url + "/api/settings/test-ai",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        assert captured[-1]["headers"].get("authorization") == "Bearer secret-key"


# 5. MEDIUM — registrazione iniziale: DB cifrato prima dell'account, nessuno
# stato parziale se la scrittura del DB fallisce.
@pytest.mark.skipif(os.geteuid() == 0, reason="root ignora i permessi della directory")
def test_first_registration_rolls_back_when_db_write_fails(app):
    _reset_state(app)
    with running_server(app) as url:
        db_path = app / "database.json"
        auth_path = app / "auth.json"
        # initDb ha creato un database.json cifrato di bootstrap (prima
        # registrazione) con il marker di first-run che lo certifica.
        assert db_path.exists()
        bootstrap = db_path.read_bytes()
        assert {"iv", "data", "authTag"} <= json.loads(bootstrap).keys(), "initDb non cifra il DB"
        assert (app / ".metaopencoach.firstrun").exists(), "marker di first-run assente"

        # Blocca la creazione del file temporaneo atomico (nome unico per
        # processo): una directory non scrivibile fa fallire open('wx') con
        # EACCES. Il DB in chiaro resta intatto.
        original_mode = stat.S_IMODE(app.stat().st_mode)
        os.chmod(app, 0o555)
        try:
            status, body = api(url + "/api/auth/register", "POST", None,
                               {"username": "coach", "password": PASSWORD})
            assert status >= 500, f"scrittura fallita ma risposta {status}: {body}"
        finally:
            os.chmod(app, original_mode)

        if auth_path.exists():
            users = json.loads(auth_path.read_text("utf-8")).get("users", {})
            assert "coach" not in users, "utente rimasto in auth.json dopo il fallimento"
        sessions_path = app / "sessions.json"
        if sessions_path.exists():
            sessions = json.loads(sessions_path.read_text("utf-8"))
            assert all(record.get("username") != "coach" for record in sessions.values())
        assert db_path.read_bytes() == bootstrap, "il DB di bootstrap e' stato modificato dal tentativo fallito"

        # Ripristino: rimosso l'ostacolo, la stessa registrazione riesce.
        token = register(url)
        users = json.loads(auth_path.read_text("utf-8")).get("users", {})
        assert "coach" in users
        payload = json.loads(db_path.read_text("utf-8"))
        assert {"iv", "data", "authTag"} <= payload.keys(), "database non cifrato dopo il retry"
        status, body = api(url + "/api/users", "GET", token)
        assert status == 200, body


# 6. LOW — validateAiBaseUrl anche su ai-config e chat
def test_ai_config_rejects_non_http_base_url(app):
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": "ftp://127.0.0.1/v1",
             "aiModel": "m", "apiKey": ""},
        )
        assert status == 400, f"URL ftp salvato: {status} {body}"
        assert json.loads(body).get("error")


def test_chat_rejects_non_http_base_url_from_environment(app):
    _reset_state(app)
    with running_server(app, {"AI_BASE_URL": "ftp://127.0.0.1:9/v1"}) as url:
        token = register(url)
        create_user(url, token, "ftp-chat")
        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "ftp-chat", "message": "Ciao"})
        assert status == 400, f"chat con URL ftp: {status} {body}"
        assert json.loads(body).get("error")


# 7. LOW — chatLength pre-slice: a finestra piena non comprime a ogni messaggio
def test_compression_uses_pre_slice_chat_length(app):
    _reset_state(app)
    with stub_provider() as (base_url, captured), running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        create_user(url, token, "full-window")

        history = [
            {"role": "user" if index % 2 == 0 else "assistant",
             "content": f"messaggio {index}", "timestamp": index}
            for index in range(39)
        ]
        status, body = api(url + "/api/users/full-window", "PUT", token,
                           {"chatHistory": history})
        assert status == 200, body

        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "full-window", "message": "ultimo"})
        assert status == 200, body

        # 41 messaggi prima del taglio a 40: la compressione non deve partire.
        time.sleep(2.0)
        assert len(_chat_completions(captured)) == 1, (
            "compressione avviata a finestra piena: "
            f"{[entry['path'] for entry in captured]}"
        )


# 8. LOW — errore di persistenza distinto dall'errore LLM
def test_chat_persistence_failure_is_reported_and_reply_kept(app):
    _reset_state(app)
    with stub_provider() as (base_url, _captured), running_server(app) as url:
        token = register(url)
        status, body = api(
            url + "/api/settings/ai-config",
            "POST",
            token,
            {"aiProvider": "custom", "aiBaseUrl": base_url,
             "aiModel": "good-model", "apiKey": ""},
        )
        assert status == 200, body
        create_user(url, token, "persist-chat")

        # La scrittura atomica crea un tmp nella stessa directory: rendendo la
        # directory non scrivibile la persistenza fallisce mentre il resto del
        # server resta operativo.
        original_mode = stat.S_IMODE(app.stat().st_mode)
        os.chmod(app, 0o555)
        try:
            status, body = api(url + "/api/chat", "POST", token,
                               {"userId": "persist-chat", "message": "Ciao"})
            assert status >= 500, body
            payload = json.loads(body)
            assert payload.get("reply") == "Pong", "risposta LLM persa nell'errore"
            assert "LLM communication error" not in payload.get("error", "")
            assert "saved" in payload.get("error", "").lower(), payload.get("error")
        finally:
            os.chmod(app, original_mode)

        status, body = api(url + "/api/chat", "POST", token,
                           {"userId": "persist-chat", "message": "Ciao"})
        assert status == 200, body
        assert json.loads(body)["reply"] == "Pong"


# 9. MEDIUM — check-in senza peso: il server salva la data reale del giorno.
# Il roster deve mostrare "oggi" e ordinare per quella data, mentre i dati
# legacy senza date restano leggibili tramite il lunedi' della settimana ISO.
def test_checkin_without_weight_stores_real_date_and_roster_shows_today(app, browser):
    _reset_state(app)
    with running_server(app) as url:
        token = register(url)
        auth = {"Authorization": f"Bearer {token}"}

        status, body = api(
            url + "/api/users", "POST", token,
            {"id": "nodate-now", "name": "Senza Peso", "emoji": "S", "profile": {}},
        )
        assert status == 201, body
        status, body = api(
            url + "/api/users/nodate-now/progress", "POST", token,
            {"adherence": {"workouts_completed": 2, "workouts_planned": 3,
                           "stressLevel": 5, "sleepHours": 7}},
        )
        assert status == 200, body

        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        status, body = api(url + "/api/users/nodate-now", "GET", token)
        assert status == 200, body
        history = json.loads(body)["progressData"]["adherenceHistory"]
        assert history, "check-in senza peso non salvato"
        entry = history[-1]
        assert entry.get("date") == today, (
            f"adherence senza date ISO del giorno reale: {entry!r}"
        )
        assert re.fullmatch(r"\d{4}-W\d{2}", entry.get("week", "")), entry

        # Dato legacy: solo la settimana, nessuna data. Deve restare leggibile.
        status, body = api(
            url + "/api/users", "POST", token,
            {"id": "legacy-old", "name": "Legacy Check", "emoji": "L", "profile": {}},
        )
        assert status == 201, body
        status, body = api(
            url + "/api/users/legacy-old", "PUT", token,
            {"progressData": {
                "weightHistory": [],
                "performanceHistory": [],
                "adherenceHistory": [{"week": "2020-W03",
                                      "workouts_completed": 1, "workouts_planned": 2}],
            }},
        )
        assert status == 200, body

        context = browser.new_context()
        context.add_init_script(
            "try { localStorage.setItem('authToken', %s); } catch (e) {}" % json.dumps(token)
        )
        page = context.new_page()
        try:
            page.goto(url + "/roster.html")
            expect(page.locator("#client-list .client-card")).to_have_count(2, timeout=15000)

            page.fill("#client-search", "Senza Peso")
            expect(page.locator("#client-list .client-card .check")).to_have_text("Check-in oggi")

            page.fill("#client-search", "Legacy Check")
            expect(page.locator("#client-list .client-card .check")).to_have_text(
                re.compile(r"Check-in (ieri|\d+ giorni fa)")
            )

            page.fill("#client-search", "")
            page.click("#btn-view-recent")
            names = page.locator("#client-list .client-card .name")
            expect(names).to_have_count(2)
            expect(names.first).to_have_text("Senza Peso")
            expect(names.last).to_have_text("Legacy Check")
        finally:
            context.close()
