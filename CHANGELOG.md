# Changelog

Alle nennenswerten Änderungen dieses Projekts. Format orientiert sich an
[Keep a Changelog](https://keepachangelog.com/de/), Versionierung nach
[SemVer](https://semver.org/lang/de/). Die Versionsnummer wird beim
Installer-Build gesetzt (`build-installer.bat`), nicht hier von Hand.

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
