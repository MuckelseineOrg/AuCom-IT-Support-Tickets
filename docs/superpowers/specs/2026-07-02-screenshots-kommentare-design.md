# Screenshots in Kommentaren und Mitarbeiter-Formular — Design

Datum: 2026-07-02 · Zielversion: **v0.8.0** (gemeinsames Release mit
Umbenennung Mitarbeiter-Zugang und Langzeitarchiv)

## Problem

Fehlermeldungen lassen sich als Text schlecht beschreiben. Weder das IT-Team
(Kommentarboxen im Ticket-Detail-Popup) noch Mitarbeitende (Meldeformular)
können heute Screenshots anhängen.

## Ziel

Bilder an Kommentaren (Team) und an der Meldung (Mitarbeiter-Formular)
anhängen, anzeigen im Ticket-Detail-Popup, mit sinnvollen Grenzen und ohne
neuen Azure-Dienst.

## Entwurf

### Speicherung

Neue Tabelle `attachments` in der bestehenden SQLite-DB:

| Spalte | Inhalt |
|---|---|
| `id` | uuid4().hex |
| `ticket_id` | Ticket, zu dem das Bild gehört |
| `kommentar_id` | Kommentar-Referenz oder NULL (= hängt an der Meldung) |
| `filename` | Ursprünglicher Dateiname (bereinigt) |
| `mime` | image/png, image/jpeg, image/webp, image/gif |
| `size` | Bytes |
| `data` | Blob |
| `zeit` | Server-Zeitstempel |

In der DB statt im Dateisystem: der Backup-Snapshot (`/api/backup`) sichert
Bilder damit automatisch mit; die DB-Größe bleibt durch die
90-Tage-Auslagerung (Langzeitarchiv-Spec) begrenzt.

### Upload-Wege

- **Team, Ticket-Detail-Popup:** pro Kommentarbox Datei-Auswahl **und
  Einfügen aus der Zwischenablage (Strg+V)**. Ablauf: Bild sofort per
  `POST /api/tickets/<id>/bilder` (multipart) hochladen → Server antwortet mit
  Attachment-ID → Kommentar führt eine Liste `bilder: [id, …]`, die beim
  Speichern (bestehender PATCH mit Reconcile) mitgeschickt wird.
  `reconcile_comments` übernimmt nur IDs, die als Attachment des Tickets
  existieren; verwirft ein Kommentar-Update Bilder, werden die zugehörigen
  Attachment-Zeilen gelöscht.
- **Mitarbeiter-Formular:** Datei-Auswahl + Strg+V vor dem Absenden; das
  Formular sendet multipart (Felder + Bilder) an den bestehenden
  Erstell-Endpoint. Bilder hängen mit `kommentar_id = NULL` am Ticket und
  erscheinen im Detail-Popup bei der Meldung.

### Anzeige

- `GET /api/bilder/<id>` liefert das Bild (Content-Type aus `mime`,
  `Content-Disposition: inline`) — **nur für Team-Mitglieder**. Mitarbeitende
  können hochladen, aber nicht abrufen (kein Ausspähen fremder Anhänge über
  geratene IDs).
- Detail-Popup zeigt Thumbnails unter der Meldung bzw. unter jedem Kommentar;
  Klick öffnet das Bild in voller Größe (neuer Tab).

### Grenzen und Sicherheit

- Formate: PNG, JPEG, WebP, GIF. Prüfung an den **Magic Bytes**, nicht an
  Endung oder Client-MIME.
- Max. **5 MB pro Bild**, max. **3 Bilder pro Kommentar**, max. **5 Bilder
  pro Meldung**; `MAX_CONTENT_LENGTH` der App entsprechend setzen.
- Upload über den Mitarbeiter-Weg nur mit gültiger Mitarbeiter-Sitzung
  (gleiche Prüfung wie Ticket-Erstellung); Team-Weg nur mit Team-Rolle.
- Antwort-Header `X-Content-Type-Options: nosniff`; SVG ist bewusst nicht
  erlaubt (Skript-fähig).
- Uploads und Löschungen erscheinen im Audit-Protokoll.

### Löschverhalten

- Kommentar entfernt → seine Bilder werden gelöscht.
- Ticket gelöscht (Archiv) → alle Attachments des Tickets werden gelöscht.
- Auslagerung ins Langzeitarchiv → Attachments wandern mit (siehe
  Langzeitarchiv-Spec).

## Randfälle

- Zu großes/falsches Format → 400 mit klarer Fehlermeldung, Formular zeigt
  sie an; bereits gewählte gültige Bilder bleiben erhalten.
- Upload ohne zugehöriges Ticket (`ticket_id` unbekannt) → 404.
- Verwaiste Attachments (Upload ohne anschließendes Kommentar-Speichern):
  beim täglichen Sweep (Langzeitarchiv) mit aufräumen, wenn älter als 1 Tag
  und von keinem Kommentar referenziert und nicht an der Meldung hängend.

## Tests

- Upload/Abruf als Team, Upload als Mitarbeiter mit gültiger Sitzung,
  403/401 ohne Rolle bzw. Sitzung beim Abruf.
- Magic-Bytes-Prüfung (PNG akzeptiert, umbenannte EXE abgelehnt),
  Größen- und Anzahl-Limits.
- Kommentar-Reconcile: Bild-Referenzen überleben unverändertes Speichern;
  Kommentar-Löschung entfernt Attachments.
- Ticket-Löschung entfernt Attachments.
