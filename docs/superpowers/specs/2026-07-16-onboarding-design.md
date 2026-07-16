# Onboarding-Modul — Design

**Datum:** 2026-07-16 · **Status:** abgestimmt, Umsetzung in Phasen

Ersetzt das bisherige Microsoft-Forms-„IT-Onboarding" durch ein App-internes
Modul: ein für alle angemeldeten Nutzer einreichbares Formular, dessen Felder
Admins selbst pflegen, plus eine Team-Übersicht mit Detailansicht und Status.

## Ziele / Nicht-Ziele

- **Ziel:** In-App-Onboarding-Formular (Inhalt aus dem bestehenden MS-Form,
  **ohne** die VPN-Frage), Einreichungen als eigene Liste (kein Ticket),
  Team-Übersicht + Detail + Status, Admin-editierbare Feldliste, Nav-Tab neben
  der Wissensdatenbank.
- **Nicht-Ziel:** automatische Benutzeranlage/Provisionierung; Datei-Uploads;
  nachträgliches Editieren der eingereichten Antworten (nur Status änderbar);
  die VPN-Frage (Feld 16 des MS-Forms).

## Datenmodell

**Formulardefinition** (im kv-Store, ein Eintrag; admin-editierbar). Geordnete
Liste von Feldern:

```
{ "id": "startdatum", "label": "Startdatum", "typ": "datum",
  "pflicht": true, "hinweis": "Datum des 1. Arbeitstags",
  "optionen": [], "bedingung": null }
```

- **Feldtypen:** `text`, `textarea`, `datum`, `einfachauswahl` (Radio),
  `mehrfachauswahl` (Checkbox).
- `optionen`: nur bei `einfachauswahl`/`mehrfachauswahl`.
- `bedingung` (optional): `{ "feld": "<id>", "wert": "<option>" }` — Feld wird
  nur angezeigt/geprüft, wenn das referenzierte Feld diesen Wert hat.
- Fehlt der kv-Eintrag, wird die **Default-Definition** (unten) geseedet.

**Einreichungen** (neue Tabelle `onboarding_t`, analog `tickets_t`, JSON je Zeile):

```
{ "id", "nr", "eingereicht_von", "datum",
  "status": "Neu|In Bearbeitung|Erledigt",
  "antworten": { "<feldId>": <wert> } }
```

- `wert`: String (text/textarea/datum/einfachauswahl) oder Liste
  (mehrfachauswahl).
- `eingereicht_von` + `datum` serverseitig aus Identität/Uhr.

## Default-Feldliste (aus dem MS-Form, ohne Feld 16 VPN)

| id | Label | Typ | Optionen / Bedingung |
|---|---|---|---|
| vorname | Vorname | text | Pflicht |
| nachname | Nachname | text | Pflicht |
| geburtsdatum | Geburtsdatum | datum | Pflicht |
| startdatum | Startdatum | datum | Pflicht, Hinweis „1. Arbeitstag" |
| job_titel | Job-Titel | text | Pflicht, Hinweis „auf Englisch" |
| abteilung | Abteilung | einfachauswahl | 24 Abteilungen (s. MS-Form) |
| vorgesetzter | Direkter Vorgesetzter | text | Pflicht |
| epicor_ref | Referenzbenutzer Epicor | text | Pflicht |
| teams | Mitgliedschaft in welchen Teams? | textarea | Pflicht |
| notebook | Welches Notebook? | mehrfachauswahl | Normales office Notebook / Sonstiges |
| zubehoer | Zubehör | mehrfachauswahl | Smartphone / Maus / Tastatur / Sonstiges |
| headset | Headset? | einfachauswahl | Ja / Nein |
| headset_typ | Welches Headset? | einfachauswahl | Over Ear kabelgebunden / Over Ear kabellos / In Ear kabellos — **Bedingung: headset=Ja** |
| arbeitsplatz | Arbeitsplatz | einfachauswahl | Bestehend / Neu |
| arbeitsplatz_wo | Wo ist der neue Arbeitsplatz? | textarea | **Bedingung: arbeitsplatz=Neu** |
| m365_lizenz | Microsoft 365 Lizenz | einfachauswahl | Business Premium / Exchange Online |
| sonstige_infos | Sonstige Informationen | textarea | Pflicht |

## Seiten & Zugriff

| Route | Wer | Zweck |
|---|---|---|
| `GET /onboarding/neu` + `POST /api/onboarding` | alle Angemeldeten | Formular aus Definition rendern / einreichen |
| `GET /onboarding` | Team | Übersicht (Name, Startdatum, Abteilung, Status) + Status-Filter |
| Detail (im Overview) | Team | alle Antworten, Status ändern |
| `GET /onboarding/formular` + Editor-API | Admin | Feldliste pflegen |

- Nav-Tab „Onboarding" neben „Wissensdatenbank" (für Team sichtbar).
- Alle Zeitstempel/Identität serverseitig; Aktionen ins Audit-Log.

## Validierung

- Pflichtfelder müssen befüllt sein — **konditionale Felder nur, wenn ihre
  Bedingung erfüllt ist**.
- `einfachauswahl`/`mehrfachauswahl`: Werte müssen aus den definierten Optionen
  stammen. `datum`: ISO `JJJJ-MM-TT`. Längenobergrenzen wie bei Tickets.

## Phasenplan

1. **Datenmodell + Einreichung** — `onboarding_t`, Default-Definition-Seed,
   `GET /onboarding/neu` (Formular aus Definition), `POST /api/onboarding`
   (Validierung inkl. Bedingungen). Server-TDD.
2. **Übersicht + Detail + Status + Nav-Tab** — Team-Liste, Detailansicht,
   Statuswechsel (Neu/In Bearbeitung/Erledigt), Filter.
3. **Admin-Form-Editor** — Felder hinzufügen/entfernen/umsortieren,
   Label/Typ/Pflicht/Optionen/Hinweis/Bedingung ändern.

Jede Phase wird getestet und einzeln committet.
