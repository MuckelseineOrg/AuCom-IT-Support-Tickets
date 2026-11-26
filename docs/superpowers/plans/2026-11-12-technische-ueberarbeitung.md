# Befunde und Plan zur technischen Überarbeitung des Ticketsystems

Stand 12.11.2026. Geprüft wurde `main` (v1.4.1, Commit `e7098a7`), also der Stand, der in Produktion läuft. Dieses Dokument ändert keinen Code. Es beschreibt, was die Prüfung gefunden hat, in welcher Reihenfolge ich es beheben würde und welche Entscheidungen vorher fallen müssen.

## Ausgangslage

| Kennzahl | Wert |
|---|---|
| `dev.py` | 2.492 Zeilen, die gesamte App in einer Datei |
| `db.py` | 526 Zeilen |
| Templates | 14 Dateien, 4.616 Zeilen, CSS und JavaScript inline |
| Tests | 199, alle grün, jede Testdatei läuft auch einzeln |
| Abdeckung | 87,6 % in `dev.py`, 95,2 % in `db.py` (im Audit gemessen, im Repo gibt es kein Coverage-Werkzeug) |
| Routen | 45 Paare aus Route und Methode, 10 davon ruft laut Textsuche kein Test auf |
| Offener Branch | `new-featuers-3`, 5 Commits vor `main`, seit 27.07.2026 nicht gemergt, lässt sich konfliktfrei mergen |

## Wie geprüft wurde

`dev.py` und `db.py` habe ich vollständig gelesen. Logiklücken wurden mit Skripten über den Flask-Testclient gegen eine Wegwerf-Datenbank nachgestellt. Das Repo blieb dabei unverändert, Netzwerkaufrufe gab es keine.

Neun parallele Prüfläufe sollten die Bereiche einzeln zerlegen. Sie sind am Nutzungslimit abgebrochen, bevor sie ihr Ergebnis abliefern konnten. Zwei fertige Befundlisten (Wissensdatenbank, Seiten-Templates) und die Skript-Ausgaben der übrigen sieben ließen sich aus den Arbeitsordnern bergen und sind hier eingearbeitet. Die geplante zweite Runde, in der jeder Befund unabhängig widerlegt werden sollte, hat nicht stattgefunden. Deshalb steht bei jedem Befund, wie er belegt ist.

| Kürzel | Bedeutung |
|---|---|
| R | Nachgestellt, die Skript-Ausgabe liegt vor. Frontend-Fälle liefen in einem Node-Nachbau der Seitenskripte, nicht im Browser. |
| C | Am Code gelesen, nicht ausgeführt |
| B | Nur im Betrieb prüfbar (Portal, echte Easy-Auth-Sitzung) |

Schwere steht als hoch, mittel oder niedrig. Aufwand S heißt unter einem halben Tag, M bis zwei Tage, L mehr. Nicht zeilenweise geprüft sind `dashboard.html`, `ticket-notify.js`, Barrierefreiheit und die Gestaltungsdokumente.

## Was zuerst zählt

Das System läuft, und der Rollenschutz hält. Eine Stichprobe über 20 Routen und vier Rollen im Prod-Modus ergab keine Abweichung, ein ausnutzbares XSS fand sich in den 13 Seiten-Templates nicht.

Die Schwachstellen liegen woanders. Die Wissensdatenbank verliert Lösungen auf vier Wegen, und ein gelöstes Ticket lässt sich danach in keiner Ansicht mehr korrigieren. „Meine Tickets" entscheidet über den Anzeigenamen, wem ein Ticket gehört. Tests laufen erst beim Deploy auf `main`, ein roter Test fällt also nach dem Merge auf. Und fast alles existiert drei- oder viermal, weil jedes Modul durch Kopieren des vorigen entstanden ist.

## Befunde

### A. Wissensdatenbank und Ticket-Lebenszyklus

