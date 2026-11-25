# Deployment: Azure App Service (Linux, West Europe)

Die App ist eine reine WSGI-App (`dev:app`). App Service terminiert HTTPS am
Edge und serviert sie über gunicorn (`startup.sh`, bewusst **1 Worker**).
Davor sitzt **Easy Auth** (Entra ID): nur Konten aus dem AuCom-Tenant erreichen
die App überhaupt. Einen eigenen Passwort-Login hat die App nicht — die
Identität kommt aus dem Easy-Auth-Header, Rollen aus den App-Settings
`ADMIN_USERS`/`TEAM_USERS`; Konten ohne Rolle melden Tickets über
`/mitarbeiter` direkt über ihre Identität.

> ⚠️ **Wichtigste Einschränkung:** SQLite auf dem `/home`-Share ist nur mit
> **EINER Instanz und EINEM Worker** sicher. Die App läuft nur mit SQLite. Ein
> Scale-out braucht vorher einen Umbau der Datenhaltung in `db.py`.

## 1. Provisionieren (einmalig)

Auf einem Rechner mit Azure CLI (`az login`, AuCom-Tenant):

```powershell
.\deploy\provision.ps1 `
  -AdminUsers "jonathan.huerkamp@aucom.com, moritz.fleuter@aucom.com, tobias.steltig@aucom.com" `
  -TeamUsers "alex.neemann@aucom.com"
```

Das Skript ist idempotent und legt an bzw. konfiguriert:
Resource Group `rg-aucom-it-tickets`, Linux-Plan **B1** (Always On),
Web App `aucom-it-tickets` (Python 3.12, Startup `startup.sh`, HTTPS Only,
FTP aus), App Settings (`REQUIRE_LOGIN=true`, `DATA_DIR=/home/data`,
`TZ=Europe/Berlin`, `SCM_DO_BUILD_DURING_DEPLOYMENT=true`,
`ADMIN_USERS`/`TEAM_USERS` wenn
angegeben), Entra-App-Registrierung "AuCom IT-Support-Tickets" (Single Tenant)
und Easy Auth mit "Require authentication". Andere Namen: Parameter des Skripts.

**Hinweis:** Der Easy-Auth-Client-Secret ist 2 Jahre gültig. Vor Ablauf das
Skript erneut ausführen — es rotiert das Secret und setzt es sofort neu.

**Zeitzone:** Die App vergibt alle Zeitstempel in der Ortszeit des Servers.
App Service Linux läuft ohne `TZ` in UTC, der Browser liest die Werte aber
als Ortszeit. Ohne `TZ=Europe/Berlin` stehen alle Uhrzeiten eine bis zwei
Stunden zu früh. Bei einer bestehenden App das Setting im Portal nachtragen.
Zeitstempel, die vorher entstanden sind, bleiben in UTC stehen.

## 2. Deploy per GitHub Actions

Workflow: `.github/workflows/deploy-azure.yml` — läuft bei Push auf `main`
und per "Run workflow". Er führt erst die Tests aus und deployt dann per
Zip-Deploy; den pip-Build macht App Service (Oryx).

Einmalig das Publish-Profil als Repo-Secret hinterlegen:

```powershell
az webapp deployment list-publishing-profiles `
  -g rg-aucom-it-tickets -n aucom-it-tickets --xml
```

Ausgabe (komplettes XML) in GitHub unter *Settings → Secrets and variables →
Actions* als Secret **`AZURE_WEBAPP_PUBLISH_PROFILE`** speichern.

## 3. Erster Start

1. Prüfen, dass die App-Settings `ADMIN_USERS` (und ggf. `TEAM_USERS`) die
   richtigen UPNs enthalten — ohne Eintrag hat niemand Dashboard-/Adminrechte.
   Aktuelle Belegung: Admins = Jonathan Hürkamp, Moritz Fleuter, Tobias
   Steltig; Team (IT-Support) = Alex Neemann; alle übrigen Konten sind
   Melder.
2. `https://aucom-it-tickets.azurewebsites.net` aufrufen → Microsoft-Login
   (Entra). Jede*r im Tenant kann sofort über `/mitarbeiter` Tickets melden —
   kein Passwort mehr nötig.

