"""Design system Python: contrasto WCAG, font e schema del tema CustomTkinter.

Nessun test avvia Tk: ``ui_theme`` si carica con ``importlib`` e la palette e'
solo dati. I rapporti di contrasto seguono WCAG 2.1.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
import re
import subprocess
import sys
import pytest
from pathlib import Path
from types import SimpleNamespace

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

# Coppie brand esenti dal confine 3:1. NON riaprire: in dark il verde della coda
# (success_fill e hover) sta sotto 3:1 su tutte le superfici per costruzione --
# bianco su verde >=4.5 impone quel verde scuro. Il confine del controllo lo
# porta il bordo 1px line_control, verificato in
# test_success_button_boundary_is_its_border_not_its_fill.
SUCCESS_FILL_EXEMPT_PAIRS = [
    ("success_fill", "bg"),
    ("success_fill", "surface"),
    ("success_fill_hover", "bg"),
    ("success_fill_hover", "surface"),
]

# (foreground, background, soglia). Il primo indice e' light, il secondo dark.
# soglia None = coppia documentata ma esente dal 3:1 (solo i fill brand sopra).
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
    # Fill brand esenti: presenti perche' il report li calcoli, ma il confine
    # e' il bordo. Vedi SUCCESS_FILL_EXEMPT_PAIRS.
    *[(foreground, background, None) for foreground, background in SUCCESS_FILL_EXEMPT_PAIRS],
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
            if threshold is None:
                # Coppia brand esente: la verifica il test del bordo del verde.
                continue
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


def test_set_button_enabled_swaps_fill_and_state() -> None:
    """Il bottone spento cambia anche il fondo, non solo il testo."""
    calls = []

    class FakeButton:
        def configure(self, **kwargs):
            calls.append(kwargs)

    button = FakeButton()
    ui_theme.set_button_enabled(button, False, "danger_fill")
    ui_theme.set_button_enabled(button, True, "danger_fill")

    assert ui_theme.DISABLED_FILL in ui_theme.PALETTE
    assert calls == [
        {
            "state": "disabled",
            "fg_color": ui_theme.PALETTE[ui_theme.DISABLED_FILL],
        },
        {"state": "normal", "fg_color": ui_theme.PALETTE["danger_fill"]},
    ]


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


# Transizioni del tema che devono arrivare a 3:1 (4.5:1 dove e' testo):
# (blocco, campo, blocco di riferimento, campo di riferimento, soglia).
# Entrambi i colori sono letti dal
# JSON, indice 0 light / 1 dark. I soli valori esclusi sono i riempimenti dei
# bottoni azione brand (primary/stop/queue): per il verde della coda il confine
# e' il bordo 1px line_control, verificato in
# test_success_button_boundary_is_its_border_not_its_fill. Nessun altro colore
# di confine o hover puo' restare sotto soglia.
THEME_TRANSITIONS = [
    # bordi dei controlli: il bordo tocca il proprio fg o la superficie della card
    ("CTkEntry", "border_color", "CTkEntry", "fg_color", 3.0),
    ("CTkComboBox", "border_color", "CTkComboBox", "fg_color", 3.0),
    ("CTkTextbox", "border_color", "CTkTextbox", "fg_color", 3.0),
    ("CTkCheckBox", "border_color", "CTkFrame", "fg_color", 3.0),
    ("CTkRadioButton", "border_color", "CTkFrame", "fg_color", 3.0),
    # confini dei piccoli controlli e delle loro parti
    ("CTkSwitch", "fg_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSwitch", "button_color", "CTkSwitch", "fg_color", 3.0),
    ("CTkSwitch", "button_hover_color", "CTkSwitch", "fg_color", 3.0),
    ("CTkProgressBar", "fg_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSlider", "fg_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSlider", "button_color", "CTkSlider", "fg_color", 3.0),
    ("CTkSlider", "button_hover_color", "CTkSlider", "fg_color", 3.0),
    ("CTkScrollbar", "button_color", "CTkFrame", "fg_color", 3.0),
    ("CTkScrollbar", "button_hover_color", "CTkFrame", "fg_color", 3.0),
    ("CTkTextbox", "scrollbar_button_color", "CTkTextbox", "fg_color", 3.0),
    ("CTkTextbox", "scrollbar_button_hover_color", "CTkTextbox", "fg_color", 3.0),
    # segmented: CTkSegmentedButton disegna ogni segmento come CTkButton con
    # border_color = fg_color; il fill non selezionato non e' il confine. La
    # striscia e' invertita: un solo text_color bianco vale per ogni segmento,
    # quindi il testo si verifica contro entrambi i fill selezionati a 4.5:1.
    ("CTkSegmentedButton", "fg_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSegmentedButton", "selected_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSegmentedButton", "selected_hover_color", "CTkFrame", "fg_color", 3.0),
    ("CTkSegmentedButton", "text_color", "CTkSegmentedButton", "selected_color", 4.5),
    (
        "CTkSegmentedButton",
        "text_color",
        "CTkSegmentedButton",
        "selected_hover_color",
        4.5,
    ),
    (
        "CTkSegmentedButton",
        "unselected_hover_color",
        "CTkSegmentedButton",
        "unselected_color",
        3.0,
    ),
    # dropdown e bottoni freccia: hover contro lo stato di riposo che sostituisce
    ("DropdownMenu", "hover_color", "DropdownMenu", "fg_color", 3.0),
    ("CTkComboBox", "button_hover_color", "CTkComboBox", "button_color", 3.0),
    ("CTkOptionMenu", "button_hover_color", "CTkOptionMenu", "button_color", 3.0),
    # hover dei riempimenti azione non brand
    ("CTkCheckBox", "hover_color", "CTkFrame", "fg_color", 3.0),
    ("CTkRadioButton", "hover_color", "CTkFrame", "fg_color", 3.0),
]


def test_theme_json_boundaries_and_hovers_reach_three_to_one() -> None:
    theme = theme_json()
    failures = []
    for block, field, reference_block, reference_field, threshold in THEME_TRANSITIONS:
        for index, appearance in ((0, "light"), (1, "dark")):
            value = theme[block][field][index]
            reference = theme[reference_block][reference_field][index]
            ratio = contrast(value, reference)
            if ratio < threshold:
                failures.append(
                    f"{appearance} {block}.{field} {value} su "
                    f"{reference_block}.{reference_field} {reference} "
                    f"{ratio:.2f} < {threshold}"
                )
    assert not failures, "transizioni sotto 3:1:\n" + "\n".join(failures)


def palette_hex_values() -> set[str]:
    return {value.upper() for pair in ui_theme.PALETTE.values() for value in pair}


def test_theme_json_colors_are_palette_values() -> None:
    """Ogni colore del tema deve essere tracciabile a ui_theme (niente hex orfani)."""
    allowed = palette_hex_values()
    offenders: list[str] = []

    def walk(node, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f"{path}.{key}")
        elif isinstance(node, list):
            for position, value in enumerate(node):
                walk(value, f"{path}[{position}]")
        elif isinstance(node, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", node):
            if node.upper() not in allowed:
                offenders.append(f"{path}: {node}")

    walk(theme_json(), "theme")
    assert not offenders, "colori fuori da ui_theme:\n" + "\n".join(offenders)


def test_success_button_boundary_is_its_border_not_its_fill() -> None:
    """Il confine del bottone verde e' il bordo 1px line_control, non il fill.

    In dark il fill brand (success_fill 2.56:1 su bg, 2.30:1 su surface) e il suo
    hover (1.25 / 1.13) stanno sotto 3:1 per costruzione. Non inventare un nuovo
    verde: il bottone disegna border_width=1 con line_control, che passa 3:1 su
    bg, surface e raised in entrambe le apparenze. Non riaprire questo punto.
    """
    for fill, background in SUCCESS_FILL_EXEMPT_PAIRS:
        ratio = contrast(
            ui_theme.PALETTE[fill][1], ui_theme.PALETTE[background][1]
        )
        assert ratio < 3.0, (
            f"dark {fill}/{background} {ratio:.2f}: se il fill supera 3:1 "
            "l'esenzione non serve piu'"
        )
    for index, appearance in ((0, "light"), (1, "dark")):
        for background in ("bg", "surface", "raised"):
            ratio = contrast(
                ui_theme.PALETTE["line_control"][index],
                ui_theme.PALETTE[background][index],
            )
            assert ratio >= 3.0, (
                f"{appearance}: bordo line_control/{background} {ratio:.2f} < 3.0"
            )
    source = APP_UI.read_text(encoding="utf-8")
    start = source.index("self.btn_add_queue = ctk.CTkButton(")
    end = source.index("self.btn_add_queue.pack(", start)
    block = source[start:end]
    assert "border_width=1" in block, "il bottone coda non disegna il bordo"
    assert 'border_color=ui_theme.color("line_control")' in block, (
        "il bordo del bottone coda non usa il token line_control"
    )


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


@pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
def test_register_fonts_is_idempotent(tmp_path, monkeypatch, platform) -> None:
    calls = []
    registered = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(ui_theme, "_REGISTERED", False)
    monkeypatch.setattr(ui_theme, "sys", SimpleNamespace(platform=platform))
    if platform == "win32":
        fake_ctypes = SimpleNamespace(
            windll=SimpleNamespace(
                gdi32=SimpleNamespace(
                    AddFontResourceExW=lambda *args: registered.append(args) or 1
                )
            )
        )
        monkeypatch.setitem(sys.modules, "ctypes", fake_ctypes)

    target = tmp_path / "fonts"
    assert ui_theme.register_fonts(target, run=fake_run) is True

    if platform == "win32":
        # Windows carica dagli asset con AddFontResourceExW e ignora dest_dir.
        assert not target.exists()
        assert len(registered) == len(FONT_HASHES)
        assert calls == [], "Windows non chiama fc-cache"
        assert ui_theme.register_fonts(target, run=fake_run) is True
        assert len(registered) == len(FONT_HASHES), "seconda chiamata idempotente"
        return

    for name in FONT_HASHES:
        assert (target / name).read_bytes() == (FONTS_DIR / name).read_bytes()
    # fc-cache e' solo Linux: una chiamata dopo la prima copia, nessuna dopo.
    expected_calls = 1 if platform == "linux" else 0
    assert len(calls) == expected_calls
    stamps = {name: (target / name).stat().st_mtime_ns for name in FONT_HASHES}

    assert ui_theme.register_fonts(target, run=fake_run) is True
    assert len(calls) == expected_calls, "la seconda chiamata non deve rifare la cache"
    assert {name: (target / name).stat().st_mtime_ns for name in FONT_HASHES} == stamps


def test_fc_cache_failure_is_logged_without_blocking(tmp_path, caplog, monkeypatch) -> None:
    def failing_run(args, **kwargs):
        return subprocess.CompletedProcess(
            args, 1, stdout="", stderr="riga uno\nultima riga\n"
        )

    # Il ramo fc-cache esiste solo su Linux: lo si forza per testarlo ovunque.
    monkeypatch.setattr(ui_theme, "_REGISTERED", False)
    monkeypatch.setattr(ui_theme, "sys", SimpleNamespace(platform="linux"))
    target = tmp_path / "fonts"
    with caplog.at_level(logging.WARNING, logger="ui_theme_under_test"):
        assert ui_theme.register_fonts(target, run=failing_run) is True
    for name in FONT_HASHES:
        assert (target / name).is_file()
    messages = [record.getMessage() for record in caplog.records]
    assert any(
        "fc-cache" in message and "1" in message and "ultima riga" in message
        for message in messages
    ), messages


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
