# TODO

Offene Aufgaben und Ideen für das Ticketsystem. Diese Liste wird laufend
gepflegt — **vor der Arbeit hier reinschauen** und Erledigtes abhaken.

Unter jedem Punkt steht der abgestimmte Umfang (Entscheidungen aus der Planung).

Die Liste wurde am 26.11.2026 auf Wunsch von Moritz geleert. Der Stand davor
steht in der Git-Historie dieses Branches, zuletzt in Commit `d43bcaf`.

## Offen

- [ ] **Dashboard: Entwurf C (Tabelle) mit andockendem Detailbereich**
  *(2026-12-15)*
  - Wunsch Moritz (15.12.): Entwurf C wird die Grundansicht. Ein Klick auf
    ein Ticket öffnet die Details rechts neben der Liste wie in Entwurf D,
    beim Wechsel des Tickets bleibt die geteilte Ansicht stehen, ein zweiter
    Klick auf das geöffnete Ticket schließt sie.
  - Plan mit Schritten und Prüfliste:
    `docs/superpowers/plans/2026-12-15-dashboard-entwurf-c-detailbereich.md`,
    Kontrollansicht zum Anklicken in der gleichnamigen `.html`. Beide sind
    mit `DESIGN.md` in `4a1b78a` auf `work-in-progress` committet.
  - [x] Moritz: Kontrollansicht prüfen und die sieben Annahmen im Plan
    bestätigen oder ändern.
    Entscheidung Moritz (15.12.): alle sieben Annahmen gelten.
  - [x] Klären: Folgt `DESIGN.md` dem Entwurf (5 px Radius, graue gefüllte
    Schaltflächen) oder der Entwurf `DESIGN.md`.
    Entscheidung Moritz (15.12.): `DESIGN.md` folgt Entwurf C, umgesetzt in
    `4a1b78a`.
  - [x] Klären: Wie wird die Altersanzeige ab 7 Tagen hervorgehoben, wenn
    orange Schrift auf Weiß entfällt (`.ticket-age.old`).
    Entscheidung Moritz (15.12.): helle Marke (AuCom-Hell) mit fetter
    schwarzer Schrift.
  - [x] Klären: Zuerst nur Dashboard und „Nicht lösbar“, oder alle zehn
    Templates mit Kopf und Navigation in einem Zug.
    Entscheidung Moritz (15.12.): alle zehn, auf einem neuen Branch. Unter
    1024 px wird die Leiste zu einer einfachen Zeile über dem Inhalt.
  - [x] Umsetzung nach Plan mit Browsertests. `f0d2f65` auf Branch
    `design-entwurf-c` (lokal, nicht gepusht).
  - [ ] Moritz: Klicktest in Edge mit echten Daten (Plan, Schritt 8), danach
    Version und Release.
  - [x] Startseite und die drei Formulare (Ticket erstellen, On- und
    Offboarding anlegen) ins Seitengerüst mit Leiste, graue Schaltflächen.
    Wunsch Moritz (15.12.), umgesetzt `773d742`.
  - [x] Hellgraue Abschnitte (Werkzeugleiste, Spaltenkopf `#F5F4F2`,
    Detailbereich eine Stufe dunkler `#EFEDEA`). Wunsch Moritz (15.12.),
    `76bd82b`, `0d4c21f`.
  - [ ] Testlauf, Moritz entscheidet, ob er bleibt: Status, Bearbeiter, Art
    und Priorität nur noch in der Detailansicht; die Zeile im Dashboard
    zeigt nur abweichende Angaben als Text (Standard: Offen, nicht
    zugewiesen, Fehler, Mittel, keine Mitbearbeiter). Eigener Commit
    `db36123`. Auf „Nicht lösbar“ genauso (`1befbf1`, Standard dort
    „Nicht lösbar“; ein neuer Status im Detail öffnet das Ticket wieder).
    Rücknahme: `git revert 1befbf1 db36123`; „Erledigte Aufgaben“ (`6bf0ecb`)
    baut darauf auf und müsste dann mit angepasst werden. Bleibt er,
    CHANGELOG und DESIGN.md nachtragen.
  - [x] „Erledigte Aufgaben“ wie „Nicht lösbar“ (`6bf0ecb`): Dashboard-Vorlage,
    Bucket `aufgaben` samt Langzeitarchiv, `/api/aufgaben` entfernt.
    Wunsch Moritz (15.12.).
  - [ ] Wissensdatenbank neu aufbauen; Moritz plant einen eigenen Aufbau
    (15.12.). Bis dahin unverändert. Plan im eigenen Punkt
    „Wissensdatenbank: Vorschläge im Ticket verbessern“ direkt darunter.

