@echo off
REM Startet den Server UND die Admin-Konsole in diesem Fenster
REM (Server laeuft im Hintergrund-Thread, das Fenster ist die Verwaltung).
REM Zum reinen Hintergrundbetrieb stattdessen den Windows-Dienst nutzen
REM (in der Konsole:  service install).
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

"venv\Scripts\python.exe" server.py
if errorlevel 1 (
    echo.
    echo [Fehler] Der Server wurde unerwartet beendet ^(Meldung siehe oben^).
    pause
)
