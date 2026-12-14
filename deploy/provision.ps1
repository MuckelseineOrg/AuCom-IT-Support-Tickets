<#
Provisioniert die Azure-Ressourcen fuer AuCom IT-Support-Tickets.
Idempotent: vorhandene Ressourcen werden wiederverwendet; nur der
Easy-Auth-Client-Secret wird bei jedem Lauf rotiert (und sofort neu gesetzt).

Voraussetzungen:
  - Azure CLI installiert (https://aka.ms/installazurecliwindows)
  - az login   (Konto im AuCom-Tenant; Contributor auf der Subscription
                und Berechtigung, App-Registrierungen anzulegen)

Aufruf mit Standard-Namen:   .\deploy\provision.ps1
Wiederholter Lauf (Secret-Rotation): zusaetzlich -EntraAppId <App-ID>.
Danach (einmalig): Publish-Profil als GitHub-Secret hinterlegen, siehe
DEPLOY-AZURE.md Abschnitt "Deploy per GitHub Actions".
#>
param(
    [string]$ResourceGroup = "rg-aucom-it-tickets",
    [string]$Plan          = "plan-aucom-it-tickets",
    [string]$AppName       = "aucom-it-tickets",
    [string]$Location      = "westeurope",
    [string]$Runtime       = "PYTHON:3.12",
    [string]$EntraAppName  = "AuCom IT-Support-Tickets",
    # App-ID (Client-ID) der vorhandenen Entra-App-Registrierung. Pflicht,
    # sobald eine App mit $EntraAppName existiert: die Rotation soll nie an
    # einer per Anzeigename geratenen App laufen.
    [string]$EntraAppId    = "",
    # Rollenlisten (UPNs, Komma-getrennt). Nur gesetzt, wenn angegeben -
    # vorhandene App-Settings bleiben sonst unangetastet.
    [string]$AdminUsers    = "",
    [string]$TeamUsers     = ""
)

$ErrorActionPreference = "Stop"

# Secret values that must never appear in an error message.
$script:Secrets = @()

function Hide-Secrets([string]$text) {
    foreach ($s in $script:Secrets) { if ($s) { $text = $text.Replace($s, "***") } }
    return $text
}

function Invoke-Az {
    # az wirft selbst keine PowerShell-Fehler -> ExitCode pruefen und abbrechen.
    # stderr NICHT in den Rueckgabewert mergen: az schreibt Warnungen (z. B.
    # "The output includes credentials...") auf stderr, Nutzdaten auf stdout.
    # Ein 2>&1-Merge wuerde sonst Warnungen in Werte wie $clientSecret ziehen.
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$AzArgs)
    $errFile = New-TemporaryFile
    try {
        $out = az @AzArgs 2>$errFile
        if ($LASTEXITCODE -ne 0) {
            $errText = (Get-Content $errFile -Raw)
            # Arguments and stderr can carry the client secret: mask it.
            throw (Hide-Secrets ("az {0} fehlgeschlagen:`n{1}" -f ($AzArgs -join " "), $errText))
        }
        return $out
    }
    finally {
        Remove-Item $errFile -ErrorAction SilentlyContinue
    }
}

Write-Host "== 1/7 Resource Group '$ResourceGroup' ($Location)"
Invoke-Az group create --name $ResourceGroup --location $Location --output none

Write-Host "== 2/7 App Service Plan '$Plan' (Linux B1)"
Invoke-Az appservice plan create --name $Plan --resource-group $ResourceGroup `
    --location $Location --is-linux --sku B1 --output none

Write-Host "== 3/7 Web App '$AppName' ($Runtime)"
az webapp show --name $AppName --resource-group $ResourceGroup --output none 2>$null
if ($LASTEXITCODE -ne 0) {
    Invoke-Az webapp create --name $AppName --resource-group $ResourceGroup `
        --plan $Plan --runtime $Runtime --output none
}

Write-Host "== 4/7 Konfiguration (Startup, Always On, FTP aus, HTTPS only)"
Invoke-Az webapp config set --name $AppName --resource-group $ResourceGroup `
    --startup-file "startup.sh" --always-on true --ftps-state Disabled --output none
Invoke-Az webapp update --name $AppName --resource-group $ResourceGroup `
    --set httpsOnly=true --output none

Write-Host "== 5/7 App Settings"
Invoke-Az webapp config appsettings set --name $AppName --resource-group $ResourceGroup `
    --settings REQUIRE_LOGIN=true DATA_DIR=/home/data `
    SCM_DO_BUILD_DURING_DEPLOYMENT=true --output none
# Rollen: Identitaet kommt von Easy Auth; ADMIN_USERS/TEAM_USERS bestimmen, wer
# Dashboard bzw. Verwaltung/Backup sieht. Ohne diese Settings hat NIEMAND
# Team-/Adminrechte (fail closed) - beim Erstlauf also mit uebergeben:
#   .\deploy\provision.ps1 -AdminUsers "a.b@aucom.com" -TeamUsers "c.d@aucom.com"
if ($AdminUsers) {
    Invoke-Az webapp config appsettings set --name $AppName `
        --resource-group $ResourceGroup --settings "ADMIN_USERS=$AdminUsers" --output none
}
if ($TeamUsers) {
    Invoke-Az webapp config appsettings set --name $AppName `
        --resource-group $ResourceGroup --settings "TEAM_USERS=$TeamUsers" --output none
}

