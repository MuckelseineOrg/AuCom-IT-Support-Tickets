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