| Nr | Befund | Beleg | N | Schwere | A |
|---|---|---|---|---|---|
| W1 | Die Lösung eines erledigten Tickets lässt sich leeren. Die Pflicht wird nur geprüft, wenn `status` im selben Request steht. Das Ticket bleibt „Erledigt", fällt aus `/wissen` und steht bis zum Sweep in keiner Ansicht. | `dev.py:2320-2324`, `2353-2358` | R | hoch | S |
| W2 | Der Detail-Dialog sendet bei jedem Speichern den Vollzustand. Ein Dialog, der seit zehn Minuten offen ist, überschreibt Lösung, Betreff, Deadline und Schritte eines Kollegen mit seinem alten Stand. | `dashboard.html:1985-2002` | R | hoch | S |
| W3 | Erledigte Tickets haben keinen Weg in der Oberfläche. Das Dashboard zeigt offene, `/archiv` nur „Nicht lösbar", der Dialog in `/wissen` ist reine Anzeige. Wieder öffnen oder die Lösung korrigieren geht nur per API. Ein Melder-Kommentar auf ein erledigtes Ticket löst trotzdem die Teams-Karte „bitte antworten" aus. | `dev.py:205-214`, `2084-2110`, `wissen.html:143-167` | R | hoch | M |
| W4 | Das Langzeitarchiv ist nur beschreibbar, nie änderbar. Nach 90 Tagen liefern `PATCH` und `DELETE` 404, `db.py` kennt für `archive.db` nur Kopieren und Lesen. Eine falsche Lösung oder ein versehentlich notiertes Kennwort lässt sich dann nur per SQLite-Eingriff entfernen. Eine Aufbewahrungsfrist gibt es nicht. | `db.py:429-471`, `dev.py:2244-2248` | R | hoch | M |
| W5 | Bricht der Sweep nach dem Kopieren ab, bleibt das Ticket live, seine Bilder sind schon gelöscht und `last_sweep` wird trotzdem gesetzt. Am Folgetag überspringt `copy_to_archive` die vorhandene ID und löscht die neuere Live-Fassung. Die Wissensdatenbank zeigt danach den alten Text. | `dev.py:382-386`, `408-416`, `db.py:441-446` | R | mittel | S |
| W6 | Das Lösungsfeld speichert erst beim Verlassen. Wer tippt und Escape drückt, verliert den Text ohne Rückfrage. Dasselbe gilt für einen ungesendeten Kommentar. | `dashboard.html:1707-1709` | R | mittel | S |
| W7 | Abgelehnte Speicherversuche des Dialogs landen nur in der Browser-Konsole. „Erledigt" deutet jede Ablehnung als fehlende Lösung. Zwei Auslöser sind nachgestellt. Ein Mitbearbeiter steht nicht mehr in der Bearbeiter-Liste, dann scheitert jedes Speichern mit 400. Oder der 51. Kommentar blockiert die Lösung im selben Request. | `dashboard.html:2012`, `1741-1748`, `dev.py:2232-2238`, `1148-1149` | R | mittel | S |
| W8 | Die Suche prüft den ganzen Suchbegriff als eine Zeichenkette. „Drucker Papierstau" findet nichts, wenn die Wörter nicht direkt hintereinander stehen. Ticketnummer, Schritte und Kommentare werden nicht durchsucht. | `dev.py:1886`, `1903-1910` | R | mittel | S |
| W9 | Jede Suche lädt alle Live- und Archiv-Tickets unter `_data_lock` und liefert volle Datensätze ohne Obergrenze. `wissen.html` fragt 200 ms nach jedem Tastendruck an. Gemessen bei 2.000 Archiv-Tickets etwa 0,3 s und 5 MB je Aufruf, bei 10.000 etwa 1,2 s und 25 MB. Ein `PATCH` wartet so lange auf den Lock. | `dev.py:1887-1891`, `1911-1927`, `wissen.html:105-109` | R | mittel | S |
| W10 | Der automatische Betreff ist der Text bis zum ersten Punkt, Ausrufe- oder Fragezeichen. Aus „Hallo! Mein Outlook startet nicht mehr." wird „Hallo", aus „z.B. beim Start…" wird „z". Der Betreff ist der Titel des Wissenseintrags. Über den Dialog lässt er sich außerdem leeren. | `dev.py:192-198`, `2214-2218` | R | mittel | S |
| W11 | Der Melder sieht unter `/meine` den Lösungstext auch bei offenen Tickets, also Entwürfe und interne Notizen. | `dev.py:2037-2045`, `meine_tickets.html:117` | R | mittel | S |
| W12 | Ein Lösungstext an einem „Nicht lösbar"-Ticket erscheint nie in der Wissensdatenbank. Nach dem Sweep zeigt ihn auch das Langzeitarchiv nicht, weil Dialog und Suche dort `loesung` nicht kennen. | `dev.py:1898-1899`, `langzeitarchiv.html:104-109`, `152-171` | R | niedrig | S |
| W13 | Ein Zeichen genügt als Lösung. Ein wiedereröffnetes Ticket wird per Karten-Button mit dem alten Text erneut veröffentlicht, ohne dass ihn jemand sieht. | `dev.py:2356-2357`, `dashboard.html:937`, `945-957` | R | niedrig | S |
| W14 | Die Regeln zu `loesung` stehen an acht Stellen in `dev.py` und in vier Templates. `api_wissen` erledigt Datenzugriff, Dedup, Auswahlregel, Suche, Feldauswahl und Sortierung in einer Funktion. Dazu gibt es drei Ticket-Suchen mit drei Regelsätzen. | `dev.py:1882-1927`, `langzeitarchiv.html:104-109`, `dashboard.html:1143-1150` | C | mittel | S |
| W15 | Die 13 Tests der Wissensdatenbank laufen alle im Dev-Modus. Ungetestet sind der Zugriffsschutz von `/wissen` und `/api/wissen`, Sortierung, Dedup, Umlaut-Faltung, die Ausschlussregeln und der Weg über den Sweep ins Archiv. Verliert `api_wissen` beim Umbau den Decorator, bleiben alle Tests grün. | `tests/test_wissen.py:1-133` | C | hoch | S |

### B. Identität und Rechte

| Nr | Befund | Beleg | N | Schwere | A |
|---|---|---|---|---|---|
| I1 | „Meine Tickets" vergleicht den Anzeigenamen. Ein Namensvetter mit anderem Konto sieht fremde Tickets samt Screenshots und kann sie kommentieren. Ein Ticket, das einmal ohne Claims-Header entstand, ist für den Melder später unsichtbar. Ein UPN wird am Ticket nicht gespeichert, deshalb kann die App den Melder auch nicht benachrichtigen. | `dev.py:2029-2032`, `2437` | R | hoch | M |
| I2 | Für dieselbe Person gibt es vier Schreibweisen. `nutzer` ist der Entra-Anzeigename, `bearbeiter` der aus dem UPN gebaute Name, Kommentar-Autor und Protokoll der rohe UPN, der Seitenkopf mal Vorname, mal voller Name. Folge ist, dass „Übernehmen" im Pop-up auf `/protokoll` und `/benutzer` mit 400 scheitert. | `dev.py:467-474`, `567-573`, `1205-1206`, `1958-1960` | R | mittel | S |
| I3 | `REQUIRE_LOGIN` mit einem Tippfehler („ture", „wahr") gilt als aus. Auf App Service hat dann jedes angemeldete Konto Adminrechte samt Backup-Download. Der Schutz greift nur, wenn das Setting ganz fehlt. | `dev.py:36-48` | R | mittel | S |
| I4 | Die App setzt kein Cookie und importiert `session` nicht. Trotzdem bricht der Start ab, wenn `SECRET_KEY` fehlt, und `SESSION_HOURS=12h` wirft beim Import. Tote Konfiguration, die die Produktion stoppen kann. | `dev.py:49`, `60-84` | R | niedrig | S |
| I5 | „Übernehmen" und „Mir zuweisen" ersetzen die Zuweisung eines Kollegen ohne Hinweis, beide bekommen eine Mail. Der Hauptbearbeiter kann zugleich Mitbearbeiter sein und zählt dann doppelt. | `dev.py:2255-2260`, `2342-2351` | R | niedrig | S |
| I6 | Jeder Melder kann im Meldeformular einen Bearbeiter wählen. Ob das gewollt ist, steht nirgends. | `mitarbeiter_ticket.html:211-216`, `dev.py:980` | C | niedrig | S |
| I7 | Es gibt kein Limit für das Anlegen. Ein Konto erzeugte im Test 300 Tickets in 16 Sekunden, jedes löst eine Teams-Karte aus. Betrifft nur Konten im eigenen Tenant. | `dev.py:1248-1284` | R | niedrig | S |

