# IT-Support-Tickets

Schlankes Ticket-Dashboard für den internen IT-Support. Reine **WSGI-Anwendung**
(Flask), mit Login-Pflicht. Datenhaltung in **SQLite** (SQLAlchemy); für
Scale-out per `DATABASE_URL` auf PostgreSQL/Azure SQL umstellbar.
Betrieb als **Azure App Service** (Python/Linux): App Service terminiert HTTPS
am Edge und serviert die WSGI-App `dev:app` über seinen eigenen gunicorn.

## Funktionen

- **Dashboard** mit Tickets nach Tagen gruppiert, Filter (Art, Priorität,
  Bearbeiter, Nutzer, Betreff, Suche) und Sortierung.
- **Ticket-Detail-Popup**: Schritte-Checkliste mit Erledigt-Zeitstempeln,
  frei editierbare Kommentar-/Infoboxen, Rücksprache-Vermerk. Alle Zeitstempel
  werden serverseitig vergeben (Client-Uhr wird nicht vertraut).
- **Gast-Erfassung** (`/gast`): Nutzer können selbst Tickets melden.
- **Archiv** für erledigte / nicht lösbare Tickets (Löschen nur hier möglich).
- **Benutzerverwaltung** mit Rollen (Admin), Ersteinrichtung im Browser und
  **Audit-Protokoll**.

## Lokal starten (Entwicklung)

```bash
pip install -r requirements.txt
cp config.example.ini config.ini          # SECRET_KEY setzen:
python -c "import secrets; print(secrets.token_hex(32))"
python manage_users.py add <name>          # ersten Benutzer anlegen (Notfall-CLI)
python dev.py                              # Flask-Dev-Server auf http://127.0.0.1:5000
```

Den ersten Administrator kann man auch im Browser über die Einrichtungsseite
beim ersten Aufruf anlegen.

## Betrieb auf Azure App Service

Vollständige Anleitung: **[`DEPLOY-AZURE.md`](DEPLOY-AZURE.md)** (Plan/Region,
App Settings, Startup Command, TLS, Auth, Datenbank-Migration).

Kurzfassung:
- **Linux-Plan, min. B1, West Europe, Always On.** Startup Command: `startup.sh`
  (gunicorn mit **einem** Worker – der JSON-Store ist nur single-instance sicher).
- **App-Settings:** `SECRET_KEY` (Pflicht), `REQUIRE_LOGIN=true`,
  `SESSION_COOKIE_SECURE=true`, `DATA_DIR=/home/data` (persistent – nicht in
  `wwwroot`, das wird beim Redeploy gelöscht). „HTTPS Only" aktivieren.
- TLS/Port macht App Service; `ProxyFix` setzt Schema/Host hinter dem Edge richtig.

## Konfiguration

Alle Einstellungen über Umgebungsvariablen bzw. `config.ini`
(Vorlage: `config.example.ini`): `SECRET_KEY`, `REQUIRE_LOGIN`, `SESSION_HOURS`,
`DATA_DIR`, `SESSION_COOKIE_SECURE`, optional `DATABASE_URL`.

## Voraussetzungen

Python 3.11+, Abhängigkeiten siehe [`requirements.txt`](requirements.txt)
(Flask, python-dotenv, SQLAlchemy).

## Versionierung

SemVer, gepflegt im [`CHANGELOG.md`](CHANGELOG.md). Aktuelle Version: **0.5.0**.
