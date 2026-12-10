"""Design system Python: contrasto WCAG, font e schema del tema CustomTkinter.

Nessun test avvia Tk: ``ui_theme`` si carica con ``importlib`` e la palette e'
solo dati. I rapporti di contrasto seguono WCAG 2.1.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI_THEME_PATH = ROOT / "src_python" / "ui_theme.py"
THEME_JSON = ROOT / "src_python" / "assets" / "theme-ctk.json"
FONTS_DIR = ROOT / "src_python" / "assets" / "fonts"
APP_UI = ROOT / "src_python" / "app_builder_ui.py"
BUILTIN_THEME = "dark-blue"

FONT_HASHES = {
    "AtkinsonHyperlegible-Regular.ttf": "7fb917c89019896d0b52ee84b7cbb3304c18cb90b19a62f5e32712bd23e97669",
    "AtkinsonHyperlegible-Bold.ttf": "5a3b0c8cc8ca545155150b4512a1fa248298df121c50d6557e651e61fbdab92f",
}


def load_ui_theme():
    spec = importlib.util.spec_from_file_location("ui_theme_under_test", UI_THEME_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ui_theme = load_ui_theme()

# (foreground, background, soglia). Il primo indice e' light, il secondo dark.
CONTRAST_PAIRS = [
    # testo primario e secondario su tutte le superfici
    ("ink", "bg", 4.5),
    ("ink", "surface", 4.5),
    ("ink", "raised", 4.5),
    ("ink_2", "bg", 4.5),
    ("ink_2", "surface", 4.5),
    ("ink_2", "raised", 4.5),
    ("ink_3", "bg", 4.5),
    ("ink_3", "surface", 4.5),
    ("ink_3", "raised", 4.5),
    ("signal_ink", "bg", 4.5),
    ("signal_ink", "surface", 4.5),
    ("signal_ink", "raised", 4.5),
    # stato: testo sui fondi soft
    ("success", "success_soft", 4.5),
    ("warning", "warning_soft", 4.5),
    ("danger", "danger_soft", 4.5),
    ("success", "surface", 4.5),
    ("success", "bg", 4.5),
    # bianco sui riempimenti azione (inclusi hover)
    ("on_signal", "signal_fill", 4.5),
    ("on_signal", "signal", 4.5),
    ("on_signal", "primary_fill", 4.5),
    ("on_signal", "primary_fill_hover", 4.5),
    ("on_signal", "success_fill", 4.5),
    ("on_signal", "success_fill_hover", 4.5),
    ("on_signal", "danger_fill", 4.5),
    ("on_signal", "danger_fill_hover", 4.5),
    # linee: bordi dei controlli, focus e confine dei bottoni (WCAG 1.4.11)
    ("line_control", "bg", 3.0),
    ("line_control", "surface", 3.0),
    ("line_control", "raised", 3.0),
    ("line_focus", "bg", 3.0),
    ("line_focus", "surface", 3.0),
    ("line_focus", "raised", 3.0),
    ("primary_fill", "bg", 3.0),
    ("primary_fill", "surface", 3.0),
    ("primary_fill_hover", "bg", 3.0),
    ("primary_fill_hover", "surface", 3.0),
    ("danger_fill", "bg", 3.0),
    ("danger_fill", "surface", 3.0),
    ("danger_fill_hover", "bg", 3.0),
    ("danger_fill_hover", "surface", 3.0),
]

DISABLED_PAIRS = [
    # Il testo disabilitato e' esente da AA ma deve restare leggibile.
    ("ink_3", "surface", 3.0),
    ("ink_3", "raised", 3.0),
    ("on_signal", "signal_fill", 4.5),
]


def rgb(value: str) -> tuple[int, int, int]:
    value = value.strip()
    if not value.startswith("#"):
        raise ValueError(f"colore non calcolabile: {value}")
    raw = value[1:]
    if len(raw) == 3:
        raw = "".join(char * 2 for char in raw)
    return tuple(int(raw[index : index + 2], 16) for index in (0, 2, 4))


def luminance(color: tuple[int, int, int]) -> float:
    channels = []
    for part in color:
        value = part / 255
        channels.append(
            value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        )
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    light, dark = sorted((luminance(rgb(first)), luminance(rgb(second))), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def theme_json() -> dict:
    return json.loads(THEME_JSON.read_text(encoding="utf-8"))


def builtin_theme_keys() -> set[str]:
    spec = importlib.util.find_spec("customtkinter")
    assert spec and spec.submodule_search_locations, "customtkinter non installato"
    path = (
        Path(list(spec.submodule_search_locations)[0])
        / "assets"
        / "themes"
        / f"{BUILTIN_THEME}.json"
    )
    return set(json.loads(path.read_text(encoding="utf-8")))


def test_palette_is_light_dark_hex_pairs() -> None:
    for name, pair in ui_theme.PALETTE.items():
        assert isinstance(pair, tuple) and len(pair) == 2, name
        for value in pair:
            assert re.fullmatch(r"#[0-9A-Fa-f]{6}", value), f"{name}: {value}"


def test_palette_contrast() -> None:
    failures = []
    for index, appearance in ((0, "light"), (1, "dark")):
        for foreground, background, threshold in CONTRAST_PAIRS:
            ratio = contrast(
                ui_theme.PALETTE[foreground][index],
                ui_theme.PALETTE[background][index],
            )
            if ratio < threshold:
                failures.append(
                    f"{appearance}: {foreground}/{background} {ratio:.2f} < {threshold}"
                )
    assert not failures, "coppie sotto soglia:\n" + "\n".join(failures)


def test_disabled_text_stays_legible() -> None:
    failures = []
    for index, appearance in ((0, "light"), (1, "dark")):
        for foreground, background, threshold in DISABLED_PAIRS:
            ratio = contrast(
                ui_theme.PALETTE[foreground][index],
                ui_theme.PALETTE[background][index],
            )
            if ratio < threshold:
                failures.append(
                    f"{appearance}: {foreground}/{background} {ratio:.2f} < {threshold}"
                )
    assert not failures, "testo disabilitato illeggibile:\n" + "\n".join(failures)


def test_theme_json_contains_every_builtin_key() -> None:
    missing = builtin_theme_keys() - set(theme_json())
    assert not missing, f"chiavi mancanti in theme-ctk.json: {sorted(missing)}"


def test_theme_json_uses_atkinson_everywhere() -> None:
    fonts = theme_json()["CTkFont"]
    families = {block["family"] for block in fonts.values()}
    assert families == {ui_theme.FONT_FAMILY}, families


def test_theme_json_no_barlow_reference() -> None:
    text = THEME_JSON.read_text(encoding="utf-8").lower()
    assert "barlow" not in text


def test_theme_json_drawn_borders_reach_three_to_one() -> None:
    # Nei campi il bordo tocca fg_color; in checkbox/radio il bordo e' il riquadro
    # non selezionato e tocca la superficie che ospita il widget.
    adjacent_surface = {
        "CTkEntry": "fg_color",
        "CTkComboBox": "fg_color",
        "CTkTextbox": "fg_color",
        "CTkSegmentedButton": "fg_color",
        "CTkCheckBox": "surface",
        "CTkRadioButton": "surface",
    }
    light_surfaces = ["#FFFFFF", "#E7E3DA"]
    dark_surfaces = ["#1C2228", "#26303A"]
    failures = []
    for block_name, block in theme_json().items():
        if not isinstance(block, dict):
            continue
        has_border = any(
            block.get(key)
            for key in ("border_width", "border_width_unchecked", "border_width_checked")
        )
        if not has_border or "border_color" not in block:
            continue
        assert block_name in adjacent_surface, f"bordo non classificato: {block_name}"
        for index, appearance in ((0, "light"), (1, "dark")):
            border = block["border_color"][index]
            if adjacent_surface[block_name] == "fg_color":
                fills = [block["fg_color"][index]]
            else:
                fills = light_surfaces if index == 0 else dark_surfaces
            for fill in fills:
                ratio = contrast(border, fill)
                if ratio < 3.0:
                    failures.append(
                        f"{appearance} {block_name}: bordo {border} su {fill} {ratio:.2f} < 3.0"
                    )
    assert not failures, "bordi sotto 3:1:\n" + "\n".join(failures)


def test_theme_path_is_next_to_the_module() -> None:
    assert ui_theme.THEME_PATH == THEME_JSON
    assert ui_theme.FONTS_DIR == FONTS_DIR


def test_ui_theme_import_does_not_load_customtkinter() -> None:
    code = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('ui_theme_probe', {str(UI_THEME_PATH)!r})\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "print('customtkinter' in sys.modules, module._REGISTERED)\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False False", result.stdout


def test_theme_json_loads_in_customtkinter() -> None:
    code = (
        "import customtkinter as ctk\n"
        "ctk.set_appearance_mode('System')\n"
        f"ctk.set_default_color_theme({str(THEME_JSON)!r})\n"
        "print('ok')\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"


def test_font_helper_uses_single_family(monkeypatch) -> None:
    calls = {}

    class FakeCtk:
        @staticmethod
        def CTkFont(**kwargs):
            calls.update(kwargs)
            return kwargs

    monkeypatch.setitem(sys.modules, "customtkinter", FakeCtk())
    created = ui_theme.font(14, "bold")
    assert calls == {"family": ui_theme.FONT_FAMILY, "size": 14, "weight": "bold"}
    assert created == calls


def test_apply_theme_uses_json_next_to_module(monkeypatch) -> None:
    calls = {}

    class FakeCtk:
        @staticmethod
        def set_appearance_mode(mode):
            calls["mode"] = mode

        @staticmethod
        def set_default_color_theme(path):
            calls["path"] = path

    monkeypatch.setitem(sys.modules, "customtkinter", FakeCtk())
    ui_theme.apply_theme()
    assert calls == {"mode": "System", "path": str(THEME_JSON)}


def test_font_assets_match_pinned_hashes() -> None:
    for name, expected in FONT_HASHES.items():
        path = FONTS_DIR / name
        assert path.is_file(), name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == expected, f"{name}: {digest}"
    license_file = FONTS_DIR / "OFL-Atkinson.txt"
    assert license_file.is_file() and license_file.stat().st_size > 0


def test_register_fonts_is_idempotent(tmp_path) -> None:
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    target = tmp_path / "fonts"
    assert ui_theme.register_fonts(target, run=fake_run) is True
    for name in FONT_HASHES:
        assert (target / name).read_bytes() == (FONTS_DIR / name).read_bytes()
    assert len(calls) == 1, "fc-cache deve girare solo dopo una copia"
    stamps = {name: (target / name).stat().st_mtime_ns for name in FONT_HASHES}

    assert ui_theme.register_fonts(target, run=fake_run) is True
    assert len(calls) == 1, "la seconda chiamata non deve rifare la cache"
    assert {name: (target / name).stat().st_mtime_ns for name in FONT_HASHES} == stamps


def test_app_has_no_color_or_font_literals() -> None:
    source = APP_UI.read_text(encoding="utf-8")
    forbidden = [
        '"gray50"',
        '"gray60"',
        '"green"',
        '"gray"',
        '"black"',
        '"white"',
        "Consolas",
        "#2b7b41",
        "#1e5c30",
        "#b82121",
        "#8a1717",
        'set_default_color_theme("blue")',
        "ctk.CTkFont(",
    ]
    present = [literal for literal in forbidden if literal in source]
    assert not present, f"letterali residui in app_builder_ui.py: {present}"


def test_app_registers_fonts_before_constructing_the_window() -> None:
    source = APP_UI.read_text(encoding="utf-8")
    assert "ui_theme.apply_theme()" in source
    main_block = source[source.index('if __name__ == "__main__":') :]
    assert "ui_theme.register_fonts()" in main_block
    assert main_block.index("ui_theme.register_fonts()") < main_block.index(
        "AppBuilderUI()"
    )
