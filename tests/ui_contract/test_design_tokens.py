"""Token, contrasto, famiglie, focus e raggi del design system Tabellone."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "ui-redesign" / "build" / "public"
TOKENS = BUILD / "css" / "tokens.css"

PAIRS = {
    "dark": [
        ("--ink", "--bg", 4.5),
        ("--ink", "--surface", 4.5),
        ("--ink", "--raised", 4.5),
        ("--ink-2", "--bg", 4.5),
        ("--ink-2", "--surface", 4.5),
        ("--ink-2", "--raised", 4.5),
        ("--ink-3", "--bg", 4.5),
        ("--ink-3", "--surface", 4.5),
        ("--ink-3", "--raised", 4.5),
        ("--signal-ink", "--bg", 4.5),
        ("--signal-ink", "--surface", 4.5),
        ("--signal-ink", "--raised", 4.5),
        ("--on-signal", "--signal-fill", 4.5),
        ("--on-signal", "--signal", 4.5),
        ("--ink-3", "--rail", 4.5),
        ("--signal", "--bg", 3.0),
        ("--line-focus", "--surface", 3.0),
        ("--line-strong", "--bg", 3.0),
        ("--line-focus", "--bg", 3.0),
        ("--success", "--success-soft", 4.5),
        ("--warning", "--warning-soft", 4.5),
        ("--danger", "--danger-soft", 4.5),
    ],
    "light": [
        ("--ink", "--bg", 4.5),
        ("--ink", "--surface", 4.5),
        ("--ink", "--raised", 4.5),
        ("--ink-2", "--bg", 4.5),
        ("--ink-2", "--surface", 4.5),
        ("--ink-2", "--raised", 4.5),
        ("--ink-3", "--bg", 4.5),
        ("--ink-3", "--surface", 4.5),
        ("--ink-3", "--raised", 4.5),
        ("--signal-ink", "--bg", 4.5),
        ("--signal-ink", "--surface", 4.5),
        ("--signal-ink", "--raised", 4.5),
        ("--on-signal", "--signal-fill", 4.5),
        ("--on-signal", "--signal", 4.5),
        ("--ink-3", "--rail", 4.5),
        ("--signal", "--bg", 3.0),
        ("--line-focus", "--surface", 3.0),
        ("--line-strong", "--bg", 3.0),
        ("--line-focus", "--bg", 3.0),
        ("--success", "--success-soft", 4.5),
        ("--warning", "--warning-soft", 4.5),
        ("--danger", "--danger-soft", 4.5),
    ],
}


def variables(css: str) -> dict[str, str]:
    return {
        name: value.strip()
        for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", css)
    }


def themes() -> tuple[dict[str, str], dict[str, str]]:
    css = TOKENS.read_text(encoding="utf-8")
    dark_part, light_part = re.split(r"\n\[data-theme=\"light\"\]", css, maxsplit=1)
    dark = variables(dark_part)
    light = variables(dark_part + light_part)
    light.update(variables(light_part))
    return dark, light


def rgb(value: str) -> tuple[int, int, int]:
    value = value.strip()
    if value.startswith("#"):
        raw = value[1:]
        if len(raw) == 3:
            raw = "".join(char * 2 for char in raw)
        return tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4))
    # I token usano solo esadecimali; un valore non risolto è un errore, non un colore.
    raise ValueError(f"colore non calcolabile: {value}")


def luminance(color: tuple[int, int, int]) -> float:
    channels = []
    for part in color:
        value = part / 255
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: tuple[int, int, int], second: tuple[int, int, int]) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_contrast_pairs() -> None:
    dark, light = themes()
    failures = []
    for theme, pairs, palette in (("dark", PAIRS["dark"], dark), ("light", PAIRS["light"], light)):
        for foreground, background, threshold in pairs:
            ratio = contrast(rgb(palette[foreground]), rgb(palette[background]))
            if ratio < threshold:
                failures.append(f"{theme}: {foreground}/{background} {ratio:.2f} < {threshold}")
    assert not failures, "coppie sotto soglia:\n" + "\n".join(failures)


def test_single_font_family() -> None:
    dark, _ = themes()
    families = {
        value.split(",")[0].strip().strip('"')
        for name, value in dark.items()
        if name.startswith("--font-")
    }
    assert families == {"Atkinson Hyperlegible"}, f"famiglie tipografiche: {sorted(families)}"
    assert dark["--font-ui"] == dark["--font-display"]


def test_type_scale_is_calibrated_for_atkinson() -> None:
    dark, _ = themes()
    expected = {
        "--text-display": "32px",
        "--text-h2": "23px",
        "--text-number-xl": "40px",
        "--text-number-l": "26px",
    }
    assert {name: dark[name] for name in expected} == expected
    assert float(dark["--leading-tight"].rstrip("px")) >= 1.15


def test_only_atkinson_fonts_are_declared() -> None:
    fonts = (BUILD / "css" / "fonts.css").read_text(encoding="utf-8")
    declared = set(re.findall(r'font-family:\s*"([^"]+)"', fonts))
    assert declared == {"Atkinson Hyperlegible"}, f"famiglie @font-face: {sorted(declared)}"
    assets = {path.name for path in (BUILD / "fonts").iterdir()}
    assert not [name for name in assets if "barlow" in name.lower()], f"asset Barlow residui: {sorted(assets)}"


def test_no_literal_hex_outside_tokens() -> None:
    failures = []
    for path in BUILD.rglob("*"):
        if path.suffix not in {".html", ".css", ".js"}:
            continue
        # Asset legacy che la Fase 4 dichiara invariati: restano fuori dal redesign.
        if path.name in {"tokens.css", "fonts.css", "auth.js", "print.css"}:
            continue
        if path.name.endswith(".min.js"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"#[0-9A-Fa-f]{3,8}\b", text):
            failures.append(f"{path.relative_to(BUILD)}: {match.group(0)}")
    assert not failures, "colori letterali fuori da tokens.css:\n" + "\n".join(failures)


def test_focus_and_reduced_motion() -> None:
    tokens = TOKENS.read_text(encoding="utf-8")
    app = (BUILD / "css" / "app.css").read_text(encoding="utf-8")
    assert ":focus-visible" in tokens or ":focus-visible" in app
    assert "outline: none" not in tokens and "outline: none" not in app
    assert "prefers-reduced-motion" in tokens
    assert "prefers-reduced-motion" in app


def test_radius_scale_has_at_most_three_values() -> None:
    dark, _ = themes()
    values = {
        value
        for name, value in dark.items()
        if name.startswith("--radius-")
    }
    assert len(values) <= 3, f"raggi distinti: {sorted(values)}"
