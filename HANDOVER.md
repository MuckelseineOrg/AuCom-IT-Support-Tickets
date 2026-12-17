# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-12-17 · `main` = v1.6.1 (PR #30, Merge-Commit `4bbc4f2`,
deployt, Deploy-Lauf grün) · `Ready-to-publish` bei `71b8685` (gleicher Inhalt
wie `main`) · `work-in-progress` bei `9044102` (Release-Commit, Tag
`v1.6.1`, gepusht) · `AGENTS.md` liegt im
Arbeitsordner ungetrackt (auf `main` ist sie seit
`283dfaf` eingecheckt) · zuletzt: Moritz (mit Claude)

## Aktueller Stand

- **17.12.: Release v1.6.1** (Release-Commit `9044102`, Tag `v1.6.1`,
  über `71b8685` in `Ready-to-publish`, über PR #30 in `main` und
  deployt). Schmale Ticketliste als Einzeiler, Liste und Detailbereich
  wachsen mit dem Fenster, Listenbreite per Maus verschiebbar
  (`bf6fdfd`, `ead0d22`, `84ce31d`). 768 Tests grün, einer übersprungen.

- **15.12.: Release v1.6.0** (Release-Commit `6e72c21`, Tag `v1.6.0`,
  über `9d0c011` in `Ready-to-publish`, über PR #29 in `main` und
  deployt). Enthält alles unten vom 15.12. und die Änderungen nach v1.5.5
  vom 14.12.

- **15.12.: Entwurf C umgesetzt** (ab `f0d2f65` bis `799a13b` auf
  `work-in-progress`, in v1.6.0). 768 Tests grün, einer übersprungen; 21 Browsertests in
  Edge grün (Playwright-venv im Scratchpad, siehe Memory).
  - Neues Seitengerüst `templates/seite.html` mit
    `static/css/geruest.css`: linke Leiste (Navigation je Rolle über den
    Kontext `nav` aus `auth._inject_nav`), Identity Mark oben rechts in
    68 px, unter 1024 px eine Zeile über dem Inhalt. Alle zehn Seiten mit
    Kopf und Navigation erben davon.
  - Dashboard und „Nicht lösbar“: Tabelle, Detailbereich ab 1280 px
    angedockt (`placeModal`, `leaveModal` in `dashboard.html`), darunter
    Dialog. Kopf beschriftet, Filter als Aufklappfelder.
  - Nachgezogen am 15.12.: hellgraue Abschnitte (`76bd82b`, `0d4c21f`), Startseite und
    die drei Formulare im Gerüst (`773d742`, neues `static/css/formular.css`).
    Damit nutzen alle Seiten die Leiste.
  - **Testlauf** `db36123`: Status, Bearbeiter, Art und Priorität nur in
    der Detailansicht (`fillFelder`, Abschnitt `#sec-felder`), die Zeile
    zeigt nur abweichende Angaben (`ticketInfos`). Moritz entscheidet, ob
    er bleibt; sonst `git revert 1befbf1 db36123`. „Nicht lösbar“ seit
    `1befbf1` genauso; dort öffnet ein neuer Status im Detail das Ticket
    wieder.
  - **Erledigte Aufgaben** (`6bf0ecb`) laufen jetzt über `dashboard.html`
    (`page='aufgaben'`, Bucket `aufgaben` in `bucket_tickets`, inkl.
    Langzeitarchiv mit `archiviert`). Langzeitarchiv-Einträge: Felder
    gesperrt, Notiz und Löschen nur für Admins. `/api/aufgaben` und der
    Aufgabenmodus in `wissen.html` sind weg. Die Wissensdatenbank baut
    Moritz als Nächstes anders auf. Der Plan dazu steht seit 15.12. in
    [TODO.md](TODO.md) unter „Wissensdatenbank: Vorschläge im Ticket
    verbessern“ (nur Plan, nichts umgesetzt, zwei Klärungen offen).
  - **Pop-up** (`bc0b3a8`, geändert in `ecefd4d`): `data-kinds` am Skript.
    Startseite (nur Team) und Dashboard melden Tickets, Onboardings und
    Offboardings, „Onboarding“ und „Offboarding“ ihre eigenen Fälle,
    „Nicht lösbar“, „Erledigte Aufgaben“, Protokoll und Verwaltung nichts.
    Gesehene IDs je Art in `tn_seen_<art>`, von allen Seiten geteilt: Ein
    Fall meldet sich nur einmal.
  - **Meine Tickets** (`799a13b`): „Neue Antwort der IT vom …“ mit orangem
    Punkt in der Zeile, bis der Melder das Ticket öffnet (Entscheidung
    Moritz). Gemerkt je Ticket in `localStorage` (`mt_gelesen_<id>` = ID des
    letzten IT-Kommentars). Lokal nicht zu sehen, weil im Dev-Modus Melder
    und Kommentator beide „lokal“ sind und der Kommentar als eigener zählt.
  - **Onboarding-Erinnerung** 30, 14 und 7 Tage vor dem Startdatum
    (`f99921a`), Datum im Titel beider Erinnerungen (`f7acf8f`). Gemeinsame
    Funktion `_remind` in `jobs.py`. Offboarding bleibt bewusst bei 7 Tagen
    und 1 Tag (Entscheidung Moritz, 15.12.).
  - Nächster Schritt: In der Produktion durchklicken und über den
    Testlauf (Felder nur im Detail) entscheiden. Danach die
    Wissensdatenbank nach dem Plan in [TODO.md](TODO.md).

- **15.12.: Plan für das neue Dashboard-Layout** (App-Code unverändert,
  Commit `4a1b78a` auf `work-in-progress`, lokal, **nicht gepusht**, Tests
  754 grün, einer übersprungen). Moritz will Entwurf C (Tabelle mit linker
  Leiste) als Grundansicht. Ein Klick auf ein Ticket dockt die Details rechts
  neben der Liste an wie in Entwurf D, ein zweiter Klick auf dasselbe Ticket
  schließt sie wieder.
  - Plan und Kontrollansicht:
    `docs/superpowers/plans/2026-12-15-dashboard-entwurf-c-detailbereich.md`
    und die gleichnamige `.html` (eine Datei, neun erfundene Tickets, per
    Doppelklick im Browser zu öffnen). Der Klicktest in Edge ist grün
    (Öffnen, Wechseln, Schließen, Rückfrage bei ungesendetem Kommentar,
    Dialog unter 1280 px).
  - Entscheidungen Moritz (15.12.): Der Kopf des Detailbereichs zeigt die
    Angaben beschriftet wie die Übersicht, ein Symbol trägt nur der Status.
    Die Identity Mark steht oben rechts in 68 px (Mindestgröße laut
    Brandguide). `DESIGN.md` folgt Entwurf C und beschreibt jetzt das
    Zielbild, die App weicht bis zur Umsetzung davon ab.
  - Offen bei Moritz: die Kontrollansicht durchklicken, die sieben Annahmen
    im Plan bestätigen und den Umfang entscheiden (zuerst nur Dashboard und
    „Nicht lösbar“ oder alle zehn Templates mit Kopf und Navigation). Offen
    ist außerdem, wie die Altersanzeige ab 7 Tagen statt oranger Schrift
    hervorgehoben wird.

- **14.12., nach v1.5.5** (Commits `dd38a09`, `3ab1408`, `d6eb396`, `f2f3d59`, gepusht,
  über `7e7ea36` in `Ready-to-publish`, über PR #28 in `main` und deployt, Version noch
  nicht erhöht, CHANGELOG unter „Unreleased“):
  - Meldeformular: Screenshots stehen im Feld „Ihr Anliegen“ an der Stelle,
    an der sie eingefügt wurden (Marke `[Bild n]` im Text; das Feld ist jetzt
    ein contenteditable-Editor statt Textarea). Alle Ansichten zeigen das Bild
    an der Stelle, der bearbeitbare Ticketdialog die Marke mit beschrifteten
    Miniaturen.
  - Checkliste und Platzhalter: Fehlertext oder Fehlercode zusätzlich als Text.
  - Anhänge öffnen als Pop-up (`openAttachment` in `common.js`) statt im neuen Tab.
  - Meldeformular: grauer Hinweistext steht beim Schreiben als Pop-up neben dem
    Feld (`updateFeldHinweis`), bei schmalem Fenster darüber.
  - 754 Tests grün, einer übersprungen; Browsertests (10) in Edge grün.
