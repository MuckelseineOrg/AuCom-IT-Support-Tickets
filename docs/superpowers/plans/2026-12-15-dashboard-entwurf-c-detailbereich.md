# Dashboard: Entwurf C mit andockendem Detailbereich

Stand 15.12.2026, Grundlage `work-in-progress` bei `f2f3d59` (v1.5.5). Dieses Dokument ändert keinen Code. Zum Anklicken gibt es die Kontrollansicht [2026-12-15-dashboard-entwurf-c-detailbereich.html](2026-12-15-dashboard-entwurf-c-detailbereich.html), eine einzelne Datei mit neun erfundenen Tickets, die sich per Doppelklick im Browser öffnet.

## Ziel

Die Tabelle aus Entwurf C wird die Grundansicht des Dashboards. Ein Klick auf ein Ticket öffnet dessen Details rechts neben der Liste, so wie Entwurf D es zeigt. Die Liste schrumpft dabei auf 452 px und nimmt die Postfach-Form aus D an. Ein Klick auf ein anderes Ticket tauscht den Inhalt, die geteilte Ansicht bleibt stehen. Ein zweiter Klick auf das geöffnete Ticket schließt den Detailbereich, danach steht wieder die Tabelle über die volle Breite.

## Verhalten

| Auslöser | Ergebnis |
| --- | --- |
| Klick auf eine Ticketzeile, kein Ticket offen | Detailbereich dockt rechts an, die Zeile ist markiert |
| Klick auf ein anderes Ticket | Inhalt wechselt, Ansicht bleibt geteilt |
| Klick auf das geöffnete Ticket | Detailbereich schließt, Tabelle wie in C |
| × im Detailbereich oder Escape | Schließt ebenfalls, der Fokus geht zurück auf die Zeile |
| Enter oder Leertaste auf einer Zeile | Wie der Klick |
| Klick auf Auswahlfeld, „Mehr“ oder Aktion in der Zeile | Öffnet und schließt nichts, wie heute |
| Wechsel oder Schließen mit ungesendetem Kommentar | Rückfrage wie heute, bei „Abbrechen“ bleibt das Ticket offen |
| Fenster schmaler als 1280 px | Das Ticket öffnet als Dialog über der Seite, wie heute |
| Fensterbreite kreuzt 1280 px bei offenem Ticket | Wechsel zwischen angedockt und Dialog, getippter Text bleibt |

## Kopf des Detailbereichs

Wunsch Moritz vom 15.12. Der Kopf zeigt die Angaben so beschriftet wie die Übersicht, statt sie hinter Symbolen aufzureihen.

| Zeile | Inhalt |
| --- | --- |
| 1 | Nummer, Art als Marke ohne Symbol („Fehler“ grau gefüllt, „Aufgabe“ mit Kontur), Status mit Symbol |
| 2 | Ticketersteller: **Name** · Ansprechpartner: **Name**, der Ansprechpartner nur wenn vorhanden |
| 3 | Datum und Uhrzeit · Priorität: **Wert** · Bearbeiter: **Name** oder „Nicht zugewiesen“ |
| 4 | Betreff, weiter direkt bearbeitbar |

Im Detailbereich behalten nur die drei Status ihr Symbol (Offen, In Arbeit, Wartet). Die Symbole vor der Art, vor Ticketersteller und Bearbeiter sowie die Büroklammer an „Bild anhängen“ entfallen. Die Zeilen „Gerät“ und „Melder eingeschränkt“ sind heute schon beschriftet und bekommen dieselbe Form. Liste und Werkzeugleiste sind davon nicht berührt, dort stehen die Symbole vor der Art und an der Sortierung weiter.

## DESIGN.md

Entscheidung Moritz vom 15.12. [DESIGN.md](../../../DESIGN.md) folgt Entwurf C und beschreibt jetzt das Zielbild. Das heißt Tabelle statt Karten, 5 px Radius, graue statt orange Primärschaltflächen, Fokuslinie statt orangem Rand, Prioritätsbalken in 3, 6, 10 und 15 px und keine weiße Schrift auf Orange. Bis zur Umsetzung weicht die App davon ab, ein Hinweis oben in DESIGN.md sagt das. Bei der Umsetzung kommen zwei Stellen hinzu, die die Kontrollansicht nicht zeigt. Das Badge „Für Melder sichtbar“ wird Orange-Tönung mit schwarzer Schrift, und die Altersanzeige ab 7 Tagen (`.ticket-age.old`) braucht statt oranger Schrift eine andere Hervorhebung.

## Identity Mark

Entscheidung Moritz vom 15.12. In Entwurf C war die Identity Mark 56 px groß und stand unten links in der Leiste. Der Brandguide (Visual Identity, Mai 2026) verlangt mindestens 68 px und die Position oben rechts. Sie steht jetzt in 68 px oben rechts im Arbeitsbereich, auf Höhe des Titels. Der Titelbereich ist ohnehin 92 px hoch, die Liste beginnt dadurch nicht tiefer.

## Was ich angenommen habe

Diese Punkte standen nicht in der Anfrage. Die Kontrollansicht zeigt jeweils meine Wahl. Wenn eine davon nicht passt, ändert sich der Plan an der genannten Stelle.