### C. Daten und Persistenz

| Nr | Befund | Beleg | N | Schwere | A |
|---|---|---|---|---|---|
| D1 | Jedes Speichern schreibt die ganze Tabelle neu (`DELETE` aller Zeilen, dann `INSERT` aller Zeilen). Das ist atomar, kostet bei 300 Tickets aber 300 Zeilen für ein geändertes Feld. An 13 Stellen in `dev.py` steht dazu dasselbe Muster aus alle laden, suchen, ändern, alle speichern. | `db.py:153-164`, `193-203`, `232-242` | R | mittel | M |
| D2 | Mehrschrittige Schreibvorgänge sind nicht atomar. `add_ticket` speichert das Ticket und danach die Bilder. Scheitert der zweite Schritt, sieht der Melder einen Fehler, das Ticket existiert aber mit toten Bildverweisen. `delete_ticket` löscht die Bilder vor dem Ticket. | `dev.py:1001-1003`, `2479-2480` | R | mittel | S |
| D3 | Zeitstempel entstehen an rund 20 Stellen als `datetime.now()` ohne Zeitzone. App Service Linux läuft ohne `TZ` in UTC, `provision.ps1` setzt keins. Der Browser liest die Werte als Ortszeit, dann stehen alle Uhrzeiten eine bis zwei Stunden zu früh. | `dev.py:972`, `deploy/provision.ps1:87-89` | B | mittel | S |
| D4 | Das Versprechen `DATABASE_URL` stimmt nicht. Alle Lesefunktionen sortieren nach `rowid`, das es nur in SQLite gibt. PostgreSQL und Azure SQL scheitern beim ersten Lesen, Archiv und Backup sind ohnehin an SQLite gebunden. | `db.py:149`, `189`, `228`, `462`, `517` | R | niedrig | S |
| D5 | `next_ticket_nr` und `set_kv` lesen und schreiben ohne eigene Sperre. Ohne `_data_lock` vergaben 1.200 parallele Aufrufe 1.050 doppelte Nummern. Heute hält der Lock in `dev.py` das zusammen, der Docstring behauptet Atomarität. | `db.py:125-138`, `362-371` | R | niedrig | S |
| D6 | Der Tagesjob läuft im ersten Request des Tages. Mit drei überfälligen Tickets dauerte dieser Request 3 Sekunden, weil die Webhooks synchron senden. Die Erinnerung wird vor dem Senden als erledigt markiert, ein Fehlversuch wird nie wiederholt. Ein gescheiterter Sweep steht nicht im Protokoll. | `dev.py:398-418`, `879-884` | R | mittel | S |
| D7 | Das Backup lädt die ganze Datenbank in den Arbeitsspeicher und entsteht nur, wenn jemand klickt. Die Anleitung zur Wiederherstellung nennt `app.db`, `archive.db` fehlt. Alle Wissenseinträge älter als 90 Tage liegen dort. | `dev.py:1999`, `DEPLOY-AZURE.md` Abschnitt 4 | R | hoch | S |
| D8 | Fehlt `DATA_DIR` auf App Service, schreibt die App in `data/` neben dem Code, also an einen Ort, den ein Deploy ersetzt. Einen Startabbruch wie bei `REQUIRE_LOGIN` gibt es nicht. | `config.py:14-21` | C | niedrig | S |
| D9 | Falsche JSON-Typen führen zu 500 statt 400 (`name: 5` im Offboarding). Im Onboarding sind Mehrfachauswahl-Antworten unbegrenzt, 300.000 Einträge wurden gespeichert. Die Feld-ID-Prüfung lässt einen Zeilenumbruch am Ende durch, nach dem Kürzen entstehen doppelte IDs. | `dev.py:1733-1735`, `1379-1382`, `1506` | R | niedrig | S |
| D10 | Das Protokoll hält 5.000 Einträge, die API liefert die neuesten 500, die Filter laufen im Browser auf diesen 500. Ältere Einträge sind nur über ein Backup lesbar. Jeder Offboarding-`PATCH` schreibt einen Eintrag, auch ohne Änderung. | `dev.py:627`, `1974`, `1793-1795` | R | niedrig | S |
| D11 | Die Form eines Tickets steht an zwei Stellen, in `add_ticket` und in `normalize_ticket`. Die Antwort auf `POST` hat vier Felder weniger als die auf `GET`. `keywords` werden einmal berechnet und veralten, wenn die Nachricht geändert wird. | `dev.py:250-272`, `970-988`, `2331-2335` | R | niedrig | S |

### D. Doppelter und toter Code im Backend