- [ ] **Wissensdatenbank: Vorschläge im Ticket verbessern** *(2026-12-15)*
  - Fernziel Moritz (15.12.): Wissen sammeln, damit auf lange Sicht ein Bot
    Tickets allein löst und den Meldern Rückmeldung gibt. Erste Idee war ein
    geteiltes Claude-Projekt mit eigener Datenbank und ein MCP am
    Ticketsystem (Ticket per Nummer oder Name holen, erst Wissensdatenbank,
    dann Internetrecherche).
  - Entscheidung Moritz (15.12.): Das Wissen bleibt in der Datenbank des
    Ticketsystems. Zuerst kommt ein einfacherer Weg, die vorgeschlagenen
    Lösungswege sollen besser werden. MCP, Claude-Projekt und Bot sind
    zurückgestellt. Bisher ist nur geplant, nichts umgesetzt.
  - Heute (`work-in-progress` bei `f7acf8f`): Die Wissensdatenbank hat keinen
    eigenen Bestand, sie ist eine Lesesicht auf gelöste Fehler-Tickets mit
    Lösung, live und aus dem Langzeitarchiv (`wissen_entries`,
    `wissen.py:67`). Der Abschnitt „Ähnliche gelöste Tickets“ im
    Ticket-Dialog zeigt bis zu drei Einträge (`api_ticket_suggestions`,
    `wissen.py:175`, Anzeige `fillVorschlaege` in `dashboard.html`).
  - Schwächen laut Code (`_wissen_score`, `wissen_search`,
    `wissen.py:115–155`, Aufruf `wissen.py:199`):
    - Die Suche prüft Teilzeichenketten, „rot“ trifft „Protokoll“.
    - Jedes Wort zählt gleich viel, seltene Wörter wiegen nicht mehr.
    - Die ganze Nachricht geht als Suchtext ein. Je länger sie ist, desto
      mehr Zufallstreffer erreichen die Schwelle von 2 Punkten.
    - Bei gleicher Punktzahl gewinnt das neuere Ticket.
    - Der Bonus aus den Bewertungen summiert sich ohne Grenze.
    - Gezeigt wird ein altes Ticket mit Freitext im Lösungsfeld, kein
      Lösungsweg.
  - [ ] Klären: Meint „vorgeschlagene Lösungswege“ den Abschnitt „Ähnliche
    gelöste Tickets“? Der Plan unten geht davon aus (Lesart Claude, von
    Moritz noch nicht bestätigt).
  - [ ] Klären: Lösungsfeld beim Schließen in Ursache und Lösungsweg teilen
    (Schritt 3), oder bleibt es bei einem Feld.
  - [ ] Schritt 1, Ausgangswert: Bewertungen „Sinnvoll“ und „Nicht sinnvoll“
    aus der Produktion auszählen, dazu 15 bis 20 echte Tickets sammeln, bei
    denen der Vorschlag daneben lag oder fehlte. Prüfung: Die Quote steht
    fest, die Fälle liegen als Testdaten vor.
  - [ ] Schritt 2, Treffer verbessern ohne KI: ganze Wörter statt
    Teilzeichenketten, seltene Wörter höher gewichten, den Betreff des
    offenen Tickets stärker werten als die Nachricht, den Bewertungsbonus
    deckeln. Prüfung: Die Fälle aus Schritt 1 laufen als pytest und liefern
    den erwarteten Eintrag unter den ersten drei.
  - [ ] Schritt 3, Lösung beim Schließen besser erfassen: zwei Felder,
    Ursache und Lösungsweg, beim Typ Fehler mit Mindestlänge. Alte Einträge
    bleiben unverändert. Prüfung: Ein neu gelöstes Ticket zeigt im Vorschlag
    Ursache und Lösungsweg getrennt.
  - [ ] Schritt 4, Vorschlag als Lösungsweg zeigen: Ursache und Schritte
    stehen direkt im Abschnitt, das alte Ticket bleibt einen Klick entfernt.
    Prüfung: Klicktest im Dialog.
  - [ ] Schritt 5, nach vier Wochen neu auszählen. Prüfung: Die Quote
    „Sinnvoll“ liegt über dem Ausgangswert. Danach Entscheidung über
    Recherche und Claude.
  - Zurückgestellt, erst nach Schritt 5 entscheiden:
    - Internetrecherche auf dem einfachsten Weg: Knopf „Für Claude kopieren“
      im Ticket-Dialog (Ticket mit den besten Wissenseinträgen als Text) und
      ein Feld „Recherche“ am Ticket für das Ergebnis mit Quellen und Datum.
      Braucht weder MCP noch Anmeldung. Recherchen zählen erst als Wissen,
      wenn das Ticket damit gelöst wurde.
    - MCP am Ticketsystem. Größtes Risiko ist die Anmeldung: Der
      Claude-Connector ruft von Anthropics Servern aus an, Easy Auth weist
      ihn ab. Der Weg wäre Entra-OAuth über die MCP-Autorisierung von App
      Service (Preview) mit vorregistriertem Client. Vorher ein Versuch mit
      Jonathan (ein Werkzeug `whoami`), dann zuerst nur lesend.
    - Bot: serverseitig bei Ticketeingang, zuerst als Antwortentwurf, den
      das Team freigibt. Vorher messen, welcher Anteil der Tickets mit
      Wissen lösbar ist (Passwort, Lizenz und Hardware brauchen Aktionen).
    - Für jede Anbindung an Claude gilt: Suchanfragen im Netz ohne Namen
      und Hostnamen (AuCom-Grundregel 3), und Tickettext ist fremde Eingabe,
      Schreibzugriffe deshalb nur anhängend.

- [x] **Onboarding: Checkboxen zum Abarbeiten wie beim Offboarding**
  *(2026-11-26, erledigt 14.12.2026)*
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
  - [x] Klären: Woran hängen die Haken? An den Antworten des Formulars (je
    bestellter Position ein Haken, zum Beispiel Laptop oder Teams) oder an
    einer eigenen Aufgaben-Vorlage wie beim Offboarding.
  - [x] Klären: Ergibt sich der Status dann aus den Haken, oder bleibt das
    Dropdown.
  - [x] Umsetzung mit Tests und Klicktest im Browser.
  - Prüfung 14.12.: Die Beschreibung des heutigen Stands stimmt
    (`templates/onboarding.html:92–115`). Der Punkt wartet auf die beiden
    Klärungen.
  - Entscheidung Moritz (14.12.): eigene Aufgaben-Vorlage wie beim
    Offboarding, der Status ergibt sich aus den Haken, das Dropdown entfällt.
  - Umgesetzt 14.12.: `61b183e`. Vorlage unter `/onboarding/vorlage` (nur
    Admins). Bestehende Onboardings bekommen beim Start die Aufgaben der
    Vorlage, erledigte Fälle mit allen Haken gesetzt.

## Code-Review vom 14.12.2026

Geprüfter Stand war `work-in-progress` bei `e107438` einschließlich der lokalen
Änderung in `templates/offboarding.html`. R01–R42 entsprechen den Nummern im
Review, B01–B10 den weiteren Beobachtungen in ihrer ursprünglichen Reihenfolge.
Die Priorität gibt die empfohlene Bearbeitungsreihenfolge an. Alle Punkte
sind offen. Die Bewertung basiert auf einer statischen Prüfung und einzelnen
JavaScript-Tests im Speicher. Die Azure-Konfiguration wurde nicht live geprüft.
Die Zeilenangaben beziehen sich auf den geprüften Stand. HTML-Dateien liegen
unter `templates/`, JavaScript-Dateien unter `static/js/`.

