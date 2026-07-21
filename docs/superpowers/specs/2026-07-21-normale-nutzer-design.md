# Normale Nutzer: „Meine Tickets" + intern/extern-Kommentare — Design

**Datum:** 2026-07-21 · **Status:** abgestimmt · **Branch:** `normale-nutzer`

Jeder angemeldete Tenant-Nutzer bekommt eine eigene, minimale Ansicht seiner
selbst gemeldeten Tickets („Meine Tickets"). Ticket-Kommentare werden
**intern/extern** unterschieden: der Melder sieht nur externe (und seine
eigenen) Kommentare, das Team sieht alle. Der Melder kann selbst externe
Kommentare schreiben. Zusätzlich werden Kommentare **append-only** (nach dem
Speichern nicht mehr editier-/löschbar, rückwirkend für den Bestand).

## Ziele / Nicht-Ziele

- **Ziel:** Melder-Selfservice-Ansicht der eigenen Tickets mit
  Bearbeitungsstatus, Lösung, Bearbeiter und dem für ihn sichtbaren
  Kommentarverlauf; Melder kann externe Kommentare beitragen; Team kann
  Kommentare intern/extern markieren; Kommentar-Historie ist unveränderlich.
- **Nicht-Ziel:** Melder darf keine Ticketfelder ändern (nur Kommentar
  anhängen); keine internen Felder (Priorität, Deadline, Rücksprache, Schritte,
  interne Kommentare) sichtbar; Melder-Kommentare tragen **keine** Bilder;
  kein Umbau des Kommentar-Speichers auf eine eigene Tabelle (bleibt eingebettet
  im Ticket-JSON).

## Entscheidungen (aus der Abstimmung)

1. **Migration Bestand:** alle bereits gespeicherten Kommentare gelten als
   **intern** (`extern=false`). Kein versehentliches Offenlegen.
2. **Ticket-Zuordnung:** Match über den **Anzeigenamen**
   (`ticket.nutzer == principal_display_name()`). Kein UPN-Feld. Deckt Bestand
   ab; Namensgleichheit im kleinen Tenant vernachlässigbar.
3. **Team-Kommentar-Sichtbarkeit:** Default **intern**, pro Kommentar auf
   **extern** umschaltbar.
4. **Melder-Kommentar → Benachrichtigung:** Teams-Karte an die zugewiesenen
   Bearbeiter (@Mention) über den bestehenden `TEAMS_WEBHOOK_URL`.
   Fire-and-forget. Bei nicht zugewiesenem Ticket: Karte ohne Mention.
5. **Bilder in der Melder-Ansicht:** Melder **sieht** Bilder seiner eigenen
   Tickets (eigene Screenshots + Bilder externer Team-Kommentare) über einen
   melder-gescopten Endpoint. Melder-**Kommentare** sind reiner Text.

## Datenmodell

Pro Kommentar ein neues Feld `extern` (bool):

```
{ "id", "text", "bilder": [...], "zeit", "autor", "extern": false }
```

- `normalize_ticket` setzt `extern` per `setdefault(..., False)` — Bestand wird
  damit automatisch intern (Migrationsentscheidung 1).
- Melder-erzeugte Kommentare: `extern=true`, `autor = current_user()` (UPN).
- Team-erzeugte Kommentare: `extern` kommt aus der UI (Default false).

Keine weiteren Ticketfelder, keine neue Tabelle, kein UPN-Feld.

## Melder-Sichtbarkeit (Projektion)

Melder-sichtbare Felder eines Tickets:

| sichtbar | verborgen |
|---|---|
| `nr`, `fehler`, `nachricht`, `status`, `loesung`, `bearbeiter`, `mitbearbeiter`, `datum`, `bilder` (eigene Screenshots), Kommentare mit `extern=true` **oder** vom Melder selbst | `prioritaet`, `deadline`, `deadline_notified`, `ruecksprache`, `schritte`, `keywords`, `source`, `ansprechpartner`, interne Kommentare, `geloest_am` |

Die Projektion wird **serverseitig** gebaut (nicht clientseitig gefiltert), damit
interne Daten nie über die Leitung gehen.

Sichtbare Kommentare je Melder: `c.extern == true OR c.autor == current_user()`.
So sieht der Melder auch seine eigenen Beiträge, aber keine internen
Team-Notizen. In der Projektion wird `autor` als Anzeigename (`display_name()`)
ausgegeben, nicht als roher UPN.

## Neue Routen

Alle Melder-Routen prüfen: angemeldet, und das Ticket gehört dem Melder
(`ticket.nutzer == principal_display_name()`). Kein `team_required`.

- `GET /meine` — Seite „Meine Tickets" (neues Template `meine_tickets.html`,
  gleicher AuCom-Stil wie `wissen.html`/`langzeitarchiv.html`, Detail-Modal).
- `GET /api/meine/tickets` — Liste der eigenen Tickets als **Projektion**
  (nur sichtbare Felder, gefilterte Kommentare). Auch archivierte? Nein:
  nur Live-DB (Bestand im Langzeitarchiv bleibt Team-intern).
