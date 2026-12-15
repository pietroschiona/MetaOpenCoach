#!/usr/bin/env bash
# MetaOpenCoach - Linux launcher. ASCII only, no emoji.
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || { echo "[ERR] Impossibile entrare in $SCRIPT_DIR"; exit 1; }

pause_on_error() {
    echo
    read -r -p "Premi INVIO per chiudere..." _
}

fail() {
    echo "[ERR] $*" >&2
    pause_on_error
    exit 1
}

echo "=================================================="
echo "MetaOpenCoach - One-Click Starter (Linux)"
echo "=================================================="

command -v python3 >/dev/null 2>&1 || fail "python3 non trovato. Installa Python 3.10+ e riprova."
command -v node >/dev/null 2>&1 || fail "node non trovato. Installa Node.js 18+ e riprova."
command -v npm >/dev/null 2>&1 || fail "npm non trovato. Installa Node.js 18+ (include npm) e riprova."

[ -f requirements.txt ] || fail "requirements.txt non trovato in $SCRIPT_DIR"

VENV="$SCRIPT_DIR/.venv"
if [ ! -x "$VENV/bin/python" ]; then
    echo "[..] Creo l'ambiente virtuale in .venv"
    python3 -m venv "$VENV" || fail "Creazione venv fallita. Su Debian/Ubuntu: sudo apt install python3-venv"
fi

PY="$VENV/bin/python"

echo "[..] Installo le dipendenze"
"$PY" -m pip install -r requirements.txt || fail "Installazione dipendenze fallita. Controlla la connessione e riprova."
echo "[OK] Dipendenze pronte"

echo "[..] Avvio la UI"
"$PY" src_python/app_builder_ui.py
STATUS=$?

if [ "$STATUS" -ne 0 ]; then
    echo "[ERR] La UI e' terminata con codice $STATUS" >&2
    pause_on_error
fi

exit "$STATUS"
