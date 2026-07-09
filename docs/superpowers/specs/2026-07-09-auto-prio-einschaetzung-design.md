# Design: Automatische Prio-Einschätzung

**Datum:** 2026-07-09 · **Branch:** `auto-prio-einschaetzung` · **Version:** 0.11.0 (Minor)

## Ziel

Neue Tickets bekommen die Priorität automatisch nach Schwere des Problems —
regelbasiert, deterministisch, kein externer Dienst. Analog zur bestehenden
`classify_type`.

## Entscheidungen (abgestimmt)

- **Eine Eskalationsstufe:** Schwere-Stichwort im Text → **Hoch**, sonst
  **Mittel**. „Dringend" setzt das Team weiterhin manuell.
- **Nur Fehler** werden eskaliert; **Aufgaben** bleiben immer **Mittel**.
- **Nur bei Erstellung** (in `add_ticket`); manuelle Prio-Änderung des Teams
  bleibt danach unangetastet (kein Neu-Berechnen bei Edits).
- Gilt für **beide** Anlage-Wege (Melder + Team), da beide durch `add_ticket`
  laufen. Keine Sonder-Anzeige („auto"); das Prio-Feld bleibt editierbar.

## Änderungen (dev.py)

- Neue kuratierte Liste `SEVERITY_KEYWORDS` (eigene Liste, **nicht** alle
  `ERROR_KEYWORDS` — „sehr langsam"/„bug" sollen nicht eskalieren):
  `ausfall`, `geht nicht mehr`, `geht nicht`, `kein zugriff`, `kein zugang`,
  `keine verbindung`, `abgestürzt`, `stürzt ab`, `bluescreen`, `bsod`,
  `produktion steht`, `alle betroffen`, `niemand kann`, `dringend`, `sofort`,
  `kritisch`, `notfall`.
- Neue Funktion `classify_priority(text, type_value)`:
  - `type_value == "Aufgabe"` → `DEFAULT_PRIORITY` ("Mittel").
  - sonst: Schwere-Stichwort im Text (Matching wie `extract_keywords`:
    `_fold` + Wortgrenze) → "Hoch", sonst "Mittel".
- `add_ticket`: `"prioritaet": classify_priority(message, type_value)` statt fix
  `DEFAULT_PRIORITY`.

## Tests (TDD)

- `classify_priority`: Fehler + Schwerewort → "Hoch"; Fehler ohne → "Mittel";
  Aufgabe (auch mit Schwerewort) → "Mittel".
- Anlage über `/api/tickets`: Fehler „Totalausfall Server" → `prioritaet`
  "Hoch"; harmloser Fehler → "Mittel"; Aufgabe → "Mittel".
- Manuelle Übersteuerung: PATCH `prioritaet` bleibt erhalten (add_ticket läuft
  bei Edits nicht erneut — durch bestehende PATCH-Logik ohnehin gegeben).

## Erfolgskriterien

- `python -m pytest` grün.
- Neue Fehler-Tickets mit Schwere-Stichwort landen auf "Hoch", der Rest auf
  "Mittel"; Aufgaben immer "Mittel"; manuelle Prio bleibt bestehen.

## Nicht im Scope

- Zweite Stufe „Dringend" automatisch (bewusst manuell).
- Neu-Bewertung bei Textänderung im Nachhinein.
