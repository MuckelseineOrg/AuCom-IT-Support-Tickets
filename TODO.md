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

- [x] **MS-Login für alle Benutzer** *(v0.10.0: umgesetzt)*
  - Geteiltes „Mitarbeiter"-Passwort **abgeschafft**; jeder Tenant-Nutzer meldet
    direkt über Entra (Easy Auth steht in Prod ohnehin vor der App).
  - Melder-Name fest aus der Identität (voller Anzeigename aus den
    Easy-Auth-Claims, Fallback UPN) statt Freitext.
  - Neues Feld **„Ansprechpartner"** als *zusätzlicher Rückfrage-Kontakt*
    (freie Angabe, optional) — im Melder- *und* Team-Formular.

- [x] **Automatische Prio-Einschätzung** nach Schwere des Problems *(v0.11.0)*
  - **Regelbasiert**: Schwere-Stichwortliste (`SEVERITY_KEYWORDS`) im Text hebt
    ein **Fehler**-Ticket auf **„Hoch"** (eine Stufe), sonst „Mittel".
    Deterministisch, kein externer Dienst.
  - **Aufgaben** bleiben Default **„Mittel"**; „Dringend" nur manuell.
  - Nur bei Erstellung; manuelle Übersteuerung durch das Team bleibt erhalten.

- [x] **Wissensdatenbank** *(v1.0.0)*
  - Speist sich **aus gelösten Tickets**: beim Abschließen wird ein
    **Lösungstext** erfasst → **Pflichtfeld bei Status „Erledigt"**.
  - Gelöste Tickets mit Lösung bilden die **durchsuchbare** Wissensbasis
    (`/wissen`, inkl. Langzeitarchiv). Kein separates Artikelsystem.

- [ ] **Onboarding-Forms**
  - Formular für **neue Mitarbeiter** (Konto, Hardware, Zugänge), das
    automatisch eine oder mehrere **Aufgaben/Tickets** fürs IT-Team erzeugt
    („Übergang zum Ticketsystem").

- [ ] **Itemea-Mails in Aufgaben/Tickets umwandeln** *(zurückgestellt)*
  - Eingang über **HTTP-Endpoint**: Postfachregel/Power Automate leitet Mails
    an einen neuen App-Endpoint weiter, der daraus Tickets erzeugt (kein
    Postfach-Polling).
  - **Filtern**: nur relevante Mails werden zu Tickets, andere (reine
    Info-Mails, Watchguard etc.) per Regel verworfen.

## Erledigt

- [x] **CLAUDE.md: Mehrere Entwickler** — Team-Abschnitt vorhanden
- [x] **CLAUDE.md: Verweis auf ToDo-Liste** ergänzt
