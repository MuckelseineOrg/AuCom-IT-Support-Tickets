# TODO

Offene Aufgaben und Ideen für das Ticketsystem. Diese Liste wird laufend
gepflegt — **vor der Arbeit hier reinschauen** und Erledigtes abhaken.

Unter jedem Punkt steht der abgestimmte Umfang (Entscheidungen aus der Planung).

Die Liste wurde am 26.11.2026 auf Wunsch von Moritz geleert. Der Stand davor
steht in der Git-Historie dieses Branches, zuletzt in Commit `d43bcaf`.

## Offen

- [ ] **Onboarding: Checkboxen zum Abarbeiten wie beim Offboarding**
  *(2026-11-26, offen)*
  - Wunsch Moritz (26.11.): Öffnet ein Team-Mitglied in der
    Onboarding-Übersicht ein eingegangenes Onboarding, soll es dort wie beim
    Offboarding Checkboxen zum Abarbeiten geben.
  - Heute: Der Dialog der Übersicht (`openModal` in
    `templates/onboarding.html`) zeigt Status, Bearbeiter und die Antworten
    des Formulars nur zum Lesen. Den Status („Neu", „In Bearbeitung",
    „Erledigt") setzt das Team von Hand über das Dropdown in der Liste
    (`api_onboarding_update` in `boarding.py`).
  - Vorbild Offboarding: Aufgaben aus einer Vorlage, je Aufgabe ein Haken und
    eine Notiz, ein Button „Speichern". Der Status ergibt sich aus dem
    Fortschritt (`_instantiate_tasks`, `_offboarding_status`,
    `api_offboarding_update` in `boarding.py`, Dialog in
    `templates/offboarding.html`).
  - [ ] Klären: Woran hängen die Haken? An den Antworten des Formulars (je
    bestellter Position ein Haken, zum Beispiel Laptop oder Teams) oder an
    einer eigenen Aufgaben-Vorlage wie beim Offboarding.
  - [ ] Klären: Ergibt sich der Status dann aus den Haken, oder bleibt das
    Dropdown.
  - [ ] Umsetzung mit Tests und Klicktest im Browser.

## Code-Review vom 14.12.2026

Geprüfter Stand war `work-in-progress` bei `e107438` einschließlich der lokalen
Änderung in `templates/offboarding.html`. R01–R42 entsprechen den Nummern im
Review, B01–B10 den weiteren Beobachtungen in ihrer ursprünglichen Reihenfolge.
Die Priorität gibt die empfohlene Bearbeitungsreihenfolge an. Alle Punkte
sind offen. Die Bewertung basiert auf einer statischen Prüfung und einzelnen
JavaScript-Tests im Speicher. Die Azure-Konfiguration wurde nicht live geprüft.
Die Zeilenangaben beziehen sich auf den geprüften Stand. HTML-Dateien liegen
unter `templates/`, JavaScript-Dateien unter `static/js/`.

### P1 – Zugangsdaten, Zugriffsrechte und Datenverlust

- [ ] **R01 – Bei der Secret-Rotation andere Zugangsdaten erhalten.**
  `deploy/provision.ps1:90–109` wählt den ersten Treffer nach Anzeigename.
  Der verwendete Reset entfernt standardmäßig alle Passwörter und Schlüssel
  dieser App-Registrierung. Die Ziel-App eindeutig prüfen und sicherstellen,
  dass andere Anbindungen auch nach der Rotation funktionieren.
  [Azure-CLI-Dokumentation](https://learn.microsoft.com/en-us/cli/azure/ad/app/credential?view=azure-cli-latest)
- [ ] **R02 – Client-Secret aus Fehlermeldungen heraushalten.**
  `deploy/provision.ps1:38–41,108–110` gibt bei einem Fehler die komplette
  Argumentliste aus. Mit einem Testwert prüfen, dass weder der Befehl noch
  die Fehlerausgabe vertrauliche Werte im Protokoll hinterlassen.
- [ ] **R03 – Fremde Änderungen beim Speichern und Schließen erhalten.**
  `dashboard.html:2166–2300` übernimmt den aktuellen Serverstand als
  Vergleichsbasis, lässt aber alte Feldwerte im Dialog stehen. Im Speicher
  reproduziert. Person A ändert Lösung und Schritte, Person B nur die Deadline.
  Beim Schließen von B müssen Lösung und Schritte von A erhalten bleiben.
- [ ] **R04 – Nach abgebrochener Archivierung die aktuelle Boarding-Fassung sichern.**
  `db.py:487–501` überspringt vorhandene Archivkopien. `jobs.py:59–75`
  entfernt danach die Live-Fassung. Für On- und Offboardings einen Abbruch
  zwischen Kopieren und Löschen mit anschließender Änderung testen. Nach
  dem nächsten Lauf muss die neueste Fassung im Archiv stehen.
- [ ] **R05 – Nur sichtbare Anhänge versenden.**
  `mitarbeiter_ticket.html:313–320,392` bricht bei einer zu großen oder
  sechsten Datei vor dem Aktualisieren der Vorschau ab. Bei sechs Bildern
  blieben im Speichertest fünf unsichtbar zum Versand vorgemerkt. Vorschau
  und tatsächliche Versandliste müssen auch nach Fehlern übereinstimmen.
- [ ] **R06 – Rollen und Ticketbesitz bei Änderungen des Anmeldenamens prüfen.**
  `auth.py:145–152` und `tickets.py:712–718` verwenden den UPN. Umbenennung
  und Wiedervergabe einer Adresse können Zuordnungen verlieren oder auf ein
  anderes Konto übertragen. Stabile Entra-Identitäten und die Zuordnung
  vorhandener Tickets prüfen. Beide Fälle mit getrennten Konten testen.
  [Microsoft zu Identitätsmerkmalen](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation)
- [ ] **R07 – Abgebrochene Tagesjobs am selben Tag nachholen.**
  `jobs.py:155–188` speichert `last_sweep` unmittelbar nach dem Start des
  Hintergrundthreads. Ein Neustart oder Backupfehler kann die Sicherung
  und Erinnerungen für den Rest des Tages ausfallen lassen. Die Teilaufgaben
  getrennt prüfen und erfolgreiche Zustellungen beim Wiederholen auslassen.
- [ ] **B01 – Wiederherstellung bei Verlust des Speicherorts absichern.**
  Laut `jobs.py:113–129` liegen beide Datenbanken und ihre automatischen
  Sicherungen auf demselben Speicher. Prüfen, ob außerhalb davon aktuelle
  Kopien bestehen und sich beide Datenbanken daraus wiederherstellen lassen.

### P2 – Fehler im Arbeitsablauf und Sicherheitsrisiken

- [ ] **R08 – Gleichzeitige Übernahme eines Vorgangs absichern.**
  `ticket-notify.js:398–414` meldet auch dann Erfolg, wenn zwischenzeitlich
  jemand anderes übernommen hat. Für Tickets, On- und Offboardings prüfen,
  dass nur die erste Übernahme gelingt und die zweite den Konflikt anzeigt.
- [ ] **R09 – Beim schnellen Abhaken die letzte Eingabe behalten.**
  `dashboard.html:2244–2254` kann einen in der Zwischenzeit entfernten
  Haken durch eine ältere Serverantwort wieder setzen. Im Speicher
  reproduziert. Mit verzögerten Antworten und schnellem Umschalten testen.
- [ ] **R10 – Neue Kommentare nach dem Tippen anzeigen.**
  `dashboard.html:2271–2299` übernimmt eingehende Kommentare beim Tippen
  in den lokalen Zustand, lässt aber die Anzeige aus. Auch beim nächsten
  Abruf fehlt der Kommentar, weil seine ID bereits bekannt ist. Im Speicher
  reproduziert. Nach Fokuswechsel muss er ohne Verlust des Entwurfs erscheinen.
- [ ] **R11 – Hauptbearbeiter aus den Mitbearbeitern entfernen.**
  `tickets.py:1209–1218` bereinigt die Liste nur bei einer Änderung der
  Mitbearbeiter. Wird ein Mitbearbeiter später Hauptbearbeiter, kann die
  Statistik ihn doppelt zählen. Beide Reihenfolgen der Zuweisung testen.
- [ ] **R12 – Falsche JSON-Datentypen kontrolliert ablehnen.**
  `tickets.py:403–426,876–877` ruft `.strip()` und `.get()` teilweise ohne
  Typprüfung auf. Ungültige Eingaben beim Anlegen und Kommentieren müssen
  eine verständliche Antwort mit HTTP 400 ergeben.
- [ ] **R13 – Kommentarlimit nach dem Zusammenführen prüfen.**
  `tickets.py:476–507,538–543` prüft beim Team die Länge der eingehenden
  Liste. Bereits gespeicherte Kommentare können die Gesamtlänge über 50
  erhöhen. Teilübertragungen und gleichzeitige Kommentare an der Grenze testen.
- [ ] **R14 – Bildreferenzen dem richtigen Kommentar zuordnen.**
  `tickets.py:1174–1185` prüft die Ticketzugehörigkeit, berücksichtigt aber
  die ursprüngliche Kommentar-ID nicht. Sicherstellen, dass ein internes
  Bild nicht versehentlich in einem externen Kommentar sichtbar wird.
- [ ] **R15 – Prüfung hochgeladener Bilder und PDFs bewerten.**
  `tickets.py:567–596` prüft Größe und Dateisignatur. Eine vollständige
  Format- oder Schadsoftwareprüfung ist im Anwendungscode nicht erkennbar.
  Vorhandenen Schutz der Infrastruktur klären und beschädigte Dateien testen.
- [ ] **R16 – Entfernte Entwurfsbilder beim Uploadlimit berücksichtigen.**
  `dashboard.html:2111–2117` entfernt nur die lokale Referenz. Die Datei
  zählt bis zur Bereinigung in `jobs.py:34–56` weiter zum Limit. Nach dem
  Entfernen eines von drei Bildern muss ein Ersatzbild möglich sein.
- [ ] **R17 – Datumsangaben einheitlich verarbeiten.**
  `tickets.py:1054–1060` akzeptiert auch einstellige Monate und Tage.
  `jobs.py:203–207,235` vergleicht Datumszeichenketten oder erwartet ein
  ISO-Datum. Eingaben und Bestandsdaten für Deadlines und letzte Arbeitstage
  prüfen, damit ein einzelnes Datum keine weiteren Erinnerungen verhindert.
  [Python-Dokumentation](https://docs.python.org/3.12/library/datetime.html)
- [ ] **R18 – Letzten Arbeitstag mit dem Austrittsdatum abgleichen.**
  `boarding.py:486–503,589–598` lässt einen letzten Arbeitstag nach dem
  Austritt zu. Zulässige Ausnahmen mit HR klären und die vereinbarte Regel
  beim Anlegen und Ändern prüfen.
- [ ] **R19 – Unbeantwortete Einfachauswahl als leer behandeln.**
  `onboarding_neu.html:99–110` liefert ohne ausgewählten Radiobutton den
  Wert der ersten Option. Im Speicher reproduziert. Das Feld „Welches
  Headset?“ darf erst nach der ausdrücklichen Auswahl „Ja“ erscheinen.
- [ ] **R20 – Bedingungen im Onboarding-Formular vereinheitlichen.**
  `boarding.py:85–90,278–310` und `onboarding_neu.html:99–130` werten
  Mehrfachauswahlen unterschiedlich aus. Der Editor erlaubt gegenseitige
  Abhängigkeiten. Mehrfachauswahl, verborgene Auslöser und zyklische
  Bedingungen in Editor, Formular und API prüfen.
- [ ] **R21 – Archivierte Offboardings tatsächlich schreibgeschützt anzeigen.**
  `offboarding.html:118–169` lässt Checkboxen und Notizen im Archiv
  bedienbar, obwohl kein Speichern möglich ist. Im Archiv müssen Änderungen
  ausgeschlossen sein, in aktiven Fällen weiterhin möglich.
- [ ] **R22 – Herkunft der Links in Teams-Karten absichern.**
  `core.py:86` und `notify.py:30–40` leiten die Basisadresse aus der
  Anfrage ab. Eine Host-Beschränkung fehlt in der App. Azure- und
  Proxy-Konfiguration prüfen und nur vorgesehene Zieladressen zulassen.
  [Flask-Dokumentation](https://flask.palletsprojects.com/en/stable/web-security/)
- [ ] **R23 – Echte Teams-Nachrichten aus Tests ausschließen.**
  `tests/conftest.py:17–25` isoliert die Datenbank, deaktiviert aber
  konfigurierte Webhooks nicht generell. Auch bei vorhandenen
  Umgebungsvariablen oder lokaler `config.ini` dürfen Tests keine echten
  Kanalnachrichten oder Direktnachrichten auslösen.
- [ ] **R24 – Namensgleiche Bearbeiter eindeutig unterscheiden.**
  `auth.py:87–102` erzeugt Namen aus UPNs und verwendet diese als Schlüssel.
  Bei gleichen Anzeigenamen kann eine Zuordnung die andere verdrängen.
  Zuweisungen, Filter und Teams-Erwähnungen mit zwei gleichnamigen Konten testen.
- [ ] **B02 – Wiederholte Pop-ups ab 5.001 Vorgängen verhindern.**
  `ticket-notify.js:107–123,179–201` entfernt alte IDs, obwohl die zugehörigen
  Vorgänge weiterhin geladen werden. Im Speicher reproduziert. Mehrere
  Abrufe mit unverändertem Bestand dürfen keine neuen Meldungen erzeugen.
- [ ] **B03 – Boarding-Zähler im Dashboard aktuell halten.**
  `dashboard.html:2347–2364` lädt die Anzahl offener Fälle nur beim Start.
  Neue und abgeschlossene Fälle müssen ohne Neuladen berücksichtigt werden.
  Ein Ladefehler darf nicht wie ein bestätigter Nullstand aussehen.
- [ ] **B04 – Lesefehler im Protokoll sichtbar machen.**
  `dev.py:104–111` liefert bei Datenbankfehlern eine leere Liste.
  In `protokoll.html` müssen fehlgeschlagene Abfragen von einer erfolgreichen
  Suche ohne Treffer unterscheidbar sein.
- [ ] **B05 – Offboarding-Änderungen nachvollziehbar protokollieren.**
  `boarding.py:601–624` erfasst Aufgabenänderungen und Bearbeiterwechsel
  nur unvollständig. Prüfen, ob sich geänderte Haken und Zuweisungen
  zuordnen lassen, ohne vertrauliche Notiztexte ins Protokoll zu kopieren.
- [ ] **B07 – Wirkung der vorausgewählten Einschränkung fachlich bestätigen.**
  `mitarbeiter_ticket.html:245–251` sendet standardmäßig „Nein“. Dadurch
  setzt `tickets.py:348–350` die Startpriorität auf „Mittel“, außer bei
  „Dringend“ aus dem Text. `tests/test_melder_angaben.py:32–53` bestätigt
  dieses Verhalten ausdrücklich. Vor einer Änderung die gewünschte
  Gewichtung von Selbsteinschätzung und Textklassifizierung mit der IT klären.
- [ ] **B08 – Azure-Anleitung an den tatsächlichen Deployment-Ablauf anpassen.**
  `README.md:107`, `DEPLOY-AZURE.md:50–58` und `deploy/provision.ps1:12`
  beschreiben ein Publish-Profil. `.github/workflows/deploy-azure.yml:43–54`
  verwendet OIDC. Voraussetzungen und benötigte GitHub-Variablen abgleichen.

### P3 – Leistung, Zuverlässigkeit und Testabdeckung

- [ ] **R25 – Regelmäßige API-Abfragen im Dashboard bündeln.**
  `dashboard.html:2311–2314` und `ticket-notify.js:45–85,456–458` lösen
  zusammen fünf Abrufe alle fünf Sekunden aus, bei schnellen Antworten
  rund 60 pro Minute und Tab. Doppelte Abrufe messen und reduzieren.
- [ ] **R26 – Datenmenge für Pop-ups begrenzen.**
  `ticket-notify.js:45–85` lädt alle Live-Tickets samt Kommentaren sowie
  vollständige On- und Offboardings. Nur die für Erkennung und Anzeige
  nötigen Felder übertragen. Die Erkennung neuer Vorgänge muss erhalten bleiben.
- [ ] **R27 – Leseaufwand beim Speichern einzelner Datensätze reduzieren.**
  `db.py:136–164` liest vollständige Tabellen und vergleicht alle Datensätze,
  auch wenn nur einer geändert wurde. Leseaufwand und Speicherzeit bei
  wachsendem Bestand messen. Die bestehenden Transaktionsgarantien erhalten.
- [ ] **R28 – Wartezeiten durch die gemeinsame Datensperre untersuchen.**
  `core.py:117` verwendet eine Sperre für Tickets und Boarding-Vorgänge.
  Gleichzeitige Zugriffe messen und unnötig lange Sperrzeiten eingrenzen.
  Die Vorgabe für einen SQLite-Worker dabei beibehalten.
- [ ] **R29 – Wissenssuche mit großem Langzeitarchiv prüfen.**
  `wissen.py:68–101,139–157` lädt für jede Suche den Live-Bestand und das
  gesamte Archiv. Suchzeit und Speicherverbrauch messen, auch bei Vorschlägen
  im Ticketdialog. Trefferreihenfolge und Dublettenfilter erhalten.
- [ ] **R30 – Wiederholte vollständige Migrationsläufe beim Start prüfen.**
  `dev.py:28–33`, `tickets.py:1028–1052` und `db.py:548–569` durchsuchen bei
  jedem Start große Teile des Bestands. Startzeit nach abgeschlossener
  Migration messen und die Wiederherstellung älterer Sicherungen berücksichtigen.
- [ ] **R31 – Speicherbedarf beim Backup-Download begrenzen.**
  `dev.py:138–159` lädt die gesamte temporäre Datenbank in den Arbeitsspeicher.
  Große und parallele Downloads prüfen. Die Sicherung muss konsistent bleiben
  und temporäre Dateien müssen auch bei einem Abbruch verschwinden.
- [ ] **R32 – Versand von Teams-Nachrichten bei Last und Ausfällen prüfen.**
  `notify.py:129–145` startet je Nachricht einen Hintergrundthread ohne
  feste Obergrenze. Für diese Versandart fehlen zuverlässige Wiederholungen.
  Gleichzeitige Ereignisse, Zeitüberschreitungen und doppelte Zustellung prüfen.
- [ ] **B06 – Verwaiste Bewertungen in der Wissensdatenbank bereinigen.**
  `wissen.py:216–242,283–291` und `tickets.py:1323–1340` lassen beim
  Löschen Bewertungen im Schlüssel `vorschlag_bewertungen` zurück. Beide
  Seiten der Zuordnung prüfen. Beim Archivieren gültige Bewertungen erhalten.
- [ ] **B09 – Tests voneinander isolieren.**
  `tests/conftest.py:17–25,52–56` verwendet für mehrere Tests dieselbe
  temporäre Datenbank. Einzelne Tests ersetzen ganze Bestände. Prüfen,
  dass die betroffenen Tests einzeln, gemeinsam und in anderer Reihenfolge
  dasselbe Ergebnis liefern.
- [ ] **B10 – Kritische Browserabläufe automatisiert testen.**
  `tests/test_dialoge.py:12–19` und `tests/test_meine_tickets.py:184–189`
  prüfen beispielsweise Quelltext oder Funktionsnamen. Ergänzend echtes
  Browserverhalten für parallele Änderungen, Anhangsvorschau, Benachrichtigungen
  und bedingte Formularfelder prüfen.

### P4 – Dubletten und überflüssiger Code

- [ ] **R33 – HTML-Escaping in den Vorlageneditoren vereinheitlichen.**
  `onboarding_editor.html:34` und `offboarding_vorlage.html:26` definieren
  dieselbe Funktion `esc()`. `common.js:6` enthält bereits `escapeHtml()`.
  Sonderzeichen in Texten und Attributen beim Abgleich berücksichtigen.
- [ ] **R34 – Drei Varianten von `showMsg()` abgleichen.**
  `common.js:103`, `onboarding_editor.html:106` und
  `offboarding_vorlage.html:70` verwenden unterschiedliche Parameter.
  Die gemeinsame Variante wird derzeit nicht aufgerufen. Die gegensätzliche
  Bedeutung der Wahrheitswerte für Erfolg und Fehler beachten.
- [ ] **R35 – Zeitstempel einheitlich formatieren.**
  `common.js:121`, `dashboard.html:1554` und `protokoll.html:159` enthalten
  ähnliche Funktionen. Die gewünschte Darstellung mit oder ohne führende
  Nullen klären und die Ortszeit des Betrachters erhalten.
- [ ] **R36 – Wiederholte Logik in den Boarding-Übersichten reduzieren.**
  `onboarding.html:52–89,130–158` und `offboarding.html:67–101,176–185,210–227`
  wiederholen Filter, Listenaufbau, Archivwechsel und Zuweisung. Unterschiede
  bei Rollen und Statussteuerung erhalten.
- [ ] **R37 – Anhangsvorschauen und Ticketdetails abgleichen.**
  `wissen.html:94–142`, `langzeitarchiv.html:74–104` und
  `meine_tickets.html:76–77,142–180` enthalten ähnliche Darstellungen.
  Gemeinsame Teile prüfen und getrennte Zugriffswege für Melder, Team und
  Archiv beibehalten.
- [ ] **R38 – Doppelte SQLite-Sicherungslogik prüfen.**
  `db.py:351–364,471–484` führt fast identische Sicherungsschritte aus.
  Beim Zusammenführen die Sonderbehandlung für ein fehlendes Archiv erhalten.
- [ ] **R39 – Überflüssigen Parameter `allow_typ` prüfen.**
  `tickets.py:398–430,649,1016` übergibt bei beiden Aufrufen `True`.
  Den ungenutzten Zweig entfernen, sofern beide Erstellungswege weiterhin
  dieselben Typen akzeptieren.
- [ ] **R40 – Ungenutzte und doppelt berechnete Statistikwerte prüfen.**
  `tickets.py:976–1006` liefert `total` und `by_date`. `dashboard.html:1065–1074`
  berechnet die Summe erneut. Das Frontend verwendet `by_date` nicht.
  Vor dem Entfernen mögliche weitere API-Verbraucher prüfen.
- [ ] **R41 – Ungenutzte Stile der früheren Benutzerverwaltung prüfen.**
  `benutzer.html:52–68,75–77` enthält Regeln für Aktionsbuttons, Formularfelder
  und Meldungen ohne entsprechende Elemente. Die verwendeten Stile der
  Backup-Schaltflächen erhalten.
- [ ] **R42 – Wartungsaufwand im Dashboard reduzieren.**
  `dashboard.html` bündelt auf 2.368 Zeilen CSS, HTML, API-Aufrufe, Filter,
  Dialoge und Speicherlogik. Nach Absicherung der kritischen Abläufe prüfen,
  welche zusammengehörigen Teile sich ohne Verhaltensänderung trennen lassen.
