# ============================================================================
#  New-SigningCert.ps1 - erzeugt EINMALIG das Code-Signing-Zertifikat, mit dem
#  der Installer (und kuenftige Versionen) signiert werden.
#
#  Zweck: WatchGuard Endpoint Security blockiert unbekannte, unsignierte EXEs
#  (Advanced Protection / Lock-Modus). Ist alles mit DEMSELBEN Zertifikat
#  signiert, genuegt eine einmalige Freigabe des Zertifikats in der WatchGuard-
#  Konsole - danach laufen auch alle neuen Versionen ohne Block.
#
#  Ergebnis:
#    - Zertifikat im Speicher  Cert:\CurrentUser\My  (zum Signieren)
#    - installer\signing\AucomCodeSigning.cer   (oeffentlich - fuer IT/WatchGuard/GPO)
#    - installer\signing\AucomCodeSigning.pfx   (mit privatem Schluessel - Backup,
#                                                 NICHT verteilen!)
#
#  Liegt unter installer\ und wird daher NICHT in den Installer gepackt
#  (die .iss schliesst den Ordner "installer" aus).
# ============================================================================
[CmdletBinding()]
param(
    [string]$Subject  = 'AUCOM MCS',
    [int]   $Years    = 10,
    # PFX-Passwort fuer das Backup-Export. Leer => zufaellig erzeugt und in
    # signing\PFX-PASSWORT.txt abgelegt (nur lokal, nicht im Installer).
    [string]$PfxPassword = ''
)

$ErrorActionPreference = 'Stop'
$SigningDir = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'signing'
New-Item -ItemType Directory -Force -Path $SigningDir | Out-Null

$CerPath = Join-Path $SigningDir 'AucomCodeSigning.cer'
$PfxPath = Join-Path $SigningDir 'AucomCodeSigning.pfx'
$PwPath  = Join-Path $SigningDir 'PFX-PASSWORT.txt'

# --- Bereits vorhandenes Zertifikat? ---------------------------------------
$existing = Get-ChildItem Cert:\CurrentUser\My |
    Where-Object { $_.Subject -eq "CN=$Subject" -and $_.HasPrivateKey -and
                   ($_.EnhancedKeyUsageList.FriendlyName -contains 'Code Signing') } |
    Sort-Object NotAfter -Descending | Select-Object -First 1

if ($existing) {
    Write-Host "Es existiert bereits ein Code-Signing-Zertifikat:" -ForegroundColor Yellow
    Write-Host "  Subject:    $($existing.Subject)"
    Write-Host "  Thumbprint: $($existing.Thumbprint)"
    Write-Host "  Gueltig bis: $($existing.NotAfter)"
    Write-Host "  -> Build-Setup.ps1 verwendet dieses automatisch." -ForegroundColor Green
    return
}

# --- Neues selbst-signiertes Code-Signing-Zertifikat -----------------------
Write-Host "Erzeuge Code-Signing-Zertifikat 'CN=$Subject' ($Years Jahre) ..." -ForegroundColor Cyan
$cert = New-SelfSignedCertificate `
    -Type CodeSigningCert `
    -Subject "CN=$Subject" `
    -KeyUsage DigitalSignature `
    -KeyAlgorithm RSA -KeyLength 3072 `
    -CertStoreLocation Cert:\CurrentUser\My `
    -NotAfter (Get-Date).AddYears($Years) `
    -FriendlyName "AUCOM Code Signing"

Write-Host "  Thumbprint: $($cert.Thumbprint)"

# --- Oeffentlichen Teil exportieren (fuer WatchGuard-Freigabe / GPO) --------
Export-Certificate -Cert $cert -FilePath $CerPath -Force | Out-Null
Write-Host "  Oeffentliches Zertifikat: $CerPath" -ForegroundColor Green

# --- PFX-Backup (privater Schluessel) - NICHT verteilen --------------------
if (-not $PfxPassword) {
    $PfxPassword = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
    Set-Content -Path $PwPath -Value $PfxPassword -Encoding UTF8
    Write-Host "  PFX-Passwort zufaellig erzeugt und abgelegt: $PwPath" -ForegroundColor Yellow
}
$sec = ConvertTo-SecureString -String $PfxPassword -Force -AsPlainText
Export-PfxCertificate -Cert $cert -FilePath $PfxPath -Password $sec | Out-Null
Write-Host "  PFX-Backup: $PfxPath" -ForegroundColor Green

Write-Host ""
Write-Host "Fertig. Naechste Schritte:" -ForegroundColor Cyan
Write-Host "  1. Installer bauen (signiert automatisch):  build-installer.bat"
Write-Host "  2. IT: $CerPath in WatchGuard freigeben"
Write-Host "     (Authorized software -> nach Zertifikat) und optional per GPO/Intune"
Write-Host "     in 'Vertrauenswuerdige Herausgeber' verteilen."
