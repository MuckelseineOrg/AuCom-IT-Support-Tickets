# Deployment: Azure App Service (Linux, West Europe)

Die App ist eine reine WSGI-App (`dev:app`). App Service terminiert HTTPS am
Edge und serviert sie über gunicorn. Kein eigener Server, kein Installer, kein
Windows-Dienst.

> ⚠️ **Wichtigste Einschränkung:** Die Daten liegen in einer **SQLite**-Datenbank
> (`<DATA_DIR>/app.db`). Auf dem Azure-Files-Mount ist das nur in **EINER Instanz
> mit EINEM Worker** sicher. Vor jedem Scale-out (mehr Instanzen/Worker)
> `DATABASE_URL` auf eine managed DB setzen (PostgreSQL Flexible Server / Azure
> SQL). Siehe Abschnitt 8.

## 1. Plan & Region

- **OS:** Linux (Python gibt es nur auf Linux-Plänen).
- **SKU:** mindestens **B1 Basic** (für *Always On*, Custom Domain, TLS).
  Free/Shared können kein Linux/Always-On. S1 = Autoscale, P1v3 = Produktion.
- **Region:** **West Europe** (in der EU Data Boundary → Datenresidenz EU).
- **Always On:** aktivieren (sonst entlädt die App im Leerlauf).

## 2. App Settings (Konfiguration → Anwendungseinstellungen)

| Key | Wert | Zweck |
|-----|------|-------|
| `SECRET_KEY` | langer Zufallswert | signiert Login-Sessions (Pflicht). Erzeugen: `python -c "import secrets;print(secrets.token_hex(32))"` |
| `REQUIRE_LOGIN` | `true` | Login erzwingen |
| `SESSION_COOKIE_SECURE` | `true` | Cookie nur über HTTPS |
| `DATA_DIR` | `/home/data` | **persistenter** Pfad – hier liegt die SQLite-DB `app.db`. Default läge in `wwwroot` und würde bei jedem Redeploy gelöscht! `/home` bleibt erhalten |
| `DATABASE_URL` | *(optional)* | nur für eine managed DB statt SQLite (Scale-out), siehe Abschnitt 8 |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | bereits in `.deployment`; pip-Install beim Deploy |

`SECRET_KEY` idealerweise als **Key-Vault-Reference** (Managed Identity) statt im Klartext.

Zusätzlich **„HTTPS Only"** in den TLS/SSL-Einstellungen aktivieren.

## 3. Startup Command

In den Konfigurations-Einstellungen als **Startup Command** eintragen:

```
startup.sh
```

`startup.sh` (im Repo) startet bewusst mit **einem** Worker:

```
gunicorn --bind=0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120 dev:app
```

gunicorn ist im App-Service-Python-Image enthalten (kein Pin in `requirements.txt` nötig).

## 4. Deploy

Mit der Azure CLI aus dem Repo-Stamm:

```bash
az webapp up \
  --name <app-name> \
  --resource-group <rg> \
  --location westeurope \
  --runtime "PYTHON:3.12" \
  --sku B1
# danach Startup Command + App Settings (oben) setzen, App neu starten
```

Laufzeiten prüfen: `az webapp list-runtimes --os linux --output table`.
Alternativ: Zip-Deploy oder GitHub Actions (Publish Profile als Secret).

## 5. Ersten Administrator anlegen

- Im Browser über die Einrichtungsseite beim ersten Aufruf, **oder**
- per SSH-Konsole der Instanz: `python manage_users.py add <name> --admin`.

## 6. TLS / Custom Domain

- Custom Domain binden, kostenloses **App Service Managed Certificate** ausstellen
  und binden, **HTTPS Only** an.

## 7. Authentifizierung (optional, empfohlen)

Für ein internes Tool bietet sich **Entra ID „Easy Auth"** (App Service
Authentication) an statt des eingebauten Logins:
- Entra-App-Registrierung (Workforce, single-tenant), „Require authentication".
- Die Plattform übernimmt dann den Login; der eingebaute Login/Setup wird
  überflüssig (separater Umbau, hier noch nicht umgesetzt).

## 8. Datenhaltung & Skalierung

- **Standard: SQLite** unter `<DATA_DIR>/app.db` (kein Treiber nötig). Beim
  ersten Start werden vorhandene Alt-Daten aus `tickets.json`/`users.json`/
  `audit.json`/`guest.json` **einmalig automatisch importiert**.
- **Nur 1 Instanz / 1 Worker** betreiben (SQLite über Azure Files = unzuverlässiges
  Locking bei mehreren Schreibern). `startup.sh` erzwingt 1 Worker.
- **Scale-out:** `DATABASE_URL` auf eine managed DB setzen und den Treiber in
  `requirements.txt` ergänzen – kein Code-Umbau nötig (SQLAlchemy):
  - **PostgreSQL Flexible Server:** `postgresql+psycopg://…` + `psycopg[binary]`
  - **Azure SQL:** `mssql+pyodbc://…?driver=ODBC+Driver+18+for+SQL+Server` + `pyodbc`
  - beide in West Europe verfügbar.