| Nr | Befund | Beleg | Aufwand |
|---|---|---|---|
| S1 | Drei fast gleiche Adaptive-Card-Bauer, auf `new-featuers-3` ein vierter. Viermal derselbe `try`-Block für `base_url`. `_assignee_mentions` und `_email_recipients` sammeln die Namen mit derselben Schleife. Ein Karten-Helfer spart etwa 90 Zeilen. | `dev.py:701-746`, `774-805`, `821-856`, `765-768`, `813-816`, `866-869`, `949-952` | S |
| S2 | `db.py` enthält dreimal dieselbe Nummernvergabe und dreimal dasselbe Paar aus Laden und Speichern, nur die Tabelle wechselt. Für die Archivseite gibt es die generische Fassung schon. Etwa 70 Zeilen. | `db.py:125-138`, `171-182`, `210-221`, `145-164`, `185-203`, `224-242` | S |
| S3 | Drei `PATCH`-Handler mit demselben Gerüst. Der JSON-Body wird neunmal von Hand geprüft. `_sweep_records` und `run_sweep` enthalten dieselbe Schleife, die beiden Backfills ebenso. | `dev.py:1477-1503`, `1755-1796`, `2193-2376`, `348-386` | M |
| S4 | Die Prüfung „angemeldet" steht achtmal inline statt in einem Decorator. Drei Rollenfunktionen wiederholen dieselben vier Zeilen, drei Bild-Endpunkte denselben Antwortblock. | `dev.py:1243`, `1254`, `1434`, `1442`, `2063`, `2071`, `2087`, `2450`, `535-559`, `1948-1952`, `2422-2426`, `2457-2461` | S |
| S5 | Toter Code. Session-Konfiguration (I4). Kaskaden-Löschung in `update_ticket`, seit Kommentare unveränderlich sind. Beide Backfills, die bei jedem Start zwei Tabellen komplett lesen und nichts mehr schreiben. Der Redirect `/gast`. `ASSIGNEE_UPNS`, wirkungslos sobald die Rollenlisten gesetzt sind. Zwei `GET`-Endpunkte ohne Aufrufer in der Oberfläche. Uploads ohne `kommentar_id`, auf die nichts verweist und die das Aufräumen überspringt. | `dev.py:2305-2318`, `275-309`, `1232-1235`, `691-692`, `1567-1570`, `1836-1839`, `2387-2407` | S |
| S6 | `dev.py` mischt 13 Themen. Die Tests greifen direkt auf Modul-Globals zu (`dev.REQUIRE_LOGIN`, `dev.ADMIN_USERS`, `dev.ASSIGNEES`, `dev._data_lock`). Das macht jedes Aufteilen heikel. Die Datei heißt wie ein Entwicklungsskript, ist aber der Produktions-Einstieg (`dev:app` in `startup.sh`). | Tabelle in Phase 4 | L |

### E. Frontend

| Nr | Befund | Beleg | N | Schwere | A |
|---|---|---|---|---|---|
| F1 | Kein Template nutzt `extends`, `include` oder `macro`. Gemessen sind 543 CSS-Regeln, 185 davon überflüssige Kopien, 34 Selektoren mit abweichendem Inhalt. `escapeHtml` existiert siebenmal lokal, obwohl `common.js` es bereitstellt. Es gibt fünf Zeitformatierer mit drei Ausgaben, sieben Dialog-Fassungen und vier Arten, Fehler anzuzeigen. `wissen.html` und `langzeitarchiv.html` sind zu 76 % gleich. | alle Templates, `static/css/aucom.css:1-21` | C | hoch | M |
| F2 | Easy Auth leitet abgelaufene Sitzungen per 302 zum Login um. Ein `fetch` bekommt dann einen CORS-Fehler, `apiFetch` reagiert aber nur auf 401. Ein Dashboard-Tab, der über Nacht offen bleibt, zeigt still den Stand von gestern. | `static/js/common.js:15-29`, `deploy/provision.ps1:127-129` | B | hoch | S |
| F3 | Fünf Seiten zeigen einen API-Fehler als leere Liste, in `/wissen` steht dann „Keine gelösten Tickets gefunden". Das Formular „Ticket erstellen" im Dashboard zeigt bei einer Ablehnung nichts und legt bei Doppelklick zwei Tickets an. Ein Melder-Kommentar geht bei gehaltener Enter-Taste mehrfach raus. | `wissen.html:177-185`, `meine_tickets.html:120-136` | R | mittel | S |
| F4 | Offboarding speichert alle Aufgaben nach Position und überschreibt Haken und Notizen eines Kollegen. Aufgaben mit unbekanntem Bucket werden nicht gezeichnet, das Speichern bricht dann ab und der Fall erreicht nie „Erledigt". Die Notiz zum Fall wird erfasst und nirgends angezeigt. Ein Fall lässt sich weder umbenennen noch löschen. | `offboarding.html:152-157`, `178-187`, `dev.py:1779-1786` | R | mittel | S |
| F5 | Die Onboarding-Übersicht liest `vorname`, `nachname`, `startdatum` und `abteilung` fest aus den Antworten, der Editor erlaubt aber, diese IDs umzubenennen. Alte Einreichungen werden gegen das heutige Formular gezeichnet, Antworten zu entfernten Feldern verschwinden. Bedingte Felder funktionieren nur mit Einfachauswahl als Auslöser. | `onboarding.html:129`, `141`, `151-158`, `dev.py:1352-1357` | R | mittel | M |
| F6 | Jeder offene Dashboard-Tab lädt alle 5 Sekunden dreimal alle Tickets, bei 300 Tickets etwa 8,7 MB je Minute. Eine verspätete Antwort bringt einen gelöschten Schritt zurück. Die Rückfrage vor „Nicht lösbar" ist im Code vorgesehen und wird nie erreicht. | `dashboard.html:1405-1410`, `2087` | R | niedrig | S |
| F7 | Grenzwerte des Servers stehen als Zahlen in acht Templates, darunter 14 `maxlength`-Attribute. Wer `MAX_LOESUNG_LEN` erhöht, bekommt im Dialog weiter 2.000 Zeichen. | `dashboard.html:921-925`, `1708`, `1895-1896` | C | niedrig | S |
| F8 | Dieselben Dinge heißen je Seite anders (Melder und Nutzer, Nachricht und Anliegen, „In Arbeit" und „In Bearbeitung"). Das graue Badge bedeutet bei Tickets „Nicht lösbar", bei On- und Offboarding „Erledigt". | `dashboard.html:433-436`, `onboarding.html:40-42` | C | niedrig | M |
| F9 | Das Pop-up für neue Tickets ist in drei von zehn Team-Seiten eingebunden, der Dateikopf nennt alle. | `static/js/ticket-notify.js:2-4` | R | niedrig | S |

### F. Betrieb, Tests und Repo

