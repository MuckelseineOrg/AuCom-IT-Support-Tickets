# ============================================================================
#  New-Release.ps1 - friert den aktuellen Quellstand vor groesseren Aenderungen
#  ein, damit die alte Version nicht ueberschrieben wird.
#
#  Fragt beim Start:
#    [1] Kleine Aenderung : nichts wird eingefroren - direkt im Live-Ordner
#                           aendern. (Der Build zaehlt spaeter den Patch hoch.)
#    [2] Neue Version     : der AKTUELLE Quellstand wird unveraenderlich nach
#                           releases\vX.Y.Z\ kopiert (Snapshot).
#
#  WICHTIG: Dieses Skript zaehlt die Version NICHT hoch - das macht allein der
#  Installer-Build (build-installer.bat -> Patch/Minor/Major). Hier wird nur
#  archiviert. Quelle der Versionsnummer bleibt version.py (__version__).
# ============================================================================
[CmdletBinding()]
param(
    # small | version. Leer => interaktive Abfrage beim Start.
    [ValidateSet('small', 'version', '')]
    [string]$Kind = ''
)

$ErrorActionPreference = "Stop"

$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot  = Split-Path -Parent $InstallerDir
$VersionPy    = Join-Path $ProjectRoot "version.py"
$ReleasesDir  = Join-Path $ProjectRoot "releases"

# UTF-8 ohne BOM schreiben - haelt die Info-Datei sauber (Inhalt ist ASCII).
function Set-FileText {
    param([string]$Path, [string]$Text)
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Get-PyVersion {
    param([string]$Text)
    if ($Text -match '__version__\s*=\s*"(\d+\.\d+\.\d+)"') { return $Matches[1] }
    throw "Versionszeile (__version__ = `"X.Y.Z`") nicht in $VersionPy gefunden."
}

# --- aktuelle Version lesen (nur fuer den Ordnernamen) ---------------------
$curStr = Get-PyVersion -Text (Get-Content -Raw -LiteralPath $VersionPy)

# --- Abfrage ---------------------------------------------------------------
if (-not $Kind) {
    Write-Host ""
    Write-Host "Aktuelle Version: $curStr" -ForegroundColor White
    Write-Host "Was steht an?"
    Write-Host "  [1] Kleine Aenderung -> kein Snapshot, direkt im Live-Ordner aendern"
    Write-Host "  [2] Neue Version     -> aktuellen Stand nach releases\v$curStr einfrieren"
    Write-Host "  [3] Abbrechen"
    $choice = Read-Host "Auswahl [1]"
    switch ($choice) {
        '2'     { $Kind = 'version' }
        '3'     { Write-Host "Abgebrochen." -ForegroundColor Yellow; exit 0 }
        default { $Kind = 'small' }
    }
}

# --- Fall A: kleine Aenderung - nichts einfrieren --------------------------
if ($Kind -eq 'small') {
    Write-Host ""
    Write-Host "Kleine Aenderung: es wird nichts eingefroren." -ForegroundColor Green
    Write-Host "Direkt im Live-Ordner aendern. Beim Installer-Build [1] Patch waehlen." -ForegroundColor White
    exit 0
}

# --- Fall B: neue Version - aktuellen Stand einfrieren ---------------------
$SnapDir = Join-Path $ReleasesDir "v$curStr"
if (Test-Path $SnapDir) {
    Write-Host ""
    Write-Host "Snapshot existiert bereits: $SnapDir" -ForegroundColor Red
    Write-Host "Version $curStr wurde schon eingefroren - es wird nichts ueberschrieben." -ForegroundColor Yellow
    Write-Host "Bitte den bestehenden Snapshot pruefen/umbenennen und erneut starten." -ForegroundColor Yellow
    exit 1
}
New-Item -ItemType Directory -Path $SnapDir -Force | Out-Null

Write-Host ""
Write-Host "==> Friere aktuellen Stand ein -> releases\v$curStr ..." -ForegroundColor Cyan

# robocopy kopiert den gesamten Quellstand, spart aber Laufzeit-/Build-/Geheim-
# Daten aus: releases (sonst Selbst-Rekursion), data (Tickets/User-Hashes),
# certs (TLS-Schluessel), dist (Build-Ergebnis), Caches und config.ini (Secrets).
$exDirs  = @('releases', 'data', '__pycache__', 'certs', 'dist', '.git', '.venv', 'venv')
$exFiles = @('*.bak*', '*.tmp', 'config.ini')
$rcArgs  = @($ProjectRoot, $SnapDir, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1', '/XD') `
           + $exDirs + @('/XF') + $exFiles
& robocopy @rcArgs | Out-Null
if ($LASTEXITCODE -ge 8) {
    Write-Host "robocopy meldete Fehlercode $LASTEXITCODE - Snapshot unvollstaendig." -ForegroundColor Red
    exit $LASTEXITCODE
}
$global:LASTEXITCODE = 0   # robocopy 1..7 = Erfolg (Dateien kopiert/uebersprungen)

# kleine Info-Datei in den Snapshot
$stamp  = (Get-Date).ToString('yyyy-MM-dd HH:mm')
$readme = @"
Eingefrorener Quellstand der Version $curStr
Erstellt: $stamp

Dieser Ordner ist ein Snapshot und darf NICHT mehr veraendert werden.
Aktive Weiterentwicklung passiert im Live-Ordner darueber.
Nicht enthalten: data\, certs\, config.ini, dist\ (Laufzeit-/Geheim-Daten).
"@
Set-FileText -Path (Join-Path $SnapDir "SNAPSHOT.txt") -Text $readme

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Snapshot v$curStr eingefroren:" -ForegroundColor Green
Write-Host "   $SnapDir" -ForegroundColor White
Write-Host "============================================================" -ForegroundColor Green
Write-Host ""
Write-Host "Jetzt die groesseren Aenderungen im Live-Ordner umsetzen." -ForegroundColor White
Write-Host "Beim Installer-Build dann [2] Minor bzw. [3] Major waehlen -" -ForegroundColor White
Write-Host "der Build allein zaehlt die Version hoch." -ForegroundColor White