1. Die Werkzeugleiste mit Suche und Filtern bleibt über die ganze Breite stehen, geteilt wird nur der Bereich darunter. Beim Öffnen und Schließen springt dadurch oben nichts. Die Alternative wäre ein Detailbereich ab der Oberkante, dann müsste die Werkzeugleiste in die 452 px breite Listenspalte umbrechen.
2. In der geteilten Liste stehen „Mir zuweisen“, „Erledigt“ und „Nicht lösbar“ nur am geöffneten Ticket, so wie in D. Status und Bearbeiter lassen sich an jedem Eintrag ändern.
3. Die Seite scrollt nicht mehr als Ganzes. Linke Leiste und Werkzeugleiste stehen fest, Liste und Detailbereich scrollen einzeln. Ohne das ginge die Liste beim Lesen eines langen Tickets aus dem Bild.
4. Setzt jemand einen Filter, der das geöffnete Ticket ausblendet, bleibt der Detailbereich offen. In der Liste ist dann nichts markiert. Er schließt erst von Hand oder wenn das Ticket erledigt oder als nicht lösbar markiert wird.
5. Beim Öffnen springt der Fokus in den Detailbereich, wie heute in den Dialog.
6. Die Seite „Nicht lösbar“ (`/archiv`) nutzt dasselbe Template und bekommt dieselbe Ansicht, der Detailbereich bleibt dort schreibgeschützt.
7. Die Rückfrage behält ihren Text „Der Kommentar ist noch nicht gesendet. Dialog trotzdem schließen?“, obwohl es angedockt kein Dialog mehr ist.

## Offene Entscheidungen

Ein Punkt muss vor der Umsetzung entschieden werden, weil er über das Dashboard hinausgeht.

Kopf und Navigation stehen in zehn Templates (`wissen.html`, `onboarding.html`, `protokoll.html` und weitere). Stellt man nur das Dashboard um, führt die neue linke Leiste auf Seiten im alten Aussehen. Ich würde trotzdem mit Dashboard und „Nicht lösbar“ anfangen und die übrigen Seiten in einem zweiten Schritt angleichen, weil sich das Andocken nur dort prüfen lässt.

## Umsetzung

Geändert werden [templates/dashboard.html](../../../templates/dashboard.html) und [tests/test_browser.py](../../../tests/test_browser.py). Python, Datenhaltung, Benachrichtigungen und Rechte bleiben unberührt. IDs, Formularnamen, Funktionsnamen und CSRF-Felder bleiben erhalten.

1. Ausgangslage festhalten. Remote-Stand von `work-in-progress` prüfen und Screenshots der heutigen Ansicht bei 1440 und 1100 px ablegen.
   Prüfung: `python -m pytest` grün, Browsertests mit Playwright grün.
2. Tabelle aus C. Den `<style>`-Block des Dashboards auf die Regeln der Kontrollansicht umstellen und die Kopfzeile `.col-head` ins Template setzen. Was die Kontrollansicht nicht zeigt, braucht einen Platz in der Metazeile. Das sind Alter, Deadline, „Melder wartet auf Antwort“ und die Mitbearbeiter-Marken. Die Archivzeile hat drei Auswahlfelder ohne „Mehr“ und bekommt ein eigenes Spaltenraster.
   Prüfung: Screenshot bei 1440 px gegen die Kontrollansicht, dazu je ein Ticket mit allen Zusatzangaben und ein sehr langer Betreff.
3. Werkzeugleiste. Die sechs Filter werden Aufklappfelder. Ein Klick daneben schließt sie und ein gesetzter Filter bleibt am geschlossenen Feld erkennbar. Das sind wenige Zeilen JavaScript, die im Entwurf C noch fehlten. „Neues Ticket erstellen“ klappt sein Formular unter der Schaltfläche aus.
   Prüfung: Browsertest, der einen Statusfilter setzt und die gefilterte Liste zählt.
4. Detailbereich andocken. `<dialog id="ticketModal">` wandert in `.main-content` und wird ab 1280 px mit `show()` statt `showModal()` geöffnet. `openTicketModal` schaltet um. Dasselbe Ticket schließt, ein anderes speichert erst über den Weg von `closeModal` und öffnet dann neu. `openDialog` und `initDialog` in `common.js` bleiben, wie sie sind, weil andere Seiten sie nutzen. Angedockt entfallen die Scrollsperre am `body` (`dashboard.html:1653`) und die Tab-Falle (`dashboard.html:2392`), Escape braucht einen eigenen Tastendruck-Handler. `renderTicket` setzt `active` und `aria-current` aus `modalState.id`, damit die Markierung den Neuaufbau alle fünf Sekunden übersteht.
   Prüfung: Neuer Browsertest für Öffnen, Wechseln, Schließen per zweitem Klick, Escape und die Rückfrage bei ungesendetem Kommentar. Die bestehenden Tests rufen `openTicketModal(id)` auf und lesen `#modalBody`, sie müssen unverändert grün bleiben.
