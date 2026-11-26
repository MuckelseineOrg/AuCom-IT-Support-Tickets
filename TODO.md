# TODO

Offene Aufgaben und Ideen für das Ticketsystem. Diese Liste wird laufend
gepflegt — **vor der Arbeit hier reinschauen** und Erledigtes abhaken.

Unter jedem Punkt steht der abgestimmte Umfang (Entscheidungen aus der Planung).

## Offen

- [ ] **Aufgaben: keine „Ähnlichen gelösten Tickets" anzeigen** *(2026-11-26,
  umgesetzt auf `work-in-progress`)*
  - Wunsch Moritz (26.11.): Bei Tickets der Art „Aufgabe" braucht es im
    geöffneten Ticket und drumherum keine Vorschläge aus der
    Wissensdatenbank. Für Fehler bleiben sie.
  - Heute: Der Detail-Dialog im Dashboard lädt für jedes Ticket bis zu drei
    Vorschläge (`fillVorschlaege` und `sec-vorschlaege` in
    `templates/dashboard.html`, Route `/api/tickets/<id>/vorschlaege` in
    `wissen.py`). Das ist die einzige Stelle im Code.
  - [x] Umsetzung mit Test (Commit `d9e55ad`): Für Aufgaben liefert die Route
    eine leere Liste, der Abschnitt bleibt ausgeblendet. Im Klicktest
    bestätigt.
  - „Drumherum" ist nicht eigens geklärt. Vorschläge gibt es im Code nur im
    Detail-Dialog, eine weitere Stelle war nicht anzupassen.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).

- [ ] **Ähnliche gelöste Tickets: zurück zum Ticket in Arbeit** *(2026-11-26,
  umgesetzt auf `work-in-progress`)*
  - Wunsch Moritz (26.11.): Aus einem Vorschlag heraus das gelöste Ticket in
    der Wissensdatenbank öffnen, die Lösung ansehen und von dort direkt
    zurück auf das ursprüngliche, noch geöffnete Ticket springen, um darin
    weiterzuarbeiten.
  - Vorher: Der Link „In der Wissensdatenbank öffnen" im Detail-Dialog
    öffnete `/wissen?q=%23<nr>` in einem neuen Tab, ohne Weg zurück.
  - [x] Entscheidung Moritz (26.11.): Das gelöste Ticket öffnet im Dashboard
    als zweiter Dialog über dem offenen Ticket, ohne Seitenwechsel.
  - [x] Umsetzung (Commit `e7984fc`): Button „Ticket ansehen" je Vorschlag
    (`openVorschlag` in `templates/dashboard.html`, Dialog `vorschlagModal`)
    mit Lösung, Nachricht, Schritten, Kommentaren und Bildern. „Zurück zum
    Ticket", Escape oder ein Klick auf den Hintergrund schließen nur diesen
    Dialog. Getippte Eingaben im Ticket bleiben stehen. Der Link in die
    Wissensdatenbank steht jetzt in diesem Dialog.
  - [x] Klicktest im Browser (23 Prüfungen über alle vier Punkte vom 26.11.,
    Edge ohne Fenster gegen einen lokalen Server, ohne Skriptfehler).
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).

