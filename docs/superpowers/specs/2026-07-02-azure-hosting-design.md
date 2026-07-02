# Design: Hosting im AuCom-Azure-Tenant (App Service + SQLite + Entra ID)

**Datum:** 2026-07-02 · **Branch:** `Azure-implementation` · **Ziel-Version:** 0.6.0

## Ziel

Die IT-Support-Tickets-App (Flask-WSGI, `dev:app`) laeuft produktiv im
AuCom-Azure-Tenant: online erreichbar, durch Entra ID abgesichert, mit robuster
Datenhaltung und automatischem Deploy aus GitHub.

## Getroffene Entscheidungen (mit dem Nutzer, 02.07.2026)

| Frage | Entscheidung |
|---|---|
| Nutzer/Last | IT-Team (<10 Techniker) + Mitarbeiter als Melder ueber `/gast`; wenige gleichzeitige Zugriffe, **eine Instanz genuegt** |
| Anmeldung | **Entra ID "Easy Auth" vor der App** (nur AuCom-Konten), eingebauter App-Login bleibt dahinter fuer Rollen |
| Erreichbarkeit | Oeffentlich aus dem Internet, Schutz ueber Entra + Login (kein VNet, keine IP-Restriktionen) |
| Budget | ~15 EUR/Monat → App Service **B1**, keine verwaltete Datenbank |
| Hosting-Ansatz | **A: App Service + SQLite** (statt JSON behalten oder Container Apps) |
| Backups | **Admin-only Backup-Download-Endpoint** (SQLite-Snapshot), da App-Service-Backup erst ab Standard-Tier |

## Architektur

```
Browser ──HTTPS──> App Service Edge (TLS) ──> Easy Auth (Entra ID, Single Tenant)
                                                    │  nicht angemeldet → 302 Microsoft-Login
                                                    ▼
                                              gunicorn (1 Worker, 4 Threads, startup.sh)
                                                    ▼
                                              Flask dev:app (ProxyFix, eigener Login/Rollen)
                                                    ▼
                                              SQLite /home/data/app.db (persistent, SMB-Share)
```

### Azure-Ressourcen (eine Resource Group, West Europe)

| Ressource | Konfiguration |
|---|---|
| Resource Group | `rg-aucom-it-tickets`, Region West Europe (EU Data Boundary) |
| App Service Plan | `plan-aucom-it-tickets`, **Linux B1** (~13 EUR/Monat), Always On |
| Web App | `aucom-it-tickets` (Name global eindeutig; bei Kollision Suffix), Python 3.12, Startup Command `startup.sh`, HTTPS Only, FTP deaktiviert |

Alle Namen sind Parameter von `deploy/provision.ps1` mit genau diesen Defaults.
| Entra-App-Registrierung | Workforce, Single Tenant; Redirect `https://<app>.azurewebsites.net/.auth/login/aad/callback` |
| Easy Auth | Provider Entra ID, "Require authentication", unauthenticated → Redirect zum Login |

### App Settings

| Key | Wert | Zweck |
|---|---|---|
| `SECRET_KEY` | langer Zufallswert | signiert App-Sessions (Pflicht) |
| `REQUIRE_LOGIN` | `true` | App-Login erzwingen |
| `SESSION_COOKIE_SECURE` | `true` | Cookies nur ueber HTTPS |
| `DATA_DIR` | `/home/data` | persistenter Pfad (uebersteht Redeploys) |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | pip-Install beim Deploy (Oryx) |

Custom Domain (z. B. `tickets.aucom.com`) + App Service Managed Certificate:
optionaler, dokumentierter Folgeschritt (braucht DNS-Zugriff); Start unter
`https://<app-name>.azurewebsites.net`.

## Code-Aenderungen (Branch `Azure-implementation`)

1. **Merge `sqlite-storage`** (v0.5.0): `db.py` (SQLAlchemy Core), transaktionale
   Speicherung, automatischer Einmal-Import der Legacy-JSON-Dateien. SQLite ohne
   WAL (SMB-kompatibel), Busy-Timeout 30 s. Invariante bleibt: **1 Instanz,
   1 Worker**; Scale-out nur nach Umstellung auf `DATABASE_URL` (PostgreSQL/
   Azure SQL) — die Abstraktion dafuer ist in `db.py` bereits vorhanden.