5. Kopf des Detailbereichs. `renderModal` (`dashboard.html:1694`) schreibt die vier Zeilen aus dem Abschnitt oben, im Body entfällt die Büroklammer.
   Prüfung: Browsertest, der im Kopf „Ticketersteller:“, „Priorität:“ und „Bearbeiter:“ findet, einmal mit und einmal ohne Ansprechpartner.
6. Wege, die den Dialog heute von außen öffnen oder schließen. Der Link aus der Teams-Karte (`?ticket=`, `dashboard.html:2413`) öffnet angedockt. „Erledigt“ im Detailbereich schließt ihn wie bisher. Der Vorschlagsdialog und die Anhang-Ansicht bleiben echte Dialoge über allem.
   Prüfung: Je ein Browsertest für den Link und für „Erledigt“ aus dem Detailbereich.
7. Schmale Fenster. Unter 1280 px rückt die Nachricht unter den Betreff, die Aktionen stehen unter den Auswahlfeldern. Das ist in der Kontrollansicht als Vorschlag enthalten. Unter 1024 px soll die linke Leiste zu einer Zeile über dem Inhalt werden. Das ist nirgends gezeichnet und braucht vor dem Bauen einen eigenen Entwurf.
   Prüfung: Screenshots bei 1280, 1024, 768 und 390 px sowie 200 % Zoom, keine waagerechte Scrollleiste.
8. Abnahme und Release. Die sechs Punkte aus „Abnahme vor einer Umsetzung“ im Designvergleich durchgehen, Version und CHANGELOG nach dem Release-Ablauf. Der Weg ist wie immer Arbeits-Branch, dann `Ready-to-publish`, dann `main`, jeweils nach Rückfrage.
   Prüfung: `python -m pytest` grün, Klicktest in Edge mit echten Testdaten.

## Prüfliste für die Kontrollansicht

Unten links in der Leiste zeigt die Kontrollansicht die Fensterbreite und den aktuellen Zustand an.

- [ ] Fenster mindestens 1280 px breit. Die Tabelle sieht aus wie Entwurf C.
- [ ] Klick auf „Drucker in Haus 2 offline“. Der Detailbereich erscheint rechts, die Liste wird schmal, #252 ist grau hinterlegt.
- [ ] Der Kopf rechts zeigt Ticketersteller, Ansprechpartner, Datum, Priorität und Bearbeiter beschriftet. Ein Symbol hat nur der Status.
- [ ] Klick auf ein anderes Ticket. Der Inhalt rechts wechselt, die Ansicht bleibt geteilt.
- [ ] Klick auf das geöffnete Ticket. Der Detailbereich verschwindet, die Tabelle steht wieder über die volle Breite.
- [ ] Ticket öffnen und Escape drücken, dann noch einmal öffnen und × klicken. Beides schließt.
- [ ] Bei offenem Ticket an einem anderen Eintrag den Status ändern. Das offene Ticket bleibt offen.
- [ ] Im Kommentarfeld etwas tippen und ein anderes Ticket anklicken. Die Rückfrage kommt, „Abbrechen“ lässt das Ticket offen.
- [ ] Ticket #252 öffnen und „Meine“ wählen. Der Detailbereich bleibt, in der Liste ist nichts markiert.
- [ ] Liste und Detailbereich einzeln scrollen. Linke Leiste und Werkzeugleiste bleiben stehen.
- [ ] Fenster bei offenem Ticket schmaler als 1280 px ziehen. Das Ticket liegt als Dialog über der Seite. Wieder breiter ziehen, es dockt an.
- [ ] Mit Tab auf eine Zeile gehen und Enter drücken. Das Ticket öffnet, Escape führt zurück auf die Zeile.
- [ ] Filter „Nach Status“ aufklappen, „Offen“ wählen, daneben klicken. Das Feld schließt und bleibt als gesetzt erkennbar.

## Messwerte

Gemessen in Edge an der Kontrollansicht bei 1440 mal 900 px.

| Zustand | Erstes Ticket beginnt bei | Höhe je Ticket | Vollständig sichtbar |
| --- | --- | --- | --- |
| Tabelle | 310 px | 70 bis 72 px | 7, mit nur einem Tagesband 8 |
| Ticket geöffnet | 308 px | 133 bis 135 px, geöffnet 197 px | 3 |

Geöffnet ist die Liste 452 px breit, der Detailbereich 772 px breit und 708 px hoch. Bei 1280 px Fensterbreite bleiben für den Detailbereich 612 px.

## Was die Kontrollansicht nicht zeigt

Sie speichert nichts. „Erledigt“, „Nicht lösbar“, „Senden“, „Ticket hinzufügen“ und alle Links melden nur, dass sie ohne Funktion sind. Suche, Sortierung, Filter, Schnellfilter, „Mir zuweisen“ und die Auswahlfelder der Zeilen arbeiten auf den Beispieldaten. Nicht enthalten sind die Seite „Nicht lösbar“, die Zusatzangaben aus Schritt 2, der Neuaufbau alle fünf Sekunden und die Ansicht unter 1024 px. Der automatische Klicktest der Datei lief in Edge durch, mit Firefox habe ich sie nicht geöffnet.
