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

- [x] **Bearbeiter aus Team-/Admin-Benutzern statt fester Liste** *(v1.1.0)*
  - Aktuell ist `ASSIGNEES` in `dev.py` **fest verdrahtet** (Vornamen-Liste).
    Idee: die Bearbeiter-Auswahl aus den **eingeloggten Benutzern** ableiten
    (`ADMIN_USERS` + `TEAM_USERS`), damit Dropdown & Validierung automatisch zur
    echten Team-Besetzung passen.
  - Betrifft **alle Stellen**: Dropdowns (Meldeformular, Team-„Neues Ticket",
    Detail-Dialog), Server-Validierung (`bearbeiter`), Auto-Zuweisung bei
    „In Arbeit", Teams-@Mention.
  - **Noch zu klären:** Anzeigename aus UPN ableiten (bestehende
    `display_name()`-Logik) vs. eigene Zuordnung; Verhältnis zu `ASSIGNEE_UPNS`
    (würde teils redundant, da der UPN dann bekannt ist); nur `TEAM_USERS` oder
    auch `ADMIN_USERS`.

- [x] **Dashboard-Filter „Nutzer" & „Betreff" einklappbar**
  - Die Filterlisten **nach Nutzer** und **nach Betreff** im Dashboard-
    Seitenbereich als **Klappmenü** (Accordion) umsetzen, **standardmäßig
    eingeklappt** — spart Platz bei vielen Einträgen. Nur UI
    (`templates/dashboard.html`).

- [x] **„Ticket erstellen"-Bereich: Mindestbreite festlegen**
  - Im Dashboard schrumpft der **„Ticket erstellen"-Bereich** bei langen
    Ticketbeschreibungen zu stark. Gewünscht: eine **Mindestbreite** (`min-width`)
    setzen, damit lange Beschreibungen das Fenster nicht zu klein machen.
    Nur UI (`templates/dashboard.html`).