2. **Backup-Endpoint (neu):** `GET /api/backup`, nur fuer Admins
   (`admin_required`). Erstellt einen konsistenten Snapshot ueber die
   SQLite-Backup-API (nicht Datei kopieren — vermeidet Torn Reads bei laufenden
   Schreibzugriffen) und liefert ihn als Download
   `tickets-backup-<YYYYMMDD-HHMM>.db`. Download wird im Audit-Protokoll
   vermerkt. Laeuft die App mit `DATABASE_URL` auf einer Nicht-SQLite-DB,
   antwortet der Endpoint 400 mit Hinweis (Backups macht dann die DB selbst).
   UI: Button "Backup herunterladen" im Admin-Bereich (Benutzerverwaltung).
3. **CI/CD:** `.github/workflows/deploy-azure.yml` — Trigger: Push auf
   `Azure-implementation` + `workflow_dispatch`. Schritte: Checkout → Zip-Deploy
   via `azure/webapps-deploy` mit Publish-Profile-Secret
   (`AZURE_WEBAPP_PUBLISH_PROFILE`). Build (pip install) macht App Service
   selbst (Oryx). Nach Produktivgang Trigger auf `main` umstellen.
4. **Provisionierung:** idempotentes Skript `deploy/provision.ps1` (az CLI):
   Resource Group, Plan, Web App, App Settings, Startup Command, HTTPS Only,
   Entra-App-Registrierung + Easy Auth; prueft am Ende die Konfiguration.
   Wird auf dem Dev-Rechner ausgefuehrt, wenn `az` mit Tenant-Zugang verfuegbar
   ist — sonst dient es als Anleitung fuer den Admin.
5. **Doku:** `DEPLOY-AZURE.md` auf den neuen Stand bringen (Easy Auth, CI/CD,
   Backup, Provision-Skript); `README.md`-Kurzfassung angleichen;
   `CHANGELOG.md` + `version.py` → **0.6.0**.
6. **Code-Review + Korrekturen:** Nach dem Merge vollstaendiges Review des
   Branches (Korrektheit, Sicherheit, Azure-Spezifika: SMB-/Proxy-/
   Cookie-Verhalten, CSRF-Origin-Guard mit `azurewebsites.net`-Host).
   Bestaetigte Befunde werden im selben Branch gefixt.

## Auth-Modell (zwei Schichten)

1. **Easy Auth (Plattform):** Nur Konten aus dem AuCom-Tenant erreichen die App
   ueberhaupt — inklusive `/gast`. Kein App-Code noetig; die App liest keine
   Entra-Claims (bewusst: minimaler Umbau).
2. **App-Login (bestehend):** Techniker melden sich wie bisher an (Rollen,
   Admin); Melder nutzen nach dem Entra-Login das Gast-Passwort auf `/gast`.

Konsequenz: Externe ohne AuCom-Konto koennen keine Tickets melden. Das ist fuer
den internen IT-Support gewollt.

## Fehlerbehandlung & Betrieb

- DB nicht beschreibbar → bestehendes Verhalten: Log + HTTP 500.
- Easy-Auth-Fehlkonfiguration blockt vor der App; das Provision-Skript prueft
  die Auth-Einstellung am Ende und meldet Abweichungen.
- Logs: App-Service-Log-Stream (`az webapp log tail`), gunicorn-stderr.
- Erster Admin: wie bisher ueber die Einrichtungsseite beim ersten Aufruf.

## Tests / Verifikation

- **Lokal vor Deploy:** App mit SQLite starten; Kernfluesse pruefen: Setup,
  Login, Ticket anlegen/bearbeiten, Gast-Meldung, Archiv, Audit,
  Backup-Download (Snapshot oeffnen und Inhalt pruefen).
- **Nach Deploy:** Smoke-Test gegen die Azure-URL: Entra-Redirect greift,
  danach dieselben Kernfluesse; Redeploy-Test (Daten in `/home/data` bleiben).

## Bewusste Grenzen (dokumentiert, kein Blocker)

- **Kein Scale-out** ohne vorherige Umstellung auf `DATABASE_URL` mit
  verwalteter DB — SQLite auf dem SMB-Share ist nur mit 1 Instanz/1 Worker
  sicher.
- Backups sind manuell (Admin-Download); kein automatischer Backup-Job im
  Budget-Rahmen. Bei Bedarf spaeter: kleiner Timer-Job oder Standard-Tier.