- `GET /api/meine/bilder/<att_id>` — liefert ein Bild **nur**, wenn seine ID zu
  den melder-sichtbaren Referenzen gehört: Ticket-`bilder` (eigene Screenshots)
  **oder** `bilder` eines extern/eigenen Kommentars eines eigenen Tickets; sonst
  404. Damit sind Bild-IDs interner Kommentare nicht abrufbar (auch nicht durch
  Raten — IDs sind zufälliges Hex und tauchen in der Projektion nie auf).
- `POST /api/meine/tickets/<id>/kommentar` — hängt **genau einen** externen
  Kommentar an (Body `{ "text": "..." }`), `extern=true`,
  `autor = current_user()`, nur bei eigenem Ticket. Längen-/Anzahl-Limits wie
  Team (`MAX_COMMENT_LEN`, `MAX_COMMENTS`). Löst die Teams-Benachrichtigung aus.

## Kommentar-Sperre (append-only, rückwirkend)

`reconcile_comments` wird angepasst:

- Bestehende Kommentare (per `id` in `old_comments`) sind **unveränderlich**:
  Text und Bilder werden aus dem gespeicherten Stand übernommen, eingehende
  Änderungen ignoriert. `zeit`, `autor`, `extern` bleiben.
- Bestehende Kommentare dürfen **nicht entfernt** werden: fehlt ein zuvor
  gespeicherter Kommentar im eingehenden Array, bleibt er erhalten.
- Nur **neue** Kommentare (unbekannte `id`) werden angehängt.
- Für Team-Kommentare wird beim Anlegen `extern` aus dem eingehenden Objekt
  übernommen (Default false); bei bestehenden bleibt der gespeicherte Wert.

Gilt für alle Kommentare (Team + Melder), rückwirkend auch für Bestand. Die
Team-UI entfernt die Bearbeiten-/Löschen-Bedienelemente an Kommentaren
(Server erzwingt es ohnehin).

## Team-UI (Detail-Dialog)

- Pro Kommentar ein Umschalter/Checkbox **intern ⇄ extern** (nur für **neue**
  Kommentare wählbar; bei gespeicherten fix angezeigt als Badge).
- Extern-Kommentare mit sichtbarem Badge („🌐 extern" o. ä.), interne neutral.
- Kein Bearbeiten/Löschen bestehender Kommentare mehr.

## Benachrichtigung

Neuer externer Melder-Kommentar → eine Teams-Karte über `TEAMS_WEBHOOK_URL`
(fire-and-forget, wie `notify_teams`). Adressiert die zugewiesenen Bearbeiter
per @Mention (Primär + Mitbearbeiter, sofern UPN bekannt — wie in
`_teams_payload`). Inhalt: Ticket-Nr./Betreff, Melder, Kommentartext (gekürzt),
Link zum Ticket. Kein Versand ohne Webhook-URL.

## Landing

Neuer Button „Meine Tickets" (`/meine`) auf `landing.html` für **jeden**
angemeldeten Nutzer (auch Team/Admin — sie sehen dort ihre selbst gemeldeten
Tickets). Reiht sich in die bestehenden `choice`-Buttons ein.

## Tests (TDD)

- `normalize_ticket` setzt `extern=false` auf Bestandskommentaren.
- `/api/meine/tickets`: liefert nur eigene Tickets; enthält **keine** internen
  Felder; enthält nur externe + eigene Kommentare, keine internen Team-Notizen.
- `/api/meine/bilder/<id>`: eigenes Ticket-Bild 200, fremdes 404.
- `POST /api/meine/tickets/<id>/kommentar`: hängt Kommentar mit `extern=true` und
  Autor an; fremdes Ticket 403/404; Längenlimit 400.
- Kommentar-Sperre: PATCH mit geändertem Text eines bestehenden Kommentars lässt
  den Text unverändert; Weglassen eines bestehenden Kommentars entfernt ihn
  nicht; neuer Kommentar wird angehängt.
- Team-Kommentar mit `extern=true` wird gespeichert und in der Melder-Projektion
  sichtbar; ohne Flag intern und in der Projektion unsichtbar.
- Notification-Payload: Melder-Kommentar erzeugt eine Teams-Karte mit
  @Mention der Bearbeiter (Payload-Test, kein echter Versand).

## Umsetzungsreihenfolge

1. Datenmodell (`extern` + `normalize_ticket`) + Kommentar-Sperre in
   `reconcile_comments` — verify: Sperr- und Migrations-Tests grün.
2. Melder-API (`/api/meine/tickets`, `/bilder`, `/kommentar`) mit Projektion —
   verify: Projektions-/Scope-/Append-Tests grün.
3. Benachrichtigung bei Melder-Kommentar — verify: Payload-Test grün.
4. Team-UI (intern/extern-Toggle, Badge, kein Edit/Delete) + Melder-Template
   + Landing-Button — verify: manuell + bestehende Tests grün.
5. Release-Pflege (Version, CHANGELOG, TODO/HANDOVER).
