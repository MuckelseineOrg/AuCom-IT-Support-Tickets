# Azure-Hosting Implementation Plan (App Service + SQLite + Entra Easy Auth)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die IT-Support-Tickets-App laeuft produktiv im AuCom-Azure-Tenant auf App Service (Linux B1) mit Entra-ID-Easy-Auth, SQLite-Datenhaltung, Admin-Backup-Download und GitHub-Actions-Deploy.

**Architecture:** Browser -> App Service Edge (TLS) -> Easy Auth (Entra, Single Tenant) -> gunicorn (1 Worker) -> Flask `dev:app` -> SQLite `/home/data/app.db`. Der Branch `sqlite-storage` (fertige SQLAlchemy-Umstellung) wird nach `Azure-implementation` gemerged; darauf kommen Backup-Endpoint, CI/CD-Workflow und ein idempotentes az-CLI-Provisionsskript.

**Tech Stack:** Python 3.12 (Azure) / 3.14 (lokal), Flask 3.0, SQLAlchemy 2.0 (Core), pytest (nur dev), GitHub Actions, Azure CLI (PowerShell-5.1-kompatibles Skript).

**Spec:** `docs/superpowers/specs/2026-07-02-azure-hosting-design.md`

## Global Constraints

- Arbeitsverzeichnis: `C:\Users\MoritzFleuter\Documents\GitHub\AuCom-IT-Support-Tickets`, Branch **`Azure-implementation`**. Alle Pfade unten sind relativ dazu.
- Keine neuen **Runtime**-Abhaengigkeiten ausser `requirements.txt` (Flask, python-dotenv, SQLAlchemy). Der Backup-Code nutzt nur stdlib `sqlite3`.
- UI-Texte und Doku: Deutsch (Umlaute in HTML/Markdown erlaubt). Python-Kommentare: Stil der jeweiligen Datei beibehalten; in Strings, die in Logs/Konsolen landen, ASCII-sicher schreiben (`ae/oe/ue`).
- Ziel-Version **0.6.0** (`version.py` + `CHANGELOG.md`, Keep-a-Changelog-Format wie im Bestand).
- Tests laufen mit `python -m pytest -q` aus dem Repo-Stamm; nach jedem Task muessen alle Tests gruen sein.
- `deploy/provision.ps1` muss **Windows PowerShell 5.1**-kompatibel sein: keine `&&`-Ketten, keine Ternary-Operatoren, keine `?.`-Syntax.
- Azure-Namen (Default-Parameter des Skripts): Resource Group `rg-aucom-it-tickets`, Plan `plan-aucom-it-tickets`, Web App `aucom-it-tickets`, Region `westeurope`, Runtime `PYTHON:3.12`.
- Lokal ist **kein** `az` CLI installiert: Azure-seitige Schritte werden als Skript+Doku geliefert, nicht ausgefuehrt. Lokale Verifikation von PS-Skripten via PowerShell-Parser.
- Commits: deutsche, kurze Messages im Repo-Stil; jede Commit-Message endet mit der Zeile `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: `sqlite-storage` nach `Azure-implementation` mergen

**Files:**
- Modify (durch Merge): `dev.py`, `manage_users.py`, `requirements.txt`, `config.example.ini`, `README.md`, `DEPLOY-AZURE.md`, `CHANGELOG.md`, `version.py`, `templates/dashboard.html`, `templates/gast_ticket.html`
- Create (durch Merge): `db.py`

**Interfaces:**
- Produces: Modul `db` mit `engine()`, `init_db()`, `get_tickets()/save_tickets()`, `get_users()/save_users()`, `get_audit()/append_audit(entry, max_entries)`, `get_guest()/save_guest(data)`, `next_ticket_nr()` — spaetere Tasks bauen darauf. `dev.py` exportiert die Flask-App als `dev:app` (unveraendert).

- [ ] **Step 1: Merge ausfuehren**

```powershell
git -C "C:\Users\MoritzFleuter\Documents\GitHub\AuCom-IT-Support-Tickets" merge sqlite-storage --no-edit
```

Erwartet: Merge-Commit ohne Konflikte (der Spec-Commit auf `Azure-implementation` beruehrt nur `docs/`; `sqlite-storage` baut direkt auf `17a9e42` = dem vorherigen Branch-Tip auf).

- [ ] **Step 2: Abhaengigkeiten installieren**

```powershell
python -m pip install -r requirements.txt
```

Erwartet: `Successfully installed ... SQLAlchemy-2.0.36 ...` (oder "already satisfied").
**Contingency (nur falls SQLAlchemy 2.0.36 auf Python 3.14 nicht installierbar ist):** Pin in `requirements.txt` auf `SQLAlchemy==2.0.43` anheben (laeuft auch auf 3.12/Azure), erneut installieren, Aenderung mit eigener Commit-Message `SQLAlchemy-Pin fuer Python 3.14 angehoben` committen.

- [ ] **Step 3: Kompilier- und Import-Smoke-Check**

```powershell
python -m py_compile dev.py db.py config.py io_utils.py manage_users.py user_management.py version.py
$env:DATA_DIR = "$env:TEMP\tickets-merge-smoke"
python -c "import dev; print('OK', dev.APP_VERSION)"
Remove-Item -Recurse -Force "$env:TEMP\tickets-merge-smoke"
Remove-Item Env:\DATA_DIR
```

Erwartet: `OK 0.5.1` (Version wird erst in Task 8 auf 0.6.0 gehoben).

- [ ] **Step 4: Kein weiterer Commit noetig** — der Merge-Commit aus Step 1 ist das Ergebnis dieses Tasks (plus ggf. der Pin-Commit aus Step 2).

---

### Task 2: pytest-Grundlage (`requirements-dev.txt`, `tests/conftest.py`)

**Files:**
- Create: `requirements-dev.txt`
- Create: `tests/conftest.py`

**Interfaces:**
- Produces: pytest-Fixture `client` (Flask-Test-Client). Die Umgebung ist Dev-Modus: `REQUIRE_LOGIN` aus -> `user_is_admin()` liefert `True`, `current_user()` liefert `'lokal'` — Admin-Endpoints sind ohne Session testbar. `DATA_DIR` zeigt auf ein Wegwerf-Verzeichnis, das VOR dem `import dev` gesetzt wird (der Import legt die DB an).
- Consumes: `dev.app` aus Task 1.

- [ ] **Step 1: `requirements-dev.txt` anlegen**

```text
# Nur fuer Entwicklung/CI (Tests). Runtime-Abhaengigkeiten: requirements.txt.
pytest>=8
```

- [ ] **Step 2: `tests/conftest.py` anlegen**

```python
"""Test-Fixtures.

DATA_DIR wird auf ein Wegwerf-Verzeichnis gesetzt, BEVOR dev importiert wird
(der Modul-Import von dev ruft db.init_db() auf und legt dort die SQLite-DB
an). REQUIRE_LOGIN bleibt aus -> Dev-Modus: user_is_admin() ist True, alle
Endpoints sind ohne Login-Session testbar.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="tickets-test-")
os.environ.pop("REQUIRE_LOGIN", None)
os.environ.pop("DATABASE_URL", None)

import dev  # noqa: E402  # Import erst NACH dem Setzen von DATA_DIR


@pytest.fixture()
def client():
    dev.app.config["TESTING"] = True
    with dev.app.test_client() as c:
        yield c
```

- [ ] **Step 3: Installieren und Leerlauf pruefen**

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Erwartet: pytest laeuft, meldet `no tests ran` (Exit-Code 5 ist hier OK — es gibt noch keine Tests).

- [ ] **Step 4: Commit**

```powershell
git add requirements-dev.txt tests/conftest.py
git commit -m "Test-Grundlage: pytest + Fixture (Wegwerf-DATA_DIR, Dev-Modus)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: `db.backup_sqlite_to()` — konsistenter SQLite-Snapshot (TDD)

**Files:**
- Modify: `db.py` (Import oben ergaenzen + neue Funktion am Dateiende)
- Test: `tests/test_backup.py` (neu)

**Interfaces:**
- Produces: `db.backup_sqlite_to(target)` — schreibt einen konsistenten Snapshot nach `target` (Pfad); wirft `RuntimeError`, wenn die Engine nicht SQLite ist. Task 4 ruft genau diese Funktion.
- Consumes: `db.engine()` (Task 1), `dev.add_ticket(user, message)` (Bestand) zum Befuellen der DB im Test.

- [ ] **Step 1: Failing Test schreiben** — `tests/test_backup.py` anlegen:

```python
"""Tests fuer den Backup-Snapshot (db.backup_sqlite_to) und /api/backup."""
import json
import sqlite3

import pytest

import db
import dev


def test_backup_sqlite_to_creates_consistent_snapshot(tmp_path):
    ticket = dev.add_ticket("Tester", "Backup-Testticket")
    target = tmp_path / "snap.db"

    db.backup_sqlite_to(target)

    con = sqlite3.connect(str(target))
    try:
        rows = con.execute("SELECT data FROM tickets").fetchall()
    finally:
        con.close()
    ids = {json.loads(r[0])["id"] for r in rows}
    assert ticket["id"] in ids


def test_backup_sqlite_to_rejects_non_sqlite(monkeypatch, tmp_path):
    class _FakeUrl:
        @staticmethod
        def get_backend_name():
            return "postgresql"

    class _FakeEngine:
        url = _FakeUrl()

    monkeypatch.setattr(db, "engine", lambda: _FakeEngine())
    with pytest.raises(RuntimeError):
        db.backup_sqlite_to(tmp_path / "snap.db")
```

- [ ] **Step 2: Test laufen lassen — muss fehlschlagen**

```powershell
python -m pytest tests/test_backup.py -q
```

Erwartet: 2 FAILED mit `AttributeError: module 'db' has no attribute 'backup_sqlite_to'`.

- [ ] **Step 3: Implementieren** — in `db.py` oben bei den stdlib-Imports `import sqlite3` ergaenzen (alphabetisch: nach `import os`), und ans Dateiende anhaengen:

```python
# ---------------------------------------------------------------------------
# Backup (SQLite-Snapshot fuer den Admin-Download)
# ---------------------------------------------------------------------------

def backup_sqlite_to(target):
    """Schreibt einen konsistenten Snapshot der SQLite-Datenbank nach `target`
    (SQLite-Online-Backup-API statt Datei-Kopie - keine Torn Reads, auch wenn
    parallel geschrieben wird). Wirft RuntimeError, wenn die App nicht auf
    SQLite laeuft (DATABASE_URL zeigt auf eine verwaltete DB; Backups macht
    dort der Datenbankdienst selbst)."""
    eng = engine()
    if eng.url.get_backend_name() != "sqlite":
        raise RuntimeError("Backup-Download gibt es nur bei SQLite-Datenhaltung")
    dest = sqlite3.connect(str(target))
    try:
        raw = eng.raw_connection()
        try:
            # .driver_connection = das rohe sqlite3.Connection hinter dem Pool
            raw.driver_connection.backup(dest)
        finally:
            raw.close()
    finally:
        dest.close()
```

- [ ] **Step 4: Tests laufen lassen — muessen bestehen**

```powershell
python -m pytest tests/test_backup.py -q
```

Erwartet: `2 passed`.

- [ ] **Step 5: Commit**

```powershell
git add db.py tests/test_backup.py
git commit -m "db.backup_sqlite_to(): konsistenter SQLite-Snapshot (Backup-API)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: `GET /api/backup` — Admin-Download (TDD)

**Files:**
- Modify: `dev.py` (Imports + neue Route direkt nach der Route `get_audit` / `@app.route('/api/audit')`)
- Test: `tests/test_backup.py` (erweitern)

**Interfaces:**
- Consumes: `db.backup_sqlite_to(target)` (Task 3), Decorator `admin_required`, Helfer `audit(action, details)` (beides Bestand in `dev.py`).
- Produces: `GET /api/backup` -> 200 mit SQLite-Datei als Attachment `tickets-backup-<YYYYMMDD-HHMM>.db`; 400 + `{"error": ...}` bei Nicht-SQLite. Task 5 verlinkt diese URL.

- [ ] **Step 1: Failing Tests ergaenzen** — an `tests/test_backup.py` anhaengen:

```python
def test_api_backup_downloads_sqlite_snapshot(client):
    dev.add_ticket("Tester", "API-Backup-Ticket")

    resp = client.get("/api/backup")

    assert resp.status_code == 200
    assert resp.data[:16] == b"SQLite format 3\x00"
    dispo = resp.headers.get("Content-Disposition", "")
    assert "tickets-backup-" in dispo
    assert ".db" in dispo


def test_api_backup_rejects_non_sqlite(client, monkeypatch):
    def _boom(_target):
        raise RuntimeError("Backup-Download gibt es nur bei SQLite-Datenhaltung")

    monkeypatch.setattr(dev.db, "backup_sqlite_to", _boom)

    resp = client.get("/api/backup")

    assert resp.status_code == 400
    assert "SQLite" in resp.get_json()["error"]
```

- [ ] **Step 2: Tests laufen lassen — die zwei neuen muessen fehlschlagen**

```powershell
python -m pytest tests/test_backup.py -q
```

Erwartet: 2 passed (Task 3), 2 failed mit 404 statt 200/400 (Route existiert noch nicht).

- [ ] **Step 3: Route implementieren** — in `dev.py`:

(a) Imports ergaenzen: in der `from flask import (...)`-Liste `send_file` aufnehmen; bei den stdlib-Imports `import io` und `import tempfile` ergaenzen (alphabetisch einsortieren).

(b) Direkt NACH der bestehenden Funktion `get_audit()` (Route `/api/audit`) einfuegen:

```python
@app.route('/api/backup')
@admin_required
def api_backup():
    """Konsistenter Snapshot der SQLite-DB als Download (nur Admins).
    Der Snapshot wird in eine Temp-Datei geschrieben, komplett in den Speicher
    geladen und die Temp-Datei sofort geloescht - die DB ist klein (internes
    Ticket-Tool), so bleibt kein Temp-Muell liegen und send_file braucht
    keinen Aufraeum-Hook."""
    fd, tmp_name = tempfile.mkstemp(prefix="tickets-backup.", suffix=".db")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        try:
            db.backup_sqlite_to(tmp)
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 400
        payload = io.BytesIO(tmp.read_bytes())
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    audit("Backup", "Datenbank-Backup heruntergeladen")
    return send_file(payload, as_attachment=True,
                     download_name=f"tickets-backup-{stamp}.db",
                     mimetype="application/vnd.sqlite3")
```

- [ ] **Step 4: Tests laufen lassen — alle muessen bestehen**

```powershell
python -m pytest -q
```

Erwartet: `4 passed`.

- [ ] **Step 5: Commit**

```powershell
git add dev.py tests/test_backup.py
git commit -m "GET /api/backup: DB-Snapshot als Admin-Download (mit Audit-Eintrag)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: Backup-Panel in der Benutzerverwaltung

**Files:**
- Modify: `templates/benutzer.html` (neues Panel im `{% if is_admin %}`-Block)
- Test: `tests/test_backup.py` (erweitern)

**Interfaces:**
- Consumes: `GET /api/backup` (Task 4); CSS-Klassen `panel`/`btn` (Bestand in `benutzer.html`).

- [ ] **Step 1: Failing Test ergaenzen** — an `tests/test_backup.py` anhaengen:

```python
def test_benutzer_page_has_backup_button(client):
    resp = client.get("/benutzer")

    assert resp.status_code == 200
    assert "Backup herunterladen" in resp.get_data(as_text=True)
```

- [ ] **Step 2: Test laufen lassen — muss fehlschlagen**

```powershell
python -m pytest tests/test_backup.py::test_benutzer_page_has_backup_button -q
```

Erwartet: 1 failed (Text nicht in der Seite).

- [ ] **Step 3: Panel einfuegen** — in `templates/benutzer.html` direkt nach dem Gastzugang-Panel (das `</div>` nach dem Button `Gastzugang deaktivieren`) und VOR dem `{% endif %}` einfuegen:

```html
        <div class="panel">
            <h2>Datensicherung</h2>
            <p style="color: var(--aucom-grey); font-size: 13px; margin-bottom: 14px;">
                Lädt einen konsistenten Schnappschuss der Datenbank (Tickets,
                Benutzer, Protokoll, Gast-Konfiguration) als Datei herunter.
                Regelmäßig ausführen und die Datei sicher ablegen – der
                App-Service-Plan enthält keine automatische Sicherung.
                Jeder Download wird im Protokoll vermerkt.
            </p>
            <a class="btn" style="display: inline-block; text-decoration: none;"
               href="/api/backup" download>Backup herunterladen</a>
        </div>
```

- [ ] **Step 4: Tests laufen lassen — alle muessen bestehen**

```powershell
python -m pytest -q
```

Erwartet: `5 passed`.

- [ ] **Step 5: Commit**

```powershell
git add templates/benutzer.html tests/test_backup.py
git commit -m "Benutzerverwaltung: Panel Datensicherung mit Backup-Download

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: GitHub-Actions-Workflow (Zip-Deploy auf App Service)

**Files:**
- Create: `.github/workflows/deploy-azure.yml`

**Interfaces:**
- Consumes: Repo-Secret `AZURE_WEBAPP_PUBLISH_PROFILE` (wird vom Nutzer/Admin nach der Provisionierung hinterlegt — Kommando steht im Workflow-Kommentar und in `DEPLOY-AZURE.md`, Task 8).
- Produces: Automatisches Deploy bei Push auf `Azure-implementation` + manueller Trigger.

- [ ] **Step 1: Workflow-Datei anlegen** — `.github/workflows/deploy-azure.yml`:

```yaml
# Deployt die WSGI-App auf Azure App Service (Zip-Deploy). Den pip-Build macht
# App Service selbst (Oryx, siehe .deployment / SCM_DO_BUILD_DURING_DEPLOYMENT).
#
# Einmalige Voraussetzung: Publish-Profil des Web Apps als Repo-Secret
# AZURE_WEBAPP_PUBLISH_PROFILE hinterlegen. XML holen mit:
#   az webapp deployment list-publishing-profiles `
#     -g rg-aucom-it-tickets -n aucom-it-tickets --xml
name: Deploy Azure App Service

on:
  push:
    branches: [Azure-implementation]  # nach Produktivgang auf main umstellen
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: deploy-azure
  cancel-in-progress: false

env:
  AZURE_WEBAPP_NAME: aucom-it-tickets

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"  # wie die App-Service-Runtime

      - name: Tests
        run: |
          python -m pip install -r requirements.txt -r requirements-dev.txt
          python -m pytest -q

      - name: Deploy
        uses: azure/webapps-deploy@v3
        with:
          app-name: ${{ env.AZURE_WEBAPP_NAME }}
          publish-profile: ${{ secrets.AZURE_WEBAPP_PUBLISH_PROFILE }}
          package: .
```

- [ ] **Step 2: YAML-Syntax pruefen** (pyyaml nur ad hoc, nicht in requirements-dev):

```powershell
python -m pip install pyyaml
python -c "import yaml; yaml.safe_load(open('.github/workflows/deploy-azure.yml', encoding='utf-8')); print('YAML OK')"
```

Erwartet: `YAML OK`.

- [ ] **Step 3: Commit**

```powershell
git add .github/workflows/deploy-azure.yml
git commit -m "CI/CD: GitHub-Actions-Deploy auf Azure App Service (Tests + Zip-Deploy)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 7: Provisionsskript `deploy/provision.ps1` (az CLI, idempotent)

**Files:**
- Create: `deploy/provision.ps1`

**Interfaces:**
- Consumes: Azure CLI (`az login` im AuCom-Tenant; Rechte: Contributor auf der Subscription + App-Registrierungen anlegen).
- Produces: Resource Group, Plan (B1), Web App (Python 3.12), App Settings, Startup Command, HTTPS Only, Entra-App-Registrierung + Easy Auth. Web-App-Name usw. sind Parameter mit den Spec-Defaults.

- [ ] **Step 1: Skript anlegen** — `deploy/provision.ps1` (PowerShell-5.1-kompatibel):

```powershell
<#
Provisioniert die Azure-Ressourcen fuer AuCom IT-Support-Tickets.
Idempotent: vorhandene Ressourcen werden wiederverwendet; nur der
Easy-Auth-Client-Secret wird bei jedem Lauf rotiert (und sofort neu gesetzt).

Voraussetzungen:
  - Azure CLI installiert (https://aka.ms/installazurecliwindows)
  - az login   (Konto im AuCom-Tenant; Contributor auf der Subscription
                und Berechtigung, App-Registrierungen anzulegen)

Aufruf mit Standard-Namen:   .\deploy\provision.ps1
Danach (einmalig): Publish-Profil als GitHub-Secret hinterlegen, siehe
DEPLOY-AZURE.md Abschnitt "Deploy per GitHub Actions".
#>
param(
    [string]$ResourceGroup = "rg-aucom-it-tickets",
    [string]$Plan          = "plan-aucom-it-tickets",
    [string]$AppName       = "aucom-it-tickets",
    [string]$Location      = "westeurope",
    [string]$Runtime       = "PYTHON:3.12",
    [string]$EntraAppName  = "AuCom IT-Support-Tickets"
)

$ErrorActionPreference = "Stop"

function Invoke-Az {
    # az wirft selbst keine PowerShell-Fehler -> ExitCode pruefen und abbrechen.
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$AzArgs)
    $out = az @AzArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ("az {0} fehlgeschlagen:`n{1}" -f ($AzArgs -join " "), ($out | Out-String))
    }
    return $out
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
$settingsJson = Invoke-Az webapp config appsettings list --name $AppName `
    --resource-group $ResourceGroup --output json
$settings = $settingsJson | ConvertFrom-Json
$hasSecret = $false
foreach ($s in $settings) { if ($s.name -eq "SECRET_KEY") { $hasSecret = $true } }
if (-not $hasSecret) {
    # SECRET_KEY nur beim ERSTEN Lauf erzeugen - sonst wuerden alle laufenden
    # App-Sessions ungueltig.
    $rng = New-Object System.Security.Cryptography.RNGCryptoServiceProvider
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    $hex = ""
    foreach ($b in $bytes) { $hex += $b.ToString("x2") }
    Invoke-Az webapp config appsettings set --name $AppName `
        --resource-group $ResourceGroup --settings "SECRET_KEY=$hex" --output none
}
Invoke-Az webapp config appsettings set --name $AppName --resource-group $ResourceGroup `
    --settings REQUIRE_LOGIN=true SESSION_COOKIE_SECURE=true DATA_DIR=/home/data `
    SCM_DO_BUILD_DURING_DEPLOYMENT=true --output none

Write-Host "== 6/7 Entra-App-Registrierung '$EntraAppName'"
$tenantId = (Invoke-Az account show --query tenantId --output tsv | Out-String).Trim()
$redirect = "https://$AppName.azurewebsites.net/.auth/login/aad/callback"
$appId = (az ad app list --display-name $EntraAppName --query "[0].appId" --output tsv | Out-String).Trim()
if (-not $appId) {
    $appId = (Invoke-Az ad app create --display-name $EntraAppName `
        --sign-in-audience AzureADMyOrg --web-redirect-uris $redirect `
        --enable-id-token-issuance true --query appId --output tsv | Out-String).Trim()
}
$clientSecret = (Invoke-Az ad app credential reset --id $appId `
    --display-name "easyauth" --years 2 --query password --output tsv | Out-String).Trim()

Write-Host "== 7/7 Easy Auth (Anmeldung mit Entra ID erzwingen)"
Invoke-Az webapp auth microsoft update --name $AppName --resource-group $ResourceGroup `
    --client-id $appId --client-secret $clientSecret --tenant-id $tenantId `
    --issuer "https://login.microsoftonline.com/$tenantId/v2.0" --yes --output none
Invoke-Az webapp auth update --name $AppName --resource-group $ResourceGroup `
    --enabled true --action LoginWithAzureActiveDirectory --output none

# Verifikation: Auth muss aktiv sein und auf den Login umleiten.
$auth = (Invoke-Az webapp auth show --name $AppName --resource-group $ResourceGroup `
    --output json | Out-String) | ConvertFrom-Json
$enabled = $auth.properties.platform.enabled
$action = $auth.properties.globalValidation.unauthenticatedClientAction
Write-Host ""
Write-Host ("Auth aktiviert:        {0}" -f $enabled)
Write-Host ("Unangemeldete Nutzer:  {0}" -f $action)
if (-not $enabled) { throw "Easy Auth ist NICHT aktiv - bitte Ausgabe oben pruefen." }
Write-Host ""
Write-Host "Fertig. App-URL: https://$AppName.azurewebsites.net"
Write-Host "Naechste Schritte: DEPLOY-AZURE.md -> 'Deploy per GitHub Actions'."
```

- [ ] **Step 2: Syntax mit dem PowerShell-Parser pruefen** (az ist lokal nicht installiert — es geht nur um Parsebarkeit):

```powershell
$errs = $null
[System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path "deploy/provision.ps1"), [ref]$null, [ref]$errs) | Out-Null
"Parser-Fehler: $($errs.Count)"
```

Erwartet: `Parser-Fehler: 0`.

- [ ] **Step 3: Commit**

```powershell
git add deploy/provision.ps1
git commit -m "deploy/provision.ps1: idempotente Azure-Provisionierung inkl. Easy Auth

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 8: Doku + Version 0.6.0

**Files:**
- Modify: `DEPLOY-AZURE.md` (komplett ersetzen), `README.md` (Azure-Abschnitt), `CHANGELOG.md` (neuer Eintrag oben), `version.py` (Bump)

**Interfaces:**
- Consumes: alles aus Tasks 1-7 (beschreibt deren Ergebnis).

- [ ] **Step 1: `DEPLOY-AZURE.md` vollstaendig ersetzen** durch:

```markdown
# Deployment: Azure App Service (Linux, West Europe)

Die App ist eine reine WSGI-App (`dev:app`). App Service terminiert HTTPS am
Edge und serviert sie über gunicorn (`startup.sh`, bewusst **1 Worker**).
Davor sitzt **Easy Auth** (Entra ID): nur Konten aus dem AuCom-Tenant erreichen
die App überhaupt; der eingebaute Login bleibt dahinter für Rollen/Techniker.

> ⚠️ **Wichtigste Einschränkung:** SQLite auf dem `/home`-Share ist nur mit
> **EINER Instanz und EINEM Worker** sicher. Vor jedem Scale-out `DATABASE_URL`
> auf eine verwaltete DB stellen (PostgreSQL Flexible Server / Azure SQL) und
> den passenden Treiber in `requirements.txt` ergänzen — `db.py` ist darauf
> vorbereitet.

## 1. Provisionieren (einmalig)

Auf einem Rechner mit Azure CLI (`az login`, AuCom-Tenant):

```powershell
.\deploy\provision.ps1
```

Das Skript ist idempotent und legt an bzw. konfiguriert:
Resource Group `rg-aucom-it-tickets`, Linux-Plan **B1** (Always On),
Web App `aucom-it-tickets` (Python 3.12, Startup `startup.sh`, HTTPS Only,
FTP aus), App Settings (`SECRET_KEY` nur beim ersten Lauf erzeugt,
`REQUIRE_LOGIN=true`, `SESSION_COOKIE_SECURE=true`, `DATA_DIR=/home/data`,
`SCM_DO_BUILD_DURING_DEPLOYMENT=true`), Entra-App-Registrierung
"AuCom IT-Support-Tickets" (Single Tenant) und Easy Auth mit
"Require authentication". Andere Namen: Parameter des Skripts.

## 2. Deploy per GitHub Actions

Workflow: `.github/workflows/deploy-azure.yml` — läuft bei Push auf
`Azure-implementation` (nach Produktivgang auf `main` umstellen) und per
"Run workflow". Er führt erst die Tests aus und deployt dann per Zip-Deploy;
den pip-Build macht App Service (Oryx).

Einmalig das Publish-Profil als Repo-Secret hinterlegen:

```powershell
az webapp deployment list-publishing-profiles `
  -g rg-aucom-it-tickets -n aucom-it-tickets --xml
```

Ausgabe (komplettes XML) in GitHub unter *Settings → Secrets and variables →
Actions* als Secret **`AZURE_WEBAPP_PUBLISH_PROFILE`** speichern.

## 3. Erster Start

1. `https://aucom-it-tickets.azurewebsites.net` aufrufen → Microsoft-Login
   (Entra) → Einrichtungsseite: ersten Administrator anlegen.
2. In der Benutzerverwaltung das Gast-Passwort setzen (Panel „Gastzugang"),
   damit Mitarbeiter über `/gast` Tickets melden können.

## 4. Datensicherung

Benutzerverwaltung → Panel **„Datensicherung"** → *Backup herunterladen* lädt
einen konsistenten Snapshot der SQLite-DB (`GET /api/backup`, nur Admins,
wird im Protokoll vermerkt). Regelmäßig ausführen und sicher ablegen — der
B1-Plan enthält keine automatische Sicherung. Wiederherstellen: App stoppen,
Datei per SSH/Kudu nach `/home/data/app.db` legen, App starten.

## 5. Zwei-Schichten-Anmeldung

1. **Easy Auth (Entra ID):** Plattform-Login vor der App — inklusive `/gast`.
   Externe ohne AuCom-Konto haben keinen Zugriff (gewollt).
2. **App-Login:** Techniker-Konten/Rollen wie gehabt; Melder nutzen nach dem
   Entra-Login das Gast-Passwort.

## 6. TLS / Custom Domain (optional)

Custom Domain binden, kostenloses App Service Managed Certificate ausstellen,
"HTTPS Only" bleibt an. Danach in der Entra-App-Registrierung die Redirect-URI
`https://<domain>/.auth/login/aad/callback` ergänzen.

## 7. Betrieb

- Logs: `az webapp log tail -g rg-aucom-it-tickets -n aucom-it-tickets`
- SSH auf die Instanz: `az webapp ssh -g rg-aucom-it-tickets -n aucom-it-tickets`
- Notfall-CLI (z. B. Passwort-Reset): per SSH `python manage_users.py ...`
  (nutzt dieselbe DB über `DATA_DIR`).
```

- [ ] **Step 2: `README.md` anpassen** — den Abschnitt `## Betrieb auf Azure App Service` (Ueberschrift bis vor die naechste `##`-Ueberschrift) ersetzen durch:

```markdown
## Betrieb auf Azure App Service

Vollständige Anleitung: **[`DEPLOY-AZURE.md`](DEPLOY-AZURE.md)**.

Kurzfassung:
- **Provisionieren:** `deploy/provision.ps1` (az CLI) legt Plan (Linux B1),
  Web App (Python 3.12), App Settings und **Entra-ID-Easy-Auth** an — nur
  AuCom-Konten erreichen die App, der eingebaute Login bleibt dahinter.
- **Deploy:** GitHub Actions (`.github/workflows/deploy-azure.yml`) testet und
  deployt bei jedem Push; einmalig das Publish-Profil als Secret hinterlegen.
- **Daten:** SQLite unter `DATA_DIR=/home/data` (persistent). Nur
  **1 Instanz / 1 Worker** — vor Scale-out auf `DATABASE_URL` mit verwalteter
  DB umstellen. **Backup:** Benutzerverwaltung → „Datensicherung".
```

- [ ] **Step 3: `version.py` bumpen** — `__version__ = "0.5.1"` ersetzen durch `__version__ = "0.6.0"`.

- [ ] **Step 4: `CHANGELOG.md`-Eintrag oben einfuegen** (direkt nach dem Einleitungsabsatz, vor `## [0.5.1]`):

```markdown
## [0.6.0] – 2026-07-02

Betrieb im AuCom-Azure-Tenant: Easy Auth, CI/CD, Provisionierung, Backup.

### Hinzugefügt
- **Backup-Download** für Admins: `GET /api/backup` liefert einen konsistenten
  Snapshot der SQLite-DB (SQLite-Online-Backup-API, `db.backup_sqlite_to()`);
  neues Panel „Datensicherung" in der Benutzerverwaltung. Jeder Download wird
  im Protokoll vermerkt. Bei Betrieb mit `DATABASE_URL` (Nicht-SQLite)
  antwortet der Endpoint 400 — Backups macht dann der Datenbankdienst.
- **CI/CD:** GitHub-Actions-Workflow `.github/workflows/deploy-azure.yml`
  (Tests + Zip-Deploy auf App Service, Publish-Profile-Secret).
- **Provisionierung:** idempotentes Skript `deploy/provision.ps1` (az CLI):
  Resource Group, Linux-Plan B1, Web App Python 3.12, App Settings,
  Entra-App-Registrierung und Easy Auth („Require authentication").
- **Tests:** pytest-Grundlage (`requirements-dev.txt`, `tests/`) mit Tests für
  Backup-Funktion, Endpoint und UI-Einbindung.

### Geändert
- `DEPLOY-AZURE.md`/`README.md`: Zwei-Schichten-Anmeldung (Entra vor der App),
  Provisionierung per Skript, Deploy per GitHub Actions, Backup-Anleitung.
```

- [ ] **Step 5: Tests + Commit**

```powershell
python -m pytest -q
git add DEPLOY-AZURE.md README.md CHANGELOG.md version.py
git commit -m "v0.6.0: Doku fuer Azure-Betrieb (Easy Auth, CI/CD, Provision, Backup)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

Erwartet: `5 passed`, Commit erfolgreich.

---

### Task 9: Voll-Review des Branches + lokaler Smoke-Test + Fixes

**Files:**
- Modify: je nach Befunden (`dev.py`, `db.py`, Templates, Skripte)

**Interfaces:**
- Consumes: kompletter Branch-Stand aus Tasks 1-8 (Diff `main...Azure-implementation`).

- [ ] **Step 1: Lokaler Smoke-Test gegen die laufende App**

```powershell
$env:DATA_DIR = "$env:TEMP\tickets-smoke-final"
$proc = Start-Process python -ArgumentList "dev.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 3
# Landing, Dashboard, Benutzerverwaltung erreichbar (Dev-Modus, kein Login):
(Invoke-WebRequest http://127.0.0.1:5000/ -UseBasicParsing).StatusCode
(Invoke-WebRequest http://127.0.0.1:5000/dashboard -UseBasicParsing).StatusCode
(Invoke-WebRequest http://127.0.0.1:5000/benutzer -UseBasicParsing).StatusCode
# Ticket anlegen + Backup herunterladen und Magic Bytes pruefen:
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/tickets `
    -ContentType "application/json" -Body '{"user":"Smoke","message":"Testticket Smoke"}'
Invoke-WebRequest http://127.0.0.1:5000/api/backup -OutFile "$env:TEMP\smoke-backup.db" -UseBasicParsing
$bytes = [System.IO.File]::ReadAllBytes("$env:TEMP\smoke-backup.db")
[System.Text.Encoding]::ASCII.GetString($bytes[0..14])
Stop-Process -Id $proc.Id -Force
Remove-Item -Recurse -Force "$env:TEMP\tickets-smoke-final"
Remove-Item "$env:TEMP\smoke-backup.db"
Remove-Item Env:\DATA_DIR
```

Erwartet: dreimal `200`, das POST liefert das Ticket-JSON (mit `nr`), und die Magic-Bytes-Zeile lautet `SQLite format 3`.

- [ ] **Step 2: Multi-Agent-Code-Review ueber den Branch-Diff** — Review des Diffs `main...Azure-implementation` mit hoher Sorgfalt (mehrere Dimensionen: Korrektheit, Sicherheit, Azure-Spezifika wie SMB-/Proxy-/Cookie-Verhalten und CSRF-Origin-Guard hinter Easy Auth; jedes Finding adversarial verifizieren). In Claude Code: `/code-review` auf hoher Stufe bzw. Workflow-Fanout; Findings nur fixen, wenn CONFIRMED.

- [ ] **Step 3: Bestaetigte Befunde fixen** — pro Fix: Aenderung + (wo sinnvoll) Regressionstest in `tests/`, dann `python -m pytest -q` (alles gruen).

- [ ] **Step 4: Commit**

```powershell
git add -A
git commit -m "Code-Review-Fixes nach Voll-Review des Azure-Branches

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

(Entfaellt, wenn es keine bestaetigten Befunde gab.)

---

### Task 10: Push + Uebergabe der manuellen Azure-Schritte

**Files:** keine (Abschlussarbeit)

- [ ] **Step 1: Branch pushen**

```powershell
git push origin Azure-implementation
```

Erwartet: Push OK. Hinweis: der Workflow aus Task 6 laeuft dabei an und **schlaegt beim Deploy-Schritt fehl, solange das Secret fehlt** — das ist erwartet und in der Uebergabe erklaert.

- [ ] **Step 2: Uebergabe-Nachricht an den Nutzer** mit den vier manuellen Schritten (koennen nur mit Azure-/GitHub-Zugang erledigt werden):
  1. Auf einem Rechner mit Azure CLI: `az login` (AuCom-Tenant) und `.\deploy\provision.ps1` ausfuehren.
  2. Publish-Profil holen (`az webapp deployment list-publishing-profiles -g rg-aucom-it-tickets -n aucom-it-tickets --xml`) und als GitHub-Secret `AZURE_WEBAPP_PUBLISH_PROFILE` hinterlegen.
  3. Workflow "Deploy Azure App Service" erneut ausfuehren (oder pushen).
  4. `https://aucom-it-tickets.azurewebsites.net` aufrufen: Entra-Login pruefen, ersten Admin anlegen, Gast-Passwort setzen, Probe-Backup herunterladen.
