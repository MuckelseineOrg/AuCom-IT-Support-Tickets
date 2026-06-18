# IT-Support-Tickets

Schlankes Ticket-Dashboard für den internen IT-Support. Reine **WSGI-Anwendung**
(Flask), mit Login-Pflicht – ohne externe Datenbank (Speicherung in JSON).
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

- Code deployen (z.B. Git/Zip-Deploy oder GitHub Actions). App Service erkennt
  die Python-App und startet die WSGI-App **`dev:app`** automatisch über
  gunicorn. Ein eigener Server/Runner liegt nicht mehr im Repo.
- **App-Settings** (Konfiguration → Anwendungseinstellungen) setzen:
  - `SECRET_KEY` – langer Zufallswert (signiert die Login-Sessions, Pflicht)
  - `REQUIRE_LOGIN=true` – Login erzwingen
  - `SESSION_COOKIE_SECURE=true` – Session-Cookie nur über HTTPS
  - `DATA_DIR` – Pfad auf persistenten Speicher (sonst gehen Daten bei einem
    Neustart/Redeploy verloren – das App-Service-Dateisystem ist flüchtig)
- **„HTTPS Only"** aktivieren. Den Port setzt App Service selbst (`PORT`);
  `ProxyFix` sorgt dafür, dass Schema/Host hinter dem Edge stimmen.

## Konfiguration

Alle Einstellungen über Umgebungsvariablen bzw. `config.ini`
(Vorlage: `config.example.ini`): `SECRET_KEY`, `REQUIRE_LOGIN`, `SESSION_HOURS`,
`DATA_DIR`, `SESSION_COOKIE_SECURE`, lokal `PORT`.

## Voraussetzungen

Python 3.11+, Abhängigkeiten siehe [`requirements.txt`](requirements.txt)
(Flask, python-dotenv).

## Versionierung

SemVer, gepflegt im [`CHANGELOG.md`](CHANGELOG.md). Aktuelle Version: **0.4.0**.
