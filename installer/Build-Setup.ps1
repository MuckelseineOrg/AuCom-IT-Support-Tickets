# ============================================================================
#  Build-Setup.ps1 - baut den IT-Support-Tickets Windows-Installer
#  - zaehlt die Version in version.py hoch (Patch/Minor/Major - Auswahl beim
#    Start, Semver: kleinere Stellen werden auf 0 gesetzt) und spiegelt sie
#    in die .iss
#  - erzeugt aus dem Logo ein echtes Programm-Icon (app.ico)
#  - erzeugt das kleine Assistenten-Bild (wizardsmall.bmp)
#  - kompiliert installer\SupportTickets.iss mit Inno Setup (ISCC.exe)
#  Ergebnis:  dist\Support-Tickets-Setup.exe
# ============================================================================
[CmdletBinding()]
param(
    # patch | minor | major | none. Leer => interaktive Abfrage beim Start.
    [ValidateSet('patch', 'minor', 'major', 'none', '')]
    [string]$Bump = '',
    # Subject (CN) des Code-Signing-Zertifikats aus New-SigningCert.ps1.
    [string]$SignSubject = 'AUCOM MCS',
    # Signatur ueberspringen (z.B. Testbuild). Standard: immer signieren.
    [switch]$NoSign
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot  = Split-Path -Parent $InstallerDir
$LogoPng      = Join-Path $ProjectRoot "static\img\IdentityMark_AMC_Light.png"
$IcoPath      = Join-Path $InstallerDir "app.ico"
$WizBmpPath   = Join-Path $InstallerDir "wizardsmall.bmp"
$IssPath      = Join-Path $InstallerDir "SupportTickets.iss"
$VersionPy    = Join-Path $ProjectRoot "version.py"

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

# --- Versionsverwaltung ----------------------------------------------------
# Quelle der Wahrheit ist version.py (__version__). Beim Build wird sie dort
# hochgezaehlt und der Wert in die .iss gespiegelt, damit App und Installer
# immer dieselbe Version tragen.
# UTF-8 ohne BOM schreiben - haelt version.py/.iss sauber (Inhalt ist ASCII).
function Set-FileText {
    param([string]$Path, [string]$Text)
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Get-PyVersion {
    param([string]$Text)
    if ($Text -match '__version__\s*=\s*"(\d+)\.(\d+)\.(\d+)"') {
        return [pscustomobject]@{
            Major = [int]$Matches[1]; Minor = [int]$Matches[2]; Patch = [int]$Matches[3]
        }
    }
    throw "Versionszeile (__version__ = `"X.Y.Z`") nicht in $VersionPy gefunden."
}

function Set-PyVersion {
    param([string]$Text, [string]$NewVersion)
    return ($Text -replace '(__version__\s*=\s*")\d+\.\d+\.\d+(")', "`${1}$NewVersion`${2}")
}

function Get-IssVersion {
    param([string]$Text)
    if ($Text -match '#define\s+MyAppVersion\s+"(\d+)\.(\d+)\.(\d+)"') {
        return [pscustomobject]@{
            Major = [int]$Matches[1]; Minor = [int]$Matches[2]; Patch = [int]$Matches[3]
        }
    }
    throw "Versionszeile (#define MyAppVersion `"X.Y.Z`") nicht in $IssPath gefunden."
}

function Step-Version {
    param([object]$Ver, [string]$Kind)
    $maj = $Ver.Major; $min = $Ver.Minor; $pat = $Ver.Patch
    switch ($Kind) {
        'patch' { $pat++ }
        'minor' { $min++; $pat = 0 }                 # Semver: kleinere Stellen -> 0
        'major' { $maj++; $min = 0; $pat = 0 }
        'none'  { }
    }
    return "$maj.$min.$pat"
}

function Set-IssVersion {
    param([string]$Text, [string]$NewVersion)
    return ($Text -replace '(#define\s+MyAppVersion\s+")\d+\.\d+\.\d+(")', "`${1}$NewVersion`${2}")
}

# --- 1) Programm-Icon (app.ico) aus dem Logo erzeugen ----------------------
function New-IcoFromPng {
    param([string]$SrcPng, [string]$OutIco, [int[]]$Sizes = @(16,24,32,48,64,128,256))

    if (-not (Test-Path $SrcPng)) { throw "Logo nicht gefunden: $SrcPng" }
    $src = [System.Drawing.Image]::FromFile($SrcPng)
    try {
        $pngList = @()
        foreach ($s in $Sizes) {
            $bmp = New-Object System.Drawing.Bitmap($s, $s)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $g.SmoothingMode     = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $g.PixelOffsetMode   = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $g.Clear([System.Drawing.Color]::Transparent)
            $g.DrawImage($src, 0, 0, $s, $s)
            $g.Dispose()
            $ms = New-Object System.IO.MemoryStream
            $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
            $bmp.Dispose()
            $pngList += ,$ms.ToArray()
        }
    } finally { $src.Dispose() }

    $fs = [System.IO.File]::Create($OutIco)
    $bw = New-Object System.IO.BinaryWriter($fs)
    try {
        $bw.Write([uint16]0)               # reserviert
        $bw.Write([uint16]1)               # Typ: Icon
        $bw.Write([uint16]$Sizes.Count)    # Anzahl Bilder
        $offset = 6 + (16 * $Sizes.Count)
        for ($i = 0; $i -lt $Sizes.Count; $i++) {
            $s = $Sizes[$i]; $data = $pngList[$i]
            $dim = if ($s -ge 256) { 0 } else { $s }
            $bw.Write([byte]$dim)          # Breite (0 = 256)
            $bw.Write([byte]$dim)          # Hoehe  (0 = 256)
            $bw.Write([byte]0)             # Farben in Palette
            $bw.Write([byte]0)             # reserviert
            $bw.Write([uint16]1)           # Farbebenen
            $bw.Write([uint16]32)          # Bits pro Pixel
            $bw.Write([uint32]$data.Length)
            $bw.Write([uint32]$offset)
            $offset += $data.Length
        }
        foreach ($data in $pngList) { $bw.Write($data) }
    } finally { $bw.Dispose(); $fs.Dispose() }
}

# --- 2) Kleines Assistenten-Bild (wizardsmall.bmp) -------------------------
function New-WizardSmallBmp {
    param([string]$SrcPng, [string]$OutBmp, [int]$Size = 138)

    $src = [System.Drawing.Image]::FromFile($SrcPng)
    try {
        $bmp = New-Object System.Drawing.Bitmap($Size, $Size)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.SmoothingMode     = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
        $g.PixelOffsetMode   = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $g.Clear([System.Drawing.Color]::White)          # Assistent-Kopf ist weiss
        $pad = [int]($Size * 0.08)
        $g.DrawImage($src, $pad, $pad, $Size - 2*$pad, $Size - 2*$pad)
        $g.Dispose()
        $bmp.Save($OutBmp, [System.Drawing.Imaging.ImageFormat]::Bmp)
        $bmp.Dispose()
    } finally { $src.Dispose() }
}

# --- 3) ISCC.exe (Inno Setup Compiler) finden ------------------------------
# --- Code-Signatur ---------------------------------------------------------
# Findet das Code-Signing-Zertifikat (aus New-SigningCert.ps1) und signiert die
# fertige EXE. Eine einheitliche Signatur erlaubt der IT die einmalige Freigabe
# in WatchGuard - danach werden auch neue Versionen nicht mehr blockiert.
function Find-SigningCert {
    param([string]$Subject)
    Get-ChildItem Cert:\CurrentUser\My, Cert:\LocalMachine\My -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Subject -eq "CN=$Subject" -and $_.HasPrivateKey -and
            ($_.EnhancedKeyUsageList.FriendlyName -contains 'Code Signing') -and
            $_.NotAfter -gt (Get-Date)
        } | Sort-Object NotAfter -Descending | Select-Object -First 1
}

