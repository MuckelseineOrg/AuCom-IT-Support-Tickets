# Langzeitarchiv: automatische Auslagerung nach 90 Tagen — Design

Datum: 2026-07-02 · Zielversion: **v0.8.0** (gemeinsames Release mit
Umbenennung Mitarbeiter-Zugang und Screenshots)

## Problem

Gelöste Tickets („Erledigt"/„Nicht lösbar") bleiben heute unbegrenzt in der
App-Datenbank — das Archiv ist nur eine Status-Ansicht derselben Tabelle. Die
aktive DB wächst unbegrenzt (künftig verstärkt durch Bild-Anhänge), alte
Tickets sollen aber nachschlagbar bleiben.

## Ziel

Gelöste Tickets werden **90 Tage nach ihrer Lösung** automatisch aus der
App-DB entfernt und in eine separate Archivdatei verschoben, die in der App
read-only durchsuchbar bleibt.

## Entwurf

### Neuer Zeitstempel `geloest_am`

- Wird serverseitig gesetzt, wenn der Status auf „Erledigt" oder
  „Nicht lösbar" wechselt; beim Zurücksetzen auf „Offen" gelöscht. Bleibt
  beim erneuten Speichern ohne Statuswechsel erhalten.
- **Migration:** bestehende Tickets im Archiv-Status ohne `geloest_am`
  erhalten beim ersten App-Start den Migrationszeitpunkt — sie laufen also
  90 Tage ab Deploy, statt sofort ausgelagert zu werden.

### Archivdatei

- Separate SQLite-Datei **`archive.db`** im DATA_DIR (neben `app.db`),
  gleiche Struktur: Tickets-Tabelle + `attachments`. Zugriff über `db.py`
  (zweite Engine), angelegt beim ersten Sweep.
- Betrieb bei `DATABASE_URL` (Nicht-SQLite): das Langzeitarchiv bleibt
  SQLite im DATA_DIR — bewusst einfach; bei Scale-out auf mehrere Instanzen
  muss das Konzept ohnehin neu bewertet werden (wie das SQLite-Backup heute).

### Täglicher Sweep

- Beim **ersten Request des Tages** (Vergleich mit kv-Key `last_sweep`,
  unter Lock, doppelte Ausführung ausgeschlossen) läuft der Sweep:
  1. Tickets mit `geloest_am` älter als **90 Tage** samt ihrer Attachments
     in `archive.db` kopieren (idempotent: vorhandene IDs überspringen).
  2. Nach erfolgreichem Kopieren aus der App-DB löschen.
  3. Verwaiste Attachments aufräumen (siehe Screenshots-Spec).
  4. Audit-Eintrag mit Anzahl und Ticketnummern.
- Kein externer Cron/WebJob nötig — App Service, 1 Instanz, 1 Worker; bei
  ausbleibenden Requests verschiebt sich der Sweep harmlos auf den nächsten
  Zugriff.

### Read-only-Ansicht „Langzeitarchiv"

- Neue Seite `/langzeitarchiv` (Team/Admin) auf Basis der Dashboard-Ansicht:
  Suche/Filter wie im Archiv, Detail-Popup **ohne** Editierfunktionen
  (keine Status-/Feld-Änderung, keine Kommentare, kein Löschen).
- Bilder ausgelagerter Tickets liefert `GET /api/archiv/bilder/<id>` aus der
  `archive.db` (nur Team).
- Es gibt bewusst **keinen Weg zurück**: ausgelagerte Tickets können nicht
  reaktiviert werden (YAGNI; bei Bedarf späteres Feature).

### Backup

- In der Verwaltung neben „Datensicherung" (app.db) ein zweiter Download
  **„Langzeitarchiv sichern"** (`GET /api/backup?archiv=1`), gleicher
  Mechanismus (SQLite-Online-Backup, Audit-Eintrag). Existiert noch keine
  `archive.db`, antwortet der Endpoint 404 mit klarer Meldung.

## Randfälle

- Ticket wird nach Lösung wieder geöffnet → `geloest_am` wird gelöscht, die
  Frist beginnt bei erneuter Lösung neu.
- Sweep-Absturz zwischen Kopieren und Löschen → nächster Sweep überspringt
  bereits kopierte IDs und löscht nach (keine Duplikate, kein Verlust).
- Manuelles Löschen im aktiven Archiv bleibt möglich (wie heute) — endgültig,
  ohne Auslagerung.
- Leere `archive.db`-Seite: „Noch keine ausgelagerten Tickets."

## Tests

- `geloest_am` wird bei Statuswechsel gesetzt/gelöscht und überlebt
  unveränderte Saves.
- Sweep verschiebt nur Tickets älter als 90 Tage, samt Attachments;
  App-DB danach ohne, `archive.db` mit den Tickets; Idempotenz bei
  Wiederholung.
- Migration setzt `geloest_am` für Alt-Tickets im Archiv-Status.
- `/langzeitarchiv` nur für Team (403 ohne Rolle); Schreib-Endpoints für
  ausgelagerte Tickets existieren nicht.
- Backup-Endpoint mit `archiv=1` liefert die Archivdatei, 404 ohne Datei.
