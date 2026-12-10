"""Design system del compilatore: palette, font e tema CustomTkinter.

I valori di colore sono copiati da ``docs/ui-redesign/build/public/css/tokens.css``
(prima il chiaro, poi lo scuro, come vuole CustomTkinter). Questo modulo non
importa ``customtkinter`` a livello di modulo: i test di contrasto lo caricano
con ``importlib`` in un interprete senza Tk. ``customtkinter`` entra solo dentro
``font()`` e ``apply_theme()``.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

FONT_FAMILY = "Atkinson Hyperlegible"

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
THEME_PATH = ASSETS_DIR / "theme-ctk.json"

FONT_FILES = (
    "AtkinsonHyperlegible-Regular.ttf",
    "AtkinsonHyperlegible-Bold.ttf",
)

# Coppie (light, dark) copiate da tokens.css. Non inventare valori qui.
PALETTE: dict[str, tuple[str, str]] = {
    # superfici
    "bg": ("#F2F0EB", "#14181C"),
    "surface": ("#FFFFFF", "#1C2228"),
    "raised": ("#E7E3DA", "#26303A"),
    "rail": ("#E7E3DA", "#101418"),
    # inchiostro
    "ink": ("#14181C", "#F2F0EB"),
    "ink_2": ("#4A545C", "#A8B0B8"),
    "ink_3": ("#55606A", "#8C97A2"),
    "ink_inverse": ("#F2F0EB", "#14181C"),
    # linee
    "line": ("#C9C3B8", "#33404C"),
    "line_strong": ("#8A8478", "#5A6874"),
    # --line-strong non arriva a 3:1 sul campo scuro (#5A6874 su #26303A = 2.34):
    # per i bordi dei controlli si usa --ink-3, che passa su tutte le superfici.
    "line_control": ("#55606A", "#8C97A2"),
    "line_focus": ("#A8270D", "#FF6A4A"),
    # segnale
    "signal": ("#E22F10", "#E22F10"),
    "signal_fill": ("#D9350F", "#D9350F"),
    "signal_ink": ("#A8270D", "#FF6A4A"),
    "signal_soft": ("#FBE3DE", "#3A1710"),
    "on_signal": ("#FFFFFF", "#FFFFFF"),
    # stato (testo su fondo soft)
    "success": ("#17663F", "#2FBF71"),
    "success_soft": ("#DFEAE4", "#16301F"),
    "warning": ("#8A5A00", "#F2B01E"),
    "warning_soft": ("#EFE8DB", "#33270A"),
    "danger": ("#A8270D", "#FF8E75"),
    "danger_soft": ("#F3E1DD", "#3A1710"),
    # riempimenti dei bottoni: servono >=4.5:1 con testo bianco in entrambi i temi.
    # Il verde scuro #2FBF71 non regge il bianco (2.38), quindi il bottone resta
    # sul verde #17663F in tutti e due gli appearance. In dark quel verde e'
    # 2.30-2.56:1 sulle superfici: il suo confine non e' il fill ma il bordo 1px
    # line_control (>=3:1 su bg/surface/raised).
    "primary_fill": ("#D9350F", "#D9350F"),
    "primary_fill_hover": ("#E22F10", "#E22F10"),
    "success_fill": ("#17663F", "#17663F"),
    "success_fill_hover": ("#16301F", "#16301F"),
    "danger_fill": ("#E22F10", "#E22F10"),
    "danger_fill_hover": ("#D9350F", "#D9350F"),
}

_REGISTERED = False

# Riempimento dei bottoni spenti. CustomTkinter cambia solo il colore del testo
# in state="disabled": senza cambiare anche il fondo, un bottone d'azione resta
# del colore attivo e sembra cliccabile. Il grigio dei bordi e' l'unico token
# neutro che regge il testo bianco in entrambe le apparenze.
DISABLED_FILL = "line_control"


def color(name: str) -> tuple[str, str]:
    """Restituisce la coppia (light, dark) di un token della palette."""
    return PALETTE[name]


def set_button_enabled(button, enabled: bool, fill: str) -> None:
    """Accende o spegne un CTkButton cambiando anche il riempimento.

    ``fill`` e' il token del riempimento normale; da spento si usa
    ``DISABLED_FILL``. Ogni colore passa da ``PALETTE`` tramite ``color()``.
    """
    button.configure(
        state="normal" if enabled else "disabled",
        fg_color=color(fill if enabled else DISABLED_FILL),
    )


def font(size: int = 13, weight: str = "normal"):
    """Crea un CTkFont con la famiglia unica del design system."""
    import customtkinter as ctk

    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


def apply_theme() -> None:
    """Carica il tema JSON accanto al modulo e imposta l'appearance di sistema."""
    import customtkinter as ctk

    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme(str(THEME_PATH))


def _destination(dest_dir: Path | None) -> Path:
    if dest_dir is not None:
        return Path(dest_dir)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Fonts"
    return Path.home() / ".local" / "share" / "fonts"


def register_fonts(dest_dir: Path | None = None, run=None) -> bool:
    """Registra i TTF di Atkinson Hyperlegible per il sistema corrente.

    Linux: copia in ``~/.local/share/fonts`` e lancia ``fc-cache -f`` solo se un
    file e' stato copiato. macOS: copia in ``~/Library/Fonts``. Windows:
    ``AddFontResourceExW`` direttamente dagli asset. Idempotente; ogni errore
    viene loggato e non blocca l'avvio.
    """
    global _REGISTERED

    sources = [FONTS_DIR / name for name in FONT_FILES]
    missing = [path for path in sources if not path.is_file()]
    if missing:
        logger.error("Font Atkinson mancanti: %s", ", ".join(str(p) for p in missing))
        return False

    try:
        if sys.platform == "win32":
            if _REGISTERED:
                return True
            import ctypes

            FR_PRIVATE = 0x10
            for source in sources:
                added = ctypes.windll.gdi32.AddFontResourceExW(
                    str(source), FR_PRIVATE, 0
                )
                if not added:
                    logger.warning("AddFontResourceExW ha rifiutato %s", source)
            _REGISTERED = True
            return True

        target = _destination(dest_dir)
        target.mkdir(parents=True, exist_ok=True)

        copied = False
        for source in sources:
            destination = target / source.name
            if destination.is_file() and destination.read_bytes() == source.read_bytes():
                continue
            shutil.copy2(source, destination)
            copied = True

        if copied and sys.platform.startswith("linux"):
            runner = run or subprocess.run
            fc_cache = shutil.which("fc-cache") or "/usr/bin/fc-cache"
            result = runner(
                [fc_cache, "-f"], check=False, capture_output=True, text=True
            )
            returncode = getattr(result, "returncode", 0)
            if returncode:
                stderr = getattr(result, "stderr", "") or ""
                tail = "\n".join(stderr.strip().splitlines()[-3:])
                logger.warning(
                    "fc-cache -f e' uscito con codice %s%s",
                    returncode,
                    f": {tail}" if tail else "",
                )

        _REGISTERED = True
        return True
    except Exception:
        logger.exception("Registrazione dei font Atkinson fallita")
        return False