## 4. Datensicherung

Es gibt zwei Datenbanken. `app.db` hält die laufenden Tickets, `archive.db`
das Langzeitarchiv mit allen Wissenseinträgen, die älter als 90 Tage sind.

Die App sichert beide einmal am Tag nach `/home/data/backups`
(`app-JJJJ-MM-TT.db`, `archive-JJJJ-MM-TT.db`) und behält die letzten sieben
Tage. Ein Fehlschlag steht im Protokoll unter „Sicherung". Der Ordner liegt
auf demselben Speicher wie die Datenbanken. Er hilft bei einer beschädigten
oder geleerten Datenbank, nicht bei einem Verlust des Speichers.

Für eine Kopie außerhalb von Azure dient weiter Verwaltung → Panel
**„Datensicherung"**. *Backup herunterladen* und *Langzeitarchiv sichern*
laden je einen konsistenten Snapshot (`GET /api/backup`, nur Admins, wird im
Protokoll vermerkt). Regelmäßig ausführen und sicher ablegen, der B1-Plan
enthält keine Plattform-Sicherung.

Wiederherstellen:

1. App stoppen.
2. Per SSH oder Kudu die gewünschte Sicherung an die Stelle der Datenbank
   kopieren, also `backups/app-JJJJ-MM-TT.db` nach `/home/data/app.db` und
   `backups/archive-JJJJ-MM-TT.db` nach `/home/data/archive.db`. Beide vom
   selben Tag nehmen, sonst fehlen Tickets oder sie liegen doppelt vor.
3. App starten.

Der Ablauf ist als Test hinterlegt
(`test_wiederherstellung_aus_der_tagessicherung` in `tests/test_backup.py`).

## 5. Anmeldung & Rollen

1. **Easy Auth (Entra ID):** Plattform-Login vor der App — inklusive `/mitarbeiter`.
   Externe ohne AuCom-Konto haben keinen Zugriff (gewollt). Die App liest die
   Identität aus `X-MS-CLIENT-PRINCIPAL-NAME` (von App Service gesetzt;
   clientseitig mitgeschickte Kopien werden am Edge entfernt).
2. **Rollen:** `ADMIN_USERS` = Verwaltung (Backup) + Dashboard;
   `TEAM_USERS` = Dashboard/Archiv/Protokoll; `DEPARTMENT_HEAD_USERS`
   (Abteilungsleiter) = dürfen Onboarding-Formulare einreichen (Team/Admin
   ohnehin); `HR_USERS` (Personalabteilung) = Offboarding-Fälle und
   Offboarding-Vorlage. Ein Konto kann in mehreren Listen stehen, die Rechte
   addieren sich. Änderungen wirken nach dem Neustart der App (App-Settings-Änderung
   startet die App automatisch neu).
3. **Alle übrigen Tenant-Konten** sehen nur die Startseite und können dort
   direkt über ihre Identität Tickets erstellen — kein Passwort.
4. **Abmelden** führt auf `/.auth/logout` (beendet die Entra-Sitzung der App).

## Teams-Benachrichtigung (optional)

Es gibt zwei getrennte Teams-Meldungen in jeweils eigenen Kanälen.

### Ticket-Benachrichtigung

Bei jedem neuen Ticket postet die App eine Karte in einen Teams-Kanal. Neue
On- und Offboardings gehen in denselben Kanal und taggen alle Konten aus
`TEAM_USERS` und `ADMIN_USERS`.
Einmalige Einrichtung:

1. In Teams zum Zielkanal → „…" → **Workflows** → Vorlage
   **„Webhookbenachrichtigungen an einen Kanal senden"** wählen, Namen
   vergeben, anlegen.
2. Die angezeigte HTTP-URL kopieren (enthält `sig=…` — geheim halten).
3. Als App-Setting setzen — Portal: App Service → *Einstellungen →
   Umgebungsvariablen* → `TEAMS_WEBHOOK_URL`, oder per CLI:
   `az webapp config appsettings set -n <app> -g <rg> --settings TEAMS_WEBHOOK_URL="<URL>"`