- [x] **„Erledigt" ohne Lösung: auffällige Hinweismeldung** *(umgesetzt)*
  - Aktuell lehnt der Server den Wechsel auf „Erledigt" ohne Lösung ab (400) und
    das Karten-Dropdown zeigt nur einen schlichten `alert()`. Gewünscht: eine
    **auffällige Push-/Hinweismeldung** („Bitte zuerst eine Lösung eintragen"),
    die zum Lösungsfeld führt — statt des nüchternen Alerts. Nur UI.

- [x] **„Erledigt"-Button im Detail-Dialog** *(umgesetzt)*
  - Der Ticket-Detail-Dialog hat bisher **keine Status-Aktion**; der Status wird
    nur über die Dropdowns auf den Karten geändert. Gewünscht: ein **„Erledigt"-
    Button** direkt im Dialog (dort wird ohnehin die Lösung eingetragen — Lösung
    + Erledigen in einem Schritt). Muss die Lösungspflicht beachten (vgl.
    Hinweismeldung oben). Nur UI.

- [x] **Mehrere Bearbeiter je Ticket** *(umgesetzt: Primär + Mitbearbeiter)*
  - Aktuell hat ein Ticket genau **einen** `bearbeiter`. Gewünscht: einem Ticket
    **mehrere Benutzer** zuweisen können (Mehrfachauswahl). Betrifft Datenmodell
    (`bearbeiter` als Liste statt Einzelwert), Server-Validierung, Dropdowns/UI
    (Detail-Dialog, Team-Formular) und Teams-@Mention (mehrere Erwähnungen).

- [x] **Titel & Nachricht im Ticket nachträglich bearbeitbar** *(umgesetzt)*
  - Aktuell sind **Betreff** und **Beschreibung** nach dem Erstellen fix.
    Gewünscht: beide Felder im Detail-Dialog **editierbar** machen, um z. B.
    **Rechtschreibfehler** zu korrigieren. Braucht Server-Seite (Update der
    Felder inkl. Validierung) und UI im Detail-Dialog.

- [x] **Deadline-Feld (Fälligkeitsdatum) für Tickets** *(umgesetzt)*
  - **Optionales** Feld: tagesgenaues Fälligkeitsdatum (nur Datum, keine
    Uhrzeit).
  - **Nur interne Supporter**: ausschließlich **Team/Admin** können die Deadline
    setzen/ändern **und** sehen — für normale Melder komplett unsichtbar.
  - **Anzeige**: im **Detail-Dialog** (setzen) und auf den **Dashboard-Karten**
    (auf einen Blick).
  - **Überfällig**: überschrittene Deadlines werden im Dashboard **optisch
    hervorgehoben** und lösen eine **Teams-Erinnerung** aus.
  - Betrifft Datenmodell (neues Feld), Server-Validierung (Rolle + Datum),
    Detail-Dialog- und Dashboard-UI sowie die Teams-Benachrichtigung.

- [x] **E-Mail-Benachrichtigung zusätzlich zum Teams-Webhook** *(umgesetzt: Power-Automate-Webhook)*
  - Aktuell gehen Benachrichtigungen nur über den **Teams-Webhook** raus.
    Gewünscht: **zusätzlich per E-Mail** — der Webhook bleibt bestehen, E-Mail
    kommt ergänzend dazu.
  - **Noch zu klären:** Auslöser (Erstellung / Statuswechsel / Zuweisung?);
    Empfänger (zugewiesene:r Bearbeiter:in / Team-Verteiler / Melder?);
    Versandweg (Graph API über Easy-Auth-Identität / SMTP / Power Automate);
    Inhalt (Betreff, Text, Link zum Ticket).

- [x] **Onboarding-Forms** *(umgesetzt: eigenes Onboarding-Modul)*
  - Formular für **neue Mitarbeiter** (Konto, Hardware, Zugänge). Umgesetzt als
    eigenes Modul (Einreichung für alle, Team-Übersicht + Status, Admin-Editor
    für die Feldliste) statt automatischer Ticket-Erzeugung — Inhalt aus dem
    bisherigen MS-Forms (ohne VPN-Frage). Spec:
    [docs/superpowers/specs/2026-07-16-onboarding-design.md](docs/superpowers/specs/2026-07-16-onboarding-design.md).

- [x] **Offboarding-Modul** *(v1.3.0)*
  - App-interner Ersatz für den SharePoint-„Offboarding Planner IT": Checkliste
    je austretender Person (`/offboarding`, `/offboarding/neu`), Aufgaben aus
    einer admin-editierbaren Vorlage (`/offboarding/vorlage`), Gesamt-Status
    aus dem Fortschritt abgeleitet. Nur Team/Admin. Langzeitarchiv (90 Tage)
    jetzt auch für On- und Offboarding. Spec:
    [docs/superpowers/specs/2026-07-17-offboarding-design.md](docs/superpowers/specs/2026-07-17-offboarding-design.md).

- [ ] **Onboarding: „Sonstiges" & „Teams" optional** *(in `offboarding-imp` einarbeiten)*
  - Pflicht-Flag der Felder **„Sonstiges"** und **„Teams"** raus (optional).
  - Pflicht je Feld durch **alle Admins** editierbar — der Admin-Editor unter
    `/onboarding` setzt „Pflicht" bereits pro Feld; ggf. reicht das ohne Code,
    sonst Default-Feldliste anpassen.

- [ ] **Dashboard: Kachel „Gesamt Tickets" entfernen** *(in `offboarding-imp` einarbeiten)*
  - Nur die **Gesamt-Zähler-Kachel** raus (Gesamtzahl irrelevant); die übrigen
    **4 Kacheln** in der Position nachrücken. Nur UI.

- [ ] **Offboarding: Ansprechpartner & Deadline entfernen** *(in `offboarding-imp`)*
  - Pro Offboarding-Aufgabe die Felder **Ansprechpartner** und **Deadline**
    komplett raus (Datenmodell + UI); **Notiz bleibt**.

- [ ] **Button „Archiv ansehen" umbenennen in „Archivierte Tickets"**
  - Nur der Button-Text im Dashboard (`templates/dashboard.html`). Nur UI.

- [ ] **Normale Nutzer: eigene Ticket-Ansicht + interne/externe Kommentare** *(eigener Branch nach `offboarding-imp`)*
  - Startseite: neuer Button **„Meine Tickets"** für jeden Tenant-Nutzer →
    Liste der **selbst gemeldeten** Tickets mit Zusatzinfos.
  - Ersteller sieht: **Bearbeitungsstatus**, **Lösungstext**, **Bearbeiter**,
    **eigene Kommentare** und die **externen Kommentare** des Bearbeiters. Alles
    Interne (Prio, Deadline, interne Kommentare/Boxen) bleibt verborgen; das Team
    sieht intern **und** extern.
  - Kommentar-Modell: jeder Ticket-Kommentar **intern/extern** markiert.
  - Ersteller kann **selbst (externe) Kommentare** schreiben, um den Bearbeitern
    ein Statusupdate zu geben. Team-Benachrichtigung (Teams/E-Mail) — noch klären.
  - Umfang = eigenes Feature-Release → **eigene Spec** (brainstorming) vor der
    Umsetzung.

- [ ] **Ticket-Kommentare nicht mehr bearbeitbar** *(mit Feature „Normale Nutzer")*
  - Nur **Ticket-Kommentare**: einmal gespeichert **nicht editierbar und nicht
    löschbar** (Verlauf nicht verfälschen), **rückwirkend** auch für Bestand.
  - Gehört fachlich zur intern/extern-Trennung (s. „Normale Nutzer").

- [ ] **Itemea-Mails in Aufgaben/Tickets umwandeln** *(zurückgestellt)*
  - Eingang über **HTTP-Endpoint**: Postfachregel/Power Automate leitet Mails
    an einen neuen App-Endpoint weiter, der daraus Tickets erzeugt (kein
    Postfach-Polling).
  - **Filtern**: nur relevante Mails werden zu Tickets, andere (reine
    Info-Mails, Watchguard etc.) per Regel verworfen.

- [ ] **Claude-Anbindung: vollwertiger MCP-Server** *(später)*
  - Prüfen: **vollwertiger MCP-Server** fürs Ticketsystem (Tickets lesen/anlegen
    aus Claude). Harter Teil ist die **Auth** hinter Entra Easy Auth.
    Machbarkeit später bewerten.

- [ ] **Resourcenmanagement-Liste** *(später — letzter Punkt)*
  - Bestandsliste für **Hardware** und Kleinzeug. Scope/Felder später festlegen.

## Erledigt

- [x] **CLAUDE.md: Mehrere Entwickler** — Team-Abschnitt vorhanden
- [x] **CLAUDE.md: Verweis auf ToDo-Liste** ergänzt