- [ ] **Ähnliche gelöste Tickets: Vorschlag bewerten, Wissensdatenbank lernt**
  *(2026-11-26, umgesetzt auf `work-in-progress`)*
  - Wunsch Moritz (26.11.): Zwei Buttons je Vorschlag, „sinnvoll" und
    „nicht sinnvoll". Die Bewertung soll einen Lerneffekt haben, damit die
    Lösungsvorschläge auf lange Sicht besser werden.
  - Grundlage bleibt die Wortüberschneidung (`wissen_search` und
    `_wissen_score` in `wissen.py`: 2 Punkte je Wort in Betreff oder Lösung,
    1 Punkt sonst, Mindestwert 2, die besten drei).
  - [x] Entscheidung Moritz (26.11.): pro Ticket und global. „Nicht sinnvoll"
    blendet den Vorschlag bei diesem Ticket aus, „Sinnvoll" hält ihn oben.
    Die Summe aller Bewertungen hebt oder senkt den Rang des Eintrags bei
    allen Tickets.
  - [x] Umsetzung mit Tests (604 Tests grün, Commit `e7984fc`):
    `PUT /api/tickets/<id>/vorschlaege/<eintrag>` mit `bewertung` 1, -1 oder
    0, nur für das Team, mit Eintrag im Protokoll („Vorschlag bewertet").
    Gespeichert im kv-Store unter `vorschlag_bewertungen`. Buttons
    „Sinnvoll" und „Nicht sinnvoll" im aufgeklappten Vorschlag
    (`rateVorschlag` in `templates/dashboard.html`).
  - Von Claude festgelegt, nicht eigens abgestimmt: Es gilt eine Bewertung
    je Ticket und Eintrag für das ganze Team, nicht je Person. Ein zweiter
    Klick nimmt sie zurück. Jede Bewertung zählt einen Punkt zur
    Wortpunktzahl. Fällt die Summe unter den Mindestwert 2, entfällt der
    Vorschlag, schwache Treffer eines abgelehnten Eintrags verschwinden also
    zuerst. Ohne Wortbezug bringt auch eine gute Bewertung keinen Vorschlag.
    Ein abgelehnter Vorschlag bleibt blass stehen, bis der Dialog schließt,
    damit sich ein Fehlklick zurücknehmen lässt. Die Suche unter `/wissen`
    bleibt unberührt.
  - Grenze: Die Punkte summieren sich ohne Deckel. Drängen viel gelobte
    Einträge bessere Worttreffer weg, die Summe in `api_ticket_suggestions`
    begrenzen.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).

- [ ] **Offboarding: Austrittsdatum nachträglich ändern** *(2026-11-26,
  umgesetzt auf `work-in-progress`)*
  - Wunsch Moritz (26.11.): Das Austrittsdatum eines Offboarding-Falls muss
    sich nachträglich anpassen lassen, bei einem Fehler oder wenn neue
    Informationen vorliegen.
  - Der Server nahm die Änderung schon an (`PATCH /api/offboarding/<id>` mit
    `austrittsdatum`, samt Datumsprüfung in `api_offboarding_update`). Es
    fehlte nur die Oberfläche.
  - [x] Datumsfeld im geöffneten Fall (Commit `8f3657f`,
    `templates/offboarding.html`). „Speichern" sendet das Datum zusammen mit
    den Aufgaben, nur wenn es sich geändert hat. Zwei Tests für die Route,
    Klicktest im Browser. Im Langzeitarchiv bleibt der Fall
    schreibgeschützt.
  - [x] Protokoll: Die Änderung steht als „Offboarding geändert" im
    Protokoll, seit Commit `151d572` mit altem und neuem Datum („Austritt
    01.08.2026 → 15.09.2026", Entscheidung Moritz 26.11.). Auf
    `Ready-to-publish` seit Merge-Commit `3e16e63`.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).

- [ ] **Automatische Priorität: „nicht eilig" wird erkannt, vier Stufen**
  *(2026-11-26, umgesetzt auf `work-in-progress`)*
  - Anlass: Tickets mit „Keine Dringlichkeit, aber bei Zeit …" oder
    „überhaupt nicht eilig" landeten auf „Mittel". Die Automatik kannte nur
    „Mittel" und „Hoch" und keine Verneinungen.
  - Entscheidungen Moritz (26.11.): „Dringend" wird bei klaren Notfällen
    automatisch vergeben. Aussagen zur Dringlichkeit gelten auch für
    Aufgaben, hoch wie runter. Das ersetzt die Entscheidungen vom 09.07.
    (eine Stufe, „Dringend" nur von Hand, Aufgaben immer „Mittel").
  - [x] Umsetzung mit Tests (591 Tests grün, Commit `fd962af`):
    Stichwortlisten `LOW_PRIORITY_KEYWORDS`, `EMERGENCY_KEYWORDS`,
    `URGENCY_KEYWORDS`, `SEVERITY_KEYWORDS` oben in `tickets.py`, verneinte
    Dringlichkeit über `_NEGATED_URGENCY`. Der Betreff zählt mit.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).
  - Bestehende Tickets behalten ihre Priorität, eingestuft wird nur beim
    Anlegen. Fällt eine Formulierung durch, das Stichwort in die passende
    Liste eintragen und einen Fall in `tests/test_priority.py` ergänzen.

