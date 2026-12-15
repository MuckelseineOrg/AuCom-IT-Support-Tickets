# IT-Support-Tickets

Schlankes Ticket-Dashboard für den internen IT-Support. Reine **WSGI-Anwendung**
(Flask). Anmeldung übernimmt **Azure Entra ID (Easy Auth)** — nur Konten aus dem
AuCom-Tenant erreichen die App; einen eigenen Passwort-Login gibt es nicht.
Datenhaltung in **SQLite** (SQLAlchemy). Betrieb als **Azure App Service**
(Python/Linux): App Service terminiert HTTPS am Edge und serviert die WSGI-App
`dev:app` über seinen eigenen gunicorn.

## Funktionen

- **Dashboard** mit Tickets nach Tagen gruppiert, Filter (Art, Priorität,
  Bearbeiter, Nutzer, Betreff, Suche) und Sortierung.
- **Ticket-Detail-Popup**: Schritte-Checkliste mit Erledigt-Zeitstempeln,
  frei editierbare Kommentar-/Infoboxen, Rücksprache-Vermerk. Alle Zeitstempel
  werden serverseitig vergeben (Client-Uhr wird nicht vertraut).
- **Melder-Erfassung** (`/mitarbeiter`): Jede*r im Tenant meldet Tickets direkt
  über die **Entra-Identität** (kein Passwort); der Melder-Name ist fest, ein
  optionales Feld **„Ansprechpartner"** dient als Rückfrage-Kontakt.
- **Screenshots** an Kommentaren und Meldungen (Einfügen per Strg+V oder
  Datei-Auswahl; PNG/JPEG/WebP/GIF bis 5 MB). Beim Melden sind zusätzlich
  **PDF-Dateien** erlaubt.
- **Langzeitarchiv** (`/langzeitarchiv`): Gelöste Tickets werden 90 Tage
  nach Lösung automatisch samt Bildern in eine separate `archive.db`
  ausgelagert und bleiben dort durchsuchbar. Admins können dort die Lösung
  korrigieren und Einträge löschen.
