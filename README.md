# IT-Support-Tickets

Schlankes, selbst gehostetes Ticket-Dashboard für den internen IT-Support.
Reine Python-Anwendung (Flask + cheroot), läuft auf **Windows und Linux**,
mit Login-Pflicht – ohne externe Datenbank (Speicherung in JSON). Die App
lauscht per **HTTP**; **HTTPS** wird im Betrieb von **Azure App Service**
(oder einem vorgelagerten Reverse Proxy) am Edge terminiert.

## Funktionen

- **Dashboard** mit Tickets nach Tagen gruppiert, Filter (Art, Priorität,
  Bearbeiter, Nutzer, Betreff, Suche) und Sortierung.
- **Ticket-Detail-Popup**: Schritte-Checkliste mit Erledigt-Zeitstempeln,
  frei editierbare Kommentar-/Infoboxen, Rücksprache-Vermerk. Alle Zeitstempel
  werden serverseitig vergeben (Client-Uhr wird nicht vertraut).
- **Gast-Erfassung** (`/gast`): Nutzer können selbst Tickets melden.
- **Archiv** für erledigte / nicht lösbare Tickets (Löschen nur hier möglich).
- **Benutzerverwaltung** mit Rollen (Admin) und **Audit-Protokoll**.
- **Einstellungen im Web**: Status-Übersicht, `config.ini` (Port, Session,
  Datenpfad) editierbar, `SECRET_KEY` neu erzeugen, Neustart.
- **Windows-Dienst** für den Hintergrundbetrieb inkl. Admin-Konsole.

## Schnellstart

```bash
pip install -r requirements.txt
cp config.example.ini config.ini          # SECRET_KEY setzen:
python -c "import secrets; print(secrets.token_hex(32))"
python manage_users.py add <name>          # mind. einen Benutzer anlegen
python server.py                           # Server + Admin-Konsole
```

Dashboard danach lokal unter `http://<servername>:8000`. Öffentlich erreichbar
wird es über Azure App Service, das HTTPS am Edge terminiert.

## Startvarianten

| Befehl                   | Bedeutung                                              |
|--------------------------|--------------------------------------------------------|
| `python server.py`       | Server + Admin-Konsole im selben Fenster               |
| `python server.py --service` | Hintergrundbetrieb ohne Fenster (Log in Datei)     |
| `python server.py --console` | Nur die Admin-Konsole (verwaltet den Dienst)       |

Windows-Dienst am einfachsten aus der Konsole: `service install`.

## Konfiguration

Alle Einstellungen in `config.ini` (Vorlage: `config.example.ini`).
**Wichtig:** Bei Installation in einem OneDrive-/Sync-Ordner `DATA_DIR` auf einen
lokalen Pfad **außerhalb** der Cloud legen – sonst landen Daten in der
Synchronisierung. Auf Azure App Service `SESSION_COOKIE_SECURE=true` setzen und
„HTTPS Only" aktivieren; den Port setzt App Service selbst (`PORT`).

## Voraussetzungen

Python 3.11+, Abhängigkeiten siehe [`requirements.txt`](requirements.txt)
(Flask, cheroot, python-dotenv; `pywin32` nur für den Windows-Dienst).

## Versionierung

SemVer, gepflegt im [`CHANGELOG.md`](CHANGELOG.md). Aktuelle Version: **0.4.0**.
Die Versionsnummer wird beim Installer-Build gesetzt, nicht von Hand.