- [ ] **Erledigte Aufgaben getrennt von der Wissensdatenbank** *(2026-11-26,
  umgesetzt auf `work-in-progress`)*
  - Tickets der Art „Aufgabe" brauchen für „Erledigt" keinen Lösungstext
    mehr, eine Notiz ist freiwillig. Für Fehler bleibt die Lösung Pflicht.
  - Neue Ansicht „Erledigte Aufgaben" (`/aufgaben`, Button im Dashboard
    neben „Wissensdatenbank"): Suche, Detail-Dialog, Notiz bearbeiten und
    „Wieder öffnen" wie in der Wissensdatenbank, samt Langzeitarchiv. Die
    Wissensdatenbank zeigt nur noch gelöste Fehler.
  - [x] Umsetzung mit Tests (530 Tests grün, Commit `86873ad`) und Klicktest
    im Browser (13 Prüfungen, lokaler Server).
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `f6ef489`).
  - Folge: Ein Fehler, den die automatische Erkennung als Aufgabe einstuft,
    lässt sich ohne Lösung schließen. Die Art vorher auf der Ticketkarte
    prüfen.

- [ ] **Teams-Nachricht bei neuem Onboarding und Offboarding an das IT-Team**
  *(2026-11-25, umgesetzt auf `work-in-progress`)*
  - Geht ein Onboarding oder Offboarding ein, sollen alle Mitglieder des
    IT-Teams per Teams-Webhook benachrichtigt werden.
  - Heute: Eine Teams-Karte gibt es nur bei der Zuweisung eines Bearbeiters
    (`notify_boarding_assigned` in `notify.py`, aufgerufen in `boarding.py`).
    Beim Anlegen geht nichts raus. Neue Tickets schicken schon eine Karte in
    den IT-Kanal (`notify_teams`, `TEAMS_WEBHOOK_URL`).
  - Versandweg: Die Teams-Nachrichten der App laufen über einen Workflow mit
    dem Trigger „Beim Empfang einer Teams-Webhookanforderung", eingerichtet
    unter Moritz' Benutzer (kein HTTP-Trigger). Änderungen am Flow macht
    deshalb Moritz.
  - [x] Entscheidung Moritz (25.11.): Karte in denselben IT-Kanal wie die
    Tickets, getaggt wird das ganze Team. Der bestehende Flow reicht.
  - [x] Umsetzung (`notify_boarding_new`, Commit `b71d1ef`): bei jedem neuen
    Onboarding und Offboarding, auch wenn die Personalabteilung es anlegt.
    Getaggt werden alle Konten aus `TEAM_USERS` und `ADMIN_USERS`. 515 Tests
    grün.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `7b7213d`).

- [ ] **Automatische Nachricht an den Ersteller eines Tickets** *(2026-11-25,
  umgesetzt auf `work-in-progress`)*
  - Wer ein Ticket meldet, soll automatisch per E-Mail oder Teams
    benachrichtigt werden.
  - Heute gibt es nur die E-Mail bei einer für den Melder sichtbaren Antwort
    der IT (`anlass` `antwort` in `notify.py`, über `EMAIL_WEBHOOK_URL`).
    Teams-Karten gehen nur an den Team-Kanal, nicht an den Melder.
  - [x] Entscheidung Moritz (25.11.): per E-Mail, bei Zuweisung eines
    Haupt-Bearbeiters (`anlass` `melder_zuweisung`) und bei Erledigt mit
    Lösungstext (`anlass` `melder_erledigt`, Feld `ticket.loesung`). Keine
    Eingangsbestätigung, kein Teams, nicht abschaltbar.
  - [x] Umsetzung in `notify.py`/`tickets.py` mit Tests (511 Tests grün,
    Commit `bedd848`). Doku für den Flow in
    `docs/email-benachrichtigung-einrichten.md` und `DEPLOY-AZURE.md`.
  - [ ] Power-Automate-Flow um die beiden neuen `anlass`-Werte erweitern
    (Jonathan). Ohne `EMAIL_WEBHOOK_URL` ist die Mail ohnehin aus.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `7b7213d`).

