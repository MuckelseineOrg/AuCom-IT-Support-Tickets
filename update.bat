@echo off
setlocal
title IT-Support-Tickets - Update auf installierte Version

REM --- Adminrechte erzwingen (Dienst stoppen/starten + Schreiben in ProgramData) ---
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Starte mit Administratorrechten neu...
    powershell -NoProfile -Command "Start-Process -Verb RunAs -FilePath '%~f0'"
    exit /b
)

set "SRC=%~dp0"
set "DST=C:\ProgramData\IT-Support-Tickets"

if not exist "%DST%\server.py" (
    echo FEHLER: Installation unter "%DST%" nicht gefunden.
    pause
    exit /b 1
)

echo ============================================================
echo  Quelle: %SRC%
echo  Ziel  : %DST%
echo ============================================================
echo.

echo [1/3] Dienst stoppen...
sc stop SupportTickets >nul 2>&1
timeout /t 3 /nobreak >nul

echo [2/3] Dateien kopieren (Daten/Zertifikat/Config bleiben erhalten)...
robocopy "%SRC%." "%DST%" /E ^
  /XD data certs venv __pycache__ installer installer_build dist releases .git .vs .idea .pytest_cache ^
  /XF config.ini *.pem *.pyc build-installer.bat new-release.bat update.bat .env
set "RC=%errorlevel%"
if %RC% GEQ 8 (
    echo FEHLER: robocopy meldete Code %RC%. Update abgebrochen.
    sc start SupportTickets >nul 2>&1
    pause
    exit /b %RC%
)

echo [3/3] Dienst starten...
sc start SupportTickets >nul 2>&1
timeout /t 2 /nobreak >nul
sc query SupportTickets | findstr /i "STATE"

echo.
echo Update abgeschlossen.
pause
endlocal
