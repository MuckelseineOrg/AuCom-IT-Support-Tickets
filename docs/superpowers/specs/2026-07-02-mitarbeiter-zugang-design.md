# Umbenennung „Gast" → „Mitarbeiter-Zugang" — Design

Datum: 2026-07-02 · Zielversion: **v0.8.0** (gemeinsames Release mit
Screenshots in Kommentaren und Langzeitarchiv — siehe die beiden
Schwester-Specs vom selben Datum)

## Problem

Der „Gast-Zugang" (`/gast`) ist der Weg, über den Mitarbeitende Tickets
melden: gemeinsames Passwort, vereinfachtes Formular. Alle Nutzer sind bereits
per Entra ID (Easy Auth) angemeldet — es gibt keine echten Gäste. Der Name
„Gast" ist irreführend; der Zugang ist ausschließlich für AuCom-Mitarbeitende
gedacht.

## Ziel

Durchgängige Umbenennung auf **„Mitarbeiter-Zugang"** — sichtbare Texte, URLs,
Code-Identifier, DB-Key, Doku und Tests. Keine funktionale Änderung.

## Nicht-Ziele

- Keine Änderung an Bestandsdaten: alte Tickets (`source: "gast"`), alte
  Audit-Einträge („Gast-Anmeldung", „Guestuser AuCom") bleiben unverändert —
  historische Einträge.
- Keine Änderung am Auth-Modell (gemeinsames Passwort, Epoch-Invalidierung,
  Rate-Limit bleiben wie sie sind).

## Entwurf

### 1. Sichtbare Texte (Deutsch)

- Startseite (`landing.html`): „Anliegen melden – mit dem
  Mitarbeiter-Passwort"; Hinweis „Mitarbeiter-Passwort benötigt? …".
- Login-Seite: „Bitte das Mitarbeiter-Passwort eingeben", „Der
  Mitarbeiter-Zugang ist noch nicht eingerichtet."
- Verwaltung (`benutzer.html`): Panel „Mitarbeiter-Zugang („Ticket erstellen"
  auf der Startseite)", Button „Mitarbeiter-Zugang deaktivieren", Meldungs-
  und Bestätigungstexte entsprechend.
- Anzeigename auf Ticket-Formular/Status: `"Guestuser AuCom"` →
  **„Mitarbeiter AuCom"**.
- Actor in Audit/Kommentaren für Sitzungen ohne Identität: `'Gast'` →
  **`'Mitarbeiter'`**.

### 2. URLs

| Alt | Neu | Übergang |
|---|---|---|
| `/gast` (GET/POST) | `/mitarbeiter` | `/gast` → Redirect auf `/mitarbeiter` (Lesezeichen) |
| `/gast/logout` | `/mitarbeiter/logout` | kein Redirect nötig |
| `/api/gast/tickets` | `/api/mitarbeiter/tickets` | nur intern vom Formular aufgerufen |
| `/api/guest`, `/api/guest/password` | `/api/mitarbeiter`, `/api/mitarbeiter/password` | nur intern vom Admin-Panel aufgerufen |

### 3. Code & Dateien (Identifier englisch, wie im Rest der Codebase)

- `dev.py`: `guest_*` → `staff_*` (`load_staff`, `staff_configured`,
  `staff_epoch`, `set_staff_password`, `clear_staff_password`,
  `staff_session_valid`), `GUEST_TITLE` → `STAFF_TITLE`, `_guest_lock` →
  `_staff_lock`, Routen-Handler und Rate-Limit-Key entsprechend.
- Session-Keys: `guest`/`guest_epoch` → `staff`/`staff_epoch`. Aktive
  Gast-Sitzungen werden dadurch ungültig — einmalige Neuanmeldung, akzeptiert.
- `db.py`: `get_guest`/`save_guest` → `get_staff`/`save_staff`.
- Templates: `gast_login.html` → `mitarbeiter_login.html`,
  `gast_ticket.html` → `mitarbeiter_ticket.html`.
- Ticketfeld `source`: neue Tickets `"mitarbeiter"` statt `"gast"` (wird
  nirgends angezeigt, nur gespeichert).

### 4. Datenbank-Migration

kv-Key `guest` → `staff`: einmalige Umbenennung in `db.init_db()` (wenn
`staff` fehlt und `guest` existiert, Zeile umschlüsseln). Das gesetzte
Passwort und die Epoch bleiben erhalten — nach dem Deploy muss niemand etwas
neu einrichten.

### 5. Doku & Release

- `README.md`, `DEPLOY-AZURE.md`, `config.example.ini`-Kommentare anpassen.
- Release als Teil von **v0.8.0** (gemeinsam mit Screenshots und
  Langzeitarchiv): ein CHANGELOG-Eintrag `## [0.8.0]`, `version.py` → `0.8.0`,
  Release-Commit `v0.8.0: …`, Tag `v0.8.0` — erst wenn alle drei Teile
  umgesetzt sind.

## Fehlerbehandlung / Randfälle

- **Alte Lesezeichen auf `/gast`**: Redirect auf `/mitarbeiter`.
- **Laufende Gast-Sitzungen beim Deploy**: Session-Key-Wechsel beendet sie;
  Nutzer landen auf der Passwort-Seite und melden sich einmal neu an.
- **DB ohne `guest`-Key** (frische Instanz): Migration ist No-op.
- **Dev-Modus** (`REQUIRE_LOGIN` aus): Verhalten unverändert — Team-Check
  erlaubt Ticket-Erstellung weiterhin ohne Passwort.

## Tests

- `tests/test_auth.py` auf neue Routen/Funktionsnamen umstellen
  (Mitarbeiter-Flow mit richtigem/falschem Passwort).
- Neu: Redirect-Test `/gast` → `/mitarbeiter`.
- Neu: Migrationstest — kv-Key `guest` mit Passwort-Hash wird zu `staff`,
  Hash und Epoch bleiben erhalten.
