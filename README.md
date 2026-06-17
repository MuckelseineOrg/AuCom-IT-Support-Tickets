# IT-Support-Tickets

Schlankes, selbst gehostetes Ticket-Dashboard für den internen IT-Support.
Reine Python-Anwendung (Flask + cheroot), läuft auf **Windows und Linux**,
HTTPS mit Login-Pflicht – ohne externe Datenbank (Speicherung in JSON).

## Funktionen

- **Dashboard** mit Tickets nach Tagen gruppiert, Filter (Art, Priorität,
  Bearbeiter, Nutzer, Betreff, Suche) und Sortierung.
- **Ticket-Detail-Popup**: Schritte-Checkliste mit Erledigt-Zeitstempeln,
  frei editierbare Kommentar-/Infoboxen, Rücksprache-Vermerk. Alle Zeitstempel
  werden serverseitig vergeben (Client-Uhr wird nicht vertraut).
- **Gast-Erfassung** (`/gast`): Nutzer können selbst Tickets melden.
- **Archiv** für erledigte / nicht lösbare Tickets (Löschen nur hier möglich).
- **Benutzerverwaltung** mit Rollen (Admin) und **Audit-Protokoll**.
- **Einstellungen im Web**: Status-Übersicht, `config.ini` (Ports, Session,
  Datenpfad, Zertifikat) editierbar, `SECRET_KEY` neu erzeugen, Neustart.
- **Zertifikatsverwaltung**: Self-signed erzeugen oder eigenes Zertifikat
  (inkl. Fullchain) importieren.
- **Windows-Dienst** für den Hintergrundbetrieb inkl. Admin-Konsole.

## Schnellstart

```bash
pip install -r requirements.txt
cp config.example.ini config.ini          # SECRET_KEY setzen:
python -c "import secrets; print(secrets.token_hex(32))"
python manage_users.py add <name>          # mind. einen Benutzer anlegen
python generate_cert.py <servername>       # TLS-Zertifikat erzeugen
python server.py                           # Server + Admin-Konsole
```

Dashboard danach unter `https://<servername>:8443`.

## Startvarianten

| Befehl                   | Bedeutung                                              |
|--------------------------|--------------------------------------------------------|
| `python server.py`       | Server + Admin-Konsole im selben Fenster               |
| `python server.py --service` | Hintergrundbetrieb ohne Fenster (Log in Datei)     |
| `python server.py --console` | Nur die Admin-Konsole (verwaltet den Dienst)       |

Windows-Dienst am einfachsten aus der Konsole: `service install`.

## Konfiguration

Alle Einstellungen in `config.ini` (Vorlage: `config.example.ini`).
**Wichtig:** Bei Installation in einem OneDrive-/Sync-Ordner `DATA_DIR` und die
Zertifikatspfade auf einen lokalen Pfad **außerhalb** der Cloud legen – sonst
landen Daten und der private Schlüssel in der Synchronisierung.

## Voraussetzungen

Python 3.11+, Abhängigkeiten siehe [`requirements.txt`](requirements.txt)
(Flask, cheroot, cryptography, python-dotenv; `pywin32` nur für den
Windows-Dienst).

## Versionierung

SemVer, gepflegt im [`CHANGELOG.md`](CHANGELOG.md). Aktuelle Version: **0.3.0**.
Die Versionsnummer wird beim Installer-Build gesetzt, nicht von Hand.