| Nr | Befund | Beleg | N | Schwere | A |
|---|---|---|---|---|---|
| B1 | Tests laufen nur im Deploy-Job bei Push auf `main`. Für Pull Requests und andere Branches gibt es keine Prüfung. | `.github/workflows/deploy-azure.yml:13-16`, `39-42` | C | hoch | S |
| B2 | Neun Seiten werden in keinem Test gerendert, ein Fehler im Template fällt erst in Produktion auf. Am wenigsten abgedeckt ist die Dialog-Logik (`validate_detail_fields`, `update_ticket`, `reconcile_steps`, `reconcile_ruecksprache`). Das gesamte JavaScript ist ungetestet. | Routenliste und Messung aus dem Audit | R | mittel | M |
| B3 | `new-featuers-3` enthält die Bearbeiter-Zuweisung für On- und Offboarding und wartet seit 27.07.2026. Jede Überarbeitung auf `main` vergrößert den Abstand. Daneben liegen drei veraltete Branches, und die Tags v0.5.1 bis v1.0.0 fehlen. | `git branch -a -vv` | C | mittel | S |
| B4 | Die Doku weicht ab. `CLAUDE.md` verlinkt `TODO.md`, `HANDOVER.md` und `CHANGELOG.md`, die es auf `main` nicht gibt, und verlangt einen Changelog-Eintrag im Release-Commit, der auf einem Code-Branch nicht möglich ist. `DEPLOY-AZURE.md` beschreibt ein Publish-Profil, der Workflow nutzt OIDC. `README.md:47` beschreibt das Archiv im Stand vor v1.4.0. | genannte Dateien | C | mittel | S |
| B5 | Abhängigkeiten sind auf alte Stände festgenagelt (Flask 3.0.0, SQLAlchemy 2.0.36), lokal läuft Python 3.14, in CI und Produktion 3.12. Der Deploy liefert Tests und Doku mit aus. Nach dem Deploy prüft nichts, ob die App antwortet. | `requirements.txt:1-3`, `deploy-azure.yml:50-54` | C | niedrig | S |

## Wissensdatenbank

### Ist-Stand

Wissen entsteht nur als Freitext `loesung` am Ticket, höchstens 2.000 Zeichen. Ein Eintrag ist ein Ticket mit Status „Erledigt" und nicht leerer Lösung. Nach 90 Tagen wandert das Ticket samt Bildern nach `archive.db`. `GET /api/wissen` liest Live- und Archivbestand, entfernt Doppelte (Live gewinnt), faltet Groß- und Kleinschreibung sowie Umlaute und sortiert nach Lösungsdatum. Zugriff hat nur das Team.

Der Lesepfad funktioniert und übersteht den Sweep. Es fehlen vier Dinge. Die Regel „Erledigt hat eine Lösung" gilt nicht durchgehend (W1, W2). Einträge lassen sich nicht pflegen (W3, W4). Es gibt kein eigenes Lesemodell (W14). Und nichts begrenzt die Antwort (W9).

### Was der Umbau nicht brechen darf

| Bereich | Bestandteile |
|---|---|
| Routen | `GET /wissen`, `GET /api/wissen?q=`, `PATCH /api/tickets/<id>` mit `loesung` und `status`, `GET /api/bilder/<id>`, `GET /api/archiv/bilder/<id>`, `GET /api/meine/tickets` |
| `dev.py` | `api_wissen`, `_fold`, `normalize_ticket`, `validate_detail_fields`, `update_ticket`, `run_sweep`, `delete_ticket`, `team_required`, `_project_ticket_for_reporter`, `MAX_LOESUNG_LEN`, `ARCHIVE_STATUS` |
| `db.py` | `get_tickets`, `save_tickets`, `copy_to_archive`, `get_archive_tickets`, `get_attachment`, `get_archive_attachment` |
| Verhalten | Leeres `q` liefert alles. Live steht vor Archiv. Sortierung nach `geloest_am`, ersatzweise `datum`, absteigend. „Erledigt" ohne Lösung ergibt 400. Archivtreffer laden Bilder über `/api/archiv/bilder`. |
| Tests | `tests/test_wissen.py`, `tests/test_archive.py`, `tests/test_status_workflow.py:100-106`, `tests/test_images.py:150-156` |

### Zielbild für den Ausbau

Entschieden am 12.11.2026. Die Wissensdatenbank bleibt eine Funktion der App, ihre Inhalte kommen weiter aus gelösten Tickets. Sie soll die Suche nach Lösungen leichter machen. Einzelne Stichwörter finden alle passenden Einträge, und die App schlägt von sich aus inhaltlich passende Einträge vor. Artikel als Dateien im Repo sind nicht verlangt und kommen nicht.

Daraus folgen zwei Bausteine für Phase 3, beide ohne externen Dienst.

Die Stichwortsuche zerlegt die Eingabe in Wörter und prüft jedes einzeln gegen Betreff, Nachricht, Lösung, Schritte, Kommentare und Ticketnummer. Jeder Eintrag mit mindestens einem Treffer erscheint. Oben steht, wer die meisten Wörter trifft, ein Treffer in Betreff oder Lösung zählt doppelt, bei Gleichstand gewinnt das neuere Lösungsdatum.

Die Vorschläge nutzen dieselbe Funktion. Der Ticket-Dialog im Dashboard zeigt zu einem offenen Ticket bis zu drei ähnliche gelöste Tickets, berechnet aus dessen Betreff und Nachricht. Eine kurze Liste von Füllwörtern im Code (der, die, bitte, nicht) hält die Treffer sinnvoll.

Die Vorarbeit bleibt dieselbe wie bisher beschrieben, also die fehlenden Tests, die durchgehende Regel, ein Lesemodell aus zwei Funktionen (`wissen_entries` und `wissen_search`) und ein Pflegepfad.

## Plan

Jede Phase ist ein eigener Branch mit eigenem Pull Request. Fehler bekommen zuerst einen Test, der sie zeigt, dann die Korrektur. Zusammen sind das rund 13 bis 18 Arbeitstage.

### Phase 0, aufräumen vor dem Umbau (ein halber Tag)

