@echo off
REM ====================================================================
REM  Baut den IT-Support-Tickets Windows-Installer (Doppelklick).
REM  Fragt beim Start, wie die Version hochgezaehlt werden soll
REM  (Patch / Minor / Major / nicht hochzaehlen).
REM  Ergebnis:  dist\Support-Tickets-Setup.exe
REM  Voraussetzung: Inno Setup 6 (einmalig:  winget install JRSoftware.InnoSetup)
REM
REM  Optional ohne Rueckfrage:  build-installer.bat patch ^| minor ^| major ^| none
REM ====================================================================
cd /d "%~dp0"
title IT-Support-Tickets - Installer bauen

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\Build-Setup.ps1" %*

echo.
pause
