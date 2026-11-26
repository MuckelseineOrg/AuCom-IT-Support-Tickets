# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-11-26 · `main` = v1.5.0 (PR #19, deployt 23.11.) ·
`Ready-to-publish` enthält zusätzlich die Arbeit vom 25.11. und 26.11.
(Merge-Commits `7b7213d`, `f6ef489` und `3e16e63`, CI grün) und wartet auf
den Merge nach `main` · `work-in-progress` ist gepusht (bis `95b2978`) und
vollständig in `Ready-to-publish` enthalten · zuletzt: Moritz (mit Claude)

## Aktueller Stand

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

- **Jonathan:** Alle offenen Azure-, Entra- und Power-Automate-Aufgaben stehen
  als Auftrag für Claude in [AUFTRAG-JONATHAN.md](AUFTRAG-JONATHAN.md). Repo auf
  `roadmap` öffnen, Claude Code starten und den Auftrag abarbeiten lassen.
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
  Flow muss die beiden Werte noch kennen (Jonathan), die Doku dazu steht in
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

0. **Stand 26.11.:** Die Arbeit vom 25.11. und 26.11. (bis `95b2978`) liegt
   auf `Ready-to-publish` (`3e16e63`) und geht nach `main`, wenn Moritz es
   ansagt. Vorher
   die Version erhöhen und den Changelog-Abschnitt „Unreleased" datieren.
   Das Öffnen eines PDFs
   per Klick ist seit dem 26.11. im Browser geprüft. Jonathan: Flow um
   `melder_zuweisung` und `melder_erledigt` erweitern (AUFTRAG-JONATHAN.md).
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
2. **Jonathan, bitte im Azure-Portal nachsehen** und die Antworten hier
   eintragen:
   - `REQUIRE_LOGIN` und `DATA_DIR` sind geprüft (Moritz, 12.11.), hier ist
     nichts mehr zu tun.
   - Ist das App-Setting `TZ` gesetzt? Ohne `TZ=Europe/Berlin` zeigt die App
     alle Uhrzeiten eine bis zwei Stunden zu früh. `provision.ps1` setzt es
     jetzt, bei der bestehenden App bitte im Portal nachtragen.
   - Für einen Prüfaufruf nach dem Deploy braucht die App einen Pfad, den
     Easy Auth ohne Anmeldung durchlässt. Ohne ihn sieht der Workflow nur die
     Umleitung zum Login. Ist so ein Pfad gewollt?
   - Gibt es im B1-Plan Plattform-Backups, und wann wurde zuletzt ein Backup
     von `app.db` und `archive.db` gezogen? Alle Wissenseinträge älter als
     90 Tage liegen in `archive.db`.
   - Was passiert in einem Dashboard-Tab, wenn die Easy-Auth-Sitzung abläuft?
     Vermutung aus dem Code ist, dass die Liste still stehen bleibt.
   - Lädt ein Dashboard-Tab nach abgelaufener Sitzung jetzt von selbst neu?
     Die Erkennung ist neu und nur im Nachbau geprüft.
   - Kennt der E-Mail-Flow die neuen Werte `melder_kommentar` und `antwort`
     im Feld `anlass`, und darf er an beliebige Konten im Tenant senden? Bei
     `antwort` ist der Melder der Empfänger. Einzelheiten stehen in
     `DEPLOY-AZURE.md` auf dem Arbeits-Branch.
3. **Pull Request #18 ist gemergt und deployt** (12.11.). Als Nächstes bitte
   die App in der Produktion öffnen und prüfen, dass sie startet und die
   Tickets da sind. Zeigt sie „Application Error", fehlt `DATA_DIR` oder
   `REQUIRE_LOGIN` hat einen falschen Wert (siehe oben). Für neue Arbeit
   einen frischen Arbeits-Branch von `main` anlegen oder
   `technische-ueberarbeitung` weiterverwenden, der Branch besteht noch.
