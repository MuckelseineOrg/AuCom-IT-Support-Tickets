# Changelog

Alle nennenswerten Änderungen dieses Projekts. Format orientiert sich an
[Keep a Changelog](https://keepachangelog.com/de/), Versionierung nach
[SemVer](https://semver.org/lang/de/). Die Versionsnummer wird beim
Installer-Build gesetzt (`build-installer.bat`), nicht hier von Hand.

## [0.4.0] – 2026-06-18

Azure-Implementierung: Die App terminiert **kein TLS** mehr selbst. Im Betrieb
läuft sie als **Azure App Service** (oder hinter einem Reverse Proxy), der
HTTPS am Edge terminiert und einfaches HTTP an die App weiterleitet.

### Entfernt – HTTPS-Zertifikatsverwaltung
- **Gesamte Zertifikatsverwaltung entfernt:** `cert_manager.py` und
  `generate_cert.py` gelöscht, ebenso die Web-Seite „Zertifikat"
  (`templates/zertifikat.html`) samt aller `/api/zertifikat/*`-Endpunkte
  (Status/Import/Validieren/Selbstsigniert/Org-Identität/Neustart).
- **Konsole:** der Befehl `cert` / `cert renew` entfällt; die Status-Anzeige
  zeigt keine Zertifikatsinfos mehr.
- **Abhängigkeit `cryptography` entfernt** (wurde nur für die Zertifikate
  benötigt).
- Einstellungen `SSL_CERT`, `SSL_KEY` und der HTTP→HTTPS-Redirect-Port
  `HTTP_PORT` entfallen.

### Entfernt – Code-Signing des Installers
- **Code-Signing komplett entfernt:** `installer/New-SigningCert.ps1` und der
  Ordner `installer/signing/` (inkl. `AucomCodeSigning.cer`, `LIESMICH-IT.txt`)
  gelöscht; die Signier-Logik in `installer/Build-Setup.ps1`
  (`Find-SigningCert`/`Invoke-SignFile`/`Set-AuthenticodeSignature`, Parameter
  `-SignSubject`/`-NoSign`) entfernt.
- Der Installer-Build erzeugt die Setup-EXE jetzt **unsigniert**. Die
  `.gitignore`-Einträge für `*.pfx`/`PFX-PASSWORT.txt` entfallen.

### Geändert – Betrieb auf HTTP umgestellt
- Der cheroot-Server läuft jetzt **plain HTTP** (kein `BuiltinSSLAdapter`).
  `build_https_server` → `build_server`, `https_is_up` → `server_is_up`.
- **`HTTPS_PORT` → `PORT`** (Standard `8000`). Azure App Service injiziert
  `PORT` selbst; on-prem aus der `config.ini`.
- **ProxyFix** (`werkzeug`): die App vertraut den `X-Forwarded-*`-Headern, damit
  Schema/Host/`is_secure` hinter dem TLS-terminierenden Proxy stimmen – nötig
  für Secure-Session-Cookies und die CSRF-Origin-Prüfung.
- `SESSION_COOKIE_SECURE` wird **nicht mehr erzwungen**, sondern per
  `config.ini`/App-Setting gesteuert (auf Azure `true` setzen, „HTTPS Only"
  aktivieren; für direkten HTTP-On-Prem-Start `false` lassen).
- Installer (`installer_apply.py`, `SupportTickets.iss`, `bootstrap.cmd`):
  kein Zertifikatsschritt mehr, Wizard fragt einen **HTTP-Port** ab
  (`STK_HTTPS_PORT` → `STK_PORT`); URLs/Hinweise auf `http://` umgestellt.
- Dateien: `server_runtime.py`, `server.py`, `win_service.py`,
  `admin_console.py`, `dev.py`, `installer_apply.py`, `config.example.ini`,
  `requirements.txt`, `.gitignore`, `templates/einstellungen.html`,
  `templates/server_einstellungen.html`, `templates/status.html`,
  `static/js/common.js`, `installer/SupportTickets.iss`,
  `installer/New-Release.ps1`, `installer/Build-Setup.ps1`,
  `installer/hinweis.txt`, `bootstrap.cmd`, `konsole.bat`, `update.bat`,
  `README.md`.

### Migrationshinweis
- Vorhandene `config.ini`: `HTTPS_PORT` in `PORT` umbenennen (bzw. von Azure
  setzen lassen), `HTTP_PORT`/`SSL_CERT`/`SSL_KEY` entfernen. Der `certs/`-Ordner
  und die `cert_config.json` werden nicht mehr verwendet.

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
