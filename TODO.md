# TODO

Offene Aufgaben und Ideen für das Ticketsystem. Diese Liste wird laufend
gepflegt — **vor der Arbeit hier reinschauen** und Erledigtes abhaken.

Unter jedem Punkt steht der abgestimmte Umfang (Entscheidungen aus der Planung).

## Offen

- [x] **Hashtags entfernen** — auf Tickets etc. *(v0.9.4: Anzeige entfernt)*
  - Nur die **Anzeige** entfernen: `#`-Pills im Dashboard und im Detail-Modal
    raus (`templates/dashboard.html`).
  - `keywords` bleiben **intern** erhalten — sie speisen die automatische
    Typ-Klassifizierung (Fehler/Aufgabe) und die Volltextsuche.

- [ ] **MS-Login für alle Benutzer**
  - Geteiltes „Mitarbeiter"-Passwort **abschaffen**; jeder Tenant-Nutzer meldet
    direkt über Entra (Easy Auth steht in Prod ohnehin vor der App).
  - Melder-Name automatisch aus der Identität (UPN/Anzeigename) vorbelegen
    statt Freitext.
  - Neues Feld **„Ansprechpartner"** als *zusätzlicher Rückfrage-Kontakt*
    (freie Angabe, z. B. Name/Telefon/Abteilung) — Melder bleibt die fixe
    Entra-Identität.
  - Betrifft u. a.: Staff-Passwort-Flow (`dev.py` `/mitarbeiter*`, kv-Key
    `staff`), Meldeformular, Admin-Seite `/benutzer`.

- [ ] **Automatische Prio-Einschätzung** nach Schwere des Problems
  - **Regelbasiert**: feste Stichwort-/Muster-Liste im Text hebt die Prio
    (z. B. „Ausfall", „geht nicht", „dringend" → Hoch/Dringend). Deterministisch,
    kein externer Dienst.
  - **Aufgaben** bleiben Default **„Mittel"**.
  - Manuelle Übersteuerung durch das Team bleibt möglich.

- [ ] **Itemea-Mails in Aufgaben/Tickets umwandeln**
  - Eingang über **HTTP-Endpoint**: Postfachregel/Power Automate leitet Mails
    an einen neuen App-Endpoint weiter, der daraus Tickets erzeugt (kein
    Postfach-Polling).
  - **Filtern**: nur relevante Mails werden zu Tickets, andere (reine
    Info-Mails, Watchguard etc.) per Regel verworfen.

- [ ] **Wissensdatenbank**
  - Speist sich **aus gelösten Tickets**: beim Abschließen wird ein
    **Lösungstext** erfasst → **Pflichtfeld bei Status „Erledigt"**.
  - Gelöste Tickets mit Lösung bilden die **durchsuchbare** Wissensbasis
    (Suchfunktion). Kein separates Artikelsystem.

- [ ] **Onboarding-Forms**
  - Formular für **neue Mitarbeiter** (Konto, Hardware, Zugänge), das
    automatisch eine oder mehrere **Aufgaben/Tickets** fürs IT-Team erzeugt
    („Übergang zum Ticketsystem").

## Erledigt

- [x] **CLAUDE.md: Mehrere Entwickler** — Team-Abschnitt vorhanden
- [x] **CLAUDE.md: Verweis auf ToDo-Liste** ergänzt