- [ ] **Bug: „Meine Tickets" zeigt fremde Tickets** *(2026-11-25, behoben auf
  `work-in-progress`)*
  - Eine Mitarbeiterin hat Test-Tickets angelegt und sieht unter „Meine
    Tickets" neben ihren eigenen auch Tickets anderer Personen.
  - Soll: nur selbst gemeldete Tickets, keine Tickets anderer und keine
    Lösungsvorschläge.
  - Ursache: Vom Team im Dashboard angelegte Tickets haben keinen
    `nutzer_upn`. `_reporter_owns` ordnete sie über den Anzeigenamen der
    Melderin zu, bei erledigten war auch die Lösung zu sehen. Die
    Wissens-Vorschläge selbst sind nur fürs Team erreichbar.
  - [x] Test, der den Fall nachstellt, und Fix: Zuordnung nur noch über die
    UPN des angemeldeten Kontos, kein Namensabgleich mehr (Entscheidung
    Moritz: jeder Zugriff läuft über ein Konto). Meldungen von vor v1.5.0
    ohne UPN erscheinen dort nicht mehr. 507 Tests grün, Commits `39b1d4f`
    und `3764565`.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `7b7213d`).

- [ ] **PDF-Anhänge beim Ticket-Melden** *(2026-11-25, auf `work-in-progress`)*
  - Im Meldeformular lassen sich neben Screenshots auch PDF-Dateien anhängen
    (max. 5 Dateien à 5 MB, Prüfung per Magic Bytes). Kommentar-Uploads
    bleiben auf Bilder beschränkt.
  - Dashboard, „Meine Tickets", Archiv und Wissensdatenbank zeigen ein PDF
    als Symbol, ein Klick öffnet die Datei.
  - [x] Umsetzung mit Tests (506 Tests grün, Commit `cb30adb`).
  - [x] Im Browser geprüft (26.11., Klicktest mit Edge ohne Fenster, nicht
    von Hand): PDF im Meldeformular angehängt und gemeldet, Dashboard und
    „Meine Tickets" zeigen das PDF-Symbol, ein Klick öffnet die Datei in
    einem neuen Tab, ausgeliefert als `application/pdf`.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `7b7213d`).

