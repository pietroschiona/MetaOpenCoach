"""Unit F: generation pipeline integrity.

Pins five confirmed defects in src_python/config_inject.py:
1. template-literal injection must escape backticks and backslashes;
2. the generated server.js must be syntax-checked before build success;
3. literal braces in SYSTEM_PROMPT must not crash the build;
4. <html lang> must be a BCP-47 code, not a user-facing language name;
5. a missing required marker/placeholder must fail the build.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "src_python" / "config_inject.py"

BACKTICK = chr(96)
BS = chr(92)

BASE_CLIENTS = [
    {
        "key": "1_primary_goal",
        "section": "Obiettivi",
        "title": "Obiettivo primario",
        "question": "Qual e' il numero da raggiungere?",
        "type": "number",
    },
    {
        "key": "2_specific_goal",
        "section": "Obiettivi",
        "title": "Obiettivo specifico",
        "question": "Descrivi il risultato atteso.",
        "type": "text",
    },
]


def _load_config_inject():
    spec = importlib.util.spec_from_file_location("config_inject_under_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _config(
    system_prompt="Sei {APP_NAME}, coach di MMA.",
    context="Contesto di prova.",
    variables="[]",
    clients=None,
    app_name="AppDiProva",
    js_logic='bindPrompt("prompt-btn-prova-a", "COMANDO_RAPIDO");',
):
    clients = BASE_CLIENTS if clients is None else clients
    return "\n".join(
        [
            f"APP_NAME = {app_name!r}",
            'SPORT_NAME = "MMA"',
            f"SYSTEM_PROMPT = {system_prompt!r}",
            f"PERSONALIZED_CONTEXT = {context!r}",
            f"VARIABLES_TO_EXTRACT = {variables!r}",
            "PROFILE_QUESTIONS = []",
            f"CLIENTS_PROFILE_QUESTIONS = {clients!r}",
            f"PROMPT_BUTTONS_LOGIC = {js_logic!r}",
            "",
        ]
    )


def _node_check(path: Path) -> int:
    import subprocess

    return subprocess.run(
        ["node", "--check", str(path)], capture_output=True, text=True
    ).returncode


# ---------------------------------------------------------------------------
# Defect 1: template-literal escaping
# ---------------------------------------------------------------------------

def test_safe_js_inject_escapes_backtick_backslash_and_dollar():
    ci = _load_config_inject()
    assert ci.safe_js_inject("a" + BACKTICK + "b") == "a" + BS + BACKTICK + "b"
    assert ci.safe_js_inject("a" + BS + "b") == "a" + BS + BS + "b"
    assert ci.safe_js_inject("${v}") == BS + "$" + "{v}"


def test_backticks_and_backslashes_keep_server_js_parseable(generate_app):
    """Methodology, variables and system prompt may contain Markdown code."""
    tricky = "sample " + BACKTICK + "code" + BACKTICK + " C:" + BS + "tmp" + BS + "x ${v}"
    variables = json.dumps(
        [{"key": "q1", "question": "a" + BACKTICK + "b", "path": "C:" + BS + "x"}]
    )
    clients = [
        {
            "key": "1_primary_goal",
            "section": "Obiettivi",
            "title": "Titolo",
            "question": "Quanto? " + BACKTICK + "x" + BACKTICK,
            "type": "number",
        }
    ]
    config_text = _config(
        system_prompt="Sei {APP_NAME}. " + tricky,
        context="Metodo: " + tricky,
        variables=variables,
        clients=clients,
    )

    app, proc = generate_app(env_extra={"PRIMARY_GOAL_KEY": "weight"}, config_text=config_text)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    server = (app / "server.js").read_text(encoding="utf-8")
    # Escaped forms must be present in the template literals.
    assert BS + BACKTICK in server
    assert BS + BS in server
    assert _node_check(app / "server.js") == 0


# ---------------------------------------------------------------------------
# Defect 2: generated server.js must pass node --check
# ---------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_non_parsing_server_js_fails_the_build(generate_app):
    def mutate(work: Path) -> None:
        path = work / "template_core" / "metaopencoach_base" / "server.js"
        text = path.read_text(encoding="utf-8")
        path.write_text(text + "\nconst = ;\n", encoding="utf-8")

    _app, proc = generate_app(config_text=_config(), mutate=mutate, require_app=False)

    assert proc.returncode != 0
    assert "node --check" in (proc.stdout + proc.stderr)


# ---------------------------------------------------------------------------
# Defect 3: literal braces in SYSTEM_PROMPT
# ---------------------------------------------------------------------------

def test_literal_braces_in_system_prompt_do_not_crash(generate_app):
    prompt = 'Sei {APP_NAME}. JSON {"a": 1} e {value}.'
    app, proc = generate_app(config_text=_config(system_prompt=prompt))

    assert proc.returncode == 0, proc.stdout + proc.stderr
    server = (app / "server.js").read_text(encoding="utf-8")
    assert "Sei AppDiProva." in server
    assert 'JSON {"a": 1}' in server
    assert "{value}" in server


# ---------------------------------------------------------------------------
# Defect 4: <html lang> must be BCP-47 on every generated page
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "language,code",
    [
        ("Italiano", "it"),
        ("English", "en"),
        ("Espanol", "es"),
        ("Francais", "fr"),
        ("Deutsch", "de"),
        # Unknown names fall back to the default.
        ("Klingon", "it"),
    ],
)
def test_html_lang_is_bcp47_on_every_page(generate_app, language, code):
    app, proc = generate_app(
        env_extra={"APP_LANGUAGE": language, "PRIMARY_GOAL_KEY": "weight"},
        config_text=_config(),
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    pages = sorted((app / "public").glob("*.html"))
    assert pages, "no generated HTML pages found"
    for page in pages:
        text = page.read_text(encoding="utf-8")
        match = re.search(r'<html[^>]*\blang="([^"]*)"', text)
        assert match, f"{page.name}: <html lang> missing"
        assert match.group(1) == code, f"{page.name}: lang={match.group(1)!r}"


# ---------------------------------------------------------------------------
# Defect 5: a missing required marker/placeholder fails the build
# ---------------------------------------------------------------------------

def _remove_token(relative: str, token: str):
    def mutate(work: Path) -> None:
        path = work / "template_core" / "metaopencoach_base" / relative
        text = path.read_text(encoding="utf-8")
        assert token in text, f"{relative} does not contain {token!r}"
        path.write_text(text.replace(token, ""), encoding="utf-8")

    return mutate


@pytest.mark.parametrize(
    "relative,token",
    [
        ("public/js/assistant.js", "// --- QUICK_COMMANDS_END ---"),
        ("public/js/assistant.js", "// --- QUICK_COMMANDS_START ---"),
        ("public/js/clients.js", "// --- PROFILE_QUESTIONS_END ---"),
        ("public/js/clients.js", "// --- PRIMARY_GOAL_KEY_START ---"),
        ("server.js", "__SYSTEM_PROMPT_PLACEHOLDER__"),
        ("server.js", "__VARIABLES_TO_EXTRACT_PLACEHOLDER__"),
        ("public/roster.html", "[APP_NAME]"),
    ],
)
def test_missing_marker_fails_the_build(generate_app, relative, token):
    _app, proc = generate_app(
        config_text=_config(),
        mutate=_remove_token(relative, token),
        require_app=False,
    )

    assert proc.returncode != 0, (
        f"build succeeded with {token!r} removed from {relative}"
    )
    assert "INJECTION" in (proc.stdout + proc.stderr)


# ---------------------------------------------------------------------------
# Defect 6: button_logic is JavaScript, so it must pass node --check.
# The UI precompiled text used to be prose, injected verbatim into assistant.js.
# ---------------------------------------------------------------------------

def _ui_default_button_logic() -> str:
    """Extract the JS string the builder UI precompiles for button_logic."""
    src = str(ROOT / "src_python")
    inserted = src not in sys.path
    if inserted:
        sys.path.insert(0, src)
    try:
        spec = importlib.util.spec_from_file_location(
            "app_builder_ui_defaults", ROOT / "src_python" / "app_builder_ui.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if inserted:
            sys.path.remove(src)
    namespace = {}
    exec(module._DEFAULT_CONTENTS["button_logic"], namespace)
    return namespace["PROMPT_BUTTONS_LOGIC"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_ui_default_button_logic_is_valid_javascript(generate_app):
    """The precompiled default must not break assistant.js."""
    js_logic = _ui_default_button_logic()

    app, proc = generate_app(config_text=_config(js_logic=js_logic))

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assistant = app / "public" / "js" / "assistant.js"
    assert _node_check(assistant) == 0
    assert js_logic.strip() in assistant.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_invalid_button_logic_fails_the_build(generate_app):
    """Prose button_logic is not JS: the build must stop, not ship a SyntaxError."""
    bad_logic = 'Button 1: "Skill Progression" -> Generate micro-cycle'

    _app, proc = generate_app(
        config_text=_config(js_logic=bad_logic), require_app=False
    )

    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "assistant.js" in combined
    assert "node --check" in combined or "INJECTION" in combined


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_validate_js_source_raises_injection_error():
    """The shared validator turns a node --check failure into InjectionError."""
    ci = _load_config_inject()

    with pytest.raises(ci.InjectionError):
        ci.validate_js_source("Button 1: not javascript", "assistant.js")


# ---------------------------------------------------------------------------
# Defect 7: missing node is an explicit validation failure, not a skipped check.
# ---------------------------------------------------------------------------

def test_missing_node_fails_validation(tmp_path, monkeypatch):
    ci = _load_config_inject()
    monkeypatch.setattr(ci.shutil, "which", lambda _name: None)
    target = tmp_path / "generated.js"
    target.write_text("const a = 1;", encoding="utf-8")

    assert ci.validate_js_syntax(str(target)) is False
    with pytest.raises(ci.InjectionError):
        ci.validate_js_source("const a = 1;", "assistant.js", path=str(target))


# ---------------------------------------------------------------------------
# Defect 8: a file already validated with the same content is not checked twice.
# ---------------------------------------------------------------------------

def test_already_validated_content_is_not_checked_twice(tmp_path, monkeypatch):
    ci = _load_config_inject()
    runs = []

    def fake_run(args, **kwargs):
        runs.append(list(args))
        return ci.subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(ci.subprocess, "run", fake_run)
    target = tmp_path / "generated.js"
    target.write_text("const a = 1;", encoding="utf-8")

    assert ci.validate_generated_js([str(target)], str(tmp_path)) == []
    assert len(runs) == 1

    # Same content: no second node --check.
    assert ci.validate_generated_js([str(target)], str(tmp_path)) == []
    assert len(runs) == 1

    # Content changed after the last validation: it must be checked again.
    target.write_text("const a = 2;", encoding="utf-8")
    assert ci.validate_generated_js([str(target)], str(tmp_path)) == []
    assert len(runs) == 2
