# Design: Supporter-Workflow v0.9.0

**Datum:** 2026-07-06 · **Branch:** `new-features` · **Status:** vom Nutzer freigegeben

Drei Pakete, damit die vier Bearbeiter (Alex, Jonathan, Moritz, Tobias) im
Dashboard schneller triagieren und den Bearbeitungsstand sehen: erweitertes
Statusmodell (B), Triage-Quick-Wins (A), Alter/Priorität sichtbar (D).
Deep-Links/Teams-Button (C) und Wiedervorlage/Melder-Benachrichtigung (E)
wurden bewusst zurückgestellt.

## 1. Statusmodell (Paket B)

- `STATUS = ["Offen", "In Arbeit", "Wartet", "Erledigt", "Nicht lösbar"]`
  (dev.py). Neue Konstante `OPEN_STATUS = ["Offen", "In Arbeit", "Wartet"]`;
  `bucket_status("offen")` liefert `OPEN_STATUS`, `archiv` und `alle`
  unverändert.
- **Semantik:** „In Arbeit" = ein Supporter kümmert sich aktiv; „Wartet" =
  blockiert durch Rückmeldung (Nutzer/Lieferant). Beide zählen als offen:
  kein `geloest_am`, kein Archiv-Sweep. Nur Erledigt/Nicht lösbar setzen
  `geloest_am` (bestehende Logik über `ARCHIVE_STATUS`, unverändert).
- **Auto-Zuweisung serverseitig:** Im PATCH-Handler: Wechselt der Status auf
  „In Arbeit" und ist `bearbeiter` (nach Anwendung der übrigen Felder des
  Requests) leer, wird `display_name(current_user())` gesetzt, sofern der
  Name in `ASSIGNEES` steht. Der Audit-Eintrag enthält die automatische
  Zuweisung als eigene Änderung (`bearbeiter: – → Moritz (automatisch)`).
  Ein bereits gesetzter Bearbeiter wird nie überschrieben.
- **Migration:** keine — Bestandstickets behalten „Offen" (`normalize_ticket`
  unverändert).

### Dashboard-UI

- **Status-Dropdown** als viertes Element der `ticket-controls` (nur
  Dashboard, nicht Archiv), Optionen = `OPEN_STATUS` aus `/api/config`
  (`status`-Liste, gefiltert auf die offenen drei). Erledigt/Nicht lösbar
  weiterhin ausschließlich über die Aktions-Buttons ✓/⊘.
- **Status-Badge** auf der Dashboard-Karte und im Modal-Kopf für
  „In Arbeit" (🔧) und „Wartet" (⏸); „Offen" bleibt ohne Badge.
  `STATUS_ICON`/`STATUS_CLASS` im Template werden erweitert, CSS-Klassen
  `status-inarbeit`, `status-wartet`.
- **Status-Filter** in der Sidebar auch im Dashboard (Sektion „Nach Status"
  mit den drei offenen Status; Archiv behält seine zwei). Zählung über das
  vorhandene `by_status` im Summary.

## 2. Triage-Quick-Wins (Paket A)

- **„Mir zuweisen"-Button** in den Karten-Aktionen (nur Dashboard), sichtbar
  nur wenn `bearbeiter` leer UND der angemeldete Anzeigename in
  `config.bearbeiter` enthalten ist. Klick = vorhandener PATCH
  (`bearbeiter = Anzeigename`). Das Template injiziert dafür
  `CURRENT_USER_NAME` (= `current_user`, Anzeigename wie „Moritz") ins JS.
- **„Übernehmen" im Benachrichtigungs-Popup** (`static/js/ticket-notify.js`):
  pro nicht zugewiesenem Ticket ein Button; PATCH wie oben. Erfolg ersetzt
  den Button durch „✓ übernommen", Fehler zeigt eine kurze Meldung im
  Eintrag. Wichtig: Für den Vergleich bleibt der kleingeschriebene Name,
  für den PATCH-Wert wird der Original-Anzeigename aus `data-current-user`
  verwendet (Validierung gegen `ASSIGNEES` ist exakt).
- **Quick-Filter-Chips** über der Ticketliste (nur Dashboard):
  „Alle · Meine · Nicht zugewiesen". Chips setzen
  `activeFilters.bearbeiter` (Meine = {Anzeigename}, Nicht zugewiesen =
  {""}, Alle = leeren) — dieselbe Logik wie die Sidebar-Checkboxen, die
  Checkbox-Darstellung bleibt synchron (Re-Render der Filter).
- **Zwei neue Stat-Kacheln** „Nicht zugewiesen" und „Meine offenen"
  (Werte aus `summary.by_bearbeiter[""]` bzw. `[Anzeigename]`, Bucket
  „offen"). Klick auf die Kachel aktiviert den passenden Chip; die Kacheln
  Gesamt/Fehler/Aufgaben bleiben.

## 3. Alter & Priorität (Paket D)

- **Alters-Anzeige** auf der Dashboard-Karte neben der Uhrzeit:
  „· offen seit X Tagen" ab 1 Tag (Kalendertage aus `ticket.datum`,
  client-seitig). Ab **7 Tagen** zusätzlich ⏰ und Orange
  (`.ticket-age.old`). Nicht im Archiv.
- **Sortierung „Nach Priorität"** als dritte Option im Sortier-Dropdown:
  statt Tagesgruppen vier Prioritätsgruppen (Dringend → Hoch → Mittel →
  Niedrig, Gruppenkopf mit Anzahl), innerhalb neueste zuerst. Tagesgruppen
  bleiben Standard („Neueste zuerst").

## 4. Rahmen

- **Version:** 0.9.0 (Minor), CHANGELOG-Eintrag (Hinzugefügt/Geändert).
- **Tests (pytest):** neue Status im `offen`-Bucket und in der Validierung;
  Auto-Zuweisung (leer → gesetzt; belegt → unverändert; Anzeigename nicht
  in ASSIGNEES → keine Zuweisung; Dev-Modus-Actor „lokal" → keine
  Zuweisung); `geloest_am` bleibt bei In Arbeit/Wartet `None` und wird beim
  Reopen (Archiv → In Arbeit) gelöscht; `/api/config` enthält die
  Statusliste.
- **Nicht-Ziele:** kein Umbau der Archiv-Seite, keine neuen Endpoints,
  keine Änderung am Langzeitarchiv-Sweep, keine JS-Tests (Projekt-Idiom:
  Inline-JS ohne eigene Tests).
