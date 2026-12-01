# CLAUDE.md

Internes IT-Support-Ticketsystem der AuCom: reine WSGI-App (Flask, `dev:app`),
Anmeldung über Azure Entra ID (Easy Auth), Datenhaltung SQLite (SQLAlchemy
Core), Betrieb als Azure App Service. Details: [README.md](README.md) und
[DEPLOY-AZURE.md](DEPLOY-AZURE.md).

## Team

An der App arbeiten **zwei** Personen:

- **Moritz Fleuter** — Haupt-Entwickler und Repo-Eigentümer.
- **Jonathan Huerkamp** — M365-/IT-Manager bei AuCom; unterstützt gelegentlich
  bei der Entwicklung und betreut den Azure-/M365-Betrieb (Tenant, Entra,
  Hosting).

Änderungen können von beiden Seiten kommen — vor größeren Umbauten den
Remote-Stand prüfen.

## Befehle

```bash
pip install -r requirements.txt -r requirements-dev.txt   # Abhängigkeiten
python dev.py                                             # Dev-Server auf http://127.0.0.1:5000
python -m pytest                                          # Tests
```

Lokal läuft die App im Dev-Modus ohne Anmeldung (volle Rechte); Easy Auth gibt
es nur auf App Service (`REQUIRE_LOGIN` dort automatisch aktiv).

## Architektur

| Datei/Ordner | Zweck |
|---|---|
| [dev.py](dev.py) | Einstieg (`dev:app`): importiert die Module, dazu Startseite, Verwaltung, Protokoll, Backup |
| [core.py](core.py) | Start, Konfigurationsprüfungen, Flask-App, CSRF-Schutz, Datenlock |
| [auth.py](auth.py) | Identität, Rollen, Zugriffs-Decorators, Audit-Protokoll |
| [notify.py](notify.py) | Teams-Karten und E-Mails über Webhooks |
| [tickets.py](tickets.py) | Ticket-Logik und -API, Bilder, Meldeformular, „Meine Tickets" |
| [jobs.py](jobs.py) | Tagesjob: Sweep ins Langzeitarchiv, Aufräumen, Deadline- und Offboarding-Erinnerung |
| [boarding.py](boarding.py) | Onboarding und Offboarding |
| [wissen.py](wissen.py) | Langzeitarchiv, Wissensdatenbank und erledigte Aufgaben |
| [db.py](db.py) | Persistenz (SQLAlchemy Core): Tickets, Audit, kv-Store |
| [config.py](config.py) | Nur Auflösung des Datenverzeichnisses (`DATA_DIR`) |
| [version.py](version.py) | Einzige Quelle der Versionsnummer |
| [templates/](templates/) | Server-gerendertes HTML, JS inline in den Templates |
| [tests/](tests/) | pytest; `conftest.py` stellt App-Fixtures (u. a. Prod-Modus) |
| [deploy/provision.ps1](deploy/provision.ps1) | Azure-Provisionierung (az CLI) |
| [.github/workflows/deploy-azure.yml](.github/workflows/deploy-azure.yml) | CI/CD: Tests + Deploy bei Push auf `main` |

Die Module bauen in dieser Reihenfolge aufeinander auf: `core`, `auth`,
`notify`, `tickets`, `jobs`, `boarding`, `wissen`. Ein Modul importiert nur
frühere. Einstellungen und Funktionen, die Tests ersetzen (`REQUIRE_LOGIN`,
Rollenlisten, `ASSIGNEES`, Webhook-URLs, `notify_reporter`, `run_sweep`), werden
aus anderen Modulen als `modul.NAME` angesprochen und im Test am besitzenden
Modul gepatcht, zum Beispiel `monkeypatch.setattr(notify, "notify_reporter", ...)`.

Rollenmodell: `ADMIN_USERS` (Verwaltung: Backup) und
`TEAM_USERS` (Dashboard/Archiv/Protokoll) als UPN-Listen in App-Settings;
alle übrigen Tenant-Konten können nur Tickets melden. Alle Zeitstempel werden
serverseitig vergeben; Aktionen landen im Audit-Protokoll.

## Arbeitsrichtlinie

Grundsätze für jede Arbeit an diesem Code (gelten für alle Beiträge).

### 1. Think Before Coding
- Keine Annahmen raten – bei Unklarheit fragen statt raten.
- Mehrere Interpretationen offenlegen, nicht stillschweigend eine wählen.
- Einfachere Alternative vorschlagen, wenn vorhanden.
- Bei Verwirrung stoppen und konkret benennen, was unklar ist.