Write-Host "== 6/7 Entra-App-Registrierung '$EntraAppName'"
$tenantId = (Invoke-Az account show --query tenantId --output tsv | Out-String).Trim()
$redirect = "https://$AppName.azurewebsites.net/.auth/login/aad/callback"
if ($EntraAppId) {
    $appId = (Invoke-Az ad app show --id $EntraAppId --query appId --output tsv | Out-String).Trim()
}
else {
    # The display-name filter also matches name prefixes: compare exactly.
    $found = @((Invoke-Az ad app list --display-name $EntraAppName --output json | Out-String) |
        ConvertFrom-Json | Where-Object { $_.displayName -eq $EntraAppName })
    if ($found.Count -gt 0) {
        throw ("Entra-App '{0}' existiert bereits ({1}). Bitte mit -EntraAppId <App-ID> erneut aufrufen." -f
            $EntraAppName, (($found | ForEach-Object { $_.appId }) -join ", "))
    }
    $appId = (Invoke-Az ad app create --display-name $EntraAppName `
        --sign-in-audience AzureADMyOrg --web-redirect-uris $redirect `
        --enable-id-token-issuance true --query appId --output tsv | Out-String).Trim()
}
# Add the new secret next to the existing ones (--append): a plain reset
# would delete every password and key of the app, other connections included.
# The old Easy-Auth secret is only removed after the new one is in place.
$secretName = "easyauth-" + (Get-Date -Format "yyyyMMddHHmmss")
$clientSecret = (Invoke-Az ad app credential reset --id $appId --append `
    --display-name $secretName --years 2 --query password --output tsv | Out-String).Trim()
$script:Secrets += $clientSecret

Write-Host "== 7/7 Easy Auth (Anmeldung mit Entra ID erzwingen)"
# Neue Web Apps starten auf Auth-configVersion v1; die v2-Befehle unten
# verlangen v2. Nur bei v1 hochstufen - 'upgrade' auf bereits-v2 wirft Fehler.
$authVer = (Invoke-Az webapp auth config-version show --name $AppName `
    --resource-group $ResourceGroup --query configVersion --output tsv | Out-String).Trim()
if ($authVer -eq "v1") {
    Invoke-Az webapp auth config-version upgrade --name $AppName `
        --resource-group $ResourceGroup --output none
}
Invoke-Az webapp auth microsoft update --name $AppName --resource-group $ResourceGroup `
    --client-id $appId --client-secret $clientSecret `
    --issuer "https://login.microsoftonline.com/$tenantId/v2.0" --yes --output none
Invoke-Az webapp auth update --name $AppName --resource-group $ResourceGroup `
    --enabled true --action RedirectToLoginPage `
    --redirect-provider azureActiveDirectory --output none

# Verifikation: Auth muss aktiv sein und auf den Login umleiten.
$auth = (Invoke-Az webapp auth show --name $AppName --resource-group $ResourceGroup `
    --output json | Out-String) | ConvertFrom-Json
$enabled = $auth.properties.platform.enabled
$action = $auth.properties.globalValidation.unauthenticatedClientAction
Write-Host ""
Write-Host ("Auth aktiviert:        {0}" -f $enabled)
Write-Host ("Unangemeldete Nutzer:  {0}" -f $action)
if (-not $enabled) { throw "Easy Auth ist NICHT aktiv - bitte Ausgabe oben pruefen." }
if ($action -ne "RedirectToLoginPage") { throw "Unangemeldete Nutzer werden nicht zum Login umgeleitet (Ist: '$action')." }

# The new secret is active: remove only the earlier Easy-Auth secrets of this app.
$oldKeys = @((Invoke-Az ad app credential list --id $appId --output json | Out-String) |
    ConvertFrom-Json | Where-Object {
        $_.displayName -and $_.displayName.StartsWith("easyauth") -and $_.displayName -ne $secretName
    } | ForEach-Object { $_.keyId })
foreach ($keyId in $oldKeys) {
    Invoke-Az ad app credential delete --id $appId --key-id $keyId --output none
}
Write-Host ("Alte Easy-Auth-Secrets entfernt: {0}" -f $oldKeys.Count)
Write-Host ""
Write-Host "Fertig. App-URL: https://$AppName.azurewebsites.net"
Write-Host "Naechste Schritte: DEPLOY-AZURE.md -> 'Deploy per GitHub Actions'."
Write-Host "Hinweis: Der Easy-Auth-Client-Secret laeuft nach 2 Jahren ab -"
Write-Host "vor Ablauf dieses Skript mit -EntraAppId $appId erneut ausfuehren (rotiert das Secret)."
if (-not $AdminUsers) {
    Write-Host "ACHTUNG: -AdminUsers nicht angegeben. Ohne das App-Setting"
    Write-Host "ADMIN_USERS kann niemand Verwaltung/Backup nutzen."
}
