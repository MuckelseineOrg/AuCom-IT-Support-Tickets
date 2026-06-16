@echo off
REM ====================================================================
REM  Quellstand vor groesseren Aenderungen einfrieren (Doppelklick).
REM  Fragt: kleine Aenderung ODER neue Version?
REM   - Kleine Aenderung : nichts wird eingefroren, direkt im Live-Ordner aendern.
REM   - Neue Version     : aktueller Stand wird nach releases\vX.Y.Z eingefroren.
REM  Die Version zaehlt NICHT dieses Skript hoch, sondern der Installer-Build
REM  (build-installer.bat -> Patch/Minor/Major).
REM
REM  Optional ohne Rueckfrage:  new-release.bat small ^| version
REM ====================================================================
cd /d "%~dp0"
title IT-Support-Tickets - Version / Release

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\New-Release.ps1" %*

echo.
pause