- [ ] **Technische Überarbeitung** *(läuft seit 2026-11-12)*
  - Stand 2026-11-12: Phasen 1 bis 4 und die erledigten Teile der Phasen 5
    und 6 sind mit Pull Request #18 in `main` und deployt.
  - Audit von `main` (v1.4.1) mit 55 Befunden. Befunde, Belege und Plan:
    `docs/superpowers/plans/2026-11-12-technische-ueberarbeitung.md` auf Branch
    `technische-ueberarbeitung`. Entscheidungen dazu stehen im
    [HANDOVER.md](HANDOVER.md).
  - [ ] **Phase 0, Aufräumen:** `new-featuers-3` ist seit 2026-11-12 in `main`
    (PR #17, Deploy erfolgreich); alte Branches sind gelöscht. Der
    Arbeits-Branch ist gepusht, der Test-Workflow lief grün. Offen sind die
    Portal-Fragen an Jonathan (`REQUIRE_LOGIN`/`DATA_DIR`, Zeitzone, Backup,
    abgelaufene Sitzung).
  - [x] **Phase 1, Sicherheitsnetz:** 135 neue Tests (Seiten je Rolle,
    Vertrag der Wissensdatenbank, Dialog-Logik), Prod-Fixture zentral.
    *(in `main` seit PR #18)*
  - [x] **Phase 2, Fehler, die Wissen oder Daten kosten:** Lösung nicht mehr
    leerbar; Dialog sendet nur Änderungen, zeigt Fehler und speichert beim
    Schließen; Besitz über das Konto in „Meine Tickets"; Lösung für Melder
    erst bei „Erledigt"; Bearbeiter-Auswahl im Meldeformular entfernt; Sweep
    und Tagesjob robust; Startprüfungen; Session-Konfiguration entfernt.
    *(in `main` seit PR #18)*
  - [x] **Phase 3, Wissensdatenbank:** Stichwortsuche über einzelne Wörter
    mit Rangfolge, Vorschläge „ähnliche gelöste Tickets" im Ticket-Dialog,
    Lösung nachträglich korrigieren, Ticket wieder öffnen, Archiveinträge für
    Admins änder- und löschbar, Antwort auf 50 Einträge begrenzt, Betreff aus
    der ersten Zeile. *(in `main` seit PR #18)*
  - [x] **Phase 4, Backend entflechten:** `db.py` mit zeilenweisem Speichern,
    `DATABASE_URL` gestrichen, gemeinsame Helfer (Login, Rollen, Bild-Antwort,
    Teams-Karte, Name je Seite), toter Code entfernt, `dev.py` in sieben
    Module geteilt. *(in `main` seit PR #18)*
  - [x] **Phase 5, Frontend zusammenführen:** Logik-Punkte in `main` seit
    PR #18. Am 25.11. abgeschlossen auf `work-in-progress`: Basis-Template,
    gemeinsames CSS in `static/css/`, Helfer in `common.js`, alle Dialoge als
    natives `<dialog>`. Templates 576 Zeilen kürzer, Aussehen per
    Screenshot-Vergleich unverändert, Klicktest grün.
  - [ ] **Phase 6, Betrieb:** erledigt sind das tägliche Backup beider
    Datenbanken, die Zeitzone in `provision.ps1` und der Protokoll-Filter auf
    dem Server, dazu die Doku-Angleichung (`TODO.md` und `HANDOVER.md` nur
    noch auf `roadmap`). Die Abhängigkeiten sind am 25.11. angehoben (Flask
    3.1.3, SQLAlchemy 2.1.9, python-dotenv 1.2.4, auf `work-in-progress`).
    Offen ist der Prüfaufruf nach dem Deploy, er hängt an Jonathans
    Entscheidung zum Prüfpfad ([AUFTRAG-JONATHAN.md](AUFTRAG-JONATHAN.md)).
    *(in `main` seit PR #18)*
  - Danach folgt die inhaltliche Runde (Begriffe, Statusfarben, Qualität der
    Lösungen).

- [ ] **E-Mail-Benachrichtigung einschalten** *(optional, Jonathan)*
  - Power-Automate-Flow bauen und dessen URL als App-Setting
    `EMAIL_WEBHOOK_URL` setzen. Ohne das Setting ist die Funktion aus.
  - Anleitung samt Auftrag für eine Claude-Instanz:
    [docs/email-benachrichtigung-einrichten.md](docs/email-benachrichtigung-einrichten.md).
  - Danach den Stand im [HANDOVER.md](HANDOVER.md) eintragen.
  - 26.11.: Moritz meldet, dass keine Mails rausgehen. Geprüft: Die App
    sendet lokal mit gesetzter `EMAIL_WEBHOOK_URL` alle Anlässe an einen
    Test-Endpunkt, ohne das Setting sendet sie nichts (so gewollt). In
    Moritz' Postfach liegt keine Mail der App. Dass der Flow je gebaut und
    das Setting je gesetzt wurde, ist nirgends vermerkt. Die Ursache liegt
    damit sehr wahrscheinlich hier und nicht im Code.
  - [ ] Im Azure-Portal prüfen, ob `EMAIL_WEBHOOK_URL` gesetzt ist (App
    Service `aucom-it-tickets`, Einstellungen, Umgebungsvariablen). Aus einer
    Claude-Sitzung bei Moritz geht das nicht, dort fehlt die Azure CLI.

- [ ] **Rolle Personalabteilung (`HR_USERS`)** *(2026-11-12, in `main` seit
  v1.5.0, PR #19)*
  - Zugriff auf Offboarding-Fälle samt Archiv und auf die
    Offboarding-Vorlage. Rollen addieren sich, ein Konto kann in mehreren
    Listen stehen.
  - Startseite: Button „Offboarding" für Personalabteilung, Team und Admin,
    Button „Onboarding" nur noch für Abteilungsleiter und Admin.
  - [x] Umsetzung mit Tests (504 Tests grün).
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-12, Merge-Commit `c2169cc`).
  - [x] Gesammelt von `Ready-to-publish` nach `main` (v1.5.0, PR #19,
    deployt 23.11.).
  - [ ] App-Setting `HR_USERS` im Azure-Portal anlegen (Jonathan).

- [x] **Dialog Melder und IT mit Kennzeichen und Benachrichtigungen**
  *(2026-11-12, in `main` seit PR #18)*
  - Ein Kommentar des Melders unter „Meine Tickets" markiert die Ticketkarte
    als „Melder wartet auf Antwort", bis die IT für den Melder sichtbar
    antwortet. Ein offenes Dashboard blendet die neue Rückmeldung ein.
  - E-Mail in beide Richtungen über den Power-Automate-Webhook. Der
    Melder-Kommentar geht an die Bearbeiter (`anlass` `melder_kommentar`), die
    sichtbare Antwort an das Konto des Melders (`anlass` `antwort`).
  - „Meine Tickets" zeigt eine Antwort der IT in der Liste und lädt nach. Die
    Bestätigung nach dem Melden verweist dorthin.
  - [ ] Power-Automate-Flow an die beiden neuen Anlässe anpassen (Jonathan).
  - [x] Entscheidung: Mail an den Melder auch bei „Erledigt"? Ja, mit
    Lösung (25.11., `melder_erledigt`).
  - [x] Entscheidung Moritz (26.11.): Ein Kommentar des Melders öffnet ein
    erledigtes Ticket wieder. Umgesetzt mit Tests (Commit `721854f`,
    `api_meine_add_comment` in `tickets.py`): Status „Offen", `geloest_am`
    leer, das Ticket steht wieder im Dashboard mit „Melder wartet auf
    Antwort". Der Lösungstext bleibt als Entwurf. „Meine Tickets" weist vor
    dem Senden darauf hin, das Protokoll vermerkt „wieder geöffnet".
  - „Nicht lösbar" bleibt beim Kommentar unverändert (Teams-Karte und Mail
    gehen raus, das Ticket steht nicht im Dashboard). Nicht entschieden.
  - [x] Arbeits-Branch gepusht und nach `Ready-to-publish` gemergt
    (2026-11-26, Merge-Commit `3e16e63`).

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

- [x] **Onboarding: „Sonstiges" & „Teams" optional** *(v1.3.1)*
  - Pflicht-Flag der Felder **„Sonstiges"** und **„Teams"** raus (optional):
    Default-Feldliste angepasst; Pflicht je Feld bleibt im Admin-Editor
    unter `/onboarding` editierbar.

- [x] **Dashboard: Kachel „Gesamt Tickets" entfernen** *(v1.3.1)*
  - Nur die **Gesamt-Zähler-Kachel** raus (Gesamtzahl irrelevant); die übrigen
    **4 Kacheln** in der Position nachrücken. Nur UI.

- [x] **Offboarding: Ansprechpartner & Deadline entfernen** *(v1.3.1)*
  - Pro Offboarding-Aufgabe die Felder **Ansprechpartner** und **Deadline**
    komplett raus (Datenmodell + UI); **Notiz bleibt**.

- [x] **Button „Archiv ansehen" umbenennen in „Archivierte Tickets"** *(v1.3.1)*
  - Nur der Button-Text im Dashboard (`templates/dashboard.html`). Nur UI.

- [x] **Wissensdatenbank: Suche nach Melder & Bearbeiter** *(v1.4.0)*
  - Volltextsuche in `/api/wissen` zusätzlich über **Melder** (`nutzer`) und
    **Bearbeiter** (inkl. Mitbearbeiter) matchen — kein separates Filter-UI,
    nur das bestehende Suchfeld (Placeholder-Text anpassen).

- [x] **Wissensdatenbank: Tickets aufklappbar (Detail-Modal)** *(v1.4.0)*
  - Klick auf eine Zeile öffnet einen **Detail-Dialog wie im Langzeitarchiv**:
    Nachricht, Bilder, Schritte, Kommentare, Metadaten (Melder, Bearbeiter,
    Typ, Zeitstempel). `/api/wissen` muss dafür die vollen Ticketdaten liefern
    (heute nur Betreff/Lösung/Meta).

- [x] **Archiv-Ansicht wird „Nicht lösbar"-Ansicht** *(v1.4.0)*
  - `/archiv` zeigt nur noch Tickets mit Status **„Nicht lösbar"**; Umbenennung
    überall (Dashboard-Button „Archivierte Tickets" → z. B. „Nicht lösbar",
    Seitentitel, „Zurück"-Link im Langzeitarchiv).
  - **Erledigte** Tickets erscheinen dort nicht mehr — sie sind über die
    **Wissensdatenbank** auffindbar.
  - **90-Tage-Sweep** ins Langzeitarchiv bleibt unverändert (Erledigt *und*
    Nicht lösbar).
  - **Lösch-Button** bleibt in der Ansicht (betrifft damit praktisch nur noch
    „Nicht lösbar"-Tickets).

- [x] **Normale Nutzer: eigene Ticket-Ansicht + interne/externe Kommentare** *(v1.4.1: umgesetzt)*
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

- [x] **Ticket-Kommentare nicht mehr bearbeitbar** *(v1.4.1: umgesetzt)*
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

- [x] **On-/Offboarding: Bearbeiter zuweisen + Auto-Aufgabe als Info** *(umgesetzt)*
  - **Bearbeiter** (aus der Bearbeiter-Liste) je **Onboarding-** und
    **Offboarding-**Vorgang zuweisbar (Dropdown in der Übersicht, Zuweisung
    wie bei Tickets).
  - Beim Zuweisen entsteht automatisch eine **Info-Notiz im Vorgang**
    (`zuweisung_info`: wer, wann, durch wen) — kein separates Ticket.
  - **Benachrichtigung wie bei Tickets**: Teams-Karte (mit @Mention) und
    E-Mail über den Power-Automate-Webhook.
  - Entschieden: **ein** Bearbeiter je Vorgang (keine Mitbearbeiter).

- [x] **Unnötige Smileys & Icons raus — erwachseneres Design** *(umgesetzt)*
  - Überflüssige **Emojis/Smileys** und dekorative **Icons** aus der UI
    entfernt (Überschriften, Nav-Buttons, Chips, Labels mit erklärendem Text);
    funktionale Icons bleiben (Status/Typ, ✓/✕/☑, ⚠-Hinweis, 📎,
    intern/extern-Badges, 👤/🛠 als Feldmarker in Metazeilen).

- [x] **Benachrichtigungs-Workflow: nur bei Push & Merge auf Kern-Branches** *(umgesetzt)*
  - Repo-Benachrichtigungen (**Push** *und* **Merge**) ausschließlich für
    **`Ready-to-publish`**, **`main`** und **`roadmap`** auslösen — Aktivität auf
    Arbeits-/Feature-Branches bleibt stumm.
  - Umgesetzt über `branches`-Filter in `notify-push.yml` (ein Merge auf diese
    Branches ist ebenfalls ein Push-Event, damit sind beide Fälle abgedeckt).

## Erledigt

- [x] **CLAUDE.md: Mehrere Entwickler** — Team-Abschnitt vorhanden
- [x] **CLAUDE.md: Verweis auf ToDo-Liste** ergänzt
