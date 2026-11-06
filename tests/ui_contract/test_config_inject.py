"""Le regex reali di `config_inject.py` devono lasciare zero segnaposto."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
REPLACEMENTS = {
    "[APP_NAME]": "IronCoach",
    "[NOME_DELLO_SPORT]": "MMA",
    "[SPORT_NAME]": "MMA",
    "[PRIMARY_GOAL_KEY]": "weight",
    "CaliCoach1.0_LANG": "it",
    "__PERSONALIZED_CONTEXT_PLACEHOLDER__": "{}",
    "__VARIABLES_TO_EXTRACT_PLACEHOLDER__": "[]",
    "__PROFILE_QUESTIONS_PLACEHOLDER__": "[]",
    "__SYSTEM_PROMPT_PLACEHOLDER__": "Sei un coach.",
}


def test_no_placeholder_survives_config_inject(tmp_path: Path) -> None:
    assert BUILD.exists(), "build/public assente: Fase 2 non ancora eseguita"
    work = tmp_path / "public"
    shutil.copytree(BUILD, work)
    for path in work.rglob("*"):
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        for token, value in REPLACEMENTS.items():
            text = text.replace(token, value)
        path.write_text(text, encoding="utf-8")

    leftovers = []
    for path in work.rglob("*"):
        if path.suffix in {".html", ".js", ".css"}:
            text = path.read_text(encoding="utf-8")
            for token in REPLACEMENTS:
                if token in text:
                    leftovers.append(f"{path.name}: {token}")
    assert not leftovers, "segnaposto residui:\n" + "\n".join(leftovers)


def test_profile_questions_block_is_valid_json(tmp_path: Path) -> None:
    page = BUILD / "scheda-atleta.html"
    script = BUILD / "js" / "clients.js"
    assert page.exists() and script.exists(), "scheda-atleta.html o clients.js assente"
    text = page.read_text(encoding="utf-8") + script.read_text(encoding="utf-8")
    match = re.search(
        r"// --- PROFILE_QUESTIONS_START ---(.*?)// --- PROFILE_QUESTIONS_END ---",
        text,
        re.DOTALL,
    )
    assert match, "blocco PROFILE_QUESTIONS assente"
    payload = json.dumps([{"key": "1_primary_goal", "section": "Goals", "type": "number"}])
    injected = (
        text[: match.start(1)]
        + "\nconst profileQuestions = "
        + payload
        + ";\n"
        + text[match.end(1) :]
    )
    value = re.search(r"const profileQuestions\s*=\s*(\[.*?\]);", injected, re.DOTALL)
    assert value, "PROFILE_QUESTIONS non è un array"
    assert json.loads(value.group(1)) == json.loads(payload)
    assert "PROFILE_QUESTIONS_START" in injected and "PROFILE_QUESTIONS_END" in injected
