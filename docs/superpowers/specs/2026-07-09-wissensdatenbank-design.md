# Design: Wissensdatenbank

**Datum:** 2026-07-09 · **Branch:** `wissensdatenbank` · **Version:** 1.0.0 (Major, ausdrücklich gewünscht)

## Ziel

Gelöste Tickets werden zur durchsuchbaren Wissensbasis. Beim Abschließen wird
ein **Lösungstext** erfasst (Pflichtfeld bei „Erledigt"); gelöste Tickets mit
Lösung sind über eine eigene Suchseite auffindbar — inkl. Langzeitarchiv.

## Entscheidungen (abgestimmt)

- **Eigene Seite `/wissen`** (Team-only) mit Suchfeld + Server-Endpoint.
- Suche **inkl. Langzeitarchiv** (`archive.db`), nicht nur aktuelle DB.
- Lösung ist **Pflicht nur bei „Erledigt"** (nicht „Nicht lösbar").

## Änderungen

### Datenfeld (dev.py / db.py)
- Neues Ticketfeld **`loesung`** (String, default `""`).
- `add_ticket`: `"loesung": ""` im Ticket-Dict.
- `normalize_ticket`: `setdefault("loesung", "")` (Bestandstickets).
- Neue Konstante `MAX_LOESUNG_LEN = 2000`.

### Erfassung + Pflicht (PATCH `/api/tickets/<id>`)
- `loesung` wird im PATCH akzeptiert (getrimmt, längenbegrenzt); Validierung in
  `validate_detail_fields` (Typ/Länge), Anwendung + Audit-Änderung im Handler.
- **Erzwingen (server-autoritativ):** vor `save_tickets` — ist der resultierende
  Status `"Erledigt"` und die resultierende `loesung` leer → **400**
  („Für ‚Erledigt' ist ein Lösungstext erforderlich.").

### Wissenssuche (neu)
- `GET /api/wissen?q=…` (team-only): sammelt Tickets aus `get_tickets()` **und**
  `get_archive_tickets()`, filtert auf `status == "Erledigt"` **und** nicht-leere
  `loesung`, Volltext-Match (gefaltet, Substring) über Betreff/Nachricht/Lösung.
  Dedupe per `id`, Sortierung nach Datum absteigend. Ohne `q`: ganze Basis.
- `GET /wissen` (team-only): rendert `templates/wissen.html` (Suchfeld + Treffer,
  JS holt `/api/wissen`).
- Nav-Link „Wissen" im Dashboard.

### Detail-Dialog (dashboard.html)
- Neue Sektion **„Lösung"** (Textarea, an `modalState.loesung` gebunden,
  `onchange="saveModal()"`); `openTicketModal` initialisiert `loesung`,
  `doSaveModal` sendet `loesung` mit. Read-only im Archiv.
- `updateTicket` (Inline-Status): bei nicht-ok Antwort die Server-Fehlermeldung
  anzeigen (alert) + neu laden — so lernt man „erst Lösung erfassen".

## Tests (TDD)
- PATCH status→„Erledigt" ohne Lösung → 400; mit Lösung (im selben PATCH) → ok;
  wenn Lösung bereits gespeichert → ok; „Nicht lösbar" ohne Lösung → ok.
- `loesung` zu lang → 400.
- `/api/wissen?q=` findet gelöstes Ticket per Stichwort aus dem Lösungstext,
  inkl. eines Archiv-Treffers; offene/ungelöste Tickets erscheinen nicht.
- **Bestehende Tests** anpassen, die auf „Erledigt" setzen (Lösung mitgeben).

## Erfolgskriterien
- `python -m pytest` grün.
- „Erledigt" ohne Lösung ist nicht möglich; `/wissen` findet gelöste Tickets
  (aktuell + Archiv) per Stichwort; offene Tickets tauchen nicht auf.

## Nicht im Scope
- Backfill für Bestands-Tickets ohne Lösung.
- Separates Artikelsystem / Kategorien / Tags.