4. **Phase 5 ist abgeschlossen** (25.11., auf `work-in-progress`, siehe
   „Aktueller Stand"). Von Phase 6 fehlt nur der Prüfaufruf nach dem Deploy,
   der an Jonathans Entscheidung zum Prüfpfad hängt.
5. Seit dem Merge von #17 liegen Kopien von `TODO.md` und `HANDOVER.md` mit
   Stand 27.07. auf `main`. Sie werden mit der Doku-Angleichung (Phase 6)
   entfernt, samt Anpassung von `DOCS-AUF-ROADMAP.md` und `CLAUDE.md`.
6. Aus der Sitzung vom 27.07. übernommen, Stand unbekannt: App-Settings
   `DEPARTMENT_HEAD_USERS`, `EMAIL_WEBHOOK_URL` mit `SUPPORT_TEAM_EMAIL`,
   `ASSIGNEE_UPNS` und das Repo-Secret `TEAMS_DEV_WEBHOOK_URL` setzen.
   Prüfen, ob `TEAM_USERS` gesetzt ist, sonst hat das Team keinen
   Dashboard-Zugriff.
7. **Entscheidungen zum Melder-Dialog sind gefallen.** Mail bei „Erledigt":
   ja (25.11.). Kommentar auf ein erledigtes Ticket: öffnet es wieder
   (26.11., siehe „Aktueller Stand"). Offen ist nur der Fall „Nicht lösbar":
   Dort ändert ein Kommentar nichts, Teams-Karte und Mail gehen raus, im
   Dashboard sieht es niemand.
8. **E-Mail-Benachrichtigung: es gehen keine Mails raus (Moritz, 26.11.).**
   Geprüft am 26.11.: Lokal sendet die App mit gesetzter `EMAIL_WEBHOOK_URL`
   alle Anlässe (`zuweisung`, `melder_zuweisung`, `antwort`, `erledigt`,
   `melder_erledigt`) an einen Test-Endpunkt, ohne das Setting nichts. In
   Moritz' Postfach liegt keine einzige Mail der App. Ob das Setting in der
   Produktion gesetzt ist und der Flow existiert, ließ sich von Moritz'
   Rechner nicht prüfen (keine Azure CLI). Vermerkt ist beides nirgends.
   Erster Schritt: im Portal nach `EMAIL_WEBHOOK_URL` sehen. Fehlt es, den
   Flow nach der Anleitung unten bauen. Ist es gesetzt, den Verlauf des
   Flows in Power Automate und das App-Log ansehen (Fehler stehen dort als
   „Teams-Benachrichtigung fehlgeschlagen").
   **Bisheriger Text, Jonathan: E-Mail-Benachrichtigung einschalten.** Die App kann
   bei einer Zuweisung, bei „Erledigt", bei einem Kommentar des Melders und
   bei einer sichtbaren Antwort der IT eine Mail auslösen. Dafür braucht sie
   einen Power-Automate-Flow und dessen URL im App-Setting
   `EMAIL_WEBHOOK_URL`. Ohne das Setting ist die Funktion aus, es eilt also
   nicht. Ein guter Zugewinn ist sie trotzdem, weil Melder von einer Antwort
   erfahren, ohne in die App zu schauen.
   - Die vollständige Anleitung liegt hier auf `roadmap`:
     [docs/email-benachrichtigung-einrichten.md](docs/email-benachrichtigung-einrichten.md).
     Sie enthält die Felder und ein Schema für den Flow, Beispiele, die
     Schritte samt Test, eine Fehlersuche und am Ende einen Auftrag, den eine
     Claude-Instanz bei dir abarbeiten kann.
   - Kurzfassung: Flow mit HTTP-Trigger bauen, der `empfaenger`, `betreff`,
     `anlass` und `ticket` annimmt und eine Mail sendet. Die URL als
     `EMAIL_WEBHOOK_URL` setzen, auf Wunsch `SUPPORT_TEAM_EMAIL` für einen
     Verteiler. Die URL ist ein Geheimnis und gehört nicht ins Repo.
   - Vorab zu klären: aus welchem Postfach gesendet wird, ob es schon einen
     Flow für diese App gibt und welcher Trigger im Tenant ohne Zusatzlizenz
     verfügbar ist.
   - Nach dem Einrichten bitte hier eintragen: eingerichtet am,
     Absender-Postfach, Verteiler ja oder nein.
9. **Rolle Personalabteilung ausrollen.** Die Rolle und die Buttons der
   Startseite liegen seit dem 12.11. auf `Ready-to-publish`. Der Merge nach
   `main` folgt gesammelt, wenn Moritz ihn ansagt. Sobald
   die Rolle in `main` ist, legt Jonathan im Azure-Portal das App-Setting
   `HR_USERS` an. Es ist eine UPN-Liste, getrennt durch Komma oder Semikolon.
   Ohne das Setting hat niemand die Rolle, an den übrigen Rechten ändert sich
   nichts. Wer zugleich Abteilungsleiter ist, steht zusätzlich in
   `DEPARTMENT_HEAD_USERS`.
10. **Jonathan, bitte in Entra zuweisen: Mitarbeiter ohne Zuweisung kommen
    nicht in die App.** Am 12.11. bekam eine Mitarbeiterin bei der Anmeldung
    den Fehler `AADSTS50105`. Die Unternehmensanwendung „AuCom
    IT-Support-Tickets" verlangt eine Zuweisung, deshalb kommen nur
    zugewiesene Konten bis zur App. Das Meldeformular ist damit für alle
    anderen gesperrt. Am Code liegt es nicht.
    - Die Zuweisung bleibt eingeschaltet (Entscheidung 11). Zugang und Rechte
      sind damit zwei getrennte Schritte.
    - Schritt 1, Zugang: im Entra Admin Center unter Unternehmensanwendungen,
      „AuCom IT-Support-Tickets", Benutzer und Gruppen das Konto oder eine
      Gruppe hinzufügen. Wer zugewiesen ist und in keiner Rollenliste steht,
      kann Tickets melden und die eigenen Tickets sehen.
    - Schritt 2, Rechte: das Konto zusätzlich in die passende Liste der
      App-Settings eintragen (`ADMIN_USERS`, `TEAM_USERS`,
      `DEPARTMENT_HEAD_USERS`, `HR_USERS`). Ein Eintrag dort ohne Zuweisung
      in Entra wirkt nicht, das Konto kommt dann gar nicht bis zur App.
    - Sollen alle Mitarbeiter Tickets melden können, braucht die Anwendung
      eine Gruppe mit allen Mitarbeitern. Verschachtelte Gruppen zählen
      nicht, die Mitglieder müssen direkt in der Gruppe stehen. Bitte hier
      eintragen, welche Gruppe zugewiesen ist.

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
  `docs/email-benachrichtigung-einrichten.md`. Gepflegt wird sie im
  Code-Branch, hier wird sie gespiegelt.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- Geheimnisse (Webhook-URLs, Adressen) nie einchecken — nur als App-Setting in
  Portal/GitHub.