- **14.12.: Code-Review umgesetzt, Release v1.5.5** (auf
  `work-in-progress`, Commits `45aef98` bis `1067df8`, Tag `v1.5.5`, gepusht,
  über `257781d` in `Ready-to-publish`, über PR #28 in `main` und deployt). 753 Tests grün, einer übersprungen (Browsertests ohne
  Playwright). Mit Playwright laufen die sechs Browsertests grün. Je Punkt
  stehen Commit oder Messergebnis in
  [TODO.md](TODO.md#code-review-vom-14122026).
  - Entscheidungen Moritz: Onboarding mit eigener Aufgaben-Vorlage, Status
    aus den Haken (Dropdown entfällt). R18 nur warnen. B07 bei „Nein“
    entscheidet der Text. R35 Format `05.03.2026, 09:05`. R06 nur Tests und
    Doku, R24 über den UPN eindeutig. R01 über feste App-ID mit `--append`.
  - **Onboarding-Checkliste** (`61b183e`): Vorlage unter `/onboarding/vorlage`
    (nur Admins), Editor geteilt mit dem Offboarding
    (`templates/aufgaben_vorlage.html`, vorher `offboarding_vorlage.html`).
    Beim Start bekommen bestehende Onboardings die Aufgaben der Vorlage,
    erledigte Fälle mit allen Haken (Protokoll „Onboarding-Checkliste
    nachgetragen“). PATCH mit `status` gibt jetzt 400. Gemeinsamer Code der
    Boarding-Übersichten in `static/js/boarding.js` und
    `static/css/boarding.css` (R36).
  - Neu in den Tests: Jeder Test beginnt mit leerer Datenbank (B09),
    Webhooks sind in Tests immer abgefangen (R23), `tests/test_browser.py`
    mit Playwright (B10, ohne Playwright übersprungen).
  - Teams-Versand (R32): ein Sender-Thread, Warteschlange bis 200,
    Wiederholung nach 2 und 10 s.
  - Nur gemessen, kein Code: R27 bis R30. Ein Versuch zu R28 (Lesen ohne
    Sperre) machte das Schreiben langsamer und wurde verworfen.

- **14.12.: Code-Review-Punkte geprüft** (nur Prüfung, kein Code geändert,
  kein Commit auf einem Code-Branch). Claude hat alle 42 Prüfpunkte und zehn
  Beobachtungen gegen `work-in-progress` bei `6413910` geprüft. Kein Punkt
  ist erledigt, keiner ist falsch. Das Ergebnis steht in
  [TODO.md](TODO.md#code-review-vom-14122026) unter jedem Punkt in der Zeile
  „Prüfung 14.12.“. 686 Tests grün, auch jede Testdatei einzeln.
  - Umgestuft: R06 von P1 nach P3, R07 von P1 nach P2, R24 und B02 von P2
    nach P4. P4 heißt jetzt „Dubletten, überflüssiger Code und theoretische
    Fälle“.
  - Schärfer als im Review beschrieben ist R08: Die zweite Übernahme eines
    Vorgangs überschreibt die erste.
  - Nur live klärbar und damit bei Jonathan: B01 (Sicherung außerhalb des
    Speichers), R22 (`X-Forwarded-Host` auf App Service) und bei R01 die
    Frage, ob die App-Registrierung weitere Secrets trägt.
  - Fachfragen: R18 an HR, B07 an die IT.
  - In P1 bleiben R01 bis R05 und B01. Im Alltag erreichbar sind davon R03
    (zwei Personen im selben Ticket) und R05 (sechs Dateien auf einmal im
    Meldeformular).

- **14.12.: Offboarding-Arbeitsschritte einzeln abhaken** (Commit `6413910`,
  686 Tests grün, Klicktest im Browser ok, über `a70f36a` in
  `Ready-to-publish`, über PR #28 in `main` und deployt).
  - Jede nicht leere Zeile der Arbeitsschritte (ohne führendes `•`/`-`) ist
    ein Schritt mit eigenem Haken, gespeichert als `schritte` (Liste von
    bool) an der Aufgabe. Zerlegung: `_task_steps()` in `boarding.py` und
    `stepsOf()` in `templates/offboarding.html`, beide müssen gleich bleiben.
  - Die Aufgabe ist genau dann erledigt, wenn alle Schritte erledigt sind.
    Der Haken an der Aufgabe setzt oder löscht alle Schritte.
  - PATCH nimmt je Aufgabe `schritte` als Liste mit `null` für unverändert
    (wie bei der Task-Liste), falsche Länge gibt 400.
  - Ältere Fälle ohne `schritte` leiten sie aus `erledigt` ab.
  - Im selben Commit: letzter Arbeitstag in der Offboarding-Übersicht fett
    (Moritz' lokale Änderung aus dem Code-Review-Stand).
  - Onboarding hat noch keine Checkliste, siehe TODO „Onboarding: Checkboxen
    zum Abarbeiten wie beim Offboarding". Kein Changelog-Eintrag, keine
    Versionsänderung.

- **14.12.2026 – Code-Review dokumentiert.** [TODO.md](TODO.md#code-review-vom-14122026)
  enthält 42 Prüfpunkte und zehn ergänzende Beobachtungen zu `work-in-progress`
  (`e107438` mit lokaler Änderung in `templates/offboarding.html`).
  Alle Punkte sind offen. Der Code blieb unverändert. Die Prüfung der Punkte
  steht im ersten Eintrag dieser Liste.

- **10.12.: Zeitzonen umgesetzt** (Commit `dd70a9a` auf `work-in-progress`,
  gepusht, 682 Tests grün, im Browser noch nicht geprüft). Grundlage ist
  Jonathans Notiz `HINWEIS-ZEITZONE.md` auf `roadmap`.
  - Neue Zeitstempel entstehen über `utc_stamp()` in `core.py` als UTC mit
    Zone (`...+00:00`). Der Browser rechnet sie in die Ortszeit des
    Betrachters um.
  - Altbestand: `migrate_naive_stamps()` in `db.py` läuft bei jedem Start
    (Aufruf in `dev.py`) und hängt `+00:00` an Zeitstempel ohne Zone in
    `app.db` und `archive.db` (Tickets, On- und Offboarding, Protokoll).
    Das Protokoll vermerkt „Zeitstempel umgestellt" mit der Anzahl, ein
    zweiter Start ändert nichts. Die Wahl Migration statt Fallback beim
    Ausliefern hat Claude getroffen, der Hinweis ließ beides offen. In der
    Produktion lässt sie sich nur über die Tagessicherung zurückdrehen.
    Lokale Dev-Daten waren deutsche Zeit und stehen nach der Migration ein
    bis zwei Stunden daneben. Die Zeitstempel der Dateianhänge bleiben ohne
    Zone, sie werden nie angezeigt.
  - Feste Tage rechnen über `berlin_now()` in `Europe/Berlin`: Tagesjob,
    Tagessicherung, Überfällig- und Offboarding-Erinnerung, Zuweisungsnotiz
    und Backup-Dateiname. Im Dashboard gilt eine Deadline ab Mitternacht
    deutscher Zeit als überfällig. Die 90-Tage-Grenze und die Karenz für
    lose Anhänge bleiben verstrichene Zeit in UTC.
  - Dashboard und Langzeitarchiv bilden die Tagesgruppen jetzt im Browser
    nach dem Tag des Betrachters (`groupByLocalDay` in `common.js`). Die
    API gruppiert weiter nach UTC-Tag.
  - `TZ` ist aus `provision.ps1`, `DEPLOY-AZURE.md`, `README.md` und
    `config.example.ini` entfernt. Neu in `requirements.txt` ist
    `tzdata==2026.2`, ohne das Paket findet Windows `Europe/Berlin` nicht.
  - Der Changelog-Eintrag steht unter „Unreleased", die Version blieb bei
    1.5.4.

- **10.12.: Ticketersteller bei intern angelegten Tickets** (Commit
  `9b63e79`, PR #26 nach `Ready-to-publish`, PR #27 nach `main`, Deploy
  grün, 676 Tests). Fehler: Im Dashboard-Formular „Neues Ticket erstellen"
  landete der eingetippte Name als `nutzer` und stand auf der Karte als
  „Angemeldet als", der Ersteller fehlte. Entscheidungen Moritz:
  - Legt ein Team-Mitglied ein Ticket an, ist es selbst `nutzer`
    (`reporter_name()` in `create_ticket`, `tickets.py`). Das Feld „Nutzer"
    im Formular ist weg, der Ansprechpartner bleibt optional und wörtlich.
    Neu am Ticket: `ersteller` (Konto des Team-Mitglieds, sonst `None`).
    `nutzer_upn` bleibt bei diesen Tickets leer, sie erscheinen also nicht
    unter „Meine Tickets" des Erstellers.
  - Altbestand: `migrate_team_reporters` in `tickets.py` läuft bei jedem
    Start (Aufruf in `dev.py`) und fasst nur Tickets mit `source` „manual"
    ohne `ersteller` an. Der eingetippte Name wandert zum Ansprechpartner
    (ein vorhandener wird mit Komma angehängt), der Ersteller kommt aus dem
    Protokolleintrag „Ticket erstellt". Das Protokoll vermerkt „Ersteller
    nachgetragen" mit der Anzahl. Tickets ohne Protokolleintrag (Protokoll
    ist auf 5000 Einträge begrenzt) und Tickets im Langzeitarchiv bleiben
    unverändert. Geprüft an einer Kopie der lokalen Daten, in der Produktion
    hat das Ergebnis noch niemand angesehen.
  - „Angemeldet als" heißt auf Ticketkarte, Filter und Suchfeldern
    „Ticketersteller". Geblieben sind „Angemeldet als" in der Kopfzeile und
    im Meldeformular (eigenes Konto), alle „Melder"-Begriffe (Dialog mit dem
    Melder aus dem Meldeformular), „Rücksprache mit Nutzer" und die
    Teams-Karten (dort weiter „Melder"). Ob die Teams-Karten auch
    „Ticketersteller" sagen sollen, ist offen.
  - Die Suche im Dashboard, im Langzeitarchiv und in der Wissensdatenbank
    findet zusätzlich den Ansprechpartner.
  - Der Changelog-Eintrag steht unter „Unreleased", die Version blieb bei
    1.5.4 (ein Versionssprung je Sitzung).

- **10.12.: v1.5.4 ist in `main` und deployt.** Release-Commit `f3171ef` auf
  `work-in-progress` (Tag `v1.5.4`, gepusht), Merge nach `Ready-to-publish`
  über PR #24, Pull Request #25 nach `main` als Merge-Commit `b6dade5`.
  Checks und Deploy-Workflow grün, 673 Tests. Enthalten ist alles, was unten
  unter dem 02.12. und 10.12. steht. Ob die App in der Produktion startet
  und unten 1.5.4 zeigt, hat noch niemand im Browser geprüft. Im Changelog
  beginnt der nächste Eintrag wieder unter „Unreleased".

- **10.12.: Pull Request #23 nach `Ready-to-publish` gemergt** (Merge-Commit
  `366783a`, CI grün, 673 Tests). Er bringt 20 Commits vom 09. und 10.12.
  aus `work-in-progress`: Checkliste als Pop-up vor dem Melden (einmal im
  Monat), Gerätename und „Bin ich in meiner Arbeit eingeschränkt?" im
  Meldeformular (die Antwort setzt die Startpriorität, nur ein Notfall im
  Text sticht), Fragezeichen mit Feldhinweis an jedem Feld, Ticketkarte mit
  Betreff als Überschrift und fetten Namen, „offen seit" nur bei
  unbearbeiteten Tickets, Liegezeit ab 24 h gezählt ab der letzten Änderung.
  Davor auf `Ready-to-publish`, ebenfalls noch nicht auf `main`: „Meine
  Tickets" unter `/mytickets`, „Melder wartet auf Antwort" quittierbar,
  Balkenfarbe nach Status unter „Meine Tickets", Pop-up meldet auch neue
  On- und Offboardings. Einzelheiten stehen im Changelog unter
  „Unreleased".
- **10.12.: Art des Anliegens im Meldeformular** (Commits `3af3620` und
  `abdb662`). Wunsch Moritz: Dropdown über der Frage zur Einschränkung mit
  „Bitte wählen" (Pflicht), „Support" und „Anfrage". Zuordnung von Moritz
  entschieden: Support wird als Typ „Fehler" gespeichert, Anfrage als
  „Aufgabe". Damit erscheint die Wahl im Dashboard wie bisher als Typ.
  Technik: `api_mitarbeiter_create_ticket` in `tickets.py` nimmt jetzt `typ`
  an (`allow_typ=True`), erlaubt sind nur `TYPES`. Die Pflicht prüft nur das
  Formular. Kommt ein Ticket über die API ohne `typ`, rät der Server den Typ
  wie bisher aus dem Text. Tests in `tests/test_melder_angaben.py`.
- **Lokaler Dev-Server:** `python dev.py` läuft mit `debug=False`, lädt also
  weder Code noch Templates neu. Nach Änderungen neu starten.

- **02.12.: „Melder wartet auf Antwort" ohne Antwort beenden** (Commit
  `03e80dc`, 660 Tests grün, von Moritz lokal im Browser geprüft, in
  `Ready-to-publish`). Wunsch Moritz: Sonst müsste die IT auf jedes „Danke"
  antworten. Moritz hat die Kombination aus zwei Vorschlägen gewählt:
  - × am Kennzeichen auf der Ticketkarte. Ein Klick ruft
    `POST /api/tickets/<id>/quittieren` (Team) auf. Das speichert die ID des
    letzten Melder-Kommentars als `wartet_quittiert` am Ticket und schreibt
    „Rückmeldung quittiert" ins Protokoll. Im Archiv gibt es das × nicht.
  - Eine Reaktion aus dem Team auf den letzten Melder-Kommentar beendet das
    Kennzeichen ebenfalls, der Melder sieht sie unter „Meine Tickets". Die
    Reaktion des Melders auf den eigenen Kommentar zählt nicht. Wird die
    Reaktion zurückgenommen, steht das Kennzeichen wieder. Damit gilt die
    Regel vom 01.12. „Reaktion ändert den Wartestatus nicht" nicht mehr.
  - Schreibt der Melder erneut, erscheint das Kennzeichen wieder.

  Technik: `_reporter_waiting` und `_last_reporter_comment` in `tickets.py`,
  das × und `acknowledgeReporter` in `templates/dashboard.html`. Nach einer
  Reaktion lädt das Dashboard die Ticketliste sofort neu. Lokal im Dev-Modus
  wirkt die Reaktion nicht, weil das Konto `lokal` dort Melder und Team
  zugleich ist.

- **01.12.: Reaktionen auf Kommentare** (Commit `4a4a455` auf
  `work-in-progress`, nur lokal, 653 Tests grün, Klicktest im Browser mit 12
  Prüfungen grün). Wunsch Moritz: Daumen hoch, Daumen runter, Lachen, Weinen,
  Herz. Von Claude festgelegt, nicht von Moritz entschieden:
  - Beide Seiten können reagieren, im Ticket-Dialog des Dashboards und unter
    „Meine Tickets". Der Melder nur auf Kommentare, die er sieht
    (`_reporter_sees`).
  - Eine Reaktion je Konto und Kommentar. Eine andere ersetzt sie, dieselbe
    noch einmal nimmt sie zurück.
  - Eine Reaktion benachrichtigt niemanden, ändert „Melder wartet auf
    Antwort" nicht und steht nicht im Protokoll (sonst liefe es voll).
  - Im Archiv werden Reaktionen nur angezeigt.

  Technik: gespeichert im Kommentar unter `reaktionen` als
  `{Schlüssel: [Konten]}`, Schlüssel in `REACTIONS` (`tickets.py`). Die
  Seiten bekommen `{Schlüssel: {anzahl, mine, namen}}` (`_project_reactions`),
  im Dashboard über `_with_reaction_view` in der Ticketliste und in der
  Antwort auf das Speichern. Routen:
  `POST /api/tickets/<id>/kommentare/<kid>/reaktion` (Team) und
  `POST /api/meine/tickets/<id>/kommentare/<kid>/reaktion` (Melder), Körper
  `{"reaktion": "<Schlüssel>"}`. Emojis und Leiste stehen in
  `static/js/common.js` (`REACTIONS`, `reactionsHtml`), das Aussehen in
  `static/css/aucom.css`. Nicht gewählte Emojis erscheinen erst, wenn der
  Mauszeiger über dem Kommentar ist, auf Touch-Geräten immer. Nicht geprüft:
  die Bedienung auf dem Handy.
- **01.12.: Berichtigung zum Link aus der Teams-Karte.** Die Archiv-Seite
  führt nur nicht lösbare Tickets (`ARCHIVE_PAGE_STATUS`), erledigte liegen
  in der Wissensdatenbank bzw. unter den erledigten Aufgaben. Der Link öffnet
  ein erledigtes Ticket deshalb nicht, sondern zeigt einen Hinweis darauf
  (Text mit Commit `4a4a455` angepasst). Für die Karte „Neue
  Melder-Rückmeldung" kommt das selten vor, weil der Kommentar des Melders
  ein erledigtes Ticket wieder öffnet.

- **01.12.: Teams-Karte zur Melder-Rückmeldung öffnet direkt das Ticket**
  (Commit `2108322` auf `work-in-progress`, nur lokal, 638 Tests grün,
  Klicktest im Browser mit 8 Prüfungen grün). Wunsch Moritz. Der Button „Im
  Dashboard öffnen" der Karte „Neue Melder-Rückmeldung" verlinkt auf
  `/dashboard?ticket=<id>` (`_comment_teams_payload` in `notify.py`).
  `openLinkedTicket` in `templates/dashboard.html` öffnet den Dialog nach dem
  ersten Laden und nimmt den Parameter aus der Adresse. Ein Ticket, das nicht
  mehr offen ist, wird unter `/archiv` gesucht, sonst kommt ein Hinweis. Die
  Karten für neue und überfällige Tickets verlinken weiter auf das Dashboard
  ohne Ticket. Nicht geprüft: ob Easy Auth den Parameter über eine
  Anmeldung hinweg behält, wenn die Sitzung abgelaufen ist.
- **01.12.: Rückmeldung einer Testerin in der Produktion** (aus ihrem
  Kommentar an Ticket #79, von Moritz als Bildschirmfoto geteilt). Zwei
  Punkte, beide offen:
  - Sie hat keine Teams-Direktnachricht bekommen. Ob `TEAMS_DM_WEBHOOK_URL`
    da schon gesetzt war und ob der Flow für ihr Konto lief, ist nicht
    geprüft. Das ist die offene Frage, ob der Flow-Bot fremde Konten
    anschreiben darf (siehe „Als Nächstes" Punkt 7). Der Verlauf des Flows in
    Power Automate zeigt es.
  - Unter „Meine Tickets" bleibt der orange Hinweis „Antwort der IT" stehen,
    auch nachdem sie das Ticket geöffnet hat. Das ist so gebaut: Der Hinweis
    steht, solange die letzte Nachricht von der IT kommt. Ein „gelesen" gibt
    es nicht.

- **01.12.: Screenshots am Melder-Kommentar** (Commit `ae49d8b` auf
  `work-in-progress`, nur lokal, 636 Tests grün, Klicktest im Browser mit 10
  Prüfungen grün). Wunsch Moritz: Melder sollen in ihren Kommentaren
  Screenshots mitgeben können. `api_meine_add_comment` in `tickets.py` nimmt
  neben JSON jetzt Formulardaten mit bis zu drei Bildern im Feld `bilder` an
  (`MAX_IMAGES_PER_COMMENT`, je 5 MB, PNG/JPEG/WebP/GIF, keine PDFs). Bilder
  und Kommentar gehen in einer Transaktion in die Datenbank, die Anhänge
  tragen die Kommentar-ID. Ein Kommentar darf nur aus einem Bild bestehen.
  Die Seite `templates/meine_tickets.html` hat Dateiauswahl, Einfügen mit
  Strg+V und eine Vorschau mit Entfernen. Das Team sieht die Bilder im
  Ticket-Dialog (dort war nichts zu ändern), die Teams-Karte nennt die Zahl
  der Anhänge als eigene Zeile. Nicht geprüft: Einfügen aus der echten
  Zwischenablage (der Klicktest löst das Ereignis künstlich aus) und die
  Bedienung auf dem Handy.

- **01.12.: Interne Kommentare unter „Meine Tickets"** (Commit `33a543d` auf
  `work-in-progress`, nur lokal, 628 Tests grün, im Browser geprüft). Moritz
  sah in der Produktion unter „Meine Tickets" seinen eigenen internen
  Kommentar, ohne Kennzeichnung. Ursache: `_project_ticket_for_reporter` in
  `tickets.py` zeigte „externe oder eigene" Kommentare, das war seit v1.4.1 so
  gewollt. Betroffen war nur, wer intern an einem selbst gemeldeten Ticket
  kommentiert hat, also Team-Mitglieder. Interne Kommentare anderer gingen
  nie an den Melder, dafür gab es schon einen Test. Entscheidung Moritz:
  Interne Kommentare bleiben bei Team und Admins, der Sonderfall wird
  markiert. Neu: `_reporter_sees` lässt einen internen Kommentar nur noch für
  seinen Autor durch, solange der im Team oder Admin ist, auch bei den
  Bildern (`_reporter_visible_att_ids`). Die Seite zeigt ihn gestrichelt mit
  „Intern · nur für das IT-Team sichtbar". In der Produktion (1.5.2) läuft
  noch das alte Verhalten.

- **01.12.: v1.5.2 ist in `main` und deployt.** Release-Commit `67d163b` auf
  `work-in-progress` (Tag `v1.5.2`, gepusht), Merge nach `Ready-to-publish`
  (`35c4344`), Pull Request #21 nach `main` als Merge-Commit `0eabe14`.
  Checks und Deploy-Workflow grün, 625 Tests. Enthalten: Direktnachricht an
  den Melder (Titel „IT-Support: …"), Entfernen des Mail-Wegs, Offboarding
  mit festem Austrittsdatum, letztem Arbeitstag und Erinnerung. Ob die App in
  der Produktion gestartet ist und unten 1.5.2 zeigt, hat noch niemand im
  Browser geprüft. Im Changelog beginnt der nächste Eintrag wieder unter
  „Unreleased".

- **01.12.: Rückmeldung von Jonathan** (Nachricht an Moritz, er arbeitete
  noch nach dem gelöschten `AUFTRAG-JONATHAN.md` vom 25.11.). Erledigt:
  `HR_USERS` mit vier Konten gesetzt. Drei davon sind der
  Unternehmensanwendung noch nicht zugewiesen und kommen deshalb nicht in
  die App, das macht Jonathan. Bewusst nicht gemacht: keine Gruppe für alle
  Mitarbeiter zugewiesen (vorgesehen ist später die Gruppe des
  organisationsweiten Teams), `TZ` nicht gesetzt (Grund siehe „Als
  Nächstes" Punkt 9). Er wollte als Nächstes einen Mail-Flow bauen. Der ist
  seit 27.11. überholt: Die App schickt dem Melder eine Teams-Direktnachricht,
  `EMAIL_WEBHOOK_URL` darf nicht gesetzt werden, solange `main` noch 1.5.1
  ist, sonst verschickt die Produktion Mails.
- **01.12.: Offboarding mit letztem Arbeitstag und Erinnerung** (Commits
  `05c20fd` und `e111597`, seit 01.12. auf `Ready-to-publish`, 625 Tests grün,
  Klicktest im Browser mit 11 Prüfungen grün). Wunsch und Entscheidungen von
  Moritz:
  - Das Austrittsdatum ist beim Anlegen Pflicht und steht danach fest. Der
    Fall-Dialog zeigt es nur an, `api_offboarding_update` lehnt eine Änderung
    mit 400 ab. Ältere Fälle ohne Austrittsdatum bleiben ohne.
  - Neues Feld `letzter_arbeitstag`, in der Maske direkt unter dem
    Austrittsdatum. Freiwillig, im Fall-Dialog änderbar für alle, die den
    Fall öffnen dürfen (Personalabteilung, Team, Admins). Das Protokoll nennt
    altes und neues Datum.
  - Erinnerung: `notify_offboarding_last_day` in `jobs.py` läuft im Tagesjob
    (`_after_sweep`) und schickt eine Karte in den IT-Kanal
    (`TEAMS_WEBHOOK_URL`), erwähnt wird das ganze IT-Team wie bei „Neues
    Offboarding". Schlüssel `woche` ab sieben Tagen vorher, `tag` ab einem
    Tag vorher, je Datum einmal. Gemerkt wird das im Fall unter `erinnert`
    als `{Schlüssel: Datum}`, erst nach erfolgreichem Versand. Ein geändertes
    Datum erinnert neu, erledigte Fälle bekommen nichts.
  - Der Tagesjob läuft mit dem ersten Aufruf des Tages. Fällt der Stichtag
    auf einen Tag ohne Aufruf (Wochenende), kommt die Erinnerung beim
    nächsten Aufruf, die Karte nennt dann die tatsächliche Zahl der Tage oder
    „heute". Liegt der letzte Arbeitstag an einem Montag, kommt „ein Tag
    vorher" deshalb erst am Montag selbst.
  - Ein Fall, der weniger als sieben Tage vor dem letzten Arbeitstag angelegt
    wird, bekommt die Wochen-Erinnerung beim nächsten Tagesjob.
  - Der Klicktest meldet zwei Konsolenzeilen, beide ohne Bezug zur Änderung:
    den absichtlichen 400 beim Absenden ohne Austrittsdatum und einen 404 für
    `/favicon.ico`, das es in der App nicht gibt.

- **01.12.: Der zweite Teams-Workflow für die Direktnachricht steht.** Er
  heißt „IT-Support-Tickets Direktnachricht", liegt in der Standardumgebung
  und läuft unter Moritz' Konto mit derselben Teams-Verbindung wie der
  Kanal-Flow „Webhookwarnungen an Tickets senden". Er ist eine Kopie dieses
  Flows, angelegt über die Power-Automate-API. Beide Karten-Aktionen posten
  als Flow-Bot in „Chat with Flow bot", Empfänger ist
  `triggerBody()?['empfaenger']`. Die Vorlagen-Bindung an Team und Kanal
  (Variable „flow.IL") fehlt in der Kopie, das Schema des Triggers kennt
  zusätzlich `empfaenger`. Der Kanal-Flow ist unverändert. Test mit einer
  Karte an Moritz' eigenes Konto: Flow-Lauf „Succeeded", Karte kam an. Damit
  ist geklärt, dass der Trigger `empfaenger` durchreicht. Ob der Flow-Bot
  jedes Konto anschreiben darf, ist nur für das eigene Konto geprüft. In der
  Produktion ist noch nichts aktiv: `TEAMS_DM_WEBHOOK_URL` ist nicht gesetzt
  und der Code liegt nicht auf `main`.
- **01.12.: Absender der Direktnachricht.** Die Karte kommt in Teams vom Bot
  „Workflows". So heißt die Teams-App von Power Automate, der Name lässt sich
  je Flow nicht ändern. Entscheidung Moritz: Der Flow-Bot bleibt, die
  Überschrift nennt den Absender. Alle drei Titel beginnen jetzt mit
  „IT-Support:" (Commit `1fa16a8` auf `work-in-progress`, 606 Tests grün).
  Verworfen sind das Posten als Benutzer (eigenes Konto oder Dienstkonto) und
  ein eigener Bot über Copilot Studio. Zweiter Test mit einer Karte, die der
  App-Code selbst baut und sendet (`_reporter_payload`, Anlass
  `melder_zuweisung`), an Moritz' Konto: Flow-Lauf „Succeeded".

- **27.11.: Melder bekommt eine Teams-Direktnachricht statt einer E-Mail**
  (Commits `c5e0a52` und `c3938f6` auf `work-in-progress`, 606 Tests grün).
  Entscheidungen von Moritz: Direktnachricht statt Mail, zweiter Flow statt
  Umbau des Kanal-Flows, nur der Melder bekommt etwas, die App baut die Karte,
  es bleibt bei den drei Anlässen (`antwort`, `melder_zuweisung`,
  `melder_erledigt`). Die App schickt die fertige Karte samt `empfaenger`
  (Konto des Melders) an `TEAMS_DM_WEBHOOK_URL`. Jede Karte verweist auf das
  Ticketsystem und hat den Button „Meine Tickets öffnen". `notify_email`
  heißt jetzt `notify_reporter`. Entfernt sind `EMAIL_WEBHOOK_URL`,
  `SUPPORT_TEAM_EMAIL` und alle Mails an Bearbeiter (Zuweisung, Erledigt,
  Melder-Kommentar, Boarding-Zuweisung), die Karten im IT-Kanal bleiben. Die
  Anleitung heißt jetzt `docs/melder-nachricht-einrichten.md`. Der Flow
  selbst existiert noch nicht, siehe „Als Nächstes" Punkt 7.
- **26.11.: v1.5.1 ist in `main` und deployt.** Release-Commit `cc4e9fd` auf
  `work-in-progress` (Tag `v1.5.1`), Merge nach `Ready-to-publish`
  (`aef1b26`), Pull Request #20 nach `main` als Merge-Commit `1b4d56f`. Der
  Deploy-Workflow lief mit allen Schritten erfolgreich durch, 609 Tests grün.
  Enthalten ist die gesamte Arbeit vom 25.11. und 26.11., siehe die Punkte
  darunter und den Changelog. Ob die App in der Produktion gestartet ist, hat
  noch niemand bestätigt: Von außen antwortet nur die Anmeldung (401).
- **26.11.: `TODO.md` geleert, Aufgaben für Jonathan entfernt** (auf Wunsch
  von Moritz). In der Liste steht nur noch der neue Punkt zu Checkboxen im
  Onboarding. `AUFTRAG-JONATHAN.md` ist gelöscht, die Punkte für Jonathan
  unter „Als Nächstes" sind raus. Der Stand davor steht in Commit `d43bcaf`.
- **26.11., auf `Ready-to-publish` seit Merge-Commit `3e16e63`:**
  - Kommentar des Melders öffnet ein erledigtes Ticket wieder (Commit
    `721854f`, Entscheidung Moritz). `api_meine_add_comment` in `tickets.py`
    setzt bei Status „Erledigt" auf „Offen" und leert `geloest_am`. Der
    Lösungstext bleibt als Entwurf, die Wissensdatenbank führt das Ticket
    erst nach erneutem Erledigen wieder. Dann geht auch `melder_erledigt`
    ein zweites Mal raus. „Nicht lösbar" bleibt unverändert, dazu gibt es
    keine Entscheidung.
  - Das Protokoll nennt bei geändertem Austrittsdatum altes und neues Datum
    (Commit `151d572`, `_de_date` und `date_change` in `boarding.py`).
  - 609 Tests grün. Changelog und README sind angepasst (`95b2978`).
- **26.11.: zweiter Klicktest, 21 Prüfungen grün** (Edge ohne Fenster,
  lokaler Server): PDF im Meldeformular anhängen, Symbol und Öffnen im
  Dashboard und unter „Meine Tickets"; Wiederöffnen durch Melder-Kommentar
  samt Hinweis und Kennzeichen im Dashboard; Bilder eines Vorschlags aus dem
  Langzeitarchiv laden über `/api/archiv/bilder/`; zweiter Dialog bei 390 px
  Breite ohne seitliches Scrollen. Auf einem echten Handy hat es niemand
  angesehen.

- **26.11.: Vorschläge „Ähnliche gelöste Tickets" und Offboarding-Datum**
  (Commits `d9e55ad`, `e7984fc`, `8f3657f`, `f78f972`, seit Merge-Commit
  `f6ef489` auf `Ready-to-publish`). 604 Tests grün, Klicktest im
  Browser mit 23 Prüfungen grün.
  - Aufgaben bekommen keine Vorschläge mehr, `api_ticket_suggestions` in
    `wissen.py` liefert für sie eine leere Liste.
  - „Ticket ansehen" öffnet das gelöste Ticket als zweiten Dialog über dem
    Ticket-Dialog (`openVorschlag`, `vorschlagModal` in
    `templates/dashboard.html`). Schließen führt zurück, Eingaben bleiben.
    Die Vorschlags-Route liefert dafür schon den ganzen Eintrag.
  - Bewertung: `PUT /api/tickets/<id>/vorschlaege/<eintrag>` mit `bewertung`
    1, -1 oder 0 (`api_rate_suggestion`). Gespeichert im kv-Store unter
    `vorschlag_bewertungen` als `{Eintrag: {Ticket: 1 | -1}}`, eine Bewertung
    je Ticket und Eintrag. Wirkung in `api_ticket_suggestions`: abgelehnte
    Einträge fehlen bei diesem Ticket, als sinnvoll bewertete stehen oben,
    die Summe aller Bewertungen geht als `bonus` in `wissen_search` und zählt
    nur bei Einträgen, deren Wörter den Mindestwert 2 erreichen. Die Summe
    hat keinen Deckel und der Speicher wird nie aufgeräumt (Kommentare im
    Code nennen den Ausweg). Die Suche unter `/wissen` nutzt die Bewertungen
    nicht.
  - Offboarding: Datumsfeld `austritt` im Fall-Dialog, `saveCase` sendet es
    nur bei Änderung. Die Route konnte das schon. Das Protokoll nennt bei
    „Offboarding geändert" weder altes noch neues Datum.
  - Der Klicktest lief mit Playwright aus einer eigenen venv im Scratchpad
    gegen einen lokalen Server mit Wegwerf-Daten. Skript und venv sind nicht
    im Repo, Playwright ist im Projekt nicht installiert.
  - Der zweite Dialog in Handy-Breite und die Bilder eines Vorschlags aus
    dem Langzeitarchiv sind im zweiten Klicktest geprüft (siehe oben).

- **26.11.: Automatische Priorität neu** (Commit `fd962af`, auf
  `Ready-to-publish`): vier Stufen aus Betreff und Nachricht. Aussagen des
  Melders gelten für Fehler und Aufgaben („nicht eilig" → „Niedrig",
  „dringend" → „Hoch", „Notfall" → „Dringend"), Störungswörter stufen nur
  Fehler auf „Hoch", Widersprüche bleiben „Mittel". Regeln in
  `classify_priority` (`tickets.py`), Listen direkt darüber. Reine
  Stichwortregeln ohne Grammatik: frei umgestellte Verneinungen („nicht so,
  dass es dringend wäre") erkennt die Automatik nicht. 591 Tests grün.

- **26.11.: Erledigte Aufgaben** (Commit `86873ad`, auf
  `Ready-to-publish`): Aufgaben lassen
  sich ohne Lösung erledigen und stehen unter `/aufgaben`, die
  Wissensdatenbank zeigt nur noch gelöste Fehler. Regeln in `tickets.py`:
  `is_done_task`, `is_wissen_entry`, `solution_missing`. `/aufgaben` rendert
  `wissen.html` mit `aufgaben=True`, die API `/api/aufgaben` nutzt
  `wissen_entries(is_done_task)`. Im Flow für `melder_erledigt` kann
  `ticket.loesung` jetzt leer sein, die Anleitung nennt das. 530 Tests grün,
  Klicktest im Browser grün.

- **25.11.: PDF-Anhänge beim Melden** liegen auf `work-in-progress` (Commit
  `cb30adb`, nur lokal, noch nicht gepusht). Das Meldeformular nimmt neben
  Bildern auch PDFs an. `_read_image_upload(..., allow_pdf=True)` in
  `tickets.py` prüft die Magic Bytes `%PDF-`, nur der Melde-Endpunkt schaltet
  das ein. Die Ansichten erkennen ein PDF daran, dass es nicht als Bild lädt
  (`onerror`), und zeigen dann `static/img/pdf.svg`. Ein wirklich defektes
  Bild sähe genauso aus. 506 Tests grün, im Browser noch nicht geprüft.
- **25.11.: Bugfix „Meine Tickets"** (Commit `39b1d4f`, ebenfalls nur lokal
  auf `work-in-progress`): Eine Melderin sah in der Produktion vom Team für
  ihren Namen angelegte Tickets samt Lösung. `_reporter_owns` vergleicht
  jetzt nur noch `nutzer_upn` mit dem angemeldeten Konto, der Namensabgleich
  ist weg. Tickets ohne UPN (vom Team angelegt oder vor v1.5.0 gemeldet)
  sieht der Melder dort nicht mehr. Im Dev-Modus speichert das Meldeformular
  `lokal` als Konto. 507 Tests grün.
- **25.11.: E-Mail an den Melder** (Commit `bedd848`, nur lokal auf
  `work-in-progress`): bei neuem Haupt-Bearbeiter (`melder_zuweisung`) und
  bei Erledigt (`melder_erledigt`, mit `ticket.loesung`). Empfänger ist
  `nutzer_upn`, Tickets ohne UPN lösen keine Mail aus. Der Power-Automate-
  Flow muss die beiden Werte noch kennen, die Doku dazu steht in
  `docs/email-benachrichtigung-einrichten.md`. 511 Tests grün.
- **25.11.: Abhängigkeiten angehoben** (Commit `52f57a9`, nur lokal auf
  `work-in-progress`): Flask 3.1.3, SQLAlchemy 2.1.9, python-dotenv 1.2.4.
  511 Tests grün in einer frischen venv (Python 3.14), auch mit
  `DeprecationWarning` als Fehler. Python 3.12 wie in der Produktion prüft
  erst `tests.yml` nach dem Push. Die lokale Umgebung braucht
  `pip install -r requirements.txt`.
- **25.11.: Phase 5 abgeschlossen** (Commits `a5b4ec4`, `045dfbb`, `95eed92`,
  nur lokal auf `work-in-progress`). Alle 14 Seiten erben von
  `templates/base.html`. Gemeinsame Stile liegen in `static/css/` (global
  `aucom.css`, dazu `listen.css`, `wissen.css`, `boarding.css`,
  `formular.css`, `editor.css`), gemeinsame Helfer in `common.js`. Alle
  Dialoge samt Pop-up für neue Tickets sind native `<dialog>` mit
  `openDialog`, `closeDialog` und `initDialog`. Escape und Klick auf den
  Hintergrund schließen überall, neu auch bei On- und Offboarding. Schließt
  der Browser hart, öffnet `initDialog` neu und fragt nach ungesendeten
  Eingaben. `tests/test_dialoge.py` wacht darüber, 512 Tests grün.
- **25.11.: Teams-Karte bei neuem On-/Offboarding** (Commit `b71d1ef`, nur
  lokal auf `work-in-progress`): Karte in den IT-Kanal über
  `TEAMS_WEBHOOK_URL`, getaggt werden alle Konten aus `TEAM_USERS` und
  `ADMIN_USERS`. Der Teams-Flow läuft unter Moritz' Benutzer, braucht dafür
  aber keine Änderung. 515 Tests grün.
  - Klicktest: Edge ohne Fenster (Playwright) gegen einen lokalen Server mit
    festen Testdaten. Screenshots aller 15 Seiten und 6 Dialoge, Desktop und
    Handy-Breite, vorher und nachher pixelgleich bis auf Kantenglättung an
    den Dialogecken. Die Skripte lagen im Scratchpad und sind nicht im Repo.
  - Noch nicht von Hand angesehen: zwei Tabs gleichzeitig und ein echtes
    Handy.

Seit dem 12.11.2026 läuft die technische Überarbeitung. Ein Audit von `main`
(v1.4.1) hat 55 Befunde ergeben, darunter doppelter Code, Logiklücken und
Schwachstellen im Betrieb. Befunde mit Belegen und der Plan in sieben Phasen
stehen in `docs/superpowers/plans/2026-11-12-technische-ueberarbeitung.md` auf
dem Arbeits-Branch. Inhaltliche Arbeit kommt erst danach.

- `main` = **v1.4.1** plus der Stand von `new-featuers-3` (On-/Offboarding-
  Bearbeiter, Emoji-Bereinigung, Workflow-Filter). Pull Request #17 wurde am
  12.11. gemergt, das Deploy lief erfolgreich durch.
- **Seit dem 12.11. enthält `main` auch die technische Überarbeitung.** Pull
  Request #18 ist als Merge-Commit `db40e98` gemergt, die 46 Einzel-Commits
  bleiben erhalten. Der Deploy-Workflow lief erfolgreich durch. Ob die App in
  der Produktion gestartet ist, muss noch jemand durch Öffnen der Seite
  bestätigen, von außen ist das wegen der Anmeldung nicht zu sehen.
- `Ready-to-publish` sammelt seit dem 12.11. geprüfte Änderungen, siehe
  Entscheidung 9. Der Branch wurde zuerst auf den Stand von `main` gebracht
  (Merge-Commit `f11a595`) und enthält seit dem Merge-Commit `c2169cc` auch
  den Arbeits-Branch. Er liegt damit vier inhaltliche Commits vor `main`.
  Nach `main` geht davon erst etwas, wenn Moritz es ansagt.
- `technische-ueberarbeitung` ist gepusht und liegt vier Commits vor `main`.
  Zwei betreffen die Anleitung zur E-Mail-Benachrichtigung, `9c7c090` bringt
  die Rolle Personalabteilung und `8560e1e` die Buttons der Startseite je
  Rolle. 504 Tests, alle grün, auch in `tests.yml` auf GitHub.
  - Konten im App-Setting `HR_USERS` dürfen Offboarding-Fälle anlegen,
    ansehen und bearbeiten, das Offboarding-Archiv einsehen und die
    Aufgaben-Vorlage ändern. Dashboard, Tickets, Onboarding-Übersicht,
    Protokoll und Backup bleiben für sie gesperrt.
  - Die Offboarding-Übersicht führt sie zurück zur Startseite, weil sie das
    Dashboard nicht öffnen können.
  - Buttons der Startseite: „Offboarding" sehen Personalabteilung, Team und
    Admin. „Onboarding" sehen nur noch Abteilungsleiter und Admin, das Team
    geht dafür über das Dashboard. „Dashboard" bleibt bei Team und Admin. Die
    Buttons sind Abkürzungen, an den Rechten ändert sich nichts. Die Matrix
    steht als Test in `tests/test_seiten.py` (`BUTTONS`).
  - Rollen addieren sich. Ein Konto kann in mehreren Listen stehen, zum
    Beispiel in `HR_USERS` und `DEPARTMENT_HEAD_USERS`.
  - Im Code sind das `HR_USERS`, `user_is_hr()` und der Decorator
    `hr_or(...)` in `auth.py`. Die Offboarding-Routen in `boarding.py` tragen
    `@hr_or(team_required)`, die drei Routen der Vorlage
    `@hr_or(admin_required)`.
- Mit Pull Request #18 kamen die folgenden Teile nach `main`. Der Stand
  damals waren 466 Tests, alle grün, auch im ersten Lauf von `tests.yml`
  (Python 3.12, Ubuntu). Die Versionsnummer steht nur noch unten auf der
  Startseite.
  - **Phase 1, Sicherheitsnetz:** `tests.yml` führt `pytest` bei Pull Requests
    und Pushes auf Arbeits-Branches aus. Die Tests schalten den Prod-Modus nur
    noch über die Fixture `prod_mode` in `tests/conftest.py`. Neu sind
    `test_seiten.py` (jede Seite je Rolle), `test_wissen_vertrag.py` und
    `test_detail_felder.py`.
  - **Phase 2, Fehler, die Wissen oder Daten kosten:**
    - Die Lösung eines erledigten Tickets lässt sich nicht mehr leeren.
    - Der Ticket-Dialog sendet nur geänderte Felder, zeigt abgelehnte
      Speicherversuche als Meldung und speichert beim Schließen.
    - „Meine Tickets" ordnet über das Konto zu (`nutzer_upn` am Ticket), der
      Anzeigename gilt nur noch für Altbestand. Der Melder sieht die Lösung
      erst bei „Erledigt". Die Bearbeiter-Auswahl im Meldeformular ist weg.
    - Der Sweep verliert keine nachträglichen Änderungen mehr, ein Fehlschlag
      wird nach 15 Minuten wiederholt und steht im Protokoll. Erinnerungen
      laufen im Hintergrund.
    - Ticket und Bilder werden in einer Transaktion geschrieben und gelöscht.
    - Auf App Service bricht der Start ab, wenn `REQUIRE_LOGIN` nicht an ist
      oder `DATA_DIR` fehlt. `SECRET_KEY`, `SESSION_HOURS` und
      `SESSION_COOKIE_SECURE` gibt es nicht mehr.
  - **Dialog Melder und IT (12.11., außerhalb des Plans):** Ein Kommentar des
    Melders unter „Meine Tickets" markiert die Ticketkarte im Dashboard als
    „Melder wartet auf Antwort", bis die IT für den Melder sichtbar antwortet.
    Ein offenes Dashboard blendet neue Rückmeldungen ein. Über den
    E-Mail-Webhook geht bei einem Melder-Kommentar eine Mail an die Bearbeiter
    (`anlass` `melder_kommentar`) und bei einer sichtbaren Antwort eine Mail an
    das Konto des Melders (`anlass` `antwort`, Link auf „Meine Tickets"). Die
    Teams-Karte bei Melder-Kommentaren gab es schon.
  - **Phase 3, Wissensdatenbank:**
    - Lesemodell aus `is_wissen_entry`, `wissen_entries` und `wissen_search`
      in `dev.py`. `api_wissen` ruft nur noch auf.
    - Stichwortsuche. Jedes Wort zählt einzeln, durchsucht werden Betreff,
      Lösung, Nachricht, Schritte, Kommentare und die Ticketnummer (`#57`).
      Ein Treffer in Betreff oder Lösung zählt doppelt, bei Gleichstand
      gewinnt die neuere Lösung. Füllwörter stehen in `_WISSEN_STOPWORDS`.
    - Der Ticket-Dialog zeigt bis zu drei ähnliche gelöste Tickets
      (`GET /api/tickets/<id>/vorschlaege`).
    - `/api/wissen` liefert höchstens 50 Einträge, die Gesamtzahl steht im
      Header `X-Total-Count`.
    - Pflege. Im Dialog von `/wissen` lässt sich die Lösung korrigieren und
      ein Ticket wieder öffnen. Archiveinträge kann ein Admin korrigieren und
      löschen (`PATCH` und `DELETE /api/archiv/tickets/<id>`).
    - Das Langzeitarchiv durchsucht und zeigt die Lösung.
    - Der automatische Betreff ist die erste Zeile der Nachricht. Ein leerer
      Betreff wird abgelehnt.
  - **Phase 4, Backend entflechten:**
    - `db.py` hat eine generische Ablage (`_load`, `_store`, `_next_nr`).
      Speichern schreibt nur geänderte Zeilen. `DATABASE_URL` gibt es nicht
      mehr, die App läuft nur mit SQLite.
    - `assignee_name()` gibt jeder Seite denselben Namen mit. „Übernehmen"
      im Pop-up geht damit auch auf `/protokoll` und `/benutzer`.
    - `login_required`, `_has_role` und `_image_response` ersetzen
      wiederholte Blöcke. `_card_payload` baut alle vier Teams-Karten.
    - Toter Code ist entfernt (Backfills, Kaskaden-Löschung, zwei
      `db`-Funktionen). Geblieben sind `/gast`, `ASSIGNEE_UPNS` und die
      Lese-Endpunkte für Formular und Vorlage.
    - `dev.py` ist in Module geteilt und nur noch der Einstieg (`dev:app`,
      rund 130 Zeilen). Reihenfolge der Module: `core`, `auth`, `notify`,
      `tickets`, `jobs`, `boarding`, `wissen`. Ein Modul importiert nur
      frühere. Routen, Request-Hooks und alle Teams- und Mail-Payloads sind
      nach jedem Schritt mit dem Ausgangsstand verglichen und identisch.
    - **Für Tests wichtig:** Einstellungen werden am besitzenden Modul
      gepatcht (`core.REQUIRE_LOGIN`, `auth.ASSIGNEES`, `notify.notify_email`,
      `jobs.run_sweep`). `monkeypatch.setattr(dev, ...)` wirkt nicht mehr.
      Die Tabelle steht in `CLAUDE.md` auf dem Arbeits-Branch.
  - **Phase 5, Frontend (nur die Logik-Punkte):**
    - Ein Ladefehler erscheint als „Laden fehlgeschlagen" statt als leere
      Liste (`loadJson` in `common.js`). „Ticket hinzufügen" zeigt die
      Ablehnung des Servers und fängt den Doppelklick ab.
    - `apiFetch` erkennt eine abgelaufene Anmeldung auch als Umleitung zum
      Login und lädt die Seite neu, höchstens einmal je Minute. Melde- und
      Onboarding-Formular behalten dabei die Eingaben. **Nur im Nachbau
      geprüft, in Produktion noch nicht beobachtet.**
    - Grenzwerte (Zeichenlängen, Bildanzahl, Bildgröße) kommen über den
      Kontext-Prozessor `_inject_limits` in `dev.py` in alle Templates.
    - Offboarding speichert je Aufgabe nur geänderte Felder (`null` heißt
      unverändert), zeichnet unbekannte Bereiche und zeigt die Notiz.
    - Eine Onboarding-Einreichung speichert ihre Felder (`felder`).
    - Offen sind das Basis-Template und der gemeinsame Dialog. Beide ändern
      jede Seite sichtbar.
  - **Phase 6, Betrieb (drei von fünf Schritten):**
    - Der Tagesjob sichert `app.db` und `archive.db` nach `DATA_DIR/backups`
      und behält sieben Tage. Ein Fehlschlag steht im Protokoll unter
      „Sicherung". Die Wiederherstellung steht in `DEPLOY-AZURE.md` und läuft
      als Test durch.
    - `provision.ps1` setzt `TZ=Europe/Berlin`.
    - Das Protokoll filtert auf dem Server über alle Einträge
      (`/api/audit?benutzer=&aktion=&q=`).
    - Doku-Angleichung: `TODO.md` und `HANDOVER.md` sind aus dem Code-Branch
      entfernt und liegen nur noch hier auf `roadmap`. Der Changelog bleibt
      beim Code. Ein Test prüft die Links in den Markdown-Dateien.
    - Offen: der Prüfaufruf nach dem Deploy samt Heben der Abhängigkeiten.
- Lokale Testversion: `python -m flask --app dev run --reload`, dann
  http://127.0.0.1:5000. Der Server lädt bei Code-Änderungen selbst neu.

**Achtung vor dem Merge nach `main`:** In Produktion müssen die App-Settings
`REQUIRE_LOGIN=true` und `DATA_DIR=/home/data` gesetzt sein. Fehlt eines oder
ist es falsch geschrieben, startet die App nach dem Deploy nicht mehr. Moritz
hat am 12.11. bestätigt, dass beide stimmen.

## Entscheidungen vom 12.11.2026 (Moritz)

1. Die Wissensdatenbank wird als Funktion ausgebaut. Einzelne Stichwörter
   sollen alle passenden Einträge finden, und die App soll inhaltlich passende
   Einträge vorschlagen. Artikel als Dateien im Repo kommen nicht.
2. `new-featuers-3` ging zuerst nach `main` (erledigt).
3. Admins dürfen Archiveinträge korrigieren und löschen. Eine
   Aufbewahrungsfrist ist nicht nötig.
4. Der Changelog kommt zurück in die Code-Branches.
5. `DATABASE_URL` wird gestrichen, die App bleibt bei SQLite.
6. Versionsnummern steigen künftig deutlich langsamer, überwiegend in der
   Patch-Stelle. Alte Tags werden nicht nachgezogen.
7. Der Melder sieht die Lösung erst bei „Erledigt".
8. Der Melder wählt im Meldeformular keinen Bearbeiter mehr, zuweisen kann nur
   das Team.
9. Geprüfte und freigegebene Änderungen gehen zuerst nach `Ready-to-publish`.
   Dort wird gesammelt, von dort geht es später nach `main`. Der direkte Weg
   vom Arbeits-Branch nach `main` entfällt.
10. Die Personalabteilung bekommt eine eigene Rolle mit Zugriff auf
    Offboarding-Fälle und Offboarding-Vorlage. Die Vorlage ist damit keine
    reine Admin-Sache mehr.
11. Die Zuweisung an der Unternehmensanwendung in Entra bleibt eingeschaltet.
    Wer die App nutzen soll, wird dort zugewiesen. Die Rechte in der App
    kommen zusätzlich über die Rollenlisten in den App-Settings.

## Als Nächstes

**Zuerst (Stand 15.12.):** Moritz prüft die Kontrollansicht zum neuen
Dashboard-Layout und entscheidet die offenen Punkte im Plan (siehe oben).
Erst danach wird gebaut.

**Zuerst (Stand 14.12.):** v1.5.5 ist über PR #28 in `main` und deployt.

**Zuerst (Stand 10.12.):** Die App in der Produktion öffnen und prüfen, dass
sie startet, unten 1.5.4 steht und das Meldeformular die Art des Anliegens
zeigt. Im Dashboard nachsehen, ob #103 und #104 jetzt den Ersteller als
Ticketersteller und den eingetippten Namen als Ansprechpartner zeigen, und
ob im Protokoll „Ersteller nachgetragen" steht.

0. **Nach dem Release v1.5.1 (26.11.):** Die App in der Produktion öffnen
   und prüfen, dass sie startet, unten auf der Startseite 1.5.1 steht und die
   Tickets da sind. Neue Arbeit geht wieder auf `work-in-progress`, von dort
   nach `Ready-to-publish`. Im Changelog beginnt der nächste Eintrag wieder
   unter „Unreleased".
1. **Klicktest:** am 12.11. automatisiert in einem echten Browser
   durchgespielt (Edge ohne Fenster, Server im Produktionsmodus mit den drei
   Konten Melder, Team und Admin), 48 Prüfungen ohne Abweichung und ohne
   Skriptfehler. Abgedeckt sind Rollen, Meldeformular, „Meine Tickets",
   Pop-up mit „Übernehmen", Kennzeichen „Melder wartet auf Antwort", Antwort
   im Dialog, Speichern beim Schließen mit Escape, Erledigen,
   Stichwortsuche, Lösung korrigieren, Vorschläge, Wieder öffnen,
   Offboarding und Protokoll-Filter. Nicht abgedeckt sind zwei Tabs
   gleichzeitig und das Aussehen auf dem Handy. Die Liste für einen Blick von
   Hand bleibt stehen:
   **Moritz:** den Ticket-Dialog lokal im Browser prüfen. Lösung tippen und
   mit Escape schließen (Text muss gespeichert sein). Dasselbe Ticket in zwei
   Tabs öffnen, in einem die Lösung eintragen, im anderen einen Schritt
   abhaken (Lösung muss bleiben). Einen Kommentar tippen und den Dialog
   schließen (Rückfrage muss kommen). Das Meldeformular ansehen (keine
   Bearbeiter-Auswahl). Für den Melder-Dialog unter „Meine Tickets" einen
   Kommentar schreiben (die Karte im Dashboard muss „Melder wartet auf
   Antwort" zeigen), dann im Ticket-Dialog mit Haken „für Melder sichtbar"
   antworten (das Kennzeichen muss verschwinden, „Meine Tickets" zeigt
   „Antwort der IT"). Für Phase 3 in `/wissen` mit zwei Stichwörtern suchen,
   eine Lösung korrigieren und ein Ticket wieder öffnen. Im Dashboard ein
   Ticket öffnen, zu dem es ein ähnliches gelöstes gibt (der Abschnitt
   „Ähnliche gelöste Tickets" muss erscheinen).
2. **Pull Request #18 ist gemergt und deployt** (12.11.). Als Nächstes bitte
   die App in der Produktion öffnen und prüfen, dass sie startet und die
   Tickets da sind. Zeigt sie „Application Error", fehlt `DATA_DIR` oder
   `REQUIRE_LOGIN` hat einen falschen Wert (siehe oben). Für neue Arbeit
   einen frischen Arbeits-Branch von `main` anlegen oder
   `technische-ueberarbeitung` weiterverwenden, der Branch besteht noch.
3. **Phase 5 ist abgeschlossen** (25.11., auf `work-in-progress`, siehe
   „Aktueller Stand"). Von Phase 6 fehlt nur der Prüfaufruf nach dem Deploy.
   Er braucht einen Pfad, den Easy Auth ohne Anmeldung durchlässt. Ob es den
   geben soll, ist nicht entschieden.
4. Seit dem Merge von #17 liegen Kopien von `TODO.md` und `HANDOVER.md` mit
   Stand 27.07. auf `main`. Sie werden mit der Doku-Angleichung (Phase 6)
   entfernt, samt Anpassung von `DOCS-AUF-ROADMAP.md` und `CLAUDE.md`.
5. Aus der Sitzung vom 27.07. übernommen, Stand unbekannt: App-Settings
   `DEPARTMENT_HEAD_USERS`,
   `ASSIGNEE_UPNS` und das Repo-Secret `TEAMS_DEV_WEBHOOK_URL` setzen.
   `EMAIL_WEBHOOK_URL` und `SUPPORT_TEAM_EMAIL` liest die App seit dem 27.11.
   nicht mehr.
   Prüfen, ob `TEAM_USERS` gesetzt ist, sonst hat das Team keinen
   Dashboard-Zugriff.
6. **Entscheidungen zum Melder-Dialog sind gefallen.** Nachricht bei
   „Erledigt": ja (25.11., seit 27.11. als Teams-Direktnachricht). Kommentar
   auf ein erledigtes Ticket: öffnet es wieder
   (26.11., siehe „Aktueller Stand"). Offen ist nur der Fall „Nicht lösbar":
   Dort ändert ein Kommentar nichts, die Teams-Karte geht raus, im
   Dashboard sieht es niemand.
7. **Direktnachricht an den Melder: Code und Flow sind in der Produktion
   (v1.5.2, 01.12.), aktiv ist sie noch nicht.** Bis das App-Setting steht,
   bekommt der Melder nichts. Offen, in dieser Reihenfolge:
   - `TEAMS_DM_WEBHOOK_URL` im Portal setzen. Die URL steht im Trigger des
     Flows in Power Automate.
   - Schritt 6 der Anleitung
     [docs/melder-nachricht-einrichten.md](docs/melder-nachricht-einrichten.md)
     in der App durchspielen und dabei mit einem zweiten Konto prüfen, ob der
     Flow-Bot auch andere Konten anschreiben darf.
   - Die Anleitung nennt die beiden Tenant-Fragen noch als ungeprüft und
     beschreibt den Aufbau von Hand, das ist anzupassen.
8. **Offboarding mit letztem Arbeitstag (01.12.):** seit v1.5.2 in der
   Produktion. Die Erinnerung nutzt den bestehenden Kanal-Flow, einzurichten
   ist nichts. Nach dem ersten echten Fall prüfen, ob die Karten kommen.
9. **Zeitzonen (Wunsch Jonathan, 01.12.):** umgesetzt am 10.12. auf
   `work-in-progress` (`dd70a9a`, gepusht, siehe „Aktueller Stand"). Offen:
   ein Blick im Browser (Uhrzeiten, Tagesgruppen, überfällige Deadline) und
   der Weg über `Ready-to-publish` nach `main`. Nach dem Deploy im Protokoll
   nachsehen, ob „Zeitstempel umgestellt" steht und alte Tickets die
   richtige Uhrzeit zeigen. **Jonathan:** `TZ` bleibt in der Produktion
   ungesetzt. `HINWEIS-ZEITZONE.md` liegt noch auf `roadmap` und kann weg,
   sobald die Änderung deployt ist.

## Hinweise

- `TODO.md` und `HANDOVER.md` werden auf Branch `roadmap` gepflegt und nach
  jeder Sitzung aktualisiert. Für `TODO.md`, `HANDOVER.md` und `CHANGELOG.md`
  auf `roadmap` gilt eine Dauerfreigabe für Commit und Push.
- Auf dem Arbeits-Branch darf nach grünem `pytest` ohne Rückfrage lokal
  committet werden. Push, Pull Request und alles Richtung `main` brauchen
  weiter eine Freigabe.
- Der Changelog gehört laut Entscheidung 4 in die Code-Branches. Die Kopie
  auf `roadmap` wird weiter mitgepflegt.
- Auf `roadmap` liegt außerdem eine Kopie der Anleitung
  `docs/melder-nachricht-einrichten.md` (bis 27.11.
  `email-benachrichtigung-einrichten.md`). Gepflegt wird sie im
  Code-Branch, hier wird sie gespiegelt.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- Geheimnisse (Webhook-URLs, Adressen) nie einchecken — nur als App-Setting in
  Portal/GitHub.
