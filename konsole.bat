@echo off
REM Admin-Konsole fuer das laufende Ticket-Dashboard (Hintergrund-Dienst).
REM Doppelklick oeffnet die Verwaltungs-Eingabeaufforderung: status / users /
REM settings / cert / service ...  Startet selbst KEINEN Server.
chcp 65001>nul
cd /d "%~dp0"

REM Das venv-Python verwenden - nur dort liegen die Abhaengigkeiten
REM (dotenv, cryptography, flask, pywin32). Das System-Python wuerde sofort
REM mit "No module named 'dotenv'" abbrechen und das Fenster schliessen.
if not exist "venv\Scripts\python.exe" (
    echo [Fehler] Virtuelle Umgebung venv nicht gefunden.
    echo Bitte zuerst die Einrichtung ausfuehren: Verknuepfung "Einrichtung
    echo wiederholen" bzw. bootstrap.cmd im Programmordner - das legt venv an
    echo und installiert alles.
    echo.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" admin_console.py
if errorlevel 1 (
    echo.
    echo [Fehler] Die Konsole wurde unerwartet beendet ^(Meldung siehe oben^).
    pause
)
