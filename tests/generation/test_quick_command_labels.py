"""UI round 4: i comandi rapidi iniettati devono essere leggibili.

Difetto: config_inject sostituisce il blocco QUICK_COMMANDS con onclick
diretti, quindi i bottoni generati restano "Comando 1..15" senza `title`
ne' `aria-label`. Il prompt iniettato non va tradotto ne' toccato: qui si
verifica che ogni bottone esponga il prompt reale e un'etichetta visibile.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess

import pytest

BUTTON_IDS = (
    "full",
    "training",
    "nutrition",
    "plan",
    "skill",
    "weekly-analysis",
    "recovery",
    "time-saver",
    "mind-body",
    "injury",
    "variation",
    "cycle",
    "pre-event",
    "body-comp",
    "checklist",
)

# Contenuti finti: nessuna AI, nessun prompt reale del coach.
PROMPTS = {
    button_id: (
        f'Prepara il comando "{button_id}" per l\'atleta '
        f"[DURATION_min] minuti, blocco numero {index + 1}."
    )
    for index, button_id in enumerate(BUTTON_IDS)
}


def _config_text() -> str:
    """Config minimo con 15 onclick diretti, il pattern del difetto."""
    logic_lines = [
        "document.getElementById("
        f"{json.dumps(f'prompt-btn-{button_id}')}).onclick = () => "
        f"handleVisualPromptClick({json.dumps(prompt, ensure_ascii=False)});"
        for button_id, prompt in PROMPTS.items()
    ]
    return "\n".join(
        [
            'APP_NAME = "AppEtichette"',
            'SPORT_NAME = "MMA"',
            'SYSTEM_PROMPT = "Sei {APP_NAME}, coach di MMA."',
            'PERSONALIZED_CONTEXT = "Contesto di prova."',
            'VARIABLES_TO_EXTRACT = "[]"',
            "PROFILE_QUESTIONS = []",
            "CLIENTS_PROFILE_QUESTIONS = ["
            '{"key": "1_primary_goal", "section": "Obiettivi", '
            '"title": "Obiettivo", "question": "Quanto?", "type": "number"}'
            "]",
            f"PROMPT_BUTTONS_LOGIC = {('\n'.join(logic_lines))!r}",
            "",
        ]
    )


def _button_tag(page: str, button_id: str) -> str:
    match = re.search(
        rf'<button\b[^>]*\bid="prompt-btn-{re.escape(button_id)}"[^>]*>',
        page,
    )
    assert match, f"bottone prompt-btn-{button_id} assente"
    return match.group(0)


def _button_inner(page: str, button_id: str) -> str:
    match = re.search(
        rf'<button\b[^>]*\bid="prompt-btn-{re.escape(button_id)}"[^>]*>(.*?)</button>',
        page,
        re.DOTALL,
    )
    assert match, f"contenuto di prompt-btn-{button_id} assente"
    return match.group(1).strip()


def test_generated_buttons_expose_prompt_without_touching_it(generate_app) -> None:
    app, proc = generate_app(config_text=_config_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr

    page = (app / "public" / "assistente.html").read_text(encoding="utf-8")
    js = (app / "public" / "js" / "assistant.js").read_text(encoding="utf-8")

    buttons = re.findall(r'<button\b[^>]*\bid="prompt-btn-[^"]+"', page)
    assert len(buttons) == len(BUTTON_IDS), (
        f"attesi {len(BUTTON_IDS)} bottoni rapidi, trovati {len(buttons)}"
    )

    for button_id, prompt in PROMPTS.items():
        tag = _button_tag(page, button_id)
        title = re.search(r'\btitle="([^"]*)"', tag)
        aria = re.search(r'\baria-label="([^"]*)"', tag)
        assert title, f"prompt-btn-{button_id}: title assente"
        assert aria, f"prompt-btn-{button_id}: aria-label assente"
        assert html.unescape(title.group(1)).strip(), (
            f"prompt-btn-{button_id}: title vuoto"
        )
        assert html.unescape(aria.group(1)).strip(), (
            f"prompt-btn-{button_id}: aria-label vuoto"
        )

        # Il title espone il prompt iniettato, non una traduzione.
        assert html.unescape(title.group(1)) == prompt.replace("\n", " "), (
            f"prompt-btn-{button_id}: title diverso dal prompt"
        )

        # L'etichetta visibile descrive il comando, non "Comando N".
        visible = html.unescape(_button_inner(page, button_id))
        assert not re.fullmatch(r"Comando \d+", visible), (
            f"prompt-btn-{button_id}: etichetta visibile ancora '{visible}'"
        )
        assert visible, f"prompt-btn-{button_id}: etichetta visibile vuota"
        assert prompt.replace("\n", " ").startswith(
            visible.removesuffix("...")
        ), f"prompt-btn-{button_id}: etichetta non derivata dal prompt"

        # Il prompt nel blocco onclick resta identico byte per byte.
        expected = (
            f"handleVisualPromptClick({json.dumps(prompt, ensure_ascii=False)})"
        )
        assert expected in js, (
            f"prompt-btn-{button_id}: prompt modificato nel blocco onclick"
        )

    assert not re.search(r">Comando \d+<", page), (
        "bottoni statici 'Comando N' rimasti senza descrizione"
    )


@pytest.mark.skipif(shutil.which("node") is None, reason="node non disponibile")
def test_every_generated_js_parses(generate_app) -> None:
    app, proc = generate_app(config_text=_config_text())
    assert proc.returncode == 0, proc.stdout + proc.stderr

    checked = 0
    for path in sorted((app / "public").rglob("*.js")):
        if path.name in {"chart.min.js", "marked.min.js"}:
            continue
        result = subprocess.run(
            ["node", "--check", str(path)], capture_output=True, text=True
        )
        assert result.returncode == 0, f"{path.name}: {result.stderr}"
        checked += 1
    assert checked > 0, "nessun JavaScript generato da verificare"