Ohne das Setting ist die Funktion aus. Fehler beim Versand landen nur im
App-Log; die Ticket-Erstellung ist davon nie betroffen.

Optional: `ASSIGNEE_UPNS` (App-Setting, Format `Name=upn;…`) markiert den
zugewiesenen Bearbeiter per @Mention in der Karte — ohne Eintrag nur als Text.
Ob der Ping ankommt, hängt am Power-Automate-Flow (muss die Mention-Entities
durchreichen).

### E-Mail-Benachrichtigung (optional)

Die vollständige Anleitung mit Beispiel-Payloads, Schema, Test und Fehlersuche
steht in [docs/email-benachrichtigung-einrichten.md](docs/email-benachrichtigung-einrichten.md).
Hier die Kurzfassung.

Zusätzlich zur Teams-Karte kann die App bei **Zuweisung** und beim **Erledigen**
eine E-Mail auslösen. Der Versand läuft über einen **Power-Automate-Flow** (kein
Graph/SMTP-Credential in der App):

1. Flow mit HTTP-Trigger anlegen, der ein JSON `{ empfaenger: [...], betreff,
   anlass, ticket: {...} }` empfängt und eine E-Mail an `empfaenger` sendet.
2. Die Trigger-URL als App-Setting `EMAIL_WEBHOOK_URL` setzen (Geheimnis).
3. Optional `SUPPORT_TEAM_EMAIL` setzen — diese Adresse wird bei jeder
   Benachrichtigung zusätzlich zu den zugewiesenen Bearbeitern adressiert.

Ohne `EMAIL_WEBHOOK_URL` ist die Funktion aus; der Teams-Webhook bleibt davon
unberührt.

Das Feld `anlass` hat sechs Werte. `zuweisung`, `erledigt` und
`melder_kommentar` (der Melder hat unter „Meine Tickets" geschrieben) gehen an
die Bearbeiter. `antwort` (die IT hat für den Melder sichtbar kommentiert),
`melder_zuweisung` (neuer Haupt-Bearbeiter) und `melder_erledigt` (Ticket
erledigt, mit `ticket.loesung`) gehen an das Konto des Melders, `ticket.link`
zeigt dann auf „Meine Tickets". Der
Flow muss also an beliebige Konten im Tenant senden dürfen. Der Kommentartext
steht nicht im Payload. Tickets ohne gespeichertes Melder-Konto (vom Team
erfasst oder vor der Umstellung auf Konten gemeldet) lösen keine Mail an den
Melder aus.

### Entwickler-Push-Benachrichtigung

Der Workflow [notify-push.yml](.github/workflows/notify-push.yml) postet bei
jedem Push (alle Branches inkl. `main`, ohne Tags) eine kurze Zusammenfassung
in einen **eigenen** Kanal (Autor, Branch, Commit-Messages, geänderte Dateien).
Einrichtung wie oben (Schritte 1–2), aber die URL kommt **nicht** als
App-Setting, sondern als **GitHub-Repo-Secret**:

- GitHub → *Settings → Secrets and variables → Actions → New repository
  secret* → Name `TEAMS_DEV_WEBHOOK_URL`, Wert = die Webhook-URL.

Ohne das Secret läuft der Workflow durch, sendet aber nichts (No-op).

## 6. TLS / Custom Domain (optional)

Custom Domain binden, kostenloses App Service Managed Certificate ausstellen,
"HTTPS Only" bleibt an. Danach in der Entra-App-Registrierung die Redirect-URI
`https://<domain>/.auth/login/aad/callback` ergänzen.

## 7. Betrieb

- Logs: `az webapp log tail -g rg-aucom-it-tickets -n aucom-it-tickets`
- SSH auf die Instanz: `az webapp ssh -g rg-aucom-it-tickets -n aucom-it-tickets`
- Zugriff verloren (falscher/fehlender `ADMIN_USERS`-Eintrag): App-Setting im
  Portal korrigieren — kein CLI-Werkzeug nötig.
