@echo off
REM ====================================================================
REM  bootstrap.cmd - automatische Einrichtung, vom Windows-Installer
REM  aufgerufen (oder zum erneuten Einrichten per Doppelklick).
REM
REM  Ablauf (nicht-interaktiv):
REM    1. funktionierendes Python 3.8+ finden
REM    2. virtuelle Umgebung (venv) anlegen + Abhaengigkeiten installieren
REM    3. installer_apply.py: config.ini, Zertifikat, erster Admin
REM    4. optional Windows-Dienst installieren + starten
REM
REM  Eingaben kommen aus Umgebungsvariablen (setzt der Installer):
REM    STK_HTTPS_PORT STK_DATA_DIR STK_ADMIN_USER STK_ADMIN_PW
REM    STK_CERT_HOSTS STK_INSTALL_SERVICE (1 = Dienst installieren)
REM ====================================================================
chcp 65001>nul
REM UTF-8 fuer alle Python-Aufrufe erzwingen (sonst druckt z.B. generate_cert.py
REM mit cp1252 und bricht beim Unicode-Pfeil -> ab; erben die Kindprozesse).
set "PYTHONUTF8=1"
setlocal enabledelayedexpansion
cd /d "%~dp0"
title IT-Support-Tickets - Einrichtung

echo.
echo  ============================================================
echo   IT-Support-Tickets: automatische Einrichtung
echo  ============================================================
echo.

REM --- 1) Funktionierendes Python 3.8+ finden -------------------------
REM Prueft nicht nur, OB der Befehl existiert, sondern ob er startet und
REM Version 3.8+ meldet (filtert den Microsoft-Store-Platzhalter heraus).
set "PYTHON="
set "VERCHECK=import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)"

py -3 -c "%VERCHECK%" >nul 2>nul && set "PYTHON=py -3"
if not defined PYTHON (
    python -c "%VERCHECK%" >nul 2>nul && set "PYTHON=python"
)
if not defined PYTHON (
    python3 -c "%VERCHECK%" >nul 2>nul && set "PYTHON=python3"
)

if not defined PYTHON (
    echo  [FEHLER] Kein funktionierendes Python 3.8 oder neuer gefunden.
    echo.
    echo  Bitte Python 3.8+ installieren:  https://www.python.org/downloads/
    echo  Beim Installer "Add python.exe to PATH" anhaken, dann diese
    echo  Einrichtung erneut starten ^(bootstrap.cmd^).
    echo.
    echo  Hinweis: Oeffnet sich beim Tippen von "python" der Microsoft Store,
    echo  ist nur ein Platzhalter aktiv - dann Python wie oben installieren.
    echo.
    goto :fail
)
for /f "delims=" %%v in ('!PYTHON! --version 2^>^&1') do set "PYVER=%%v"
echo  Python gefunden: !PYTHON! - !PYVER!

REM --- 2) Virtuelle Umgebung + Abhaengigkeiten -----------------------
set "VENVPY=venv\Scripts\python.exe"
if exist "%VENVPY%" (
    echo  Virtuelle Umgebung venv ist bereits vorhanden.
) else (
    echo  Lege virtuelle Umgebung venv an ...
    !PYTHON! -m venv venv
)
if not exist "%VENVPY%" (
    echo  [Hinweis] venv konnte nicht angelegt werden - nutze System-Python.
    set "VENVPY=!PYTHON!"
)

echo.
echo  Installiere Abhaengigkeiten aus requirements.txt ...
echo  Beim ersten Mal kann das einige Minuten dauern.
echo.
"%VENVPY%" -m pip install --upgrade pip <nul

set "INSTALL_OK="
"%VENVPY%" -m pip install -r requirements.txt <nul && set "INSTALL_OK=1"
if not defined INSTALL_OK (
    echo.
    echo  [Hinweis] Erster Versuch fehlgeschlagen - zweiter Versuch ...
    echo.
    "%VENVPY%" -m pip install -r requirements.txt <nul && set "INSTALL_OK=1"
)
if not defined INSTALL_OK (
    echo.
    echo  [FEHLER] Die Abhaengigkeiten konnten nicht installiert werden.
    echo  Haeufig: keine Internetverbindung oder Firewall/Proxy blockiert pip.
    echo.
    goto :fail
)
echo.
echo  Abhaengigkeiten installiert.

REM --- 3) Konfiguration / Zertifikat / Admin (nicht-interaktiv) -------
echo.
"%VENVPY%" installer_apply.py
if errorlevel 1 (
    echo.
    echo  [FEHLER] Die Einrichtung ^(installer_apply.py^) ist fehlgeschlagen.
    goto :fail
)

REM --- 4) Optional: Windows-Dienst installieren + starten ------------
if "%STK_INSTALL_SERVICE%"=="1" (
    echo.
    echo  ============================================================
    echo   Windows-Dienst installieren ^(Autostart, Hintergrund^)
    echo  ============================================================
    echo.
    "%VENVPY%" win_service.py --startup auto install
    if errorlevel 1 (
        echo.
        echo  [Hinweis] Der Dienst konnte nicht registriert werden ^(siehe oben^).
        echo  Haeufige Ursache: Python aus dem Microsoft Store kann keinen Dienst
        echo  registrieren - dann ein Python von python.org verwenden. Der normale
        echo  Start ^(server-und-konsole.bat^) funktioniert weiterhin.
    ) else (
        "%VENVPY%" win_service.py start
        if errorlevel 1 (
            echo.
            echo  [Hinweis] Dienst registriert, aber Start fehlgeschlagen ^(siehe oben^).
            echo  Letzte Zeilen des Server-Logs zur Diagnose:
            echo.
            "%VENVPY%" -c "import server_runtime as rt; [print('   ' + z) for z in rt.tail_log(25)] or print('   (noch keine Logdatei vorhanden)')"
            echo.
            echo  Spaeter pruefen:  konsole.bat -^> status
        ) else (
            echo.
            echo  Dienst installiert und gestartet.
        )
    )
)

echo.
echo  ============================================================
echo   Einrichtung abgeschlossen.
echo  ============================================================
endlocal
exit /b 0

:fail
echo.
echo  Die Einrichtung wurde mit Fehlern beendet. Bitte die Meldungen oben
echo  pruefen. Nach Behebung kann bootstrap.cmd erneut ausgefuehrt werden.
echo.
pause
endlocal
exit /b 1
