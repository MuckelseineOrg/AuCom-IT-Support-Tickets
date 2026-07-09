# Design: MS-Login für alle Benutzer

**Datum:** 2026-07-09 · **Branch:** `ms-login-fuer-alle` · **Version:** 0.10.0 (Minor)

## Ziel

Das geteilte „Mitarbeiter"-Passwort abschaffen. Easy Auth (Entra) authentifiziert
in Prod bereits jeden Tenant-Nutzer — daher soll **jede authentifizierte Person
direkt Tickets anlegen** können, ohne zweites Passwort. Der Melder ist die
**feste Entra-Identität** (voller Anzeigename, nicht editierbar). Zusätzlich ein
**optionales Freitextfeld „Ansprechpartner"** als Rückfrage-Kontakt.

## Entscheidungen (abgestimmt)

- **Melder-Name:** voller Anzeigename („Moritz Fleuter"), serverseitig aus den
  Claims von `X-MS-CLIENT-PRINCIPAL` gelesen; Fallback UPN; Dev-Modus: `lokal`.
- **Melder-Feld:** read-only, serverseitig autoritativ gesetzt — ein vom Client
  geschicktes `user`-Feld wird an der Melder-Route ignoriert.
- **Ansprechpartner:** optional (darf leer bleiben); **in beiden** Anlage-Wegen
  erfassbar (Melder-Formular *und* Team-/Dashboard-Formular) „zum Nachvollziehen".
- **Anzeigenamen-Quelle:** `X-MS-CLIENT-PRINCIPAL`-Header dekodieren (kein Netz-
  werk-Call, kein `/.auth/me`).

## Änderungen

### Identität (dev.py)
- Neue Funktion `principal_display_name()`: dekodiert `X-MS-CLIENT-PRINCIPAL`
  (Base64-JSON), liest den `name`-Claim → Fallback `principal_name()` (UPN) →
  Dev-Modus `None`.
- Die Melder-Ticketanlage setzt `nutzer` autoritativ aus der Identität.

### Staff-Passwort entfernen (dev.py + db.py)
Ersatzlos raus (durch die Änderung verwaist):
- dev.py: `load_staff`, `staff_configured`, `staff_epoch`, `set_staff_password`,
  `clear_staff_password`, `staff_session_valid`, `STAFF_TITLE`, `_DUMMY_HASH`,
  der Login-Throttle (`_login_fails`, `_blocked_seconds`, `_register_fail`,
  `_prune_login_fails`, zugehörige Konstanten), die Admin-Endpoints
  `/api/mitarbeiter` (GET/POST/DELETE) und `/mitarbeiter/logout`.
- db.py: `get_staff`, `save_staff`, die Migration `_migrate_guest_key` (+ Aufruf
  in `init_db`). Der kv-Key `staff`/`guest` wird nicht mehr benutzt.
- Template `mitarbeiter_login.html` gelöscht.

### Routing & Meldeformular
- `/mitarbeiter` (GET) bleibt als URL (Bookmarks, `/gast`-Redirect), rendert aber
  **direkt** das Ticketformular — kein Passwort-Gate. Guard: authentifiziert
  (Prod) bzw. Dev-Modus; nicht mehr team-beschränkt. Kein POST-Handler mehr.
- `mitarbeiter_ticket.html`: „Ihr Name"-Eingabe → **read-only-Anzeige**
  „Angemeldet als: <Name>"; neues Feld „Ansprechpartner (optional)". Submit
  sendet kein `user` mehr, aber `ansprechpartner`.
- `/api/mitarbeiter/tickets`: erlaubt für jede Identität; `nutzer` aus Identität,
  `ansprechpartner` übernommen.

### Ticket-Daten & Anzeige
- Neues Ticketfeld `ansprechpartner` (String, ggf. leer) in `add_ticket()`.
- `_parse_ticket_input`: `ansprechpartner` optional parsen (Längenlimit
  `MAX_USER_LEN`) → wirkt für beide Endpoints.
- Anzeige: Detail-Dialog im Dashboard und Teams-Karte (`_teams_payload`, Fact
  „Ansprechpartner" nach „Melder", nur wenn gefüllt).
- Bestandstickets ohne Feld: als leer behandeln, keine Datenmigration.

### Team-/Dashboard-Formular (dashboard.html)
- Feld „Ansprechpartner (optional)" ins „Neues Ticket"-Formular; im
  `/api/tickets`-Payload mitschicken; im Detail-Dialog anzeigen.

### Admin-Seite `/benutzer`
- Passwort-Verwaltungsblock (UI in `benutzer.html` + `/api/mitarbeiter*`) raus.
  **Backup bleibt** unverändert.

### Landing (`/`)
- Passwort-Hinweis entfernt; „Ticket erstellen" führt direkt ins Formular.
  Dashboard-Kachel weiterhin nur fürs Team.

### Dev-Modus
- Keine Identität lokal → Melder-Name `lokal` (read-only), Anlage erlaubt
  (Dev = volle Rechte).

## Tests

- `test_auth.py`: Passwort-Flow-Tests entfernen
  (`test_staff_flow_with_staff_password`, `test_staff_wrong_password_rejected`,
  `test_ui_texts_say_mitarbeiter_not_gast`). Neu:
  - authentifizierter Nutzer legt Ticket **ohne** Passwort an (201),
  - `nutzer` stammt aus der Identität (Client-`user` wird ignoriert),
  - `ansprechpartner` wird gespeichert (beide Endpoints),
  - Unit-Test `principal_display_name()` aus synthetischem
    `X-MS-CLIENT-PRINCIPAL`-Header (inkl. Fallback auf UPN).
  - Modul-Docstring aktualisieren.
- `test_migration.py`: die drei guest→staff-Migrationstests entfernen;
  `test_get_set_kv_roundtrip` bleibt.

## Erfolgskriterien

- `python -m pytest` grün.
- In Prod kann jede Entra-Identität ohne Passwort ein Ticket anlegen; `nutzer`
  = Anzeigename aus der Identität; kein „Mitarbeiter-Passwort" mehr in UI/Code.
- „Ansprechpartner" optional erfassbar und in Detail-Dialog + Teams-Karte
  sichtbar.

## Nicht im Scope

- Änderungen am Rollenmodell `ADMIN_USERS`/`TEAM_USERS`.
- Speichern der Melder-E-Mail als eigenes Feld (Identität genügt; bei Bedarf
  später).
- Automatisches Löschen alter `staff`/`guest`-kv-Zeilen (harmlos, bleibt liegen).