| Schritt | Befund | Prüfung |
|---|---|---|
| `new-featuers-3` von Hand testen und nach `main` bringen | B3 | `main` enthält die fünf Commits, alle Tests grün |
| Zweiten Workflow anlegen, der `pytest` bei jedem Pull Request und Push ausführt | B1 | Ein Pull Request mit absichtlich rotem Test wird als fehlgeschlagen angezeigt |
| Alte Branches löschen. Fehlende Tags werden nicht nachgezogen | B3 | `git branch -a` zeigt `main`, `Ready-to-publish`, `roadmap` und einen Arbeits-Branch |
| Im Portal nachsehen (Jonathan), ob `TZ` gesetzt ist, ob es Plattform-Backups gibt und wie sich eine abgelaufene Sitzung verhält | D3, D7, F2 | Drei Antworten liegen schriftlich vor |

### Phase 1, Sicherheitsnetz (ein bis zwei Tage)

| Schritt | Befund | Prüfung |
|---|---|---|
| Ein parametrisierter Test rendert jede Seite, einmal im Dev-Modus und einmal im Prod-Modus je Rolle | B2 | Ein absichtlicher Tippfehler in einem Template lässt den Test scheitern |
| Vertragstests für die Wissensdatenbank (Zugriff, Sortierung, Dedup, Faltung, Ausschlussregeln, Weg über den Sweep) | W15 | Ohne `team_required` an `api_wissen` scheitert mindestens ein Test |
| Tests für Schritte, Rücksprache und die Feldprüfung des Dialogs | B2 | Die vier genannten Funktionen sind vollständig abgedeckt |
| Die `prod`-Fixture nach `conftest.py` ziehen, damit nur eine Stelle weiß, wo die Schalter liegen | S6 | Kein Test außer der Fixture setzt `dev.REQUIRE_LOGIN` |

### Phase 2, Fehler, die Wissen oder Daten kosten (zwei bis drei Tage)

| Schritt | Befund | Prüfung |
|---|---|---|
| Lösungspflicht am Endzustand prüfen | W1 | `PATCH {"loesung": ""}` auf ein erledigtes Ticket ergibt 400 |
| Dialog sendet nur Felder, die vom letzten Serverstand abweichen | W2 | Nachgestellter alter Dialog lässt fremde Lösung und Schritte stehen |
| Fehlermeldung des Servers im Dialog anzeigen, „Lösung fehlt" nur bei leerer Lösung, Rückfrage beim Schließen mit ungespeichertem Text | W6, W7 | Checkliste von Hand im Browser, drei Fälle |
| Sweep in der Reihenfolge kopieren, speichern, Bilder löschen. Archivzeile ersetzen statt überspringen. `last_sweep` nur nach Erfolg setzen | W5 | Test mit simuliertem Fehler in `save_tickets`, am Folgetag steht die korrigierte Lösung im Archiv |
| Ticket und Bilder in einer Transaktion schreiben und löschen | D2 | Test mit simuliertem Fehler hinterlässt weder Ticket noch Bildzeile |
| UPN des Melders am Ticket speichern und darüber vergleichen, Anzeigename nur noch für Altbestand | I1 | Namensvetter sieht das Ticket nicht |
| Auf App Service den Start abbrechen, wenn `REQUIRE_LOGIN` keinen gültigen Wert hat oder `DATA_DIR` fehlt | I3, D8 | Test startet die App mit `REQUIRE_LOGIN=ture` und erwartet einen Abbruch |
| Session-Konfiguration aus Code, `provision.ps1` und Doku entfernen | I4 | Die App startet ohne `SECRET_KEY` |
| Erinnerung erst nach erfolgreichem Senden markieren, Webhooks im Hintergrund senden | D6 | Test mit scheiterndem Webhook, am Folgetag neuer Versuch |
| Lösung für Melder nur bei „Erledigt" ausgeben, falsche JSON-Typen mit 400 beantworten | W11, D9 | Je ein Test |
| Bearbeiter-Auswahl aus dem Meldeformular nehmen | I6 | Ein mitgesendeter Bearbeiter wird ignoriert, das Formular hat kein Auswahlfeld |

Vor dem Merge dieser Phase nach `main` muss feststehen, dass in Produktion `REQUIRE_LOGIN=true` und `DATA_DIR` gesetzt sind. Sonst startet die App nach dem Deploy nicht.

### Phase 3, Wissensdatenbank als eigenes Lesemodell mit Pflegepfad (zwei bis drei Tage)

| Schritt | Befund | Prüfung |
|---|---|---|
| `wissen_entries` und `wissen_search` als reine Funktionen, `api_wissen` ruft nur noch auf. Auswahlregel und Pflichtregel je einmal | W14 | Vertragstests aus Phase 1 bleiben grün |
| Stichwortsuche nach dem Zielbild oben, jedes Wort einzeln, dazu Ticketnummer, Schritte und Kommentare, sortiert nach Trefferzahl | W8 | „Drucker Papierstau" liefert den Eintrag mit beiden Wörtern zuerst, danach die mit einem. „#57" trifft |
| Vorschläge im Ticket-Dialog, bis zu drei ähnliche gelöste Tickets aus Betreff und Nachricht | Zielbild | Ein offenes Ticket „Drucker druckt nicht" zeigt ein gelöstes Drucker-Ticket als Vorschlag, ein Ticket ohne Verwandte zeigt keinen |
| Antwort auf 50 Treffer kürzen und die Gesamtzahl mitgeben, Archiv außerhalb des Locks lesen, veraltete Antworten im Browser verwerfen | W9 | Bei 10.000 Archiv-Tickets bleibt die Antwort unter 200 KB |
| Im Dialog von `/wissen` die Lösung bearbeiten und das Ticket wieder öffnen | W3 | Beide Aktionen von Hand geprüft, dazu je ein API-Test |
| Archivzeile ändern und löschen, nur für Admins, mit Protokolleintrag | W4 | Test korrigiert eine Lösung im Archiv und löscht einen Eintrag samt Bildern |
| Langzeitarchiv zeigt und durchsucht die Lösung | W12 | Test und Blick in den Dialog |
| Betreff aus der ersten Zeile bilden und auf 60 Zeichen kürzen, statt am ersten Satzzeichen zu schneiden. Leeren Betreff ablehnen | W10 | Die fünf Beispiele aus dem Audit ergeben lesbare Betreffs |

