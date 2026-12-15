@echo off
REM MetaOpenCoach - Windows launcher. ASCII only, no emoji.
setlocal
cd /d "%~dp0"

echo ==================================================
echo MetaOpenCoach - One-Click Starter (Windows)
echo ==================================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERR] Python non trovato. Installa Python 3.10+ e aggiungilo al PATH.
    goto :error
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERR] Node.js non trovato. Installa Node.js 18+ e riprova.
    goto :error
)

where npm >nul 2>nul
if errorlevel 1 (
    echo [ERR] npm non trovato. Installa Node.js 18+ ^(include npm^).
    goto :error
)

if not exist requirements.txt (
    echo [ERR] requirements.txt non trovato in %CD%
    goto :error
)

set "VENV=%CD%\.venv"
if not exist "%VENV%\Scripts\python.exe" (
    echo [..] Creo l'ambiente virtuale in .venv
    python -m venv "%VENV%"
    if errorlevel 1 (
        echo [ERR] Creazione venv fallita.
        goto :error
    )
)

set "PY=%VENV%\Scripts\python.exe"

echo [..] Installo le dipendenze
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERR] Installazione dipendenze fallita. Controlla la connessione e riprova.
    goto :error
)
echo [OK] Dipendenze pronte

echo [..] Avvio la UI
"%PY%" src_python\app_builder_ui.py
if errorlevel 1 (
    echo [ERR] La UI e' terminata con un errore.
    goto :error
)

exit /b 0

:error
echo.
pause
exit /b 1