Am 14.12.2026 hat Claude alle Punkte gegen `work-in-progress` bei `6413910`
geprüft, ohne etwas umzusetzen. Kein Punkt ist erledigt, keiner ist falsch.
Das Ergebnis steht unter jedem Punkt in der Zeile „Prüfung 14.12.“.
„Nachgestellt“ heißt mit einem Wegwerf-Skript gegen eine temporäre Datenbank
ausgelöst, „Gelesen“ heißt am Code nachvollzogen, „Nur live klärbar“ braucht
die Azure-Umgebung. Vier Punkte sind umgestuft: R06 von P1 nach P3, R07 von P1
nach P2, R24 und B02 von P2 nach P4. Wo sich Zeilen seit `6413910` verschoben
haben, nennt die Prüfzeile die neue Stelle.

Am 14.12.2026 hat Claude die Punkte auf `work-in-progress` umgesetzt
(`589f57d` bis `1067df8` und die Commits davor ab `45aef98`, Release v1.5.5,
noch nicht gepusht). Unter jedem Punkt steht der Commit oder das Messergebnis.

### P1 – Zugangsdaten, Zugriffsrechte und Datenverlust

- [x] **R01 – Bei der Secret-Rotation andere Zugangsdaten erhalten.**
  `deploy/provision.ps1:90–109` wählt den ersten Treffer nach Anzeigename.
  Der verwendete Reset entfernt standardmäßig alle Passwörter und Schlüssel
  dieser App-Registrierung. Die Ziel-App eindeutig prüfen und sicherstellen,
  dass andere Anbindungen auch nach der Rotation funktionieren.
  [Azure-CLI-Dokumentation](https://learn.microsoft.com/en-us/cli/azure/ad/app/credential?view=azure-cli-latest)
  Prüfung 14.12.: Gelesen. Stimmt. `ad app list --display-name` nimmt `[0]`,
  der Reset in Zeile 96 läuft ohne `--append`. Nach Kenntnis der az CLI
  vergleicht der Filter nur den Namensanfang, live ist das nicht geprüft. Dazu
  kommt, dass der alte Secret schon ungültig ist, wenn das Skript zwischen
  Zeile 96 und 108 abbricht. Dann fällt die Anmeldung aus. Ob die
  Registrierung weitere Secrets trägt, weiß Jonathan.
  Umgesetzt 14.12.: `45aef98`. Ziel ist die feste App-ID (Parameter), das neue Secret entsteht mit `--append`, erst nach dem Setzen des App Settings wird nur das alte Secret dieser App gelöscht.
- [x] **R02 – Client-Secret aus Fehlermeldungen heraushalten.**
  `deploy/provision.ps1:38–41,108–110` gibt bei einem Fehler die komplette
  Argumentliste aus. Mit einem Testwert prüfen, dass weder der Befehl noch
  die Fehlerausgabe vertrauliche Werte im Protokoll hinterlassen.
  Prüfung 14.12.: Gelesen. Stimmt. Zeile 41 schreibt die ganze Argumentliste
  in die Fehlermeldung, beim Aufruf in 108–110 also auch den Secret.
  Umgesetzt 14.12.: `45aef98`. Fehlermeldungen zeigen den Secret maskiert.
- [x] **R03 – Fremde Änderungen beim Speichern und Schließen erhalten.**
  `dashboard.html:2166–2300` übernimmt den aktuellen Serverstand als
  Vergleichsbasis, lässt aber alte Feldwerte im Dialog stehen. Im Speicher
  reproduziert. Person A ändert Lösung und Schritte, Person B nur die Deadline.
  Beim Schließen von B müssen Lösung und Schritte von A erhalten bleiben.
  Prüfung 14.12.: Gelesen. Stimmt, P1 passt. Nach dem ersten Speichern wird
  der Serverstand zur Vergleichsbasis (`dashboard.html:2262`), die eigenen
  Felder bleiben alt. Das nächste Speichern oder das Schließen (Zeile 1682)
  schickt sie zurück. Betroffen sind Lösung, Betreff, Nachricht,
  Mitbearbeiter, Rücksprache-Notiz und Schritte.
  Umgesetzt 14.12.: `b9a3de7`. Nach dem Speichern übernimmt der Dialog für jedes seither unveränderte Feld den Serverstand.
- [x] **R04 – Nach abgebrochener Archivierung die aktuelle Boarding-Fassung sichern.**
  `db.py:487–501` überspringt vorhandene Archivkopien. `jobs.py:59–75`
  entfernt danach die Live-Fassung. Für On- und Offboardings einen Abbruch
  zwischen Kopieren und Löschen mit anschließender Änderung testen. Nach
  dem nächsten Lauf muss die neueste Fassung im Archiv stehen.
  Prüfung 14.12.: Nachgestellt. Stimmt. Das Archiv behält die alte Fassung,
  die Live-Zeile wird gelöscht. Tickets sind nicht betroffen,
  `copy_to_archive` ersetzt dort.
  Umgesetzt 14.12.: `f442179`. Eine vorhandene Archivkopie eines Boardings wird durch die aktuelle Fassung ersetzt.
- [x] **R05 – Nur sichtbare Anhänge versenden.**
  `mitarbeiter_ticket.html:313–320,392` bricht bei einer zu großen oder
  sechsten Datei vor dem Aktualisieren der Vorschau ab. Bei sechs Bildern
  blieben im Speichertest fünf unsichtbar zum Versand vorgemerkt. Vorschau
  und tatsächliche Versandliste müssen auch nach Fehlern übereinstimmen.
  Prüfung 14.12.: Gelesen. Stimmt. Das `return` in Zeile 316 und 317 kommt vor
  `renderImageList()`. Bei sechs Dateien auf einmal sind fünf vorgemerkt, ohne
  Vorschau und ohne Möglichkeit, sie zu entfernen.
  Umgesetzt 14.12.: `bfeb034`. Die Vorschau wird auch nach einem Fehler neu aufgebaut, vorgemerkt ist nur, was sichtbar ist.

### P2 – Fehler im Arbeitsablauf und Sicherheitsrisiken

- [x] **R07 – Abgebrochene Tagesjobs am selben Tag nachholen.**
  `jobs.py:155–188` speichert `last_sweep` unmittelbar nach dem Start des
  Hintergrundthreads. Ein Neustart oder Backupfehler kann die Sicherung
  und Erinnerungen für den Rest des Tages ausfallen lassen. Die Teilaufgaben
  getrennt prüfen und erfolgreiche Zustellungen beim Wiederholen auslassen.
  Prüfung 14.12.: Gelesen. Stimmt zum Teil. Umgestuft von P1 nach P2.
  `last_sweep` wird direkt nach dem Thread-Start gesetzt. Die Erinnerungen
  kommen am Folgetag nach, weil ihr Kennzeichen erst nach der Zustellung
  gesetzt wird. Verloren geht nur die Sicherung dieses Tages.
  Umgesetzt 14.12.: `7e9ded0`. Jeder Teiljob wird einzeln als erledigt vermerkt, offene laufen nach einem Abbruch am selben Tag erneut.
- [x] **R08 – Gleichzeitige Übernahme eines Vorgangs absichern.**
  `ticket-notify.js:398–414` meldet auch dann Erfolg, wenn zwischenzeitlich
  jemand anderes übernommen hat. Für Tickets, On- und Offboardings prüfen,
  dass nur die erste Übernahme gelingt und die zweite den Konflikt anzeigt.
  Prüfung 14.12.: Nachgestellt. Stimmt und ist schärfer als beschrieben. Die
  zweite Übernahme überschreibt die erste (HTTP 200, der Bearbeiter wechselt),
  der Melder bekommt eine zweite Direktnachricht. Der Server kennt keine
  Bedingung „nur wenn frei“.
  Umgesetzt 14.12.: `df17b58`. Der Server übernimmt nur, wenn der Vorgang noch frei ist, sonst HTTP 409. Gilt für Tickets, On- und Offboardings.
- [x] **R09 – Beim schnellen Abhaken die letzte Eingabe behalten.**
  `dashboard.html:2244–2254` kann einen in der Zwischenzeit entfernten
  Haken durch eine ältere Serverantwort wieder setzen. Im Speicher
  reproduziert. Mit verzögerten Antworten und schnellem Umschalten testen.
  Prüfung 14.12.: Gelesen. Stimmt. `mergeServerState` (Zeile 2251–2254) setzt
  `done` aus der Antwort des ersten Speicherns, das zweite hat dann nichts
  mehr zu senden.
  Umgesetzt 14.12.: `b9a3de7`. Eine ältere Serverantwort überschreibt keinen inzwischen geänderten Haken mehr.
- [x] **R10 – Neue Kommentare nach dem Tippen anzeigen.**
  `dashboard.html:2271–2299` übernimmt eingehende Kommentare beim Tippen
  in den lokalen Zustand, lässt aber die Anzeige aus. Auch beim nächsten
  Abruf fehlt der Kommentar, weil seine ID bereits bekannt ist. Im Speicher
  reproduziert. Nach Fokuswechsel muss er ohne Verlust des Entwurfs erscheinen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `a706744`.
- [x] **R11 – Hauptbearbeiter aus den Mitbearbeitern entfernen.**
  `tickets.py:1209–1218` bereinigt die Liste nur bei einer Änderung der
  Mitbearbeiter. Wird ein Mitbearbeiter später Hauptbearbeiter, kann die
  Statistik ihn doppelt zählen. Beide Reihenfolgen der Zuweisung testen.
  Prüfung 14.12.: Nachgestellt. Stimmt, die Statistik zählt die Person
  doppelt. Auch die automatische Übernahme bei „In Arbeit“
  (`tickets.py:1139–1144`) löst es aus.
  Umgesetzt 14.12.: `78d670f`. Der Hauptbearbeiter wird bei jeder Zuweisung aus den Mitbearbeitern entfernt.
- [x] **R12 – Falsche JSON-Datentypen kontrolliert ablehnen.**
  `tickets.py:403–426,876–877` ruft `.strip()` und `.get()` teilweise ohne
  Typprüfung auf. Ungültige Eingaben beim Anlegen und Kommentieren müssen
  eine verständliche Antwort mit HTTP 400 ergeben.
  Prüfung 14.12.: Nachgestellt. Stimmt. `message: 123` beim Anlegen sowie eine
  Liste oder `text: 5` beim Kommentieren geben 500 statt 400. Daten gehen
  dabei nicht kaputt.
  Umgesetzt 14.12.: `96c1b7f`. Falsche Typen ergeben HTTP 400.
- [x] **R13 – Kommentarlimit nach dem Zusammenführen prüfen.**
  `tickets.py:476–507,538–543` prüft beim Team die Länge der eingehenden
  Liste. Bereits gespeicherte Kommentare können die Gesamtlänge über 50
  erhöhen. Teilübertragungen und gleichzeitige Kommentare an der Grenze testen.
  Prüfung 14.12.: Nachgestellt. Stimmt, 51 Kommentare gespeichert. Erreichbar
  nur per API mit Teilliste, das Dashboard sendet immer alle. Niedriges
  Risiko.
  Umgesetzt 14.12.: `566d7de`. Das Limit gilt für die zusammengeführte Liste.
- [x] **R14 – Bildreferenzen dem richtigen Kommentar zuordnen.**
  `tickets.py:1174–1185` prüft die Ticketzugehörigkeit, berücksichtigt aber
  die ursprüngliche Kommentar-ID nicht. Sicherstellen, dass ein internes
  Bild nicht versehentlich in einem externen Kommentar sichtbar wird.
  Prüfung 14.12.: Nachgestellt. Stimmt. Es braucht einen Team-Aufruf mit
  fremder Bild-ID, das Dashboard erzeugt ihn nicht. Niedriges Risiko.
  Umgesetzt 14.12.: `566d7de`. Ein Bild bleibt an dem Kommentar, an dem es hochgeladen wurde.
- [x] **R16 – Entfernte Entwurfsbilder beim Uploadlimit berücksichtigen.**
  `dashboard.html:2111–2117` entfernt nur die lokale Referenz. Die Datei
  zählt bis zur Bereinigung in `jobs.py:34–56` weiter zum Limit. Nach dem
  Entfernen eines von drei Bildern muss ein Ersatzbild möglich sein.
  Prüfung 14.12.: Nachgestellt. Stimmt, der vierte Upload gibt 400. Der
  Kommentar in `dashboard.html:2116` („Server löscht das Attachment“) ist
  falsch, der Server löscht nichts.
  Umgesetzt 14.12.: `02112ff`. Ein entferntes Entwurfsbild wird auf dem Server gelöscht und zählt nicht mehr zum Limit.
- [x] **R17 – Datumsangaben einheitlich verarbeiten.**
  `tickets.py:1054–1060` akzeptiert auch einstellige Monate und Tage.
  `jobs.py:203–207,235` vergleicht Datumszeichenketten oder erwartet ein
  ISO-Datum. Eingaben und Bestandsdaten für Deadlines und letzte Arbeitstage
  prüfen, damit ein einzelnes Datum keine weiteren Erinnerungen verhindert.
  [Python-Dokumentation](https://docs.python.org/3.12/library/datetime.html)
  Prüfung 14.12.: Nachgestellt. Stimmt. `2026-9-1` wird angenommen und gilt
  nie als überfällig. Ein letzter Arbeitstag `2026-12-1` bricht die
  Offboarding-Erinnerung für alle Fälle ab. Über die Datumsfelder der
  Oberfläche entsteht so ein Wert nicht, nur per API.
  Umgesetzt 14.12.: `9c53f04`. Nur `JJJJ-MM-TT` wird angenommen, Altwerte brechen die Erinnerungen nicht mehr ab.
- [x] **R18 – Letzten Arbeitstag mit dem Austrittsdatum abgleichen.**
  `boarding.py:486–503,589–598` lässt einen letzten Arbeitstag nach dem
  Austritt zu. Zulässige Ausnahmen mit HR klären und die vereinbarte Regel
  beim Anlegen und Ändern prüfen.
  Prüfung 14.12.: Nachgestellt. Stimmt, der Fall wird angelegt. Fachfrage an
  HR.
  Umgesetzt 14.12.: `4cd366b`. Entscheidung Moritz: nur warnen. Speichern bleibt möglich, die Oberfläche zeigt einen Hinweis.
- [x] **R19 – Unbeantwortete Einfachauswahl als leer behandeln.**
  `onboarding_neu.html:99–110` liefert ohne ausgewählten Radiobutton den
  Wert der ersten Option. Im Speicher reproduziert. Das Feld „Welches
  Headset?“ darf erst nach der ausdrücklichen Auswahl „Ja“ erscheinen.
  Prüfung 14.12.: Gelesen. Stimmt. Das Feld steht schon beim Öffnen da. Der
  Server verlangt trotzdem die Auswahl bei „Headset?“, es geht nichts Falsches
  durch.
  Umgesetzt 14.12.: `0159c83`.
- [x] **R20 – Bedingungen im Onboarding-Formular vereinheitlichen.**
  `boarding.py:85–90,278–310` und `onboarding_neu.html:99–130` werten
  Mehrfachauswahlen unterschiedlich aus. Der Editor erlaubt gegenseitige
  Abhängigkeiten. Mehrfachauswahl, verborgene Auslöser und zyklische
  Bedingungen in Editor, Formular und API prüfen.
  Prüfung 14.12.: Nachgestellt. Stimmt. Eine zyklische Definition wird
  angenommen, ein Feld hinter einer Mehrfachauswahl ist für den Server nie
  sichtbar. Das Standardformular löst es nicht aus, dort hängen Bedingungen
  nur an Einfachauswahl.
  Umgesetzt 14.12.: `0159c83`. Formular, API und Editor werten Bedingungen gleich aus, zyklische Bedingungen lehnt der Editor ab.
- [x] **R21 – Archivierte Offboardings tatsächlich schreibgeschützt anzeigen.**
  `offboarding.html:118–169` lässt Checkboxen und Notizen im Archiv
  bedienbar, obwohl kein Speichern möglich ist. Im Archiv müssen Änderungen
  ausgeschlossen sein, in aktiven Fällen weiterhin möglich.
  Prüfung 14.12.: Gelesen. Stimmt, rein optisch. Seit `6413910` in
  `offboarding.html:152–169`.
  Umgesetzt 14.12.: `871c3fe`.
- [x] **R23 – Echte Teams-Nachrichten aus Tests ausschließen.**
  `tests/conftest.py:17–25` isoliert die Datenbank, deaktiviert aber
  konfigurierte Webhooks nicht generell. Auch bei vorhandenen
  Umgebungsvariablen oder lokaler `config.ini` dürfen Tests keine echten
  Kanalnachrichten oder Direktnachrichten auslösen.
  Prüfung 14.12.: Gelesen. Die Lücke stimmt. Im Moment hat sie keine Wirkung,
  lokal gibt es keine `config.ini` und keine Webhook-Variablen, die CI setzt
  keine.
  Umgesetzt 14.12.: `fa14060`. Eine Fixture in `tests/conftest.py` fängt jeden Webhook-Aufruf ab.
- [x] **B03 – Boarding-Zähler im Dashboard aktuell halten.**
  `dashboard.html:2347–2364` lädt die Anzahl offener Fälle nur beim Start.
  Neue und abgeschlossene Fälle müssen ohne Neuladen berücksichtigt werden.
  Ein Ladefehler darf nicht wie ein bestätigter Nullstand aussehen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `2b40279`. Der Zähler läuft mit der regelmäßigen Abfrage mit, ein Ladefehler zeigt „–“ statt 0.
- [x] **B04 – Lesefehler im Protokoll sichtbar machen.**
  `dev.py:104–111` liefert bei Datenbankfehlern eine leere Liste.
  In `protokoll.html` müssen fehlgeschlagene Abfragen von einer erfolgreichen
  Suche ohne Treffer unterscheidbar sein.
  Prüfung 14.12.: Nachgestellt. Stimmt, HTTP 200 mit leerer Liste.
  Umgesetzt 14.12.: `b10b781`. Ein Lesefehler ergibt HTTP 500 und eine Fehlermeldung in der Oberfläche.
- [x] **B05 – Offboarding-Änderungen nachvollziehbar protokollieren.**
  `boarding.py:601–624` erfasst Aufgabenänderungen und Bearbeiterwechsel
  nur unvollständig. Prüfen, ob sich geänderte Haken und Zuweisungen
  zuordnen lassen, ohne vertrauliche Notiztexte ins Protokoll zu kopieren.
  Prüfung 14.12.: Nachgestellt. Stimmt. Im Protokoll stehen nur Status und
  Datumswechsel. Bearbeiterwechsel und Haken fehlen, ein Eintrag entsteht auch
  ohne Änderung. Seit `6413910` in `boarding.py:640–652`.
  Umgesetzt 14.12.: `3c635fb`. Haken, Notizen (nur „geändert“, kein Text) und Bearbeiterwechsel landen im Protokoll, ohne Änderung entsteht kein Eintrag.
- [x] **B07 – Wirkung der vorausgewählten Einschränkung fachlich bestätigen.**
  `mitarbeiter_ticket.html:245–251` sendet standardmäßig „Nein“. Dadurch
  setzt `tickets.py:348–350` die Startpriorität auf „Mittel“, außer bei
  „Dringend“ aus dem Text. `tests/test_melder_angaben.py:32–53` bestätigt
  dieses Verhalten ausdrücklich. Vor einer Änderung die gewünschte
  Gewichtung von Selbsteinschätzung und Textklassifizierung mit der IT klären.
  Prüfung 14.12.: Gelesen. Stimmt, Fachfrage.
  Umgesetzt 14.12.: `bf67010`. Entscheidung Moritz: Bei „Nein“ entscheidet die Textklassifizierung über die Startpriorität.
- [x] **B08 – Azure-Anleitung an den tatsächlichen Deployment-Ablauf anpassen.**
  `README.md:107`, `DEPLOY-AZURE.md:50–58` und `deploy/provision.ps1:12`
  beschreiben ein Publish-Profil. `.github/workflows/deploy-azure.yml:43–54`
  verwendet OIDC. Voraussetzungen und benötigte GitHub-Variablen abgleichen.
  Prüfung 14.12.: Gelesen. Stimmt. Nebenbei nennt `README.md:128` als aktuelle
  Version noch 0.8.0.
  Umgesetzt 14.12.: `ed68a0d`. README, DEPLOY-AZURE.md und `provision.ps1` beschreiben OIDC, die Versionsangabe im README ist korrigiert.

### P3 – Leistung, Zuverlässigkeit und Testabdeckung

- [x] **R25 – Regelmäßige API-Abfragen im Dashboard bündeln.**
  `dashboard.html:2311–2314` und `ticket-notify.js:45–85,456–458` lösen
  zusammen fünf Abrufe alle fünf Sekunden aus, bei schnellen Antworten
  rund 60 pro Minute und Tab. Doppelte Abrufe messen und reduzieren.
  Prüfung 14.12.: Gelesen. Stimmt, fünf Abrufe alle fünf Sekunden je Tab.
  Umgesetzt 14.12.: `2b40279`. Ein gemeinsamer Abruf für Pop-up und Zähler.
- [x] **R26 – Datenmenge für Pop-ups begrenzen.**
  `ticket-notify.js:45–85` lädt alle Live-Tickets samt Kommentaren sowie
  vollständige On- und Offboardings. Nur die für Erkennung und Anzeige
  nötigen Felder übertragen. Die Erkennung neuer Vorgänge muss erhalten bleiben.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `2b40279`. Das Pop-up lädt eine Kurzliste mit den nötigen Feldern.
- [x] **R27 – Leseaufwand beim Speichern einzelner Datensätze reduzieren.**
  `db.py:136–164` liest vollständige Tabellen und vergleicht alle Datensätze,
  auch wenn nur einer geändert wurde. Leseaufwand und Speicherzeit bei
  wachsendem Bestand messen. Die bestehenden Transaktionsgarantien erhalten.
  Prüfung 14.12.: Gelesen. Stimmt, im Code als bekannt markiert
  (`db.py:148–149`).
  Gemessen 14.12., keine Codeänderung. Laden und Speichern bei einem geänderten Ticket: 300 Tickets 2,7/6,3 ms, 2.000 Tickets 19,5/29,4 ms, 10.000 Tickets 111/133 ms. Wächst linear, bei der heutigen Größe lohnt kein Umbau.
- [x] **R28 – Wartezeiten durch die gemeinsame Datensperre untersuchen.**
  `core.py:117` verwendet eine Sperre für Tickets und Boarding-Vorgänge.
  Gleichzeitige Zugriffe messen und unnötig lange Sperrzeiten eingrenzen.
  Die Vorgabe für einen SQLite-Worker dabei beibehalten.
  Prüfung 14.12.: Gelesen. Stimmt.
  Gemessen 14.12., keine Codeänderung. Sperre gehalten p50 9 ms (300 Tickets) und 76 ms (2.000). Gemischte Last mit vier Lesern und zwei Schreibern: Lesen p95 78 ms bzw. 316 ms, Schreiben p95 82 ms bzw. 344 ms. Ein Versuch, Lesen ohne Sperre laufen zu lassen, machte das Schreiben deutlich langsamer (p95 bis 890 ms bei 2.000, SQLite-Wartezeiten) und wurde verworfen. Der WAL-Modus kommt nicht in Frage, weil die Datenbank auf App Service auf einer Netzwerkfreigabe liegt.
- [x] **R29 – Wissenssuche mit großem Langzeitarchiv prüfen.**
  `wissen.py:68–101,139–157` lädt für jede Suche den Live-Bestand und das
  gesamte Archiv. Suchzeit und Speicherverbrauch messen, auch bei Vorschlägen
  im Ticketdialog. Trefferreihenfolge und Dublettenfilter erhalten.
  Prüfung 14.12.: Gelesen. Stimmt, im Code als bekannt markiert
  (`wissen.py:145–146`).
  Gemessen 14.12., keine Codeänderung. Suche bei 1.000/5.000/20.000 archivierten Tickets: 19/84/618 ms, Speicherspitze 6,6/29/113 MB. Vorschläge ähnlich. Reicht für die nächsten Jahre.
- [x] **R30 – Wiederholte vollständige Migrationsläufe beim Start prüfen.**
  `dev.py:28–33`, `tickets.py:1028–1052` und `db.py:548–569` durchsuchen bei
  jedem Start große Teile des Bestands. Startzeit nach abgeschlossener
  Migration messen und die Wiederherstellung älterer Sicherungen berücksichtigen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Gemessen 14.12., keine Codeänderung. Archiv mit 5.000 Tickets und 50.000 Protokolleinträgen: etwa +0,4 s Startzeit, bei 20.000 und 200.000 etwa +2 s. Die Läufe bleiben, weil eine ältere Sicherung zurückgespielt werden kann.
- [x] **R31 – Speicherbedarf beim Backup-Download begrenzen.**
  `dev.py:138–159` lädt die gesamte temporäre Datenbank in den Arbeitsspeicher.
  Große und parallele Downloads prüfen. Die Sicherung muss konsistent bleiben
  und temporäre Dateien müssen auch bei einem Abbruch verschwinden.
  Prüfung 14.12.: Gelesen. Stimmt. Die Annahme „die DB ist klein“ im Docstring
  trägt nur bedingt, weil die Anhänge in der Datenbank liegen.
  Umgesetzt 14.12.: `589f57d`. Die Sicherung wird aus einer temporären Datei gestreamt, die Datei verschwindet nach dem Download, bei Abbruch und bei Fehlern.
- [x] **R32 – Versand von Teams-Nachrichten bei Last und Ausfällen prüfen.**
  `notify.py:129–145` startet je Nachricht einen Hintergrundthread ohne
  feste Obergrenze. Für diese Versandart fehlen zuverlässige Wiederholungen.
  Gleichzeitige Ereignisse, Zeitüberschreitungen und doppelte Zustellung prüfen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `9025c89`. Ein Sender-Thread mit Warteschlange (höchstens 200), Wiederholung nach 2 und 10 s bei 429, 5xx und Verbindungsfehlern, keine Wiederholung nach Zeitüberschreitung (sonst doppelte Zustellung möglich).
- [x] **B06 – Verwaiste Bewertungen in der Wissensdatenbank bereinigen.**
  `wissen.py:216–242,283–291` und `tickets.py:1323–1340` lassen beim
  Löschen Bewertungen im Schlüssel `vorschlag_bewertungen` zurück. Beide
  Seiten der Zuordnung prüfen. Beim Archivieren gültige Bewertungen erhalten.
  Prüfung 14.12.: Gelesen. Stimmt und ist bewusst so gebaut
  (`wissen.py:49–51`).
  Umgesetzt 14.12.: `d82425f`. Bewertungen verschwinden, wenn das Ticket weder live noch im Archiv steht. Beim Archivieren bleiben sie.
- [x] **B09 – Tests voneinander isolieren.**
  `tests/conftest.py:17–25,52–56` verwendet für mehrere Tests dieselbe
  temporäre Datenbank. Einzelne Tests ersetzen ganze Bestände. Prüfen,
  dass die betroffenen Tests einzeln, gemeinsam und in anderer Reihenfolge
  dasselbe Ergebnis liefern.
  Prüfung 14.12.: Nachgestellt. Die gemeinsame Datenbank stimmt. Ein Symptom
  gibt es nicht, alle Testdateien laufen einzeln und zusammen grün (686
  Tests). Eine andere Reihenfolge ist nicht getestet.
  Umgesetzt 14.12.: `4c81d3a`. Jeder Test beginnt mit leerer Datenbank. Geprüft in umgekehrter und acht zufälligen Reihenfolgen.
- [x] **B10 – Kritische Browserabläufe automatisiert testen.**
  `tests/test_dialoge.py:12–19` und `tests/test_meine_tickets.py:184–189`
  prüfen beispielsweise Quelltext oder Funktionsnamen. Ergänzend echtes
  Browserverhalten für parallele Änderungen, Anhangsvorschau, Benachrichtigungen
  und bedingte Formularfelder prüfen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `3a22a77`. `tests/test_browser.py` mit Playwright: parallele Änderungen, Bildvorschau, Pop-up und Zähler, bedingte Felder, Onboarding-Checkliste, Pop-up bei mehr als 5.000 Vorgängen. Ohne Playwright werden die Tests übersprungen.
- [x] **R06 – Rollen und Ticketbesitz bei Änderungen des Anmeldenamens prüfen.**
  `auth.py:145–152` und `tickets.py:712–718` verwenden den UPN. Umbenennung
  und Wiedervergabe einer Adresse können Zuordnungen verlieren oder auf ein
  anderes Konto übertragen. Stabile Entra-Identitäten und die Zuordnung
  vorhandener Tickets prüfen. Beide Fälle mit getrennten Konten testen.
  [Microsoft zu Identitätsmerkmalen](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation)
  Prüfung 14.12.: Gelesen. Stimmt. Umgestuft von P1 nach P3, weil es nur
  eintritt, wenn ein UPN umbenannt oder neu vergeben wird.
  Umgesetzt 14.12.: `c1914e8`. Entscheidung Moritz: nur Tests und Doku, kein Umbau auf die Entra-Object-ID. `tests/test_upn_wechsel.py` hält das Verhalten fest, DEPLOY-AZURE.md beschreibt es.

### P4 – Dubletten, überflüssiger Code und theoretische Fälle

- [x] **R33 – HTML-Escaping in den Vorlageneditoren vereinheitlichen.**
  `onboarding_editor.html:34` und `offboarding_vorlage.html:26` definieren
  dieselbe Funktion `esc()`. `common.js:6` enthält bereits `escapeHtml()`.
  Sonderzeichen in Texten und Attributen beim Abgleich berücksichtigen.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `1eb804c`. Beide Editoren nutzen `escapeHtml`.
- [x] **R34 – Drei Varianten von `showMsg()` abgleichen.**
  `common.js:103`, `onboarding_editor.html:106` und
  `offboarding_vorlage.html:70` verwenden unterschiedliche Parameter.
  Die gemeinsame Variante wird derzeit nicht aufgerufen. Die gegensätzliche
  Bedeutung der Wahrheitswerte für Erfolg und Fehler beachten.
  Prüfung 14.12.: Gelesen. Stimmt, die gemeinsame `showMsg()` hat keinen
  Aufrufer.
  Umgesetzt 14.12.: `1eb804c`. Beide Editoren nutzen `showMsg('msg', text, 'ok'|'err')` aus `common.js`.
- [x] **R35 – Zeitstempel einheitlich formatieren.**
  `common.js:121`, `dashboard.html:1554` und `protokoll.html:159` enthalten
  ähnliche Funktionen. Die gewünschte Darstellung mit oder ohne führende
  Nullen klären und die Ortszeit des Betrachters erhalten.
  Prüfung 14.12.: Gelesen. Stimmt. Das Dashboard überschreibt `fmtStamp`
  absichtlich (Kommentar in Zeile 1553).
  Umgesetzt 14.12.: `04deb7b`. Entscheidung Moritz: `05.03.2026, 09:05`, überall in Ortszeit des Betrachters.
- [x] **R36 – Wiederholte Logik in den Boarding-Übersichten reduzieren.**
  `onboarding.html:52–89,130–158` und `offboarding.html:67–101,176–185,210–227`
  wiederholen Filter, Listenaufbau, Archivwechsel und Zuweisung. Unterschiede
  bei Rollen und Statussteuerung erhalten.
  Prüfung 14.12.: Gelesen. Stimmt. Seit `6413910` in `offboarding.html` bei
  69–103, 215–224 und 249–265.
  Umgesetzt 14.12.: `61b183e`. Gemeinsame Logik in `static/js/boarding.js`, gemeinsame Stile in `static/css/boarding.css`.
- [x] **R37 – Anhangsvorschauen und Ticketdetails abgleichen.**
  `wissen.html:94–142`, `langzeitarchiv.html:74–104` und
  `meine_tickets.html:76–77,142–180` enthalten ähnliche Darstellungen.
  Gemeinsame Teile prüfen und getrennte Zugriffswege für Melder, Team und
  Archiv beibehalten.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `b786af7`. Gemeinsame Funktion `attThumbs` in `common.js`, Zugriffswege unverändert.
- [x] **R38 – Doppelte SQLite-Sicherungslogik prüfen.**
  `db.py:351–364,471–484` führt fast identische Sicherungsschritte aus.
  Beim Zusammenführen die Sonderbehandlung für ein fehlendes Archiv erhalten.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `c8b0eb5`.
- [x] **R39 – Überflüssigen Parameter `allow_typ` prüfen.**
  `tickets.py:398–430,649,1016` übergibt bei beiden Aufrufen `True`.
  Den ungenutzten Zweig entfernen, sofern beide Erstellungswege weiterhin
  dieselben Typen akzeptieren.
  Prüfung 14.12.: Gelesen. Stimmt, beide Aufrufe übergeben `True`.
  Umgesetzt 14.12.: `fad9164`.
- [x] **R40 – Ungenutzte und doppelt berechnete Statistikwerte prüfen.**
  `tickets.py:976–1006` liefert `total` und `by_date`. `dashboard.html:1065–1074`
  berechnet die Summe erneut. Das Frontend verwendet `by_date` nicht.
  Vor dem Entfernen mögliche weitere API-Verbraucher prüfen.
  Prüfung 14.12.: Gelesen. Stimmt. Weder Templates noch Skripte noch Tests
  lesen `total` oder `by_date`.
  Umgesetzt 14.12.: `f7db926`. `by_date` entfernt, das Dashboard nutzt `total`.
- [x] **R41 – Ungenutzte Stile der früheren Benutzerverwaltung prüfen.**
  `benutzer.html:52–68,75–77` enthält Regeln für Aktionsbuttons, Formularfelder
  und Meldungen ohne entsprechende Elemente. Die verwendeten Stile der
  Backup-Schaltflächen erhalten.
  Prüfung 14.12.: Gelesen. Stimmt.
  Umgesetzt 14.12.: `9bf19cf`.
- [x] **R24 – Namensgleiche Bearbeiter eindeutig unterscheiden.**
  `auth.py:87–102` erzeugt Namen aus UPNs und verwendet diese als Schlüssel.
  Bei gleichen Anzeigenamen kann eine Zuordnung die andere verdrängen.
  Zuweisungen, Filter und Teams-Erwähnungen mit zwei gleichnamigen Konten testen.
  Prüfung 14.12.: Gelesen. Stimmt. Umgestuft von P2 nach P4, weil zwei Konten
  nur mit gleichem Namensteil in zwei Domains kollidieren.
  Umgesetzt 14.12.: `9807acb`. Gleichnamige Konten bekommen den UPN in Klammern, die Zuordnung läuft über den UPN.
- [x] **B02 – Wiederholte Pop-ups ab 5.001 Vorgängen verhindern.**
  `ticket-notify.js:107–123,179–201` entfernt alte IDs, obwohl die zugehörigen
  Vorgänge weiterhin geladen werden. Im Speicher reproduziert. Mehrere
  Abrufe mit unverändertem Bestand dürfen keine neuen Meldungen erzeugen.
  Prüfung 14.12.: Gelesen. Stimmt. Umgestuft von P2 nach P4, weil es über
  5.000 Vorgänge im Live-Bestand braucht.
  Umgesetzt 14.12.: `7f4a8d0`. Die Liste bekannter IDs entspricht dem aktuellen Bestand statt einer festen Obergrenze.