Stand 12.11.2026: umgesetzt im Arbeits-Branch, 422 Tests grün. Es gibt vier Abweichungen vom Plan. Die Gesamtzahl der Treffer steht im Header `X-Total-Count`, damit die Antwort eine Liste bleibt und die Vertragstests weiter gelten. Im Archiv lässt sich nur die Lösung ändern, alles andere nur löschen. Eine reine Grußzeile („Hallo zusammen,") zählt nicht als Betreff. Die Suche im Langzeitarchiv läuft im Browser und ist deshalb im Node-Nachbau geprüft statt mit pytest. Die Dialoge sind noch nicht von Hand im Browser geprüft.

### Phase 4, Backend entflechten (drei bis vier Tage)

Kein Verhalten ändert sich. Jedes Modul zieht in einem eigenen Commit um. `dev.py` bleibt der Einstieg und importiert die Module, damit `startup.sh` und App Service unberührt bleiben.

| Zeilen in `dev.py` | Thema | Ziel |
|---|---|---|
| 1-121, 623-656 | Start, Konfiguration, CSRF, Lock, Protokoll | `core.py` |
| 420-621 | Identität, Rollen, Decorators | `auth.py` |
| 671-956 | Teams und E-Mail | `notify.py` |
| 123-272, 658-669, 958-1197, 1228-1284, 2023-2482 | Tickets, Prüfung, Bilder, Meldeformular, Melder-Sicht | `tickets.py` |
| 1286-1853 | Onboarding und Offboarding | `boarding.py` |
| 1856-1952 | Archiv und Wissensdatenbank | `wissen.py` |
| 275-418, 859-890 | Backfill, Sweep, Erinnerung | `jobs.py` |
| 1200-1226, 1955-2021 | Verwaltung, Protokoll, Backup, Konfiguration | bleibt in `dev.py` |

| Schritt | Befund | Prüfung |
|---|---|---|
| `db.py` mit einer generischen Ablage je Tabelle, zeilenweisem Speichern und einer Nummernvergabe | S2, D1, D5 | Tests grün, ein `PATCH` schreibt genau eine Zeile |
| `DATABASE_URL` aus Code und Doku streichen | D4 | Suche nach `DATABASE_URL` im Repo ist leer |
| Karten-Helfer, Login-Decorator, eine Bild-Antwort, ein Namenshelfer für alle Seiten | S1, S4, I2 | Tests grün, „Übernehmen" auf `/protokoll` ergibt 200 |
| Toten Code löschen | S5 | Tests grün, beim Import läuft kein vollständiges `SELECT` mehr |
| Module nach der Tabelle oben herausziehen | S6 | Die Liste der 45 Routen ist vor und nach jedem Commit gleich |

Stand 12.11.2026: Alle fünf Schritte sind im Arbeits-Branch umgesetzt, 448 Tests grün. `dev.py` hat noch rund 130 Zeilen, je Modul gibt es einen Commit. Routen, Request-Hooks und alle Teams- und Mail-Payloads sind nach jedem Schritt mit dem Ausgangsstand verglichen und identisch. `audit` liegt in `auth.py` statt in `core.py`, weil es den angemeldeten Nutzer braucht. Die Regel „Erledigt hat eine Lösung" liegt in `tickets.py`, weil `update_ticket` und die Wissensdatenbank sie teilen. Der Name der Flask-App und damit des Loggers ist jetzt `core` statt `dev`. `_store` in `db.py` gleicht die Liste gegen die gespeicherten Zeilen ab und schreibt nur Abweichungen, die Aufrufstellen in `dev.py` bleiben deshalb unverändert. Die Teams- und Mail-Payloads sind vor und nach dem Karten-Helfer identisch (108 gebaute, 36 versendete im Vergleich). Nicht entfernt wurden `/gast` (alte Lesezeichen), `ASSIGNEE_UPNS` (löst alte Bearbeiter-Namen auf) und die beiden Lese-Endpunkte für Formular und Vorlage (getestet, harmlos). Die Tests patchen Einstellungen jetzt am besitzenden Modul (`core.REQUIRE_LOGIN`, `notify.notify_email`), andere Module sprechen diese Namen als `modul.NAME` an. Der Branch ist weiterhin nicht gepusht und nicht im Browser geprüft.

### Phase 5, Frontend zusammenführen (drei bis vier Tage)

| Schritt | Befund | Prüfung |
|---|---|---|
| `base.html` mit Kopf, Navigation, Fußzeile. Gemeinsame Regeln nach `aucom.css`, Helfer nach `common.js`. Zuerst die Paare (Wissen und Langzeitarchiv, Onboarding und Offboarding, die beiden Editoren) | F1 | Die 13 Seiten verlieren zusammen mindestens 500 Zeilen, der Seitentest aus Phase 1 bleibt grün |
| Ein Dialog auf Basis des nativen `<dialog>` | F1 | Escape und Klick auf den Hintergrund schließen auf jeder Seite |
| `apiFetch` erkennt die Umleitung zum Login, alle rohen `fetch`-Aufrufe ziehen um | F2 | In Produktion mit abgelaufener Sitzung lädt die Seite neu |
| Ein Ladehelfer, der Fehler als Fehler zeigt, dazu Schutz vor Doppelklick | F3 | Ein simulierter 500er zeigt „Laden fehlgeschlagen" |
| Offboarding speichert nur geänderte Aufgaben, zeichnet unbekannte Buckets, zeigt die Notiz | F4 | Zwei parallele Bearbeiter verlieren keine Haken |
| Onboarding speichert die Feldliste je Einreichung | F5 | Eine alte Einreichung zeigt nach einer Formularänderung alle Antworten |
| Grenzwerte und Listen kommen vom Server | F7 | Suche nach `maxlength="2000"` in den Templates ist leer |

Stand 12.11.2026: Die Schritte ohne Eingriff ins Aussehen sind im Arbeits-Branch umgesetzt (F2, F3, F4, F5, F7, dazu aus F6 die verspätete Antwort), 455 Tests grün. Offen sind das Basis-Template mit gemeinsamen CSS- und JS-Helfern und der gemeinsame Dialog. Beide ändern jede Seite sichtbar und brauchen einen Blick im Browser. Die Erkennung der abgelaufenen Anmeldung (F2) ist nur im Nachbau geprüft, in Produktion noch nicht beobachtet. Aus F5 ist nur die Feldliste je Einreichung umgesetzt. Die Übersicht liest Name, Startdatum und Abteilung weiter über feste Feld-IDs, und bedingte Felder brauchen weiter eine Einfachauswahl als Auslöser.

Stand 25.11.2026: Phase 5 ist abgeschlossen. Alle 14 Seiten erben von `templates/base.html`. Schrift und Farben liegen global in `aucom.css`, Regeln, die in allen Seiten einer Gruppe wortgleich standen, in `listen.css`, `wissen.css`, `boarding.css`, `formular.css` und `editor.css`. Die Templates sind zusammen 576 Zeilen kürzer. Alle Dialoge samt Pop-up für neue Tickets sind native `<dialog>`-Elemente mit `openDialog`, `closeDialog` und `initDialog` aus `common.js`. Geprüft mit einem Klicktest in Edge ohne Fenster gegen einen lokalen Server mit festen Testdaten. Screenshots aller Seiten und Dialoge vorher und nachher sind pixelgleich bis auf Kantenglättung an den Dialogecken. Escape und Klick auf den Hintergrund schließen jeden Dialog, ein ungesendeter Kommentar übersteht Escape und hartes Schließen durch den Browser.

### Phase 6, Betrieb (ein Tag, auch parallel möglich)

| Schritt | Befund | Prüfung |
|---|---|---|
| Tägliche Sicherung von `app.db` und `archive.db`, Wiederherstellung für beide dokumentieren und einmal durchspielen | D7 | Eine Wiederherstellung auf einem zweiten Slot oder lokal ist protokolliert |
| `TZ=Europe/Berlin` in `provision.ps1` und Doku | D3 | Ein frisches Ticket zeigt die richtige Uhrzeit |
| Doku angleichen, Changelog zurück in die Code-Branches | B4 | Jeder Link in `CLAUDE.md` und `README.md` führt zu einer Datei |
| Abhängigkeiten heben, Prüfaufruf nach dem Deploy | B5 | Der Workflow scheitert, wenn die Startseite nicht 200 liefert |
| Protokoll serverseitig filtern | D10 | Ein Eintrag hinter Position 500 ist über den Filter erreichbar |

Stand 12.11.2026: Drei von fünf Schritten sind im Arbeits-Branch umgesetzt, 462 Tests grün. Die tägliche Sicherung schreibt beide Datenbanken nach `DATA_DIR/backups` und behält sieben Tage, die Wiederherstellung läuft als Test in einem eigenen Prozess durch. Der Ordner liegt auf demselben Speicher wie die Datenbanken, eine Kopie außerhalb von Azure entsteht weiter nur über den Download in der Verwaltung. `provision.ps1` setzt `TZ=Europe/Berlin`, bei der bestehenden App muss das Setting im Portal nachgetragen werden. Das Protokoll filtert auf dem Server.

Die Doku-Angleichung ist nach Freigabe erledigt: `TODO.md` und `HANDOVER.md` liegen nur noch auf `roadmap`, der Changelog bleibt beim Code, ein Test prüft die Links in den Markdown-Dateien. Offen ist ein Schritt. Der Prüfaufruf nach dem Deploy sieht hinter Easy Auth nur die Umleitung zum Login, nicht die App. Er braucht einen Pfad, den Easy Auth ohne Anmeldung durchlässt, und damit eine Änderung in Azure. Das Heben der Abhängigkeiten gehört in einen eigenen kleinen Pull Request nach dem Merge dieses Branches.

## Entscheidungen vom 12.11.2026

1. Die Wissensdatenbank wird als Funktion ausgebaut, mit Stichwortsuche und Vorschlägen (siehe Zielbild). Artikel als Dateien im Repo kommen nicht.
2. `new-featuers-3` geht zuerst nach `main`. Der Arbeits-Branch `technische-ueberarbeitung` setzt darauf auf.
3. Admins dürfen Archiveinträge korrigieren und löschen. Eine Aufbewahrungsfrist ist nicht nötig.
4. Der Changelog kommt zurück in die Code-Branches. `TODO.md` und `HANDOVER.md` bleiben auf `roadmap` und werden nach jeder Sitzung aktualisiert.
5. `DATABASE_URL` wird gestrichen.
6. Phase 0 und 1 starten sofort.
7. Versionsnummern steigen künftig deutlich langsamer, überwiegend in der Patch-Stelle. Alte Tags werden nicht nachgezogen.
8. Der Melder sieht die Lösung erst bei „Erledigt" (W11).
9. Die Bearbeiter-Auswahl im Meldeformular entfällt, zuweisen kann nur das Team (I6).

## Was ich nicht vorschlage

Ein Framework oder ein Build-Schritt fürs Frontend ist bei 14 Seiten zu viel. Ein Basis-Template und zwei statische Dateien lösen das Problem.

PostgreSQL oder eine andere verwaltete Datenbank braucht es nicht. Die Risiken oben liegen in der Logik und nicht in SQLite.

Eine Volltextsuche mit FTS5 lohnt noch nicht. Ein einfaches `LIKE` über 10.000 Zeilen brauchte in der Messung 24 ms.

Blueprints, ein ORM-Modell oder ein Cache bringen neue Begriffe, aber keinen der Befunde zum Verschwinden.

`dev.py` wird nicht umbenannt. Der Name ist unglücklich, die Umbenennung würde aber den Startbefehl in Azure berühren und nichts reparieren.

Die Begriffe und Statusfarben (F8), die Qualitätsschwelle für Lösungen (W13) und die Frage, ob „Nicht lösbar" mit Text in die Wissensdatenbank gehört (W12), sind Inhalt und gehören in die nächste Runde.