function Invoke-SignFile {
    param([string]$Path, [string]$Subject)
    $cert = Find-SigningCert -Subject $Subject
    if (-not $cert) {
        Write-Host ""
        Write-Host "Kein Code-Signing-Zertifikat 'CN=$Subject' gefunden." -ForegroundColor Red
        Write-Host "Einmalig erzeugen mit:  installer\New-SigningCert.ps1" -ForegroundColor Yellow
        Write-Host "(oder Build mit -NoSign starten, um ohne Signatur zu bauen.)"
        throw "Signatur nicht moeglich - Zertifikat fehlt."
    }
    # RFC3161-Zeitstempel: haelt die Signatur auch nach Ablauf des Zertifikats
    # gueltig. Mehrere Server als Fallback (Netz/Erreichbarkeit).
    #
    # WICHTIG: Bei einem selbst-signierten Zertifikat meldet Set-Authenticode-
    # Signature den Status 'UnknownError' (Windows kennt den Herausgeber nicht) -
    # das ist KEIN Fehler: die Signatur IST eingebettet, das Vertrauen entsteht
    # extern (WatchGuard-Freigabe per Fingerabdruck, optional GPO/TrustedPublisher).
    # Erfolgskriterium ist daher der eingebettete Signer-Fingerabdruck, NICHT der
    # Trust-Status. Wir signieren genau einmal pro TS-Server und pruefen danach,
    # ob ein Zeitstempel haengt - so wird ein erfolgreicher Zeitstempel nie wieder
    # durch eine erneute Signatur verworfen.
    $tsServers = @(
        'http://timestamp.digicert.com',
        'http://timestamp.sectigo.com',
        'http://time.certum.pl'
    )
    foreach ($ts in $tsServers) {
        Set-AuthenticodeSignature -FilePath $Path -Certificate $cert `
            -HashAlgorithm SHA256 -TimestampServer $ts -ErrorAction SilentlyContinue | Out-Null
        $sig = Get-AuthenticodeSignature -FilePath $Path
        if ($sig.SignerCertificate.Thumbprint -eq $cert.Thumbprint -and $sig.TimeStamperCertificate) {
            Write-Host "    signiert (Zeitstempel: $ts)" -ForegroundColor Green
            return
        }
    }
    # Kein TS-Server lieferte einen Zeitstempel - ohne signieren (besser als gar nicht).
    Set-AuthenticodeSignature -FilePath $Path -Certificate $cert -HashAlgorithm SHA256 | Out-Null
    $sig = Get-AuthenticodeSignature -FilePath $Path
    if ($sig.SignerCertificate.Thumbprint -ne $cert.Thumbprint) {
        throw "Signatur fehlgeschlagen - keine Signatur eingebettet."
    }
    Write-Host "    signiert (OHNE Zeitstempel - kein TS-Server erreichbar)" -ForegroundColor Yellow
}

function Find-ISCC {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

# ---------------------------------------------------------------------------
# 0) Version waehlen (nur berechnen - geschrieben wird erst direkt vor ISCC)
# ---------------------------------------------------------------------------
$OrigIss       = Get-Content -Raw -LiteralPath $IssPath
$OrigVersionPy = Get-Content -Raw -LiteralPath $VersionPy
$cur     = Get-PyVersion -Text $OrigVersionPy   # version.py = Quelle der Wahrheit
$curStr  = "$($cur.Major).$($cur.Minor).$($cur.Patch)"

if (-not $Bump) {
    Write-Host ""
    Write-Host "Aktuelle Version: $curStr" -ForegroundColor White
    Write-Host "Wie soll die Version hochgezaehlt werden?"
    Write-Host "  [1] Patch  -> $(Step-Version $cur 'patch')   (kleine Korrektur)"
    Write-Host "  [2] Minor  -> $(Step-Version $cur 'minor')   (Aenderung / neue Funktion)"
    Write-Host "  [3] Major  -> $(Step-Version $cur 'major')   (komplett neue Version)"
    Write-Host "  [4] nicht hochzaehlen -> $curStr"
    $choice = Read-Host "Auswahl [1]"
    switch ($choice) {
        '2'     { $Bump = 'minor' }
        '3'     { $Bump = 'major' }
        '4'     { $Bump = 'none'  }
        default { $Bump = 'patch' }
    }
}
$NewVersion = Step-Version $cur $Bump

# --- Icons erzeugen --------------------------------------------------------
Write-Step "Erzeuge Programm-Icon (app.ico) aus dem Logo ..."
New-IcoFromPng -SrcPng $LogoPng -OutIco $IcoPath
Write-Host "    $IcoPath"

Write-Step "Erzeuge Assistenten-Bild (wizardsmall.bmp) ..."
New-WizardSmallBmp -SrcPng $LogoPng -OutBmp $WizBmpPath
Write-Host "    $WizBmpPath"

# --- Inno Setup finden (vor dem Schreiben der neuen Version) ---------------
Write-Step "Suche Inno Setup Compiler (ISCC.exe) ..."
$iscc = Find-ISCC
if (-not $iscc) {
    Write-Host ""
    Write-Host "Inno Setup wurde nicht gefunden." -ForegroundColor Red
    Write-Host "Bitte installieren:  winget install --id JRSoftware.InnoSetup -e"
    exit 1
}
Write-Host "    $iscc"

# --- Version setzen + kompilieren (bei Fehler Version zuruecksetzen) --------
Write-Step "Version: $curStr -> $NewVersion  ($Bump)"
# version.py ist die Quelle - dort hochzaehlen und den Wert in die .iss spiegeln.
Set-FileText -Path $VersionPy -Text (Set-PyVersion  -Text $OrigVersionPy -NewVersion $NewVersion)
Set-FileText -Path $IssPath   -Text (Set-IssVersion -Text $OrigIss       -NewVersion $NewVersion)

Write-Step "Kompiliere Installer ..."
& $iscc $IssPath
if ($LASTEXITCODE -ne 0) {
    # Damit nach einem Fehlversuch keine Versionsnummer "verspringt": beide zuruecksetzen.
    Set-FileText -Path $VersionPy -Text $OrigVersionPy
    Set-FileText -Path $IssPath   -Text $OrigIss
    Write-Host "ISCC ist mit Fehlercode $LASTEXITCODE beendet worden." -ForegroundColor Red
    Write-Host "Version wurde auf $curStr zurueckgesetzt." -ForegroundColor Yellow
    exit $LASTEXITCODE
}

$out = Join-Path $ProjectRoot "dist\Support-Tickets-Setup.exe"

# --- Installer signieren ---------------------------------------------------
if (-not $NoSign) {
    Write-Step "Signiere Installer ..."
    Invoke-SignFile -Path $out -Subject $SignSubject
} else {
    Write-Host "==> Signatur uebersprungen (-NoSign)." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Fertig! Installer Version $NewVersion erstellt:" -ForegroundColor Green
Write-Host "   $out" -ForegroundColor White
Write-Host "============================================================" -ForegroundColor Green
