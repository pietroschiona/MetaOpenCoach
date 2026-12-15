"""AC-1..AC-7: il generatore reale deve produrre un'app iniettata."""

from __future__ import annotations

import json
import re
from pathlib import Path

PLACEHOLDERS = ("[APP_NAME]", "[SPORT_NAME]", "[NOME_DELLO_SPORT]", "CaliCoach1.0_LANG")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def block(text: str, name: str) -> str:
    match = re.search(
        rf"// --- {name}_START ---(.*?)// --- {name}_END ---", text, re.DOTALL
    )
    assert match, f"marcatori {name}_START/END assenti"
    return match.group(1)


def test_ac1_profile_questions_in_clients_js(generated, cfg) -> None:
    app, _ = generated
    text = read(app / "public" / "js" / "clients.js")
    inner = block(text, "PROFILE_QUESTIONS")
    match = re.search(r"const profileQuestions\s*=\s*(\[.*\]);", inner, re.DOTALL)
    assert match, "const profileQuestions assente fra i marcatori"
    assert json.loads(match.group(1)) == cfg.CLIENTS_PROFILE_QUESTIONS


def test_ac2_primary_goal_key_is_set(generated) -> None:
    app, _ = generated
    text = read(app / "public" / "js" / "clients.js")
    match = re.search(r"const PRIMARY_GOAL_KEY\s*=\s*'([^']+)';", text)
    assert match and match.group(1) == "1rm", "PRIMARY_GOAL_KEY non iniettata"


def test_ac3_quick_commands_in_assistant_js(generated) -> None:
    app, _ = generated
    text = read(app / "public" / "js" / "assistant.js")
    assert "COMANDO_RAPIDO_A del fixture" in text
    assert "COMANDO_RAPIDO_B del fixture" in text
    assert "QUICK_COMMANDS_START" not in text
    assert "QUICK_COMMANDS_END" not in text


def test_ac4_no_placeholder_survives(generated) -> None:
    app, _ = generated
    offenders = []
    for path in sorted((app / "public").rglob("*")):
        if path.suffix not in {".html", ".js"}:
            continue
        text = read(path)
        for token in PLACEHOLDERS:
            if token in text:
                offenders.append(f"{path.relative_to(app)}: {token}")
    assert not offenders, f"segnaposto residui: {offenders}"


PAGES = (
    "assistente.html",
    "roster.html",
    "scheda-atleta.html",
    "panoramica.html",
    "impostazioni.html",
    "onboarding.html",
)


def test_ac5_all_page_titles_have_app_name(generated, cfg) -> None:
    app, _ = generated
    missing = []
    for name in PAGES:
        path = app / "public" / name
        match = re.search(r"<title>(.*?)</title>", read(path), re.DOTALL)
        assert match, f"{path.name}: <title> assente"
        if cfg.APP_NAME not in match.group(1):
            missing.append(f"{path.name}: {match.group(1)!r}")
    assert not missing, f"titoli senza nome app: {missing}"


def test_ac6_no_file_not_found_errors(generated) -> None:
    _, proc = generated
    assert "ERROR: File not found" not in proc.stdout
    assert "NOT found" not in proc.stdout


def test_ac7_manual_progress_mode(manual_generated, cfg) -> None:
    app, _ = manual_generated
    scheda = read(app / "public" / "scheda-atleta.html")
    match = re.search(
        r'(<div class="progress-inputs[^"]*">)(.*?)</div>\s*(?=<button type="button" id="update-progress-btn")',
        scheda,
        re.DOTALL,
    )
    assert match, "blocco .progress-inputs non trovato in scheda-atleta.html"
    assert "field-row" in match.group(1), "classi originali del blocco perse"
    assert cfg.CUSTOM_PROGRESS_HTML.split(">")[0] in match.group(2), "HTML custom non iniettato"
    assert 'id="prova-field"' in match.group(2), "campo custom non iniettato"

    clients = read(app / "public" / "js" / "clients.js")
    assert "if (input.id === 'current-weight' || input.id.includes('weight')) weight = val;" in clients, (
        "nuovo listener updateProgressBtn non iniettato"
    )


def test_manual_progress_mode_without_html_fails_loudly(generate_app) -> None:
    """Defect 1: manual progress mode with no HTML must crash, not limp."""
    _, proc = generate_app(
        env_extra={"PROGRESS_MODE": "manual"}, require_app=False
    )
    combined = (proc.stdout or "") + (proc.stderr or "")
    assert proc.returncode != 0
    assert "PROGRESS_MODE" in combined
    assert "CUSTOM_PROGRESS_HTML" in combined