### 2. Simplicity First
- Minimalcode, der das Problem löst. Nichts Spekulatives.
- Keine Features über die Anfrage hinaus.
- Keine Abstraktionen für Einmal-Code.
- Keine Flexibilität/Konfigurierbarkeit, die nicht verlangt wurde.
- Kein Error-Handling für unmögliche Szenarien.
- Wenn 200 Zeilen auch 50 sein könnten: umschreiben.
- Test: Würde ein Senior-Entwickler das als overcomplicated bezeichnen? Wenn ja, vereinfachen.

### 3. Surgical Changes
- Nur anfassen, was nötig ist.
- Keine "Verbesserung" von angrenzendem Code, Kommentaren oder Formatierung.
- Kein Refactoring von Dingen, die nicht kaputt sind.
- Bestehenden Stil beibehalten, auch wenn man es anders machen würde.
- Toten Code, der nicht zur Anfrage gehört, nur erwähnen – nicht löschen.
- Durch eigene Änderungen verwaiste Imports/Variablen/Funktionen entfernen.
- Test: Jede geänderte Zeile muss sich direkt auf die Anfrage zurückführen lassen.

### 4. Goal-Driven Execution
- Erfolgskriterien definieren, bis Verifikation loopen.
- "Validierung hinzufügen" → "Tests für ungültige Inputs schreiben, dann bestehen lassen"
- "Bug fixen" → "Test schreiben, der ihn reproduziert, dann fixen"
- "X refactoren" → "Tests vor und nach sicherstellen"
- Bei Multi-Step-Aufgaben kurzen Plan nennen:
  1. [Schritt] → verify: [Check]
  2. [Schritt] → verify: [Check]
  3. [Schritt] → verify: [Check]

## Arbeitsregeln

- **`TODO.md` beachten** — dort stehen offene Aufgaben und Ideen. Vor der
  Arbeit reinschauen; Umgesetztes direkt abhaken.
- **`HANDOVER.md` pflegen** — am Ende jeder Arbeitssitzung das Handover
  aktualisieren (aktueller Stand + nächste Schritte), in place und egal wer
  gearbeitet hat, damit die/der andere nahtlos weitermachen kann.
- **Beide Dateien liegen nur auf dem Branch `roadmap`**, siehe
  [DOCS-AUF-ROADMAP.md](DOCS-AUF-ROADMAP.md). Der Changelog liegt in den
  Code-Branches.
- **`main` deployt automatisch in die Produktion** (GitHub Actions bei jedem
  Push). Änderungen laufen immer über Feature-Branch + Pull Request.
- **Nie eigenständig nach `main` mergen oder pushen** — vorher immer
  rückfragen.
- **Pushen und Pull Requests nie automatisch** — egal auf welchen Branch:
  vor jedem `git push` und vor jedem Anlegen eines Pull Requests den Nutzer
  fragen.
- **Vor jedem Commit `python -m pytest` ausführen**; nur mit grünen Tests
  committen.
- **Sprachen:** Doku, UI-Texte, CHANGELOG und Commit-Messages auf Deutsch;
  Code-Identifier und Code-Kommentare auf Englisch.

## Versionierung

[version.py](version.py) ist die einzige Quelle der Versionsnummer (von Hand
erhöhen). Versionierung nach [SemVer](https://semver.org/lang/de/) mit
folgenden projektspezifischen Regeln:

| Stufe | Wann |
|---|---|
| **Patch** (`0.0.x`) | Kleine Änderungen: Umbenennungen, UI-/Text-Anpassungen, Bugfixes, Doku, kleine Refactorings |
| **Minor** (`0.x.0`) | Größere Code-Änderungen: neue Features, neue Seiten/Endpoints, Architektur-Änderungen |
| **Major** (`x.0.0`) | **Nur auf ausdrückliche Anfrage** — niemals eigenständig erhöhen |

Im Zweifel die kleinere Stufe wählen.

## Release-Ablauf

1. Version in `version.py` erhöhen.
2. Eintrag in [CHANGELOG.md](CHANGELOG.md) ergänzen: Format
   [Keep a Changelog](https://keepachangelog.com/de/), auf Deutsch, mit
   Datum, kurzem Einleitungsabsatz und den Kategorien
   **Hinzugefügt / Geändert / Entfernt** (nur die, die zutreffen).
   Alte Einträge bleiben unangetastet.
3. Release-Commit im Format `vX.Y.Z: <Kurzbeschreibung>`.
4. Commit taggen: `git tag vX.Y.Z`.
