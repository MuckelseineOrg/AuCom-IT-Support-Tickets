# Changelog

Alle nennenswerten Änderungen dieses Projekts. Format orientiert sich an
[Keep a Changelog](https://keepachangelog.com/de/), Versionierung nach
[SemVer](https://semver.org/lang/de/).

## [1.6.1] – 2026-12-17

Die schmale Ticketliste neben dem geöffneten Ticket zeigt jede Zeile als
Einzeiler, Liste und Detailbereich wachsen mit dem Fenster, und die Breite
der Liste lässt sich per Maus verschieben.

### Geändert

- **Schmale Ticketliste neben dem geöffneten Ticket als Einzeiler.** Jede
  Zeile zeigt Nummer, Betreff, Status, Bearbeiter als Kürzel (voller Name
  und Mitbearbeiter im Tooltip) und die Tage seit der letzten Änderung.
  Ticketersteller, Ansprechpartner, Beschreibung und Feldnamen stehen nur
  noch im Detailbereich. Fälligkeit und „Melder wartet“ bleiben als zweite
  Zeile sichtbar. Das geöffnete Ticket ist dunkelgrau mit weißer Schrift
  hinterlegt.
- Liste und Detailbereich wachsen mit dem Fenster: Die schmale Liste ist
  30 % der Fensterbreite breit (mindestens 452 px, höchstens 680 px), der
  Detailbereich nutzt den Rest bis 1200 px statt fester 680 px.
- Die Breite der Liste lässt sich am Rand zwischen Liste und Detailbereich
  per Maus verschieben (Liste mindestens 380 px, Detailbereich mindestens
  480 px). Der Browser merkt sich die Breite, ein Doppelklick auf den Rand
  setzt sie zurück.
- Das Symbol vor „Sortierung“ in der Filterleiste ist entfernt.

## [1.6.0] – 2026-12-15

Neues Seitengerüst mit linker Leiste auf allen Seiten und das Dashboard
nach Entwurf C: Tabelle mit andockendem Detailbereich, auch für „Nicht
lösbar“ und „Erledigte Aufgaben“. Dazu die Onboarding-Erinnerung vor dem
Startdatum, Pop-ups auf Startseite und Dashboard, der Hinweis auf neue
Antworten in „Meine Tickets“ und Screenshots an ihrer Stelle im Anliegen.

### Hinzugefügt

- **Dashboard nach Entwurf C.** Die Tickets stehen als Tabelle mit
  Spaltenkopf (Ticket, Status, Bearbeiter, Aktionen). Ein Klick auf ein
  Ticket öffnet die Details rechts neben der Liste, die Liste wird dabei
  schmal. Ein Klick auf ein anderes Ticket wechselt den Inhalt, ein zweiter
  Klick auf das geöffnete Ticket, × oder Escape schließen den
  Detailbereich. Unter 1280 px Fensterbreite öffnet das Ticket wie bisher
  als Dialog. Liste und Detailbereich scrollen einzeln. „Nicht lösbar“
  nutzt dieselbe Ansicht, dort schreibgeschützt.
- Teams-Erinnerung vor dem Start eines Onboardings, wie beim Offboarding:
  30, 14 und 7 Tage vor dem Startdatum eines offenen Onboardings erinnert
  der tägliche Job das IT-Team im Kanal, mit Person, Startdatum, Abteilung,
  Stand der Aufgaben und Bearbeiter. Wird ein Zeitfenster verpasst, kommt
  die Erinnerung des nächsten, nicht beide.
- Die Erinnerungen nennen das Datum direkt im Titel, zum Beispiel
  „Onboarding #12: Start am 01.02.2027 (in 14 Tagen)“ und „Offboarding #5:
  letzter Arbeitstag am 22.12.2026 (morgen)“.
- Linke Leiste auf allen Seiten: Logo, Navigation (nur die
  Seiten, die die Rolle öffnen darf), Anmeldung, „Verwaltung“ und
  „Abmelden“. Die Identity Mark steht oben rechts in 68 px. Unter 1024 px
  wird die Leiste zu einer Zeile über dem Inhalt.

### Geändert

- Aussehen nach `DESIGN.md`: weiße Arbeitsfläche, Listen als Zeilen mit
  Trennlinie statt Karten, 5 px Radius, graue statt orange gefüllte
  Schaltflächen, orange Fokuslinie, schmalere Prioritätsbalken. Weiße
  Schrift auf Orange kommt nicht mehr vor. Betroffen sind Dashboard,
  „Nicht lösbar“, Langzeitarchiv, Wissensdatenbank, Erledigte Aufgaben,
  On- und Offboarding samt Vorlagen und Formular-Editor, Protokoll,
  Verwaltung, „Meine Tickets“, Startseite und die Formulare „Ticket
  erstellen“, „IT-Onboarding“ und „Neues Offboarding“.
- Startseite: die Optionen stehen als Zeilen zwischen Linien statt als
  Kacheln. Formulare ohne Karte, Titel und Hinweis im Kopf der Seite.
- Hellgraue Abschnitte: die Werkzeugleiste als Band über die volle Breite,
  der Spaltenkopf der Tabelle und der Detailbereich (eine Stufe dunkler)
  heben sich von der weißen Liste ab.
- Filter im Dashboard sind Aufklappfelder in einer Werkzeugleiste. Ein
  gesetzter Filter bleibt am geschlossenen Feld erkennbar. „Neues Ticket
  erstellen“ klappt sein Formular unter der Schaltfläche aus.
- Kopf des Detailbereichs: Ticketersteller, Ansprechpartner, Datum,
  Priorität und Bearbeiter stehen beschriftet statt hinter Symbolen. Ein
  Symbol tragen dort nur die drei offenen Status.
- Altersanzeige ab 7 Tagen als helle Marke in Fett statt in oranger Schrift.
- „Erledigte Aufgaben“ ist wie „Nicht lösbar“ aufgebaut: Tabelle mit
  andockendem Detailbereich, Filter und Sortierung. Aufgaben aus dem
  Langzeitarchiv stehen mit in der Liste und tragen den Hinweis
  „Langzeitarchiv“. Die Notiz bleibt bearbeitbar, im Langzeitarchiv nur für
  Admins. Die Suche läuft wie im Dashboard über die geladene Liste statt
  über die Stichwortsuche der Wissensdatenbank.
- „Meine Tickets“: eigene Beiträge rechts in Orange-Tönung, Antworten der
  IT links in Grau.

- Meldeformular: Screenshots stehen im Feld „Ihr Anliegen“ an der Stelle,
  an der sie eingefügt wurden. Gespeichert wird im Text eine Marke
  `[Bild 1]`. „Meine Tickets“, Wissensdatenbank, Langzeitarchiv und die
  Vorschläge im Dashboard zeigen das Bild an dieser Stelle. Im bearbeitbaren
  Ticketdialog steht die Marke im Text, die Miniaturen darunter tragen
  „Bild 1“, „Bild 2“. Betreff und Stichwörter ignorieren die Marken.
- Meldeformular: Checkliste und Platzhalter bitten neben dem Screenshot auch
  um den Fehlertext oder Fehlercode als Text.
- Anhänge öffnen sich als Pop-up über der Seite statt in einem neuen Tab,
  PDFs im Browser-Viewer. „In neuem Tab öffnen“ bleibt als Link im Pop-up.
- Meldeformular: Der graue Hinweistext eines Feldes steht, sobald man darin
  schreibt, als Pop-up neben dem Feld, bis man das Feld verlässt. Bei
  schmalem Fenster erscheint er über dem Feld.

- „Meine Tickets“: Eine neue Antwort der IT steht mit orangem Punkt als
  „Neue Antwort der IT vom …“ in der Zeile, bis der Melder das Ticket
  öffnet. Gemerkt wird das im Browser. Bisher stand der Hinweis, solange
  die letzte Nachricht von der IT war.
- Pop-up bei neuen Vorgängen: Startseite (für das Team) und Dashboard
  melden neue Tickets, Onboardings und Offboardings, „Onboarding“ und
  „Offboarding“ zusätzlich ihre eigenen Fälle (dort nur für das Team).
  „Nicht lösbar“, „Erledigte Aufgaben“, Protokoll und Verwaltung zeigen
  kein Pop-up mehr. Ein Vorgang meldet sich nur einmal, egal auf welcher
  dieser Seiten.

### Entfernt

- Endpunkt `/api/aufgaben`: „Erledigte Aufgaben“ lädt jetzt über
  `/api/tickets?bucket=aufgaben`.

## [1.5.5] – 2026-12-14

Onboarding mit Checkliste wie beim Offboarding, Uhrzeiten in der Ortszeit
des Betrachters und die Punkte aus dem Code-Review vom 14.12.: parallele
Änderungen im Ticketdialog, robustere Tagesjobs, Teams-Versand und
Sicherung, einheitliche Zeitstempel und Browsertests.

### Hinzugefügt
- **Checkliste im Onboarding.** Jedes eingereichte Onboarding bekommt
  Aufgaben aus einer eigenen Vorlage, die Admins unter „Vorlage bearbeiten"
  pflegen. Im Dialog der Übersicht gibt es je Aufgabe und Arbeitsschritt
  einen Haken und eine Notiz. Der Status ergibt sich aus den Haken. Haken
  und Notizen stehen im Protokoll, ohne den Notiztext. Bestehende
  Onboardings bekommen beim ersten Start einmalig Aufgaben aus der Vorlage;
  erledigte mit allen Haken, die übrigen behalten ihren Status bis zum
  ersten Haken.
- **Hinweis zum letzten Arbeitstag.** Liegt er beim Offboarding nach dem
  Austrittsdatum, zeigen Formular und Dialog einen Hinweis. Speichern
  bleibt möglich.
- **Browsertests** (`tests/test_browser.py`) für parallele Änderungen im
  Ticketdialog, Bildvorschau im Meldeformular, Pop-up und Zähler, bedingte
  Formularfelder, Onboarding-Checkliste und das Pop-up bei großem Bestand.
  Sie laufen nur, wo Playwright installiert ist, sonst werden sie
  übersprungen.

### Geändert
- **Uhrzeiten in der Ortszeit des Betrachters.** Die App speichert alle
  Zeitstempel jetzt in UTC mit Zone, der Browser rechnet sie in die Ortszeit
  um. Bisher standen die Uhrzeiten in Deutschland eine Stunde zu früh, im
  Sommer zwei, an anderen Standorten entsprechend mehr. Auch die
  Tagesgruppen im Dashboard und im Langzeitarchiv richten sich nach dem Tag
  des Betrachters. Bestehende Zeitstempel ohne Zone werden beim ersten Start
  einmalig als UTC gekennzeichnet, in der Datenbank und im Langzeitarchiv.
- **Feste Tage gelten in deutscher Zeit.** Der Tagesjob, der Name der
  Tagessicherung und des Backup-Downloads, das Datum in der Zuweisungsnotiz
  bei On- und Offboarding und die Erinnerungen rechnen mit dem Kalendertag in
  `Europe/Berlin`. Eine Deadline gilt ab Mitternacht deutscher Zeit als
  überfällig, im Dashboard und in der Teams-Erinnerung. Bisher wechselte der
  Tag auf dem Server erst um 1 oder 2 Uhr deutscher Zeit.
- **App-Setting `TZ` entfällt.** `provision.ps1` setzt es nicht mehr, die
  Doku nennt es nicht mehr. Neu in `requirements.txt` ist `tzdata` für die
  Zeitzonendaten.
- **Vom Team angelegte Tickets nennen den Ticketersteller.** Legt ein
  Team-Mitglied im Dashboard ein Ticket an, steht es selbst als
  Ticketersteller am Ticket. Das Feld „Nutzer" im Formular „Neues Ticket
  erstellen" entfällt, der eingetippte Ansprechpartner bleibt wörtlich
  Ansprechpartner. Bisher stand der eingetippte Name als „Angemeldet als" auf
  der Karte und der Ersteller fehlte. Bestehende Tickets werden beim ersten
  Start einmalig berichtigt: Der eingetippte Name wandert zum
  Ansprechpartner, der Ersteller kommt aus dem Protokoll. Tickets ohne
  Protokolleintrag und Tickets im Langzeitarchiv bleiben unverändert.
- **„Ticketersteller" statt „Angemeldet als" im Dashboard.** Die Ticketkarte,
  der Filter (bisher „Nach Nutzer") und die Suchfelder im Dashboard und im
  Langzeitarchiv nennen die Person jetzt Ticketersteller. Die Suche im
  Dashboard, im Langzeitarchiv und in der Wissensdatenbank findet zusätzlich
  den Ansprechpartner.
- **Ticketdialog überschreibt keine fremden Änderungen.** Speichert jemand
  anders, während der Dialog offen ist, bleiben dessen Lösung, Schritte und
  Kommentare erhalten. Schnell hintereinander gesetzte Haken kommen in der
  richtigen Reihenfolge an, und ein Abschnitt, der gerade bearbeitet wird,
  springt beim Neuladen nicht zurück.
- **„Übernehmen" nur, solange der Vorgang frei ist.** Hat ihn schon jemand
  übernommen, meldet die App „Bereits übernommen von …", bei Tickets, On-
  und Offboarding.
- **Kommentarbilder.** Ein im Entwurf entferntes Bild wird auch auf dem
  Server gelöscht. Bilder gehören fest zu ihrem Kommentar; zu viele
  Kommentare werden abgelehnt. Das Meldeformular zeigt in der Vorschau genau
  die Bilder, die gesendet werden, auch bei zu vielen oder zu großen Dateien.
- **Hauptbearbeiter steht nicht zusätzlich als Mitbearbeiter am Ticket.**
- **Strengere Prüfung der Eingaben.** Textfelder müssen Text sein, Daten
  das Format JJJJ-MM-TT haben. Ältere Daten ohne führende Nullen stoppen
  die Erinnerungen nicht mehr.
- **Bedingte Felder im Onboarding-Formular** funktionieren auch hinter einer
  Mehrfachauswahl und in Ketten. Bedingungen, die einen Kreis bilden, lehnt
  der Editor ab.
- **Offboarding im Langzeitarchiv ist schreibgeschützt**, auch Haken und
  Notizen. Das Protokoll eines Offboardings nennt geänderte Haken,
  Notizen, Bearbeiter, Namen und letzten Arbeitstag.
- **Tagesjobs einzeln wiederholt.** Erinnerungen und Sicherung werden je
  Job als erledigt vermerkt; schlägt einer fehl, wird nur er nach einer
  Pause wiederholt.
- **Ein Abruf für Pop-up und Zähler.** Das Pop-up für neue Vorgänge und die
  Zähler im Dashboard teilen sich einen Abruf, die Zähler aktualisieren
  sich ohne Neuladen und zeigen bei einem Fehler „–" statt 0. Bei mehr als
  5.000 Vorgängen meldet das Pop-up keine alten Vorgänge mehr neu.
- **Protokoll** meldet einen Lesefehler als Fehler statt als leere Liste.
- **Meldeformular: bei „Nein" entscheidet der Text.** Ist der Melder nicht
  eingeschränkt, bestimmt die Einordnung des Textes die Startpriorität
  statt fest „Mittel".
- **Teams-Versand** über einen Sender-Thread mit begrenzter Warteschlange.
  Kommt eine Nachricht nicht an, weil keine Verbindung besteht oder Teams
  ausgelastet ist, versucht die App es zweimal erneut. Nach einer
  Zeitüberschreitung nicht, damit keine Karte doppelt erscheint.
- **Backup-Download** wird aus einer Temp-Datei gestreamt statt in den
  Speicher geladen; die Datei verschwindet auch bei einem Abbruch.
- **Bewertungen in der Wissensdatenbank** verschwinden mit dem endgültig
  gelöschten Ticket.
- **Gleichnamige Bearbeiter** aus zwei Domains bekommen ihren UPN an den
  Namen angehängt, damit Zuweisung, Filter und Teams-Erwähnung das richtige
  Konto treffen.
- **Zeitstempel überall im Format 05.03.2026, 09:05.**
- **Provisionierung** (`provision.ps1`): Die Entra-App wird über ihre App-ID
  angesprochen, ein neues Easy-Auth-Secret kommt hinzu, und erst nach
  erfolgreicher Einrichtung werden die alten Easy-Auth-Secrets dieser App
  entfernt. Die Deploy-Anleitung beschreibt die Anmeldung von GitHub
  Actions über OIDC.
- **Rollen bei geändertem oder neu vergebenem UPN.** DEPLOY-AZURE.md
  beschreibt, was dann zu tun ist; Tests halten das Verhalten fest.
- **Tests** beginnen mit leerer Datenbank und schicken keine echten
  Teams-Nachrichten, auch wenn Webhook-URLs gesetzt sind.

### Entfernt
- **Status-Dropdown in der Onboarding-Übersicht.** Der Status folgt den
  Haken der Checkliste.
- **`by_date` in `/api/tickets/summary`.** Der Wert wurde nicht genutzt.

## [1.5.4] – 2026-12-10

Meldeformular mit Checkliste, Gerätename, Einschränkung und Art des
Anliegens, „Melder wartet auf Antwort" quittierbar, Pop-up auch für On- und
Offboarding, neue Ticketkarten im Dashboard.

### Hinzugefügt
- **Gerätename und Einschränkung im Meldeformular.** Unter „Ihr Anliegen"
  stehen zwei weitere Felder: der Gerätename (optional) und die Frage „Bin
  ich in meiner Arbeit eingeschränkt?" mit „Nein" (Vorgabe), „Das Problem
  behindert mich" und „Die Arbeit steht still". Beides steht im Ticket-Dialog
  unter dem Ansprechpartner. Die Antwort setzt die Startpriorität des Tickets
  (Nein = Mittel, behindert = Hoch, steht still = Dringend) und ersetzt dort
  die automatische Einstufung aus dem Text. Nur ein erkannter Notfall im Text
  („Produktion steht", „Sicherheitsvorfall" und ähnliche) setzt weiter auf
  „Dringend". Das Team ändert die Priorität beim Durchsehen im Dashboard.
- **Art des Anliegens im Meldeformular.** Über der Frage zur Einschränkung
  wählt der Melder „Support" oder „Anfrage", ohne Auswahl lässt sich das
  Formular nicht absenden. Im Dashboard erscheint die Wahl als Typ: Support
  als „Fehler", Anfrage als „Aufgabe". Bisher hat das System den Typ nur aus
  dem Text erraten, das gilt weiter für Tickets ohne Angabe.
- **Fragezeichen an jedem Feld im Meldeformular.** Neben jedem Feldnamen
  steht ein eingekreistes „?". Maus darüber oder Tabulator darauf zeigt, was
  in das Feld gehört: Pflicht oder optional, erlaubte Dateitypen und was die
  Auswahl zur Einschränkung bewirkt.
- **Checkliste vor dem Ticket.** Beim Öffnen von „Ticket erstellen" legt sich
  ein Fenster über das Formular: was in ein gutes Ticket gehört (was ist
  passiert, seit wann, Screenshot statt abgetipptem Fehlertext, Gerät,
  Dringlichkeit, ein Anliegen pro Ticket). Weiter geht es erst über den Knopf
  „Alles verstanden!". Das Fenster kommt einmal im Monat je Anmeldung, die
  Kurzfassung steht dauerhaft als Hinweistext im Feld „Ihr Anliegen".
- **Pop-up auch bei neuem On- und Offboarding.** Das Pop-up für neue
  Support-Tickets meldet jetzt ebenso neu eingereichte Onboardings und neu
  angelegte Offboardings – in einem gemeinsamen Fenster, mit Person,
  Einreicher, Startdatum bzw. letztem Arbeitstag und dem Knopf
  „Übernehmen". Es gilt dieselbe Regel wie bei Tickets: gemeldet wird nur,
  was nicht zugewiesen oder einem selbst zugewiesen ist, und der Bestand beim
  allerersten Aufruf löst nichts aus.
- **„Melder wartet auf Antwort" ohne Antwort beenden.** Das Kennzeichen auf
  der Ticketkarte hat ein ×, ein Klick quittiert die Rückmeldung (Protokoll:
  „Rückmeldung quittiert"). Auch eine Reaktion aus dem Team auf den letzten
  Kommentar des Melders beendet es, der Melder sieht die Reaktion unter
  „Meine Tickets". Schreibt der Melder erneut, erscheint das Kennzeichen
  wieder. Im Archiv gibt es das × nicht.

### Geändert
- **„Meine Tickets" liegt jetzt unter `/mytickets`.** Die alte Adresse `/meine`
  leitet dauerhaft dorthin um, Lesezeichen und bereits gesendete Teams-Karten
  funktionieren weiter. Die Schnittstelle `/api/meine/*` bleibt unverändert.
- **Ticketkarten im Dashboard.** Statt des großen Namens steht klein
  „Angemeldet als: …" und, falls angegeben, daneben „Ansprechpartner: …",
  die Namen fett. Der Betreff ist die Überschrift der Karte, die Nachricht erscheint auf zwei
  Zeilen gekürzt. Den vollen Text zeigt der Dialog beim Öffnen des Tickets.

## [1.5.3] – 2026-12-01

Screenshots und Reaktionen bei Kommentaren, Teams-Karte der Melder-Rückmeldung
mit Direktlink und Überschrift, wieder geöffnete nicht lösbare Tickets unter
dem heutigen Datum.

### Hinzugefügt
- **Meine Tickets: Screenshots am Kommentar.** Der Melder kann seinem
  Kommentar bis zu drei Bilder mitgeben (PNG, JPEG, WebP, GIF, je 5 MB), per
  Auswahl oder mit Strg+V aus der Zwischenablage. Ein Kommentar darf auch nur
  aus einem Bild bestehen. Das Team sieht die Bilder im Ticket-Dialog, die
  Teams-Karte im IT-Kanal nennt die Zahl der Anhänge.
- **Reaktionen auf Kommentare**: Daumen hoch, Daumen runter, Lachen, Weinen
  und Herz, im Ticket-Dialog des Dashboards und unter „Meine Tickets". Jede
  Person hat je Kommentar eine Reaktion: Eine andere ersetzt sie, dieselbe
  noch einmal nimmt sie zurück. Der Melder reagiert nur auf Kommentare, die er
  sieht. Eine Reaktion benachrichtigt niemanden, zählt nicht als Antwort und
  steht nicht im Protokoll. Im Archiv werden Reaktionen nur angezeigt.

### Geändert
- **Nicht lösbares Ticket wieder öffnen**: Das Datum des Tickets wird auf den
  Zeitpunkt des Wiederöffnens gesetzt, das Ticket erscheint im Dashboard unter
  dem heutigen Tag. Ein wieder geöffnetes erledigtes Ticket behält sein Datum.
- **Teams-Karte „Neue Melder-Rückmeldung"**: Der Text der Rückmeldung steht
  unter der Überschrift „Nachricht".
- **Teams-Karte „Neue Melder-Rückmeldung"**: Der Button „Im Dashboard öffnen"
  öffnet jetzt direkt den Dialog des Tickets (`/dashboard?ticket=<id>`). Ein
  nicht lösbares Ticket öffnet sich im Archiv. Für ein erledigtes Ticket
  erscheint ein Hinweis auf Wissensdatenbank und erledigte Aufgaben. Die
  Karten für neue und überfällige Tickets verlinken weiter auf das Dashboard.
- **Meine Tickets: Interne Kommentare bleiben im Team.** Die Ansicht des
  Melders zeigte neben den für ihn sichtbaren Kommentaren auch die eigenen.
  Hatte ein Team-Mitglied an seinem selbst gemeldeten Ticket intern
  kommentiert, stand dieser Kommentar dort ohne Kennzeichnung. Kommentare
  anderer waren nicht betroffen. Jetzt erscheint ein interner Kommentar dort
  nur noch für seinen Autor, solange der im Team oder Admin ist, und trägt
  die Markierung „Intern · nur für das IT-Team sichtbar". Für angehängte
  Bilder gilt dasselbe.

## [1.5.2] – 2026-12-01

Teams-Direktnachricht an den Melder statt E-Mail, Offboarding mit letztem
Arbeitstag und Erinnerung an das IT-Team, Austrittsdatum fest nach dem
Anlegen.

### Hinzugefügt
- **Offboarding: Feld „Letzter Arbeitstag"** beim Anlegen, direkt unter dem
  Austrittsdatum. Es ist freiwillig und bleibt im Fall-Dialog änderbar
  (Personalabteilung, Team, Admins). Das Protokoll nennt bei einer Änderung
  altes und neues Datum.
- **Erinnerung vor dem letzten Arbeitstag**: Der tägliche Job schickt eine
  Woche und einen Tag vorher eine Karte in den IT-Kanal und erwähnt das ganze
  IT-Team (Team und Admins). Erledigte Fälle bekommen keine Erinnerung. Ändert
  sich das Datum, wird neu erinnert. Der Job läuft mit dem ersten Aufruf des
  Tages. An einem Tag ohne Aufruf, etwa am Wochenende, kommt die Erinnerung
  beim nächsten Aufruf.

### Geändert
- **Offboarding: Das Austrittsdatum ist Pflicht und steht nach dem Anlegen
  fest.** Der Fall-Dialog zeigt es nur noch an, die API lehnt eine Änderung
  ab. Ältere Fälle ohne Austrittsdatum bleiben ohne.
- Der Melder bekommt statt einer E-Mail eine **Direktnachricht in Teams**:
  bei einer Antwort der IT, bei einem neuen Haupt-Bearbeiter und bei
  „Erledigt" (mit Lösung). Die App schickt eine fertige Karte mit dem Hinweis,
  im Ticketsystem zu antworten, und dem Button „Meine Tickets öffnen". Dafür
  braucht es einen zweiten Teams-Workflow und das App-Setting
  `TEAMS_DM_WEBHOOK_URL`, siehe
  [docs/melder-nachricht-einrichten.md](docs/melder-nachricht-einrichten.md).

### Entfernt
- E-Mail-Versand über `EMAIL_WEBHOOK_URL` samt Team-Verteiler
  `SUPPORT_TEAM_EMAIL`. Er war in der Produktion nie eingerichtet. Damit
  entfallen die Mails an Bearbeiter bei Zuweisung, Erledigt, Melder-Kommentar
  und On-/Offboarding-Zuweisung. Die Karten im IT-Kanal bleiben.

## [1.5.1] – 2026-11-26

Erledigte Aufgaben als eigene Ansicht, PDF-Anhänge beim Melden, bewertbare
Lösungsvorschläge, automatische Priorität in vier Stufen und E-Mails an den
Melder.

### Hinzugefügt
- Meldeformular: Neben Screenshots lassen sich jetzt auch **PDF-Dateien**
  anhängen (gleiche Grenzen: max. 5 Dateien à 5 MB, Prüfung per Magic Bytes).
  In Dashboard, „Meine Tickets", Archiv und Wissensdatenbank erscheint ein
  PDF als Symbol, ein Klick öffnet die Datei. Kommentar-Uploads bleiben auf
  Bilder beschränkt.
- E-Mail an den Melder, wenn sein Ticket einen Bearbeiter bekommt
  (`anlass` `melder_zuweisung`) und wenn es erledigt ist (`anlass`
  `melder_erledigt`, mit Lösungstext). Geht wie die Antwort der IT an das
  Konto des Melders, Link auf „Meine Tickets". Der Power-Automate-Flow muss
  die beiden neuen Werte kennen.
- Teams-Karte bei neuem Onboarding und Offboarding im IT-Kanal (gleicher
  Webhook wie bei Tickets). Getaggt werden alle Konten aus `TEAM_USERS` und
  `ADMIN_USERS`.
- Ansicht **„Erledigte Aufgaben"** (`/aufgaben`, Button im Dashboard): zeigt
  erledigte Tickets der Art „Aufgabe", mit Suche, Detail-Dialog und „Wieder
  öffnen" wie in der Wissensdatenbank, auch aus dem Langzeitarchiv.
- Ähnliche gelöste Tickets: „Ticket ansehen" öffnet das gelöste Ticket im
  Dashboard als zweiten Dialog über dem offenen Ticket, mit Lösung,
  Nachricht, Schritten, Kommentaren und Bildern. „Zurück zum Ticket",
  Escape oder ein Klick auf den Hintergrund führen zurück, getippte Eingaben
  im Ticket bleiben stehen. Der Link in die Wissensdatenbank steht jetzt in
  diesem Dialog.
- Ähnliche gelöste Tickets: Jeder Vorschlag lässt sich mit „Sinnvoll" oder
  „Nicht sinnvoll" bewerten, ein zweiter Klick nimmt die Bewertung zurück.
  Es gilt eine Bewertung je Ticket und Eintrag, für das ganze Team. Ein
  abgelehnter Vorschlag erscheint bei diesem Ticket nicht mehr, ein als
  sinnvoll bewerteter steht oben. Die Summe aller Bewertungen eines Eintrags
  zählt bei jedem Ticket zu seiner Wortpunktzahl (je Bewertung ein Punkt).
  Fällt sie unter die Mindestpunktzahl 2, entfällt der Vorschlag; ohne
  Wortbezug bringt auch eine gute Bewertung keinen Vorschlag. Die Suche in
  der Wissensdatenbank bleibt davon unberührt. Bewertungen stehen im
  Protokoll („Vorschlag bewertet").
- Offboarding: Das Austrittsdatum lässt sich im geöffneten Fall nachträglich
  ändern.

### Geändert
- Tickets der Art „Aufgabe" bekommen keine Vorschläge „Ähnliche gelöste
  Tickets" mehr.
- Kommentiert ein Melder unter „Meine Tickets" ein erledigtes Ticket, wird es
  wieder geöffnet (Status „Offen"). Es steht damit wieder im Dashboard, mit
  dem Kennzeichen „Melder wartet auf Antwort", und fehlt in der
  Wissensdatenbank, bis es erneut erledigt ist. Der Lösungstext bleibt als
  Entwurf im Ticket. „Meine Tickets" weist vor dem Senden darauf hin, das
  Protokoll vermerkt „wieder geöffnet". Tickets mit Status „Nicht lösbar"
  bleiben beim Kommentar unverändert.
- Offboarding: Das Protokoll nennt bei einem geänderten Austrittsdatum das
  alte und das neue Datum.
- Automatische Priorität neu: vier Stufen statt zwei, aus Betreff und
  Nachricht. „Nicht eilig", „keine Dringlichkeit", „bei Gelegenheit" und
  ähnliche Aussagen ergeben „Niedrig", auch mit Verstärkern („überhaupt nicht
  eilig", „wirklich gar keine Dringlichkeit"). „Dringend", „zeitnah", „heute
  noch" ergeben „Hoch", klare Notfälle („Notfall", „Produktion steht",
  „niemand kann arbeiten", „bitte sofort") ergeben „Dringend". Diese Aussagen
  gelten jetzt auch für Aufgaben. Störungswörter stufen weiter nur Fehler auf
  „Hoch", die Liste ist erweitert. Widersprechen sich die Aussagen, bleibt
  es bei „Mittel". Bestehende Tickets werden nicht neu eingestuft.
- Tickets der Art „Aufgabe" lassen sich ohne Lösungstext erledigen, eine
  Notiz ist freiwillig. Für Fehler bleibt die Lösung Pflicht. Die
  Wissensdatenbank zeigt nur noch gelöste Fehler, erledigte Aufgaben stehen
  unter „Erledigte Aufgaben". Eine erledigte Aufgabe ohne Notiz lässt sich
  nicht nachträglich zum Fehler machen.
- „Meine Tickets" ordnet Tickets nur noch über das angemeldete Konto (UPN)
  zu, nicht mehr über den Namen. Tickets, die das Team im Dashboard anlegt,
  und Meldungen von vor v1.5.0 (ohne gespeichertes Konto) erscheinen dort
  nicht mehr. Fremde Tickets samt Lösung sind für Melder damit nicht mehr
  sichtbar.
- Abhängigkeiten angehoben: Flask 3.1.3 (vorher 3.0.0), SQLAlchemy 2.1.9
  (vorher 2.0.36), python-dotenv 1.2.4 (vorher 1.0.0).
- Dialoge: Ticket-Details, „Meine Tickets", Wissensdatenbank, Langzeitarchiv,
  Onboarding, Offboarding und das Pop-up für neue Tickets sind jetzt native
  Browser-Dialoge. Escape und ein Klick auf den abgedunkelten Hintergrund
  schließen überall, neu auch bei On- und Offboarding. Escape schließt nur den
  obersten Dialog, ein offener Ticket-Dialog bleibt beim Wegklicken des
  Pop-ups stehen.
- Technisch: Alle Seiten erben von einem Basis-Template. Gemeinsame Stile
  liegen in `static/css/`, gemeinsame Hilfsfunktionen in `common.js`. Die
  Templates sind zusammen 576 Zeilen kürzer, das Aussehen ist unverändert.

## [1.5.0] – 2026-11-23

Technische Überarbeitung, Rolle Personalabteilung mit Offboarding-Button auf
der Startseite, Rückkanal zwischen Melder und IT.

### Hinzugefügt
- On-/Offboarding: je Vorgang kann ein **Bearbeiter** zugewiesen werden
  (Dropdown in der Team-Übersicht). Beim Zuweisen entsteht automatisch eine
  **Info-Notiz** im Vorgang (wer, wann, durch wen) und es geht — wie bei
  Tickets — eine **Teams-Karte** (mit @Mention) und eine **E-Mail** über den
  Power-Automate-Webhook an den Bearbeiter.
- Test-Workflow (GitHub Actions): `pytest` läuft bei jedem Pull Request und bei
  jedem Push auf einen Arbeits-Branch, nicht mehr erst beim Deploy auf `main`.
- Sicherheitsnetz für die technische Überarbeitung: 135 neue Tests. Jede Seite
  wird je Rolle gerendert, dazu Vertragstests der Wissensdatenbank und Tests der
  Dialog-Logik. Befunde und Plan stehen in
  `docs/superpowers/plans/2026-11-12-technische-ueberarbeitung.md`.
- Schreibt der Melder unter „Meine Tickets" einen Kommentar, zeigt die
  Ticketkarte im Dashboard „Melder wartet auf Antwort", bis die IT für den
  Melder sichtbar antwortet. Ein offenes Dashboard blendet die neue
  Rückmeldung zusätzlich kurz ein. Im Ticket-Dialog tragen Kommentare des
  Melders das Kennzeichen „Vom Melder".
- E-Mail über den Power-Automate-Webhook in beide Richtungen. Bei einem
  Kommentar des Melders geht eine Mail an die Bearbeiter (`anlass`
  `melder_kommentar`). Antwortet die IT sichtbar, geht eine Mail an das Konto
  des Melders (`anlass` `antwort`, Link auf „Meine Tickets"). **Der Flow muss
  beide Anlässe kennen und an Melder senden dürfen.**
- „Meine Tickets" zeigt in der Liste, wenn die letzte Nachricht von der IT
  stammt, und lädt alle 30 Sekunden nach. Die Bestätigung nach dem Melden
  verweist auf „Meine Tickets".
- Wissensdatenbank mit Stichwortsuche. Jedes Wort zählt einzeln, durchsucht
  werden Betreff, Lösung, Nachricht, Schritte, Kommentare und die
  Ticketnummer (`#57`). Oben steht der Eintrag mit den meisten Treffern, ein
  Treffer in Betreff oder Lösung zählt doppelt, bei Gleichstand gewinnt die
  neuere Lösung. Füllwörter wie „der" oder „nicht" zählen nicht.
- Der Ticket-Dialog zeigt bis zu drei ähnliche gelöste Tickets samt Lösung,
  berechnet aus Betreff und Nachricht (`GET /api/tickets/<id>/vorschlaege`).
- Tägliche Sicherung von `app.db` und `archive.db` nach `DATA_DIR/backups`,
  aufbewahrt werden sieben Tage. Die Wiederherstellung beider Dateien steht
  in `DEPLOY-AZURE.md`.
- Anleitung zum Einrichten der E-Mail-Benachrichtigung
  (`docs/email-benachrichtigung-einrichten.md`): Vertrag zwischen App und
  Flow, Schritte, Test, Fehlersuche und ein Auftrag für eine Claude-Instanz.
- Pflege der Wissensdatenbank. Im Dialog von `/wissen` lässt sich die Lösung
  korrigieren und ein Ticket wieder öffnen. Einträge im Langzeitarchiv kann
  ein Admin korrigieren und samt Bildern löschen (`PATCH` und `DELETE
  /api/archiv/tickets/<id>`), beides steht im Protokoll.
- Neue Rolle **Personalabteilung** (App-Setting `HR_USERS`, UPN-Liste). Sie
  darf Offboarding-Fälle anlegen, ansehen und bearbeiten, das
  Offboarding-Archiv einsehen und die Aufgaben-Vorlage ändern. Rollen
  addieren sich. Ein Konto kann in mehreren Listen stehen, zum Beispiel
  Personalabteilung und Abteilungsleiter.
- Startseite mit dem Button „Offboarding" für Personalabteilung, Team und
  Admin.

### Geändert
- Nüchterneres, professionelleres UI: dekorative Emojis/Icons aus Überschriften,
  Navigations-Buttons, Filter-Chips und beschrifteten Labels entfernt;
  funktionale Icons (Status/Typ, Häkchen, Warnhinweis, Büroklammer,
  intern/extern-Badges, Feldmarker in Metazeilen) bleiben erhalten.
- Teams-Push-Benachrichtigung (GitHub Actions) läuft nur noch bei Push/Merge
  auf die Kern-Branches `main`, `Ready-to-publish` und `roadmap`;
  Arbeits-/Feature-Branches bleiben stumm.
- Wissensdatenbank: Die Lösung eines erledigten Tickets lässt sich nicht mehr
  leeren. Ein länger offener Ticket-Dialog überschreibt keine Eingaben von
  Kollegen mehr, weil er nur noch geänderte Felder sendet.
- Ticket-Dialog: Abgelehnte Speicherversuche erscheinen als Meldung. Beim
  Schließen wird ungespeicherter Text gespeichert, vor dem Verwerfen eines
  ungesendeten Kommentars fragt der Dialog nach.
- „Meine Tickets" ordnet Tickets über das Konto (UPN) zu statt über den
  Anzeigenamen. Der Melder sieht die Lösung erst bei Status „Erledigt".
- Langzeitarchiv: Ein abgebrochener Sweep verliert keine nachträglichen
  Änderungen mehr und wird nach 15 Minuten wiederholt. Deadline-Erinnerungen
  laufen im Hintergrund und werden nach einem Fehlversand am Folgetag
  wiederholt.
- Ticket und Bilder werden gemeinsam gespeichert und gelöscht.
- Auf App Service bricht der Start ab, wenn `REQUIRE_LOGIN` nicht an ist oder
  `DATA_DIR` fehlt. **Vor dem Deploy prüfen, dass beide App-Settings gesetzt
  sind.**
- Falsche JSON-Typen im Offboarding ergeben 400 statt 500. Das Onboarding
  lehnt doppelte Werte in der Mehrfachauswahl ab.
- `/api/wissen` liefert höchstens 50 Einträge, die Gesamtzahl steht im Header
  `X-Total-Count`. Das Archiv wird außerhalb des Datenlocks gelesen, eine
  Suche hält kein Speichern mehr auf.
- Das Langzeitarchiv durchsucht und zeigt die Lösung.
- Speichern schreibt nur noch die Zeilen, die sich geändert haben, statt die
  ganze Tabelle neu. Die Nummernvergabe für Tickets, Onboarding und
  Offboarding vergibt auch bei parallelen Aufrufen keine doppelten Nummern.
- „Übernehmen" im Ticket-Pop-up funktioniert auch auf `/protokoll` und
  `/benutzer`. Beide Seiten gaben bisher nur den Vornamen weiter.
- Hochgeladene Bilder ohne Kommentar-Bezug, auf die nichts verweist, räumt
  der Tagesjob nach 24 Stunden ab. Bisher blieben sie liegen.
- Die Versionsnummer steht nur noch unten auf der Startseite, nicht mehr auf
  jeder Seite.
- `dev.py` ist in Module geteilt (`core`, `auth`, `notify`, `tickets`, `jobs`,
  `boarding`, `wissen`). `dev:app` bleibt der Einstieg, am Verhalten ändert
  sich nichts.
- Ein Ladefehler erscheint als „Laden fehlgeschlagen" statt als leere Liste
  (Wissensdatenbank, Langzeitarchiv, Meine Tickets, Onboarding, Offboarding).
- „Ticket hinzufügen" im Dashboard zeigt die Ablehnung des Servers und legt
  bei Doppelklick nur ein Ticket an. Ein Melder-Kommentar geht bei gehaltener
  Enter-Taste nur einmal raus. Ein gelöschter Schritt kommt nicht mehr durch
  eine verspätete Antwort zurück.
- Eine abgelaufene Anmeldung wird auch erkannt, wenn Easy Auth zum Login
  umleitet. Die Seite lädt dann neu, statt still den alten Stand zu zeigen.
  Melde- und Onboarding-Formular behalten dabei die Eingaben. **In Produktion
  noch nicht beobachtet.**
- Zeichenlängen, Bildanzahl und Bildgröße kommen vom Server. In den Seiten
  stehen keine festen Zahlen mehr.
- Offboarding speichert je Aufgabe nur die geänderten Felder. Zwei Bearbeiter
  am selben Fall überschreiben sich nichts mehr. Aufgaben aus unbekannten
  Bereichen werden gezeichnet, die Notiz zum Fall steht im Dialog.
- Eine Onboarding-Einreichung speichert ihre Felder mit und bleibt nach einer
  Formularänderung vollständig lesbar.
- Das Protokoll filtert auf dem Server über alle gespeicherten Einträge.
  Bisher sah die Seite nur die neuesten 500.
- `provision.ps1` setzt `TZ=Europe/Berlin`. **Bei der bestehenden App das
  Setting im Portal nachtragen**, sonst stehen die Uhrzeiten weiter eine bis
  zwei Stunden zu früh.
- Der automatische Betreff ist die erste Zeile der Nachricht, gekürzt auf 60
  Zeichen. Eine reine Grußzeile wird übersprungen. Ein leerer Betreff wird
  abgelehnt.
- Den Button „Onboarding" auf der Startseite sehen nur noch Abteilungsleiter
  und Admins. Das Team erreicht Onboarding weiter über das Dashboard, an den
  Rechten ändert sich nichts.
- Kommentarfarben nach Herkunft, gleich auf allen Seiten (Dashboard, Meine
  Tickets, Langzeitarchiv, Wissensdatenbank): Melder dunkelgrau, für den
  Melder sichtbare Antworten von Team und Admin orange, interne Kommentare
  hellgrau.

### Entfernt
- `TODO.md` und `HANDOVER.md` aus den Code-Branches. Beide liegen nur noch
  auf `roadmap`, der Changelog bleibt beim Code.
- `DATABASE_URL`. Die App läuft nur mit SQLite, PostgreSQL und Azure SQL
  haben nie funktioniert (alle Lesefunktionen sortieren nach `rowid`).
- Bearbeiter-Auswahl im Meldeformular. Zuweisen kann nur noch das Team.
- App-Settings `SECRET_KEY`, `SESSION_HOURS` und `SESSION_COOKIE_SECURE`. Die
  App setzt kein eigenes Cookie.

## [1.4.0] – 2026-07-21

Ausbau der Wissensdatenbank und Schärfung der Archiv-Ansicht.

### Hinzugefügt
- Wissensdatenbank: Klick auf einen Treffer öffnet einen **Detail-Dialog** (wie
  im Langzeitarchiv) mit Nachricht, Bildern, Schritten, Kommentaren und
  Metadaten (Melder, Bearbeiter, Typ, Status, Zeitstempel). `/api/wissen`
  liefert dafür die vollen Ticketdaten.

### Geändert
- Wissensdatenbank: die Suche berücksichtigt zusätzlich **Melder** und
  **Bearbeiter** (inkl. Mitbearbeiter); der Suchfeld-Platzhalter nennt die neuen
  Felder.
- Archiv-Ansicht (`/archiv`) zeigt nur noch Tickets mit Status **„Nicht lösbar"**
  und heißt entsprechend **„Nicht lösbar"** (Dashboard-Button, Seitentitel,
  „Zurück"-Link im Langzeitarchiv). **Erledigte** Tickets sind stattdessen über
  die **Wissensdatenbank** auffindbar. Der 90-Tage-Sweep ins Langzeitarchiv
  (Erledigt *und* Nicht lösbar) und der Lösch-Button bleiben unverändert.

## [1.3.1] – 2026-07-21

Kleinere Anpassungen aus der TODO-Liste vor dem Merge nach `main`.

### Geändert
- Onboarding: die Felder **„Mitgliedschaft in welchen Teams?"** und
  **„Sonstige Informationen"** sind in der Default-Feldliste jetzt **optional**
  (Pflicht je Feld bleibt im Admin-Editor einstellbar).
- Dashboard: Button **„Archiv ansehen"** heißt jetzt **„Archivierte Tickets"**.

### Entfernt
- Dashboard: die Kachel **„Gesamt"** (Gesamtzahl der Tickets); die übrigen vier
  Kacheln rücken nach.
- Offboarding: die Felder **Ansprechpartner** und **Deadline** pro Aufgabe
  (Datenmodell, Fall-Ansicht und Vorlagen-Editor); die **Notiz** bleibt.

## [1.3.0] – 2026-07-17

Neues Offboarding-Modul (App-interner Ersatz für den SharePoint-„Offboarding
Planner IT") und Langzeitarchivierung für On- und Offboarding.

### Hinzugefügt
- **Offboarding-Modul** (`/offboarding`, nur Team/Admin): Checkliste je
  austretender Person, deren Aufgaben aus einer **admin-editierbaren Vorlage**
  (`/offboarding/vorlage`) kommen. Pro Aufgabe abhakbar mit Notiz,
  Ansprechpartner und Deadline; der **Gesamt-Status** (Offen / In Bearbeitung /
  Erledigt) wird aus dem Fortschritt abgeleitet. Default-Vorlage aus dem
  bisherigen Planner übernommen.
- **Dashboard-Kacheln** „🧑‍💼 Onboarding" und „👋 Offboarding" (mit Zahl offener
  Fälle) als Einstieg.

### Geändert
- **Langzeitarchiv** umfasst jetzt auch **On- und Offboarding**: erledigte Fälle
  wandern – wie Tickets – nach 90 Tagen nach `archive.db`. Bestehende erledigte
  Onboardings werden dafür einmalig gestempelt.
- Dashboard: die Zählerkacheln „Fehler" und „Aufgaben" wurden durch die
  On-/Offboarding-Kacheln ersetzt; der bisherige Onboarding-Nav-Button entfällt.

## [1.2.0] – 2026-07-16

Großes Funktions-Release: neues Onboarding-Modul, E-Mail-Benachrichtigungen,
Fälligkeitsdaten mit Erinnerung, mehrere Bearbeiter je Ticket sowie mehrere
Verbesserungen im Detail-Dialog. Enthält auch v1.1.0 (Bearbeiter aus den
Rollenlisten), das zuvor nicht separat nach `main` gemergt war.

### Hinzugefügt
- **Onboarding-Modul** (löst das bisherige Microsoft-Forms „IT-Onboarding" ab):
  App-internes Onboarding-Formular unter `/onboarding/neu`, das
  **Abteilungsleiter, Team und Admin** einreichen dürfen (neue Rolle
  `DEPARTMENT_HEAD_USERS`), eine **Team-Übersicht** `/onboarding` mit
  Detailansicht, **Status** (Neu / In Bearbeitung / Erledigt) und Filter, sowie
  ein **Admin-Editor**, mit dem sich die Formularfelder selbst pflegen lassen
  (Typ, Pflicht, Optionen, Hinweis, konditionale Anzeige). Auf der Startseite als
  eigener „Onboarding"-Button (Abteilungsleiter → Einreichen, Team/Admin →
  Übersicht). Inhalt aus dem bisherigen Formular übernommen (ohne die
  VPN-Frage). Neuer Nav-Tab „Onboarding".
- **E-Mail-Benachrichtigung zusätzlich zum Teams-Webhook**: Bei **Zuweisung**
  (Bearbeiter/Mitbearbeiter gesetzt) und beim **Erledigen** geht – sofern
  konfiguriert – eine E-Mail an die zugewiesenen Bearbeiter und den
  Team-Verteiler. Versand über einen Power-Automate-Webhook
  (`EMAIL_WEBHOOK_URL`), Team-Adresse über `SUPPORT_TEAM_EMAIL`; ohne
  Konfiguration passiert nichts (der Teams-Webhook bleibt unberührt).
- **Mehrere Bearbeiter je Ticket**: Neben dem (primären) Bearbeiter lassen sich
  zusätzliche **Mitbearbeiter** zuweisen — auf den Dashboard-Karten und im
  Detail-Dialog über ein Dropdown (Standard „Nicht zugewiesen"); gewählte
  erscheinen als entfernbare Liste. Der Filter „nach Bearbeiter" und die
  Teams-@Mention berücksichtigen die Mitbearbeiter mit.
- **Deadline (Fälligkeitsdatum) für Tickets** *(nur Team)*: Optionales,
  tagesgenaues Fälligkeitsdatum, setzbar im Detail-Dialog. Auf den
  Dashboard-Karten sichtbar; überfällige Tickets werden dort hervorgehoben.
  Beim Überschreiten geht **einmalig** eine Teams-Erinnerung raus (über den
  täglichen Job, ein Hinweis je Ticket). Für Melder nicht sichtbar.
- **Betreff und Nachricht nachträglich bearbeitbar**: Beide Felder lassen sich
  im Detail-Dialog direkt bearbeiten (z. B. zum Korrigieren von
  Rechtschreibfehlern) und speichern automatisch. Nur fürs Team; im Archiv
  bleiben sie schreibgeschützt. Betreff optional, Nachricht darf nicht leer
  sein.
- **„Erledigt"-Button im Detail-Dialog**: Tickets lassen sich direkt aus dem
  Detail-Dialog abschließen — Lösung eintragen und in einem Schritt auf
  „Erledigt" setzen. Ohne Lösung führt der Button zum hervorgehobenen
  Lösungsfeld, statt kommentarlos abzubrechen.

### Geändert
- **Auffälliger Hinweis bei „Erledigt" ohne Lösung**: Wird ein Ticket ohne
  Lösungstext auf „Erledigt" gesetzt (Karten-Dropdown oder „✓ Erledigt"-Button),
  öffnet sich jetzt der Detail-Dialog mit hervorgehobenem Lösungsfeld und einem
  deutlichen Hinweis — statt des nüchternen Alerts bzw. gar keiner Rückmeldung.
- **Dashboard-Filter „Nach Nutzer" und „Nach Betreff" einklappbar**: beide
  Filterlisten sind jetzt aufklappbare Abschnitte (nativ `<details>`),
  standardmäßig eingeklappt — spart Platz bei vielen Einträgen.
- **„Ticket erstellen"-Bereich behält seine Breite**: Das linke Panel hat eine
  Mindestbreite; lange Ticketbeschreibungen brechen jetzt um, statt die Spalte
  zu verbreitern und den Erstellen-Bereich zu quetschen.

## [1.1.0] – 2026-07-13

Die Bearbeiter-Auswahl richtet sich jetzt nach der echten Team-Besetzung:
statt einer fest verdrahteten Namensliste werden die zuweisbaren Bearbeiter aus
den Rollenlisten (`TEAM_USERS` + `ADMIN_USERS`) abgeleitet.

### Geändert
- **Bearbeiter aus den Rollenlisten**: Die Auswahl in allen Dropdowns, die
  Server-Validierung, die Auto-Zuweisung bei „In Arbeit" und die Teams-@Mention
  beziehen ihre Namen aus `TEAM_USERS` + `ADMIN_USERS`. Der Anzeigename wird
  aus dem UPN abgeleitet (`vorname.nachname@…` → „Vorname Nachname"). Lokal
  ohne Rollenlisten greift weiter die bisherige feste Namensliste.
- `ASSIGNEE_UPNS` bleibt als optionaler Override für die Teams-@Mention
  erhalten.

## [1.0.0] – 2026-07-09

Erste stabile Version. Gelöste Tickets werden zur durchsuchbaren
Wissensdatenbank: Beim Abschließen ist ein Lösungstext Pflicht, und gelöste
Tickets werden samt Lösung durchsuchbar — auch im Langzeitarchiv.

### Hinzugefügt
- **Wissensdatenbank** unter `/wissen` (Team): durchsucht gelöste Tickets samt
  Lösungstext über Betreff/Nachricht/Lösung, **inklusive Langzeitarchiv**.
  Verlinkt aus dem Dashboard.
- **Lösungstext** (`loesung`) je Ticket, erfassbar im Detail-Dialog.

### Geändert
- **„Erledigt" verlangt einen Lösungstext**: Der Statuswechsel auf „Erledigt"
  wird serverseitig abgelehnt, solange keine Lösung erfasst ist (im
  Detail-Dialog eintragen). „Nicht lösbar" bleibt ohne Lösungspflicht.

## [0.11.0] – 2026-07-09

Neue Tickets bekommen die Priorität automatisch nach Schwere des Problems —
regelbasiert und deterministisch, ohne externen Dienst.

### Hinzugefügt
- **Automatische Prio-Einschätzung**: Ein neues **Fehler**-Ticket wird auf
  **„Hoch"** gesetzt, wenn die Nachricht ein Schwere-Stichwort enthält (z. B.
  „Ausfall", „geht nicht", „kein Zugriff", „abgestürzt", „dringend", „kritisch");
  sonst „Mittel". **Aufgaben** bleiben immer „Mittel". Die Einschätzung greift
  nur bei der Erstellung; eine manuelle Prio-Änderung durch das Team bleibt
  erhalten. Die Priorität „Dringend" wird weiterhin nur manuell vergeben.

## [0.10.0] – 2026-07-09

MS-Login für alle: Das geteilte Mitarbeiter-Passwort entfällt. Da Easy Auth
(Entra) ohnehin jede*n im Tenant authentifiziert, kann jede angemeldete Person
direkt Tickets melden. Der Melder ist die feste Entra-Identität.

### Hinzugefügt
- **Ansprechpartner** – optionales Freitextfeld beim Anlegen (Melder-Formular
  *und* Team-/Dashboard-Formular) als zusätzlicher Rückfrage-Kontakt (z. B.
  Name/Abteilung/Telefon). Wird im Detail-Dialog und in der Teams-Karte
  angezeigt, sofern gefüllt.
- **Melder-Name aus der Identität**: Das Meldeformular zeigt den angemeldeten
  Namen (voller Anzeigename aus den Easy-Auth-Claims, Fallback UPN) fest an;
  der Server setzt ihn autoritativ (Client-Eingaben werden ignoriert).

### Geändert
- **Ticket melden ohne Passwort**: `/mitarbeiter` zeigt direkt das Formular;
  jede*r im Tenant kann melden.

### Entfernt
- **Geteiltes Mitarbeiter-Passwort** samt Verwaltung (Login-Seite, Passwort-
  Setzen/-Deaktivieren unter „Verwaltung", Fehlversuch-Sperre, kv-Speicher).

## [0.9.4] – 2026-07-09

Kleinere UI-Anpassung.

### Entfernt
- **Hashtag-Anzeige** (die `#`-Stichwort-Pills) auf den Ticketkarten und im
  Detail-Dialog. Die Stichwörter (`keywords`) bleiben intern erhalten und
  fließen weiterhin in die automatische Typ-Klassifizierung und die Suche ein.

## [0.9.3] – 2026-07-09

Beim neuen Ticket wird der zugewiesene Bearbeiter im Teams-Kanal per @Mention
markiert, sofern seine Identität hinterlegt ist.

### Hinzugefügt
- **Bearbeiter-@Mention in der Teams-Ticketkarte**: Ist der Bearbeiter in der
  neuen Zuordnung `ASSIGNEE_UPNS` (App-Setting, Format `Name=upn;…`) hinterlegt,
  markiert die Karte ihn per Mention. Ohne Eintrag erscheint der Name wie bisher
  nur als Text. Ob der Ping tatsächlich zugestellt wird, hängt vom
  Power-Automate-Flow ab (muss die Mention-Entities durchreichen).

## [0.9.2] – 2026-07-09

Entwickler-Benachrichtigung: Bei jedem Push meldet ein GitHub-Actions-Workflow
eine kurze Zusammenfassung nach Microsoft Teams, damit der jeweils andere
Entwickler sieht, was sich getan hat.

### Hinzugefügt
- **Teams-Push-Benachrichtigung**: Neuer Workflow
  `.github/workflows/notify-push.yml` postet bei Push auf jeden Branch
  (inkl. main, ohne Tags) eine Adaptive Card mit Autor, Branch,
  Commit-Messages und geänderten Dateien in einen eigenen Teams-Kanal
  (Repo-Secret `TEAMS_DEV_WEBHOOK_URL`; ohne Secret ein No-op). Kartenaufbau
  in `scripts/notify_push.py`, per pytest abgedeckt.

## [0.9.1] – 2026-07-09

Kleinere Doku-Anpassung.

### Hinzugefügt
- **Abschnitt „Arbeitsrichtlinie" in [CLAUDE.md](CLAUDE.md)**: allgemeine
  Grundsätze für die Arbeit am Code (Think Before Coding, Simplicity First,
  Surgical Changes, Goal-Driven Execution) — gelten damit projektweit für
  beide Entwickler.
- **[TODO.md](TODO.md)** als gepflegte Liste offener Aufgaben, plus Verweis
  darauf in den Arbeitsregeln.

## [0.9.0] – 2026-07-06

Supporter-Workflow: Tickets zeigen jetzt, ob jemand aktiv daran arbeitet
oder auf eine Rückmeldung wartet; Übernehmen und Filtern der eigenen
Tickets geht mit einem Klick; liegen gebliebene Tickets fallen auf.

### Hinzugefügt
- **Status „In Arbeit" und „Wartet"**: zählen weiterhin als offen (kein
  Langzeitarchiv-Sweep). Neues Status-Dropdown auf der Ticketkarte,
  Status-Badges (🔧/⏸) und ein Status-Filter auch im Dashboard. Der
  Wechsel auf „In Arbeit" trägt automatisch den handelnden Supporter als
  Bearbeiter ein, wenn noch niemand zugewiesen ist (im Audit als
  „automatisch" gekennzeichnet).
- **Triage mit einem Klick**: „Mir zuweisen"-Button auf nicht zugewiesenen
  Ticketkarten, „Übernehmen"-Button im Benachrichtigungs-Popup,
  Quick-Filter-Chips „Alle / Meine / Nicht zugewiesen" über der Ticketliste
  und zwei neue, klickbare Kacheln „Nicht zugewiesen" und „Meine offenen".
- **Alters-Anzeige**: offene Tickets zeigen „offen seit X Tagen", ab
  7 Tagen hervorgehoben (⏰).
- **Sortierung „Nach Priorität"**: gruppiert die Liste nach Dringend →
  Niedrig statt nach Tagen.

### Geändert
- Der Standard-Bucket „offen" umfasst jetzt Offen, In Arbeit und Wartet;
  Bestandstickets behalten unverändert „Offen".

## [0.8.0] – 2026-07-02

Der Gast-Zugang heißt jetzt Mitarbeiter-Zugang; Tickets können Screenshots
tragen; gelöste Tickets wandern nach 90 Tagen automatisch in ein
Langzeitarchiv; neue Tickets werden optional nach Teams gemeldet.

### Hinzugefügt
- **Screenshots**: Bild-Anhänge (PNG/JPEG/WebP/GIF, max. 5 MB) an
  Kommentaren (max. 3, Datei-Auswahl oder Strg+V) und an Meldungen über den
  Mitarbeiter-Zugang (max. 5). Ablage als Blob in der neuen
  `attachments`-Tabelle — vom Backup mit abgedeckt; Formatprüfung an den
  Magic Bytes, Anzeige nur fürs Team (`/api/bilder/<id>`).
- **Langzeitarchiv**: Neuer Zeitstempel `geloest_am` (bei Statuswechsel auf
  Erledigt/Nicht lösbar; Alt-Tickets erhalten ihn beim ersten Start). Ein
  täglicher Sweep verschiebt Tickets 90 Tage nach Lösung samt Bildern in
  `archive.db` (DATA_DIR). Read-only-Seite `/langzeitarchiv` mit Suche;
  Backup-Download über `/api/backup?archiv=1` („Langzeitarchiv sichern" in
  der Verwaltung).
- **Teams-Benachrichtigung**: Bei jedem neuen Ticket (beide Erstellwege)
  postet die App eine Adaptive Card an einen Teams-Workflow-Webhook
  (App-Setting `TEAMS_WEBHOOK_URL`; leer = aus). Fire-and-forget mit 5 s
  Timeout — die Ticket-Erstellung schlägt nie an Teams fehl.

### Geändert
- **Umbenennung Gast → Mitarbeiter-Zugang**: Seiten `/mitarbeiter`,
  `/mitarbeiter/logout` (alte URL `/gast` leitet um), APIs
  `/api/mitarbeiter*`, UI-Texte („Mitarbeiter-Passwort"), Anzeigename
  „Mitarbeiter AuCom", Audit-Actor „Mitarbeiter", Code `staff_*`,
  Session-Keys `staff`/`staff_epoch` (laufende Sitzungen müssen sich einmal
  neu anmelden), kv-Schlüssel `guest` → `staff` (Migration erhält Passwort
  und Epoch). Historische Daten (Audit-Texte, `source: "gast"`) bleiben
  unverändert.
- Kommentare dürfen jetzt auch ohne Text bestehen, wenn sie Bilder tragen;
  gelöschte Kommentare/Referenzen räumen ihre Bilder mit ab.
- Upload-Limit der App (`MAX_CONTENT_LENGTH`) von 1 MB auf 27 MB erhöht
  (Meldung mit bis zu 5 Bildern).

## [0.7.0] – 2026-07-02

Anmeldung vollständig auf Azure Entra ID (Easy Auth) umgestellt; der lokale
Passwort-Login ist entfernt. Das einzige verbleibende Passwort ist das
Gast-Passwort für Mitarbeitende.

### Entfernt
- **Lokaler Passwort-Login**: Routen `/login`, `/logout`, `/setup`, die
  komplette `/api/users`-Familie inkl. „Eigenes Passwort ändern", die
  Templates `login.html`/`setup.html`, die Benutzer-Panels in `benutzer.html`,
  das Notfall-CLI `manage_users.py` und das Regelmodul `user_management.py`.
- `db.get_users()`/`db.save_users()` und die `users`-Tabellendefinition.
  Bestehende Datenbanken behalten die (nun ungenutzte) Tabelle; sie kann
  manuell gelöscht werden (`DROP TABLE users;`).

### Hinzugefügt
- **Identität aus Easy Auth**: Die App liest den UPN aus
  `X-MS-CLIENT-PRINCIPAL-NAME` (nur im Produktionsmodus vertraut; App Service
  entfernt clientseitige Kopien am Edge). Audit-Einträge und Kommentar-Autoren
  tragen den UPN; die UI zeigt den Kurznamen (Vorname aus dem UPN).
- **Rollen per App-Setting**: `ADMIN_USERS` (Verwaltung: Gastzugang, Backup)
  und `TEAM_USERS` (Dashboard/Archiv/Protokoll) als UPN-Listen
  (Komma/Semikolon, case-insensitiv); Admins zählen automatisch zum Team.
  Tenant-Konten ohne Rolle sehen nur die Startseite und den Gast-Flow.
  `provision.ps1` nimmt die Listen per `-AdminUsers`/`-TeamUsers` entgegen.
- **Tests** für die Auth-Grenze (`tests/test_auth.py`): 401 ohne Identität,
  403 ohne Rolle, Admin-Pflicht für `/api/backup`, Case-Insensitivität,
  Gast-Flow mit richtigem/falschem Passwort, entfernte Login-Routen.

### Geändert
- **Fail-safe-Default**: `REQUIRE_LOGIN` ist auf App Service automatisch aktiv
  (`WEBSITE_SITE_NAME` gesetzt) — ein fehlendes App-Setting führt nicht mehr
  in den „jeder ist Admin"-Dev-Modus.
- **CI/CD**: Deploy-Workflow triggert auf `main` (statt des gemergten
  Feature-Branches `Azure-implementation`).
- „Abmelden" führt auf `/.auth/logout` (Entra-Sitzung), `benutzer.html` ist
  jetzt die admin-only Seite „Verwaltung" (Gastzugang + Datensicherung),
  Startseite verlinkt das Dashboard nur noch für Team-Mitglieder.
- Doku/Kommentare bereinigt (JSON-Store-Reste in `startup.sh`/`dev.py`/
  `.deployment`, `README.md`, `DEPLOY-AZURE.md`, `config.example.ini`);
  Hinweis auf den 2-Jahres-Ablauf des Easy-Auth-Client-Secrets ergänzt.

## [0.6.0] – 2026-07-02

Betrieb im AuCom-Azure-Tenant: Easy Auth, CI/CD, Provisionierung, Backup.

### Hinzugefügt
- **Backup-Download** für Admins: `GET /api/backup` liefert einen konsistenten
  Snapshot der SQLite-DB (SQLite-Online-Backup-API, `db.backup_sqlite_to()`);
  neues Panel „Datensicherung" in der Benutzerverwaltung. Jeder Download wird
  im Protokoll vermerkt. Bei Betrieb mit `DATABASE_URL` (Nicht-SQLite)
  antwortet der Endpoint 400 — Backups macht dann der Datenbankdienst.
- **CI/CD:** GitHub-Actions-Workflow `.github/workflows/deploy-azure.yml`
  (Tests + Zip-Deploy auf App Service, Publish-Profile-Secret).
- **Provisionierung:** idempotentes Skript `deploy/provision.ps1` (az CLI):
  Resource Group, Linux-Plan B1, Web App Python 3.12, App Settings,
  Entra-App-Registrierung und Easy Auth („Require authentication").
- **Tests:** pytest-Grundlage (`requirements-dev.txt`, `tests/`) mit Tests für
  Backup-Funktion, Endpoint und UI-Einbindung.

### Geändert
- `DEPLOY-AZURE.md`/`README.md`: Zwei-Schichten-Anmeldung (Entra vor der App),
  Provisionierung per Skript, Deploy per GitHub Actions, Backup-Anleitung.

## [0.5.1] – 2026-06-19

Laufende Ticketnummer.

### Hinzugefügt
- **Laufende Nummerierung** je Ticket (`nr`): monotoner, nie wiederverwendeter
  Zähler – auch nach dem Löschen eines Tickets zählt er weiter (kein Recycling).
  Der Zählerstand liegt persistent in der `kv`-Tabelle (`ticket_seq`).
- `db.next_ticket_nr()` vergibt die nächste Nummer atomar (eine Transaktion);
  in `add_ticket()` unter dem `_data_lock` aufgerufen, sodass die Reihenfolge der
  Nummern der Einfügereihenfolge entspricht.
- **Einmalige Migration** `db._migrate_ticket_nr()` beim Start: vergibt
  bestehenden Tickets ohne Nummer in rowid-Reihenfolge eine `nr` und setzt den
  Zähler entsprechend. Idempotent. Läuft nach dem Legacy-Import (schreibt in
  `kv`, was sonst den „Tabelle leer“-Check des Gast-Imports stören würde).
- Anzeige der Nummer als `#N` in der Ticket-Karte und im Detail-Modal
  (`dashboard.html`); die Gast-Bestätigung nennt die vergebene Ticketnummer
  (`gast_ticket.html`, API `/api/gast/tickets` liefert nun `nr` mit).
  Das Protokoll-Kürzel (`ticket_summary`) wird mit `#N` vorangestellt.

### Hinweis
- Backward-kompatibel: Legacy-Tickets ohne `nr` rendern ohne Badge
  (`normalize_ticket` setzt `nr=None`), erhalten die Nummer aber bei der
  Migration. Dateien: `db.py`, `dev.py`, `templates/dashboard.html`,
  `templates/gast_ticket.html`, `version.py`.

## [0.5.0] – 2026-06-18

Datenhaltung von JSON-Dateien auf **SQLite** (SQLAlchemy) umgestellt – atomare,
transaktionssichere Speicherung statt Ganzdatei-Rewrites. Verhalten der App nach
außen unverändert.

### Geändert – Persistenz
- **Neu `db.py`** (SQLAlchemy Core): Tabellen `tickets`/`users`/`audit`/`kv`
  (Gast-Konfig), jeweils mit JSON-`data`-Spalte – die App arbeitet weiter mit
  denselben dicts/lists. Engine über `DATABASE_URL`; Default
  `sqlite:///<DATA_DIR>/app.db`.
- **Einmaliger Auto-Import:** beim ersten Start werden vorhandene
  `tickets.json`/`users.json`/`audit.json`/`guest.json` aus `DATA_DIR` in die DB
  übernommen (nur wenn die jeweilige Tabelle leer ist).
- `dev.py`: `load/save_tickets`, `load_users`/`_read_users_raw`/`users_state`/
  `save_users`, Gast-Funktionen und `audit()` lesen/schreiben jetzt über `db.py`.
  Der mtime-Cache für `users.json` entfällt (DB-Query pro Request ist günstig);
  die In-Process- und Cross-Process-Locks bleiben (1 Worker bleibt Pflicht).
- `manage_users.py`: nutzt dieselbe DB (`db.py`), legt sie bei Bedarf an.
- **`SQLAlchemy==2.0.36`** in `requirements.txt`. SQLite braucht keinen Treiber;
  für PostgreSQL/Azure SQL `DATABASE_URL` + passenden Treiber ergänzen.

### Hinweis
- SQLite ist auf Azure App Service nur bei **1 Instanz / 1 Worker** sicher
  (Azure-Files-Locking). Für Scale-out `DATABASE_URL` auf PostgreSQL Flexible
  Server bzw. Azure SQL setzen – kein Code-Umbau nötig (SQLAlchemy). Details in
  [`DEPLOY-AZURE.md`](DEPLOY-AZURE.md).
- Dateien: `db.py` (neu), `dev.py`, `manage_users.py`, `requirements.txt`,
  `config.example.ini`, `DEPLOY-AZURE.md`, `README.md`, `version.py`.

## [0.4.0] – 2026-06-18

Azure-Implementierung: Aus der selbst gehosteten Windows-Anwendung wird eine
**reine WSGI-App** (`dev:app`) für **Azure App Service**. App Service terminiert
HTTPS am Edge und serviert die App über seinen eigenen gunicorn. Self-Hosting
(cheroot), Windows-Dienst, Admin-Konsole, der Inno-Setup-Installer samt
Code-Signing und alle `.bat`/`.cmd`-Skripte entfallen.

### Hinzugefügt – App-Service-Deployment
- `startup.sh` (gunicorn-Startup, bewusst **1 Worker** wegen des JSON-Stores),
  `.deployment` (Oryx-Build aus `requirements.txt`), `.gitattributes`
  (`*.sh` → LF) und **`DEPLOY-AZURE.md`** (Plan/Region/SKU, App-Settings,
  Startup Command, TLS, Entra-ID-Easy-Auth, Datenbank-Migration vor Scale-out).

### Entfernt – HTTPS-Zertifikatsverwaltung
- `cert_manager.py` und `generate_cert.py` gelöscht, ebenso die Web-Seite
  „Zertifikat" (`templates/zertifikat.html`) samt aller `/api/zertifikat/*`-
  Endpunkte. Abhängigkeit `cryptography` entfernt. Einstellungen `SSL_CERT`,
  `SSL_KEY`, `HTTP_PORT` entfallen. TLS macht jetzt Azure App Service.

### Entfernt – Self-Hosting, Installer, Konsole, Skripte
- **cheroot-Self-Hosting:** `server.py`, `win_service.py` (Windows-Dienst),
  `admin_console.py` (Admin-Konsole) und `server_runtime.py` gelöscht. Die
  Datenpfad-Auflösung lebt jetzt im schlanken `config.py`.
- **Inno-Setup-Installer komplett entfernt:** `installer/` (`SupportTickets.iss`,
  `Build-Setup.ps1`, `New-Release.ps1`, `app.ico`, `wizardsmall.bmp`,
  `hinweis.txt`) und `installer_apply.py` gelöscht – inkl. Code-Signing
  (`New-SigningCert.ps1`, `installer/signing/`).
- **Alle Batch-/CMD-Skripte gelöscht:** `bootstrap.cmd`, `build-installer.bat`,
  `new-release.bat`, `konsole.bat`, `server-und-konsole.bat`, `update.bat`.
- **Web-Admin „Einstellungen" entfernt:** die Seiten Status / Server & Netzwerk
  / Neustart (`templates/einstellungen.html`, `status.html`,
  `server_einstellungen.html`) und ihre APIs (`/api/server/status|config|secret|
  restart`) hingen am Self-Hosting (Statusdatei, Dienst, Port, Neustart) und sind
  auf App Service gegenstandslos. Menü-Link „Einstellungen" entfernt.
  Benutzerverwaltung und Audit-Protokoll bleiben.
- Abhängigkeiten `cheroot` und `pywin32` aus `requirements.txt` entfernt.

### Geändert
- **ProxyFix** (`werkzeug`): die App vertraut den `X-Forwarded-*`-Headern, damit
  Schema/Host/`is_secure` hinter dem TLS-terminierenden App Service stimmen –
  nötig für Secure-Session-Cookies und die CSRF-Origin-Prüfung.
- `SESSION_COOKIE_SECURE` wird nicht erzwungen, sondern per App-Setting
  gesteuert (auf Azure `true` + „HTTPS Only"). Login/`SECRET_KEY` über die
  App-Settings `REQUIRE_LOGIN=true` / `SECRET_KEY` setzen.
- `python dev.py` startet weiterhin den Flask-Dev-Server (nur lokal, 127.0.0.1).
- `README.md` / `config.example.ini` auf das App-Service-Modell umgeschrieben.

### Migrationshinweis
- **Betrieb:** App als `dev:app` auf Azure App Service deployen; App-Settings
  `SECRET_KEY`, `REQUIRE_LOGIN=true`, `SESSION_COOKIE_SECURE=true`, `DATA_DIR`
  (persistenter Speicher!) setzen, „HTTPS Only" aktivieren.
- Vorhandene `config.ini`: `HTTPS_PORT`/`HTTP_PORT`/`SSL_CERT`/`SSL_KEY` entfernen.
  `certs/` und `cert_config.json` werden nicht mehr verwendet.
- Wer bisher den Windows-Dienst/Installer nutzte: dieser Weg entfällt – der
  Betrieb läuft ausschließlich über Azure App Service.

## [0.3.0] – 2026-06-17

Vollständiger Code-Review von v0.2.1 (Bugs + Duplikate). Verhalten nach außen
unverändert, abgesehen von den unten genannten Korrekturen.

### Sicherheit / Datensicherheit
- **users.json prozessübergreifend gesperrt:** Web-Server, Admin-Konsole und
  `manage_users.py` (Notfall-CLI) sichern jede Lese-Ändern-Schreiben-Sequenz mit
  einem gemeinsamen Datei-Lock (`io_utils.file_lock`). Bisher umgingen Konsole und
  CLI den Server-Lock – gleichzeitige Änderungen konnten sich gegenseitig
  überschreiben (verlorene Benutzer/Rollen).
- **Audit-Log wird bei transientem Lesefehler nicht mehr geleert:** ein kurzzeitig
  gesperrtes/unlesbares `audit.json` setzte zuvor den gesamten Verlauf auf einen
  Eintrag zurück. Jetzt: Retry-Lesen; echte Korruption wird als
  `audit.corrupt-<zeit>.json` beiseitegelegt, der Hauptverlauf bleibt erhalten.
- **Atomare Writes kollidieren nicht mehr:** eindeutiger Temp-Dateiname pro
  Schreibvorgang (statt fixem `.tmp`), sodass parallele Writer dieselbe Zieldatei
  nicht mehr beschädigen können.
- **Fehllogin blockiert keinen Worker-Thread mehr:** das feste `time.sleep(0.5)` pro
  Fehlversuch entfällt (Slow-Hash + Lockout-Zähler genügen).

### Behoben
- `--service`-Start fängt Fehler beim App-/Server-Aufbau ab (kein kryptischer
  Absturz, Statusdatei wird zuverlässig aufgeräumt) – analog zum Windows-Dienst.
- Dienst-Logging kann sich nicht mehr in eine Endlosrekursion verfangen, wenn die
  Logdatei zur Laufzeit unbeschreibbar wird (`_StreamToLogger` mit Reentrancy-Schutz).
- `generate_cert.py` schreibt das Zertifikat jetzt an den konfigurierten
  `SSL_CERT`/`SSL_KEY`-Pfad (vorher immer nach `certs/`, sodass der Server es nicht fand).
- Windows-Schlüsselrechte (`harden_key_permissions`) gewähren der tatsächlichen
  Dienst-Identität Lesezugriff und prüfen die Lesbarkeit nach – kein Aussperren mehr,
  wenn der Dienst unter einem anderen Konto läuft.
- HTTP→HTTPS-Weiterleitung behält den Query-String.
- Windows-Dienst-Start nutzt `socket.gethostname()` direkt (kein None-Deref der
  Statusdatei).
- Konsole: `log N` lehnt negative/0-Werte ab; `_change_port` lehnt Ports < 1024 ab
  (passend zur Eingabeaufforderung); belegter Port wertet Stop/Port-Wechsel-Ergebnis aus.
- Zertifikat-Restlaufzeit rundet auf (kein „läuft in 0 Tagen ab" bei noch gültigem Cert).
- Ticket-Pop-up: die im Speicher gehaltenen gesehenen IDs werden gekappt wie die
  persistierte Liste – ein Archiv-Ticket erscheint nach Reload nicht erneut als „neu".

### Geändert – intern (kein Verhaltensunterschied)
- `io_utils.py` neu: `file_lock` (msvcrt/fcntl), `read_json` (Retry +
  Korruptionstoleranz, ersetzt vier Kopien in `dev.py` u.a.), eindeutiger Temp-Name.
- `server_runtime.cert_info()` delegiert SAN-/Gültigkeits-Parsing an `cert_manager`;
  `write_status_file` nutzt `atomic_write_json`; `is_admin()` an einer Stelle (von
  Konsole und Dienst genutzt); `cert_manager` stellt `iso`/`jsonify_cert_info` bereit.
- Benutzerregeln-Orchestrierung (`apply_set_admin`/`apply_remove`/`describe_user`/
  `prompt_new_password`) in `user_management.py` zusammengeführt (Konsole + CLI).
- `apiFetch` (401/403-Redirect) und `showMsg` aus den Templates nach
  `static/js/common.js` gezogen; Ticket-Eingabevalidierung als `_parse_ticket_input`
  geteilt; Datenpfad-Auflösung an einer Stelle (`server_runtime.resolve_data_dir`).

### Hinweis
- **`DATA_DIR`-Standard vereinheitlicht:** Web-App und `manage_users.py` nutzen jetzt
  denselben Default wie der Server (Windows: `%PROGRAMDATA%\IT-Support-Tickets`),
  vorher `./data` neben dem Code. Im Normalbetrieb setzt der Installer `DATA_DIR`
  ohnehin explizit. Wer das mitgelieferte `data/` weiterverwenden will, setzt
  `DATA_DIR` in der `config.ini` auf dessen Pfad.

## [0.2.1] – 2026-06-17

### Sicherheit
- **Löschen serverseitig auf das Archiv beschränkt:** `DELETE /api/tickets/<id>`
  lehnt Tickets ab, die nicht den Status „Erledigt"/„Nicht lösbar" tragen (409).
  Damit greift die in 0.1.3 nur in der UI umgesetzte Beschränkung jetzt auch bei
  direkten API-Aufrufen.
- **CSRF-Härtung:** zusätzlich zu `SameSite=Lax` prüft ein `before_request`-Hook
  bei zustandsändernden Anfragen (POST/PATCH/DELETE) einen vorhandenen
  `Origin`/`Referer`-Header gegen den Host; fremde Herkunft → 403.
- **Benutzername-Prüfung:** reine Leerzeichen-Namen werden abgelehnt
  (`validate_new_user`); gilt jetzt auch für `manage_users.py add`.

### Behoben
- `cert renew` in der Konsole meldete „Fertig", auch wenn `generate_cert.py`
  fehlschlug – jetzt wird der Exitcode geprüft.
- Atomare Schreibvorgänge lassen bei endgültigem Fehlschlag keine `.tmp`-Datei
  mehr zurück.
- Beschädigte `users.json`/`guest.json` (ungültiges JSON) wird jetzt geloggt
  statt still verschluckt (das Fail-closed-Verhalten bleibt unverändert).

### Geändert – intern (kein Verhaltensunterschied)
- Gemeinsame Module gegen Code-Duplikate: `user_management.py` (Benutzerregeln:
  Suche/Validierung/Letzter-Admin-Schutz/Passwort+Epoch/Erst-Admin) und
  `io_utils.py` (atomare Writes). Genutzt von `dev.py`, `manage_users.py`,
  `admin_console.py` und `cert_manager.py`; Passwort-Abfrage und
  Letzter-Admin-Schutz liegen damit an genau einer Stelle.
- `escapeHtml` aus sechs Templates in `static/js/common.js` zusammengeführt.
- Dateien: `user_management.py` (neu), `io_utils.py` (neu),
  `static/js/common.js` (neu), `dev.py`, `manage_users.py`, `admin_console.py`,
  `cert_manager.py`, `templates/*.html`.

### Offen
- Größerer Frontend-Umbau (gemeinsames `base.html`, ausgelagerte
  `fonts.css`/`base.css`, Inline-JS in eigene Dateien) steht noch aus – betrifft
  alle 13 Templates, rein kosmetisch.

## [0.2.0] – 2026-06-16

### Neu – Ticket-Detailansicht (Popup)
- **Klick auf ein Ticket öffnet ein Detail-Popup** mit erweiterten Infos und
  Bearbeitungsfeldern. Klicks auf die Inline-Bedienelemente (Erledigt/Nicht
  lösbar, Art/Priorität/Bearbeiter-Dropdowns) öffnen das Popup nicht.
- **Rücksprache-Haken** „Bereits mit dem Nutzer gesprochen / kommuniziert":
  beim Setzen wird automatisch Zeitpunkt und Bearbeiter festgehalten; dazu ein
  kleines Notizfeld (wann/wie kommuniziert).
- **Schritte-Checkliste:** Schritte dynamisch über „+ Schritt hinzufügen"
  ergänzen (zu Beginn ein leeres Feld). Jeder Schritt hat eine
  Erledigt-Checkbox; beim Abhaken wird automatisch die **Erledigt-Zeit**
  gesetzt (bleibt erhalten, solange erledigt; wird beim Abwählen geleert).
- **Kommentar-/Infoboxen:** mehrere frei editierbare Boxen, beliebig
  hinzufügen/bearbeiten/löschen, jeweils mit Zeitstempel der letzten Änderung
  und Autor.
- **Archiv:** das Popup öffnet dort nur lesend (Felder deaktiviert).
- Zeitstempel werden **serverseitig** vergeben (Client-Uhr wird nicht
  vertraut). Das Frontend sendet den vollständigen Feldwert; der Server
  gleicht ihn per Zeilen-ID gegen den gespeicherten Stand ab und setzt die
  Zeitstempel autoritativ. Leere Schritte/Kommentare werden verworfen.
- Neue Ticketfelder `ruecksprache`, `schritte`, `kommentare`; für ältere
  Tickets über `normalize_ticket` rückwärtskompatibel mit Defaults befüllt.
  `PATCH /api/tickets/<id>` akzeptiert die drei Felder zusätzlich (mit
  Längen-/Anzahl-Limits) und protokolliert Änderungen im Audit-Log.
- Dateien: `dev.py`, `templates/dashboard.html`

### Geändert – Dashboard
- Der **„✓ Erledigt"-Button** ist nicht mehr dunkel hinterlegt, sondern nutzt
  dieselbe dezente Aufmachung wie „⊘ Nicht lösbar".
- Dateien: `templates/dashboard.html`

## [0.1.3] – 2026-06-16

### Geändert – Zertifikatsverwaltung
- **CA-Zwischenkette komplett entfernt.** Es gibt kein separates Upload-Feld,
  keine `chain.pem` und keine `SSL_CHAIN`-Einstellung mehr. Stattdessen:
  enthält die hochgeladene Zertifikatsdatei bereits Zwischenzertifikate
  (Fullchain-PEM), werden diese automatisch erkannt und in die `cert.pem`
  übernommen – der Server präsentiert die vollständige Kette aus einer Datei.
- `validate_import()` / `import_certificate()` haben keinen `chain`-Parameter
  mehr; das Backup/Rollback und der TLS-Adapter arbeiten nur noch mit
  Zertifikat + Schlüssel.
- Status-Anzeige „Kette ✓ / keine Kette" und das Feld `chain_vorhanden`
  entfallen.
- Migrationshinweis: Wer zuvor ein CA-Zertifikat mit *separater* Kette
  importiert hatte, muss es einmal neu importieren (Kette jetzt Teil der
  Zertifikatsdatei).
- Dateien: `cert_manager.py`, `server_runtime.py`, `dev.py`,
  `admin_console.py`, `installer_apply.py`, `config.example.ini`,
  `templates/zertifikat.html`

### Neu – Einstellungen-Bereich
- **Neue Hub-Seite `/einstellungen`** (nur Admins) mit Kacheln zu Zertifikat,
  Status und Server & Netzwerk sowie einem Neustart-Button.
- **Status-Seite `/einstellungen/status`**: Server-Übersicht wie in der
  Konsole (läuft/gestoppt, Modus/PID, Rechnername, Ports, erreichbare URLs,
  Windows-Dienst, Zertifikat, Datenordner/Zähler), aktualisiert sich alle
  5 Sekunden automatisch, inkl. Neustart-Button.
- **Server & Netzwerk `/einstellungen/server`**: `config.ini` direkt im Web
  editierbar (`HTTPS_PORT`, `HTTP_PORT`, `SESSION_HOURS`, `DATA_DIR`,
  `SSL_CERT`, `SSL_KEY`); `SECRET_KEY` neu erzeugen; Anzeige der IP-Adressen
  und erreichbaren URLs. Änderungen gelten nach einem Neustart.
- Neue API-Endpunkte: `GET /api/server/status`, `GET|POST /api/server/config`,
  `POST /api/server/secret`, `POST /api/server/restart`.
- Schreibzugriff nutzt denselben Mechanismus wie die Konsole
  (`admin_console._set_env_value`); die Eingabeprüfung wurde als
  `admin_console.validate_setting()` herausgezogen und wird von Konsole und
  Web gemeinsam genutzt. Nicht beschreibbare `config.ini` (Dateirechte) wird
  abgefangen und gemeldet statt zu crashen.
- Im Kopf-Menü ersetzt **„Einstellungen"** den bisherigen „Zertifikat"-Link;
  die Zertifikat-Seite verlinkt zurück auf „← Einstellungen".
  „Benutzer verwalten" bleibt ein eigener Menüpunkt.
- Dateien: `dev.py`, `admin_console.py`, `templates/einstellungen.html` (neu),
  `templates/status.html` (neu), `templates/server_einstellungen.html` (neu),
  `templates/dashboard.html`, `templates/zertifikat.html`

### Neu / Geändert – Dashboard-Filter
- **Neuer Filter „Nach Priorität"** (Niedrig/Mittel/Hoch/Dringend mit Anzahl),
  platziert direkt hinter „Nach Art". Backend liefert dafür `by_prioritaet`
  in der Ticket-Summary.
- **Neue Sortierung** (Dropdown „↕️ Sortierung"): *Neueste zuerst* (Standard)
  oder *Älteste zuerst* – sortiert Datumsgruppen und Tickets innerhalb eines
  Tages; bleibt über den Auto-Refresh erhalten.
- **Filter-Reihenfolge angepasst:** „Nach Betreff" ans Ende verschoben;
  „Nach Bearbeiter" und „Nach Nutzer" getauscht.
  Neue Reihenfolge: Suche → Sortierung → (Status, nur Archiv) → Art →
  Priorität → Bearbeiter → Nutzer → Betreff.
- Dateien: `dev.py`, `templates/dashboard.html`

### Sicherheit
- **„✕ Löschen"-Button im Dashboard entfernt.** Tickets können nur noch über
  das **Archiv** gelöscht werden, um versehentliches Löschen offener Tickets
  zu vermeiden.
- Hinweis: Dies ist eine UI-Maßnahme. Der Endpunkt `DELETE /api/tickets/<id>`
  löscht weiterhin jedes Ticket, wenn er direkt aufgerufen wird – eine
  serverseitige Beschränkung auf archivierte Tickets ist noch offen.
- Dateien: `templates/dashboard.html`

[0.2.1]: #
[0.2.0]: #
[0.1.3]: #
