"""Regression tests for src_python/generate_config.py AI call handling.

The generation batch died on prompt 4 with:
    REST Compatible call ERROR: expected string or bytes-like object, got 'NoneType'
because the endpoint returned {"message": {"content": null}} and the code fed
None straight into re.sub(). These tests pin the contract: a null/empty content
is retried, reported clearly, and never raises a raw TypeError.
"""
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "src_python" / "generate_config.py"


def _load_generate_config():
    spec = importlib.util.spec_from_file_location("generate_config", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (http.server API)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        self.server.seen.append(json.loads(body) if body else {})
        payload = self.server.responder(len(self.server.seen))
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture
def ai_server(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.seen = []
    server.responder = lambda attempt: _openai_reply("ok")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    monkeypatch.setenv("AI_BASE_URL", f"http://127.0.0.1:{server.server_address[1]}/v1")
    monkeypatch.setenv("AI_MODEL", "stub-model")
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_TEMPERATURE", "0.6")
    monkeypatch.setenv("AI_MAX_TOKENS", "128")

    yield server

    server.shutdown()
    server.server_close()


def _openai_reply(content, finish_reason="stop"):
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
        "usage": {"completion_tokens": 8192},
    }


def _null_reply(finish_reason="length", reasoning=True):
    message = {"content": None}
    if reasoning:
        message["reasoning_content"] = "the model only produced reasoning"
    return {"choices": [{"message": message, "finish_reason": finish_reason}]}


def _patch_sleep(monkeypatch, module):
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)


def test_null_content_is_reported_and_retried(ai_server, monkeypatch, capsys):
    """AC-1: content=null must not raise TypeError; it retries then returns None."""
    module = _load_generate_config()
    _patch_sleep(monkeypatch, module)
    ai_server.responder = lambda attempt: _null_reply()

    result = module.call_generative_ai("prompt", max_retries=3)

    assert result is None
    assert len(ai_server.seen) == 3, "every retry must reach the endpoint"
    out = capsys.readouterr().out
    assert "no text content" in out
    assert "finish_reason='length'" in out
    assert "reasoning_content" in out
    assert "expected string or bytes-like object" not in out


def test_null_content_recovers_on_retry(ai_server, monkeypatch):
    """AC-2: a null response followed by real text still yields usable code."""
    module = _load_generate_config()
    _patch_sleep(monkeypatch, module)
    ai_server.responder = lambda attempt: (
        _null_reply() if attempt == 1 else _openai_reply("SYSTEM_PROMPT = 1")
    )

    result = module.call_generative_ai("prompt", max_retries=3)

    assert result == "SYSTEM_PROMPT = 1"
    assert len(ai_server.seen) == 2


def test_normal_content_is_unchanged(ai_server, monkeypatch):
    """AC-3: valid responses keep the existing behaviour (fences stripped)."""
    module = _load_generate_config()
    _patch_sleep(monkeypatch, module)
    ai_server.responder = lambda attempt: _openai_reply("```python\nSYSTEM_PROMPT = 1\n```")

    result = module.call_generative_ai("prompt", max_retries=3)

    assert result == "SYSTEM_PROMPT = 1"
    assert len(ai_server.seen) == 1


def test_empty_string_content_counts_as_empty(ai_server, monkeypatch, capsys):
    """AC-4: content='' is as useless as null and must take the same path."""
    module = _load_generate_config()
    _patch_sleep(monkeypatch, module)
    ai_server.responder = lambda attempt: _openai_reply("")

    result = module.call_generative_ai("prompt", max_retries=2)

    assert result is None
    assert len(ai_server.seen) == 2
    assert "no text content" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# App Name override (unit D): the name chosen in the builder must win.
# ---------------------------------------------------------------------------

def test_resolve_app_name_prefers_override(monkeypatch):
    module = _load_generate_config()
    monkeypatch.setenv("APP_NAME", "MenteD")
    assert module.resolve_app_name("MMA") == "MenteD"
    assert module.resolve_app_name("MMA", override="  Iron  ") == "Iron"


def test_resolve_app_name_falls_back_to_sport(monkeypatch):
    module = _load_generate_config()
    monkeypatch.delenv("APP_NAME", raising=False)
    assert module.resolve_app_name("MMA") == "MMA"
    monkeypatch.setenv("APP_NAME", "   ")
    assert module.resolve_app_name("MMA") == "MMA"


def test_system_prompt_block_sets_both_names():
    module = _load_generate_config()
    block = module.build_system_prompt_block("MenteD", "MMA", "You are a coach.")
    namespace: dict = {}
    exec(block, namespace)  # noqa: S102 - test of generated literal
    assert namespace["APP_NAME"] == "MenteD"
    assert namespace["SPORT_NAME"] == "MMA"
    assert namespace["SYSTEM_PROMPT"].strip() == "You are a coach."


def test_system_prompt_block_escapes_quotes():
    module = _load_generate_config()
    block = module.build_system_prompt_block('My "App"', "MMA", "prompt")
    namespace: dict = {}
    exec(block, namespace)  # noqa: S102 - test of generated literal
    assert namespace["APP_NAME"] == 'My "App"'