- **Wissensdatenbank** (`/wissen`): Beim Abschließen eines Fehlers wird ein
  **Lösungstext** erfasst (Pflicht bei „Erledigt"); gelöste Fehler sind
  darüber samt Lösung durchsuchbar – inklusive Langzeitarchiv. Die Suche nimmt einzelne
  Stichwörter und stellt den besten Treffer nach oben. Der Ticket-Dialog
  schlägt zu jedem Fehler bis zu drei ähnliche gelöste Tickets vor, Aufgaben
  bekommen keine. „Ticket ansehen" öffnet das gelöste Ticket über dem
  offenen Ticket, Schließen führt zurück. Das Team bewertet Vorschläge mit
  „Sinnvoll" oder „Nicht sinnvoll": Ein abgelehnter Vorschlag verschwindet
  bei diesem Ticket, und die Summe aller Bewertungen hebt oder senkt den
  Rang eines Eintrags bei allen Tickets. Im Dialog
  der Wissensdatenbank lässt sich die Lösung korrigieren und ein Ticket
  wieder öffnen.
- **Erledigte Aufgaben** (`/aufgaben`): Tickets der Art „Aufgabe" lassen sich
  ohne Lösungstext erledigen und stehen danach in einer eigenen Ansicht,
  getrennt von der Wissensdatenbank. Die Ansicht ist wie „Nicht lösbar"
  aufgebaut und zeigt auch Aufgaben aus dem Langzeitarchiv. Eine Notiz zur
  Erledigung ist freiwillig; ein offener Status im Detailbereich öffnet die
  Aufgabe wieder.
- **Automatische Priorität** in vier Stufen, aus Betreff und Nachricht: Was
  der Melder zur Dringlichkeit sagt, gilt für Fehler und Aufgaben („nicht
  eilig", „bei Gelegenheit" → „Niedrig"; „dringend", „zeitnah" → „Hoch";
  „Notfall", „Produktion steht" → „Dringend"). Ohne solche Aussage wird ein
  Fehler bei Störungswörtern („Ausfall", „kein Zugriff") „Hoch", alles andere
  bleibt „Mittel". Die Stichwortlisten stehen oben in `tickets.py`. Manuell
  übersteuerbar.
- **Teams-Benachrichtigung** bei neuen Tickets über einen
  Workflows-Webhook (`TEAMS_WEBHOOK_URL`, optional); der zugewiesene Bearbeiter
  wird per @Mention markiert, wenn in `ASSIGNEE_UPNS` hinterlegt. Neue
  On- und Offboardings landen im selben Kanal, dort wird das ganze IT-Team
  getaggt. Eine Woche und einen Tag vor dem letzten Arbeitstag eines offenen
  Offboardings erinnert der tägliche Job das IT-Team im selben Kanal,
  ebenso 30, 14 und 7 Tage vor dem Startdatum eines offenen Onboardings.
- **Direktnachricht an den Melder** in Teams über einen zweiten
  Workflows-Webhook (`TEAMS_DM_WEBHOOK_URL`, optional): bei einer Antwort der
  IT, bei einem neuen Haupt-Bearbeiter und bei „Erledigt". Die Karte schickt
  den Melder mit einem Button auf „Meine Tickets".
- **Meine Tickets** (`/mytickets`): Der Melder sieht Stand, Bearbeiter und Verlauf
  seiner Tickets und kann nachfragen, auf Wunsch mit bis zu drei Screenshots
  je Kommentar. Sein Kommentar erzeugt eine Teams-Karte
  im IT-Kanal und das Kennzeichen „Melder wartet auf Antwort"
  auf der Ticketkarte. Es verschwindet mit einer sichtbaren Antwort, einer
  Reaktion aus dem Team auf den Kommentar oder per Klick auf das × am
  Kennzeichen. Antwortet die IT für den Melder sichtbar, bekommt der
  Melder eine Direktnachricht in Teams. Kommentiert der Melder ein
  erledigtes Ticket, wird es wieder geöffnet und steht erneut im Dashboard.
- **Fälligkeitsdatum (Deadline)** je Ticket (nur Team): im Detail-Dialog
  setzbar, auf den Karten sichtbar, überfällige hervorgehoben; einmalige
  Teams-Erinnerung über den täglichen Job.
- **Mehrere Bearbeiter** je Ticket: primärer Bearbeiter plus zusätzliche
  Mitbearbeiter (Mehrfachauswahl auf Karten und im Detail-Dialog).
- **Onboarding** (`/onboarding`): App-internes IT-Onboarding-Formular für neue
  Mitarbeiter (löst das bisherige Microsoft-Forms ab) — Einreichung durch
  Abteilungsleiter/Team/Admin, Team-Übersicht mit Checkliste zum Abarbeiten
  wie beim Offboarding (der Status ergibt sich aus den Haken) sowie
  admin-editierbarer Formular-Editor und Aufgaben-Vorlage. Auf der Startseite
  als eigener Button.
- **Archiv** für erledigte / nicht lösbare Tickets (Löschen nur hier möglich).
- **Rollen** über App-Settings (UPN-Listen aus Entra): `ADMIN_USERS`
  (Verwaltung: Backup), `TEAM_USERS` (Dashboard/Archiv/Protokoll),
  `DEPARTMENT_HEAD_USERS` (Abteilungsleiter — dürfen Onboarding einreichen)
  und `HR_USERS` (Personalabteilung, Offboarding-Fälle und -Vorlage). Ein
  Konto kann in mehreren Listen stehen, die Rechte addieren sich.
- **Audit-Protokoll** aller Aktionen (Akteur = Entra-UPN).

## Lokal starten (Entwicklung)

```bash
pip install -r requirements.txt
python dev.py           # Flask-Dev-Server auf http://127.0.0.1:5000
```

Lokal läuft die App im Dev-Modus ohne Anmeldung (volle Rechte) — Easy Auth gibt
es nur auf App Service. `config.ini` (Vorlage: `config.example.ini`) ist lokal
optional.

## Betrieb auf Azure App Service

Vollständige Anleitung: **[`DEPLOY-AZURE.md`](DEPLOY-AZURE.md)**.

Kurzfassung:
- **Provisionieren:** `deploy/provision.ps1` (az CLI) legt Plan (Linux B1),
  Web App (Python 3.12), App Settings und **Entra-ID-Easy-Auth** an — nur
  AuCom-Konten erreichen die App. Rollen per
  `-AdminUsers`/`-TeamUsers` mitgeben.
- **Deploy:** GitHub Actions (`.github/workflows/deploy-azure.yml`) testet und
  deployt bei jedem Push auf `main`. Die Anmeldung bei Azure läuft über
  OIDC, einmalig die Deploy-App in Entra und drei Repo-Variablen einrichten.
- **Daten:** SQLite unter `DATA_DIR=/home/data` (persistent). Nur
  **1 Instanz / 1 Worker**. **Backup:** Verwaltung → „Datensicherung".

## Konfiguration

Alle Einstellungen über Umgebungsvariablen bzw. `config.ini`
(Vorlage: `config.example.ini`): `REQUIRE_LOGIN`, `ADMIN_USERS`,
`TEAM_USERS`, `DEPARTMENT_HEAD_USERS`, `HR_USERS`, `DATA_DIR`, optional
`TEAMS_WEBHOOK_URL`, `ASSIGNEE_UPNS` und `TEAMS_DM_WEBHOOK_URL`. Auf App
Service bricht der Start ab, wenn `DATA_DIR`
fehlt oder `REQUIRE_LOGIN` nicht an ist.

## Voraussetzungen

Python 3.11+, Abhängigkeiten siehe [`requirements.txt`](requirements.txt)
(Flask, python-dotenv, SQLAlchemy).

## Versionierung

SemVer, gepflegt im [`CHANGELOG.md`](CHANGELOG.md). Die aktuelle Version steht in
[`version.py`](version.py).
