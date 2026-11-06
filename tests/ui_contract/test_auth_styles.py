"""Il login usa il design system: classi e token, non colori scritti a mano."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "template_core" / "metaopencoach_base" / "public"
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b")


def modal_markup(auth_js: str) -> str:
    start = auth_js.index('<div id="auth-modal"')
    end = auth_js.index("`;", start)
    return auth_js[start:end]


def test_auth_js_has_no_handwritten_colors() -> None:
    assert not HEX.findall((PUBLIC / "auth.js").read_text(encoding="utf-8")), (
        "auth.js contiene colori esadecimali"
    )


def test_auth_modal_uses_classes() -> None:
    markup = modal_markup((PUBLIC / "auth.js").read_text(encoding="utf-8"))
    assert 'class="modal auth-modal"' in markup
    assert 'class="modal-content"' in markup
    assert "style=" not in markup, "il modal usa ancora stili inline"
    for ident in (
        "auth-modal",
        "auth-title",
        "auth-form",
        "auth-username",
        "auth-password",
        "auth-remember",
        "auth-feedback",
        "auth-submit-btn",
    ):
        assert f'id="{ident}"' in markup, f"id {ident} perso"


def test_app_css_defines_auth_modal_with_tokens() -> None:
    for root in (PUBLIC, BUILD):
        css = (root / "css" / "app.css").read_text(encoding="utf-8")
        match = re.search(r"\.auth-modal[^{]*\{(.*?)\}", css, re.DOTALL)
        assert match, f"{root}: regola .auth-modal assente"
        body = match.group(1)
        assert "var(--font-ui)" in body
        assert "var(" in body
