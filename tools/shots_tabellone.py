"""Cattura le sei pagine del Tabellone servite da e2e_env, tema chiaro e scuro.

Presuppone `python tools/e2e_env.py --serve --port 3100` gia' attivo.
Registra coach/segretissimo, configura il motore AI, semina l'atleta marco-e2e
con un check-in, poi salva 24 PNG full-page in
docs/ui-redesign/build/screens/2026-12-10/.
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3100"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "docs/ui-redesign/build/screens/2026-12-10"
OUT = DEFAULT_OUT
CREDS = {"username": "coach", "password": "segretissimo"}
ATHLETE = "marco-e2e"


def post(path, data, token=None):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read() or b"{}")


def register_or_reuse(creds):
    """Registra il coach; su un server gia' seminato accetta "already exists"."""
    try:
        post("/api/auth/register", creds)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        if exc.code != 400 or "already exists" not in body:
            raise


def seed_athlete(token):
    """Crea atleta e primo check-in; su un server gia' seminato non li duplica."""
    try:
        post(
            "/api/users",
            {
                "id": ATHLETE,
                "name": "Marco Rossi",
                "emoji": "🏋",
                "profile": {"1_primary_goal": "10 trazioni", "2_specific_goal": "10 trazioni", "3_experience": "6 anni"},
                "benchmarkProfile": {"initialWeight": 80, "targetWeight": 75},
            },
            token,
        )
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        if exc.code == 400 and "already exists" in body:
            return
        raise
    post(
        f"/api/users/{ATHLETE}/progress",
        {
            "weight": 78.4,
            "bodyFat": 16.2,
            "adherence": {
                "workoutsCompleted": 3,
                "workoutsPlanned": 4,
                "stressLevel": 7,
                "sleepHours": 6.5,
                "rpe": 7,
                "adherencePercentage": 75,
            },
        },
        token,
    )


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="cartella di destinazione dei PNG (default: docs/ui-redesign/build/screens/2026-12-10)")
    args = parser.parse_args()
    OUT = Path(args.out)
    OUT.mkdir(parents=True, exist_ok=True)
    register_or_reuse(CREDS)
    token = post("/api/auth/login", CREDS)["token"]
    post(
        "/api/settings/ai-config",
        {"apiKey": "test-key", "aiProvider": "custom", "aiBaseUrl": "http://127.0.0.1:9/v1", "aiModel": "test-model"},
        token,
    )
    seed_athlete(token)

    pages = [
        ("onboarding", "/onboarding.html"),
        ("assistente", "/assistente.html"),
        ("roster", "/roster.html"),
        ("scheda-atleta", f"/scheda-atleta.html?id={ATHLETE}"),
        ("panoramica", "/panoramica.html"),
        ("impostazioni", "/impostazioni.html"),
    ]
    viewports = [(1440, 900), (390, 844)]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for width, height in viewports:
            for theme in ("dark", "light"):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.add_init_script(
                    f"localStorage.setItem('authToken', {json.dumps(token)});"
                    f"localStorage.setItem('theme', {json.dumps(theme)});"
                )
                page = ctx.new_page()
                for name, path in pages:
                    page.goto(BASE + path, wait_until="load")
                    # Chart.js anima per ~1 s: 2 s assicurano grafici a riposo
                    # e screenshot riproducibili tra un run e l'altro.
                    time.sleep(2.0)
                    page.screenshot(path=str(OUT / f"{name}-{width}-{theme}.png"), full_page=True)
                    print("ok", name, width, theme)
                ctx.close()
        browser.close()
    print("OUT", OUT, "file:", len(list(OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
