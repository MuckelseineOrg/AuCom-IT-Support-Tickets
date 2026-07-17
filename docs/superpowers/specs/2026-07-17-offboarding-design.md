# Offboarding-Modul — Design

**Datum:** 2026-07-17 · **Status:** abgestimmt, Umsetzung in Phasen

App-internes Offboarding als **Checklisten-/Planner-Modul** (ersetzt den
SharePoint-„Offboarding Planner IT"). Pro austretende Person ein Fall, der eine
admin-editierbare Task-Vorlage instanziiert; das Team hakt die Aufgaben ab.
Nur für Team/Admin. Erledigte On- und Offboardings wandern — wie Tickets — nach
90 Tagen ins Langzeitarchiv.

## Ziele / Nicht-Ziele

- **Ziel:** In-App-Offboarding als Checkliste (Buckets + abhakbare Tasks aus der
  bestehenden CSV), pro Fall pflegbare Task-Details (Ansprechpartner, Deadline,
  Notiz, Erledigt), auto-abgeleiteter Gesamt-Status, admin-editierbare
  Task-Vorlage, Team-Übersicht + Detail; Dashboard-Einstieg statt der
  Fehler/Aufgabe-Zählerkacheln; Retention/Archiv für On- **und** Offboarding.
- **Nicht-Ziel:** automatische Provisionierung/Deprovisionierung von Konten;
  Datei-Uploads; E-Mail-Versand aus den Tasks; Rollen außerhalb Team/Admin
  (kein Einreichen durch Abteilungsleiter — anders als Onboarding).

## Datenmodell

### Vorlage (kv-Store `offboarding_vorlage`, admin-editierbar)

Geordnete Task-Liste; fehlt der Eintrag, wird die Default-Vorlage (unten,
aus der CSV) geseedet.

```
{ "id": "<hex>", "bucket": "Benutzer Zugänge",
  "titel": "Datenzugriffe und Zugänge sperren",
  "arbeitsschritte": "• Postfach umwandeln\n• Automatische Antwort erstellen",
  "ansprechpartner": ["moritz.fleuter@aucom.com", "jonathan.huerkamp@aucom.com"],
  "notiz": "" }
```

- `bucket`: Freitext, leer erlaubt (Gruppierung in der UI; leere = „Allgemein").
- `ansprechpartner`: Liste von Freitext-Einträgen (i. d. R. E-Mail-Adressen; **kein**
  Dropdown-Zwang, da nicht alle Ansprechpartner im Team-Rollenkreis sind).
- `notiz`: optionaler Default-Text je Task (z. B. Auto-Antwort-Vorlage).

### Fall (neue Tabelle `offboarding_t`, analog `onboarding_t`, JSON je Zeile)

```
{ "id", "nr", "name", "austrittsdatum", "notiz",
  "erstellt_von", "datum",
  "status": "Offen|In Bearbeitung|Erledigt", "geloest_am": null,
  "tasks": [
    { "bucket", "titel", "arbeitsschritte",   // Snapshot aus der Vorlage
      "ansprechpartner": [..], "deadline": "", "erledigt": false, "notiz": "" }
  ] }
```

- Beim Anlegen werden die Vorlagen-Tasks **kopiert** (Snapshot). Spätere
  Vorlagen-Änderungen berühren laufende Fälle nicht (echte Planner-Instanz).
- Pro Fall editierbar: `erledigt`, `notiz`, `ansprechpartner`, `deadline`.
  `bucket/titel/arbeitsschritte` stammen aus dem Snapshot und sind im Fall fest.
- `name` (Pflicht) = austretende Person; `austrittsdatum` (optional, ISO
  `JJJJ-MM-TT`); `notiz` (optional, Fall-Ebene).
- `erstellt_von` + `datum` serverseitig aus Identität/Uhr; `nr` monotone
  laufende Nummer (eigener kv-Counter, nie wiederverwendet).

### Auto-Status

Aus dem Task-Fortschritt abgeleitet, bei jedem PATCH neu berechnet:

- keine Task erledigt → **Offen**
- einige erledigt → **In Bearbeitung**
- **alle** erledigt → **Erledigt**, setzt `geloest_am = jetzt`
- Haken zurücknehmen nach „Erledigt" → zurück auf „In Bearbeitung",
  `geloest_am` wird gelöscht (analog Ticket-Reopen).

Ein Fall braucht ≥ 1 Task; ein Fall ohne Tasks kann nicht „Erledigt" werden.

## Default-Vorlage (aus `Offboarding Planner IT - BackUp.csv`)

| Bucket | Titel | Arbeitsschritte | Ansprechpartner (Default) |
|---|---|---|---|
| *(leer)* | Mail an Vorgesetzten | • Hatte der Mitarbeiter weitere Zugänge auf externen Plattformen?<br>• Was hatte der Mitarbeiter alles für Hardware? | — (Abteilungsleiter) |
| Geräte Rückgabe | Rückgabe Arbeitsmittel und -geräte | • Rückgabe Laptop, Zubehör, Handy | moritz, jonathan, tobias, alex |
| Benutzer Zugänge | Datenzugriffe und Zugänge sperren | • Postfach umwandeln<br>• Automatische Antwort erstellen | moritz, jonathan, tobias |
| Benutzer Zugänge | Datenzugriffe und Zugänge sperren | • Anmeldung in M365 Admin Center sperren / in Entra prüfen | moritz, jonathan, tobias |
| Benutzer Zugänge | Datenzugriffe und Zugänge sperren | • Epicor | moritz, jonathan, tobias |
| Benutzer Zugänge | Datenzugriffe und Zugänge sperren | • d.velop<br>• Pipedrive<br>• Tepcon - Instructor | moritz, jonathan, tobias |
| Benutzer Zugänge | Datenzugriffe und Zugänge sperren | • Kenntnisse über Admin-Zugänge oder Shared User | jonathan, tobias |
| Lizenzen | Lizenzen entziehen | • M365 Lizenzen | moritz, jonathan, tobias |
| Lizenzen | Lizenzen entziehen | • Acrobat Pro<br>• ChatGPT<br>• CoPilot<br>• Claude | jonathan, tobias |
| Lizenzen | Lizenzen entziehen | • Watchguard deinstallieren<br>• NinjaOne deinstallieren | moritz, jonathan, tobias |
| Geräte Bereinigung | Geräte zurücksetzen | • iPhone zurücksetzen | moritz, jonathan |
| Geräte Bereinigung | Geräte zurücksetzen | • Primären Benutzer entfernen<br>• Laptop wipen | moritz, alex |

Die Auto-Antwort-Vorlage (langer CSV-Notiz-Text bei „Postfach umwandeln") wird
als Default-`notiz` dieser Task hinterlegt. Ansprechpartner-Kürzel oben stehen
für die vollen UPNs aus der CSV (`vorname.nachname@aucom.com`).

## Seiten & Zugriff

| Route | Wer | Zweck |
|---|---|---|
| `GET /offboarding` | Team | Übersicht: Name, Austrittsdatum, Fortschritt (x/n), Status + Status-Filter |
| Detail (in der Übersicht) | Team | Tasks nach Bucket gruppiert, abhaken + Notiz/Ansprechpartner/Deadline setzen |
| `GET /offboarding/neu` | Team | Fall anlegen (Name + Austrittsdatum + Notiz) |
| `POST /api/offboarding` | Team | Fall anlegen (instanziiert Tasks aus der Vorlage) |
| `GET /api/offboarding` | Team | Liste aller Fälle |
| `PATCH /api/offboarding/<id>` | Team | Task-Felder ändern; Status serverseitig neu berechnen |
| `GET /offboarding/vorlage` | Admin | Vorlagen-Editor (Tasks hinzufügen/entfernen/umsortieren) |
| `GET/PUT /api/offboarding/vorlage` | Admin | Vorlage lesen/speichern |

- Alle Zeitstempel/Identität serverseitig; Aktionen ins Audit-Log.

## Validierung

- Fall anlegen: `name` Pflicht (nicht leer, Längenobergrenze wie Onboarding);
  `austrittsdatum` optional, wenn gesetzt ISO `JJJJ-MM-TT`.
- PATCH: nur bekannte Task-Indizes; `erledigt` bool; `deadline` leer oder ISO;
  Freitext-Längen begrenzt.
- Vorlage: ≥ 1 Task; jede Task braucht `titel`; `bucket`/`arbeitsschritte`
  optional; `ansprechpartner` Liste von Texten.

## Dashboard-Umbau

- Summary-Kacheln **⚠️ Fehler** und **🗒️ Aufgaben** entfernen (inkl. der jetzt
  verwaisten JS, die `count-fehler`/`count-aufgabe` befüllt).
- Zwei klickbare Kacheln **🧑‍💼 Onboarding** und **👋 Offboarding** ergänzen →
  öffnen die jeweilige Übersicht; Zahl = offene Fälle (Status ≠ Erledigt),
  gelesen aus den Team-Listen-Endpunkten.
- Bisherigen Onboarding-Nav-Button entfernen (durch die Kachel redundant).
- Verbleibende Kacheln: Gesamt · Onboarding · Offboarding · Nicht zugewiesen ·
  Meine offenen.
- Nur `page='main'`; die Archiv-Ansicht bleibt unverändert.

## Retention / Langzeitarchiv

Bestehender Mechanismus für Tickets (`SWEEP_AFTER_DAYS = 90`, `run_sweep` im
täglichen `_daily_sweep`, zweite SQLite-Datei `archive.db`) wird auf beide
Module ausgeweitet.

- **Onboarding** bekommt `geloest_am`: gesetzt beim Wechsel auf Status
  „Erledigt" (im PATCH), gelöscht beim Zurücksetzen. **Backfill** „jetzt" für
  bestehende erledigte Onboardings (analog `_backfill_geloest_am` bei Tickets →
  laufen 90 Tage nach Deploy aus statt sofort).
- **Offboarding** `geloest_am` kommt aus der Auto-Status-Logik.
- `run_sweep` erweitert: erledigte On-/Offboardings mit `geloest_am` älter als
  90 Tage → nach `archive.db`. Neue Archiv-Tabellen `archive_onboarding_t`,
  `archive_offboarding_t` (kein Anhang-Handling nötig, daher simpler als
  Tickets). Kopieren-dann-löschen wie bei Tickets.
- **Archiv-Ansicht** (optional, letzte Phase): read-only Toggle „Langzeitarchiv"
  in beiden Übersichten, liest aus den Archiv-Tabellen. Ohne diese Phase sind
  archivierte Fälle nur noch im Backup-Download enthalten.

## Phasenplan

Jede Phase wird getestet (Server-TDD, wo möglich) und einzeln committet.

1. **Persistenz** — `offboarding_t` + Nr-Counter + get/save in `db.py`;
   Archiv-Tabellen `archive_onboarding_t`/`archive_offboarding_t` + copy/getter.
2. **Offboarding-Kern** — Default-Vorlage (CSV-Seed), `get_offboarding_vorlage`,
   Fall anlegen (`POST`), `PATCH` mit Auto-Status-Neuberechnung, Übersicht +
   Detail (nach Bucket gruppiert, Checkboxen), Validierung.
3. **Admin-Vorlagen-Editor** — Tasks hinzufügen/entfernen/umsortieren,
   Titel/Bucket/Arbeitsschritte/Ansprechpartner/Notiz ändern.
4. **Retention** — Onboarding-`geloest_am` + Backfill; `run_sweep` +
   Archiv-Tabellen für beide Module.
5. **Dashboard-Umbau** — Zählerkacheln durch On-/Offboarding-Kacheln ersetzen,
   alten Onboarding-Nav-Button entfernen.
6. **(optional)** Langzeitarchiv-Ansicht in beiden Übersichten.

## Versionierung

Neues Modul → **Minor**: `v1.3.0`. CHANGELOG-Eintrag beim Release
(Keep a Changelog, Deutsch, Kategorien Hinzugefügt/Geändert).
