# Auftrag für Jonathans Claude

Stand 25.11.2026, geschrieben von Moritz mit Claude. Diese Datei sammelt alle
offenen Aufgaben am IT-Support-Ticketsystem, die in Azure, Entra oder Power
Automate liegen. Am Code ist dafür nichts zu ändern.

## Start (für Jonathan)

1. Repository holen oder aktualisieren und auf den Branch `roadmap` wechseln:

   ```powershell
   git fetch origin
   git switch roadmap
   git pull
   ```

2. Im Repository-Ordner Claude Code starten und schreiben:
   „Lies AUFTRAG-JONATHAN.md und arbeite den Auftrag ab."
3. Claude fragt nach, bevor es etwas ändert. Du gibst frei oder korrigierst.

Für die Azure-Schritte hilft die Azure CLI (`az login` vorher). Ohne sie
führt Claude dich durch das Portal.

## Regeln für Claude

Diese Regeln gelten für den ganzen Auftrag und gehen jeder Bequemlichkeit vor.

1. Jede Änderung in Azure, Entra, Exchange oder Power Automate erst als Plan
   zeigen und auf Jonathans Freigabe warten. Lesen ist ohne Freigabe erlaubt.
2. Webhook-URLs sind Geheimnisse. Sie erscheinen nicht im Terminal, nicht im
   Chat und nicht im Repository. App-Settings deshalb nur mit Namen auflisten
   (Befehl unten), nie mit Werten.
3. Nichts löschen, kein Setting und keine Zuweisung, ohne ausdrückliches Okay.
4. Am Code nichts ändern und keine Code-Branches anfassen. Geschrieben wird
   nur auf `roadmap`, und zwar die Ergebnisse in `HANDOVER.md` und `TODO.md`.
   Vor dem Push Jonathan fragen.
5. Namen von Kolleginnen und Kollegen gehören nicht in Websuchen.
6. Testmails nur an Jonathans eigene Adresse.
7. Nichts annehmen. Ist etwas offen, Jonathan fragen und die Antwort
   abwarten.

## Wo was liegt

| Was | Wo |
|---|---|
| Web App | `aucom-it-tickets` in der Resource Group `rg-aucom-it-tickets`, Linux-Plan B1 |
| Adresse | https://aucom-it-tickets.azurewebsites.net |
| Unternehmensanwendung in Entra | „AuCom IT-Support-Tickets" |
| Produktion | Version 1.5.0, deployt am 23.11.2026 aus `main` |
| Betriebsdoku | `DEPLOY-AZURE.md` auf `main`, lesen mit `git show origin/main:DEPLOY-AZURE.md` |
| Anleitung E-Mail-Flow | `docs/email-benachrichtigung-einrichten.md` (liegt auch auf `roadmap`) |
| Code der Benachrichtigungen | `git show origin/main:notify.py` |
| Rollen und Rechte | `git show origin/main:auth.py` |
| Stand und Hintergrund | `HANDOVER.md` und `TODO.md` auf `roadmap` |

Rechte vergibt die App über App-Settings mit UPN-Listen, getrennt durch Komma
oder Semikolon. Wer in keiner Liste steht, darf Tickets melden und die
eigenen sehen. Damit jemand überhaupt bis zur App kommt, muss das Konto in
Entra der Unternehmensanwendung zugewiesen sein. Zugang und Rechte sind also
zwei getrennte Schritte.

| App-Setting | Wofür |
|---|---|
| `ADMIN_USERS` | Verwaltung und Backup |
| `TEAM_USERS` | Dashboard, Archiv, Protokoll. Fehlt es, hat das IT-Team keinen Dashboard-Zugriff. |
| `DEPARTMENT_HEAD_USERS` | Abteilungsleiter, Onboarding anlegen |
| `HR_USERS` | Personalabteilung, Offboarding samt Archiv und Vorlage |
| `ASSIGNEE_UPNS` | optional, Zuordnung Bearbeiter zu UPN für @Mentions in Teams-Karten |
| `TEAMS_WEBHOOK_URL` | Teams-Karten an den IT-Kanal (Geheimnis) |
| `EMAIL_WEBHOOK_URL` | Power-Automate-Flow für E-Mails (Geheimnis). Fehlt es, sendet die App keine Mails. |
| `SUPPORT_TEAM_EMAIL` | optional, Verteiler, der jede Mail an die Bearbeiter mitbekommt |
| `DATA_DIR` | Ablage der Datenbanken auf dem persistenten Speicher |
| `TZ` | sollte `Europe/Berlin` sein, sonst zeigt die App Uhrzeiten zu früh |

`REQUIRE_LOGIN` setzt die App auf App Service selbst, das ist geprüft.

## Aufgaben

Der Reihe nach abarbeiten. Nach jeder Aufgabe kurz berichten, was gemacht und
was geprüft wurde.

### 1. Bestandsaufnahme (nur lesen)

```powershell
az account show --query "{tenant:tenantId, user:user.name}"
az webapp show -g rg-aucom-it-tickets -n aucom-it-tickets --query "{state:state, host:defaultHostName}"
az webapp config appsettings list -g rg-aucom-it-tickets -n aucom-it-tickets --query "[].name" -o tsv
```

Die Namen mit der Tabelle oben abgleichen und Jonathan zeigen, welche
vorhanden sind und welche fehlen. Danach öffnet Jonathan die Adresse im Browser. Erwartet
sind die Startseite und unten die Version 1.5.0.

### 2. Zugang für alle Mitarbeiter (Entra)

Am 12.11. bekam eine Mitarbeiterin bei der Anmeldung `AADSTS50105`. Die
Unternehmensanwendung verlangt eine Zuweisung, und ohne die kommt niemand ins
Meldeformular. Die Zuweisungspflicht bleibt eingeschaltet, das ist
entschieden.

1. Lesen: Welche Benutzer und Gruppen sind der Anwendung zugewiesen?
   Entra Admin Center, Unternehmensanwendungen, „AuCom IT-Support-Tickets",
   Benutzer und Gruppen.
2. Jonathan fragen, welche Gruppe alle Mitarbeiter enthält. Verschachtelte
   Gruppen zählen nicht, die Konten müssen direkt Mitglied sein.
3. Plan zeigen, Freigabe abwarten, Gruppe zuweisen.
4. Prüfen: Ein Konto ohne IT-Rolle meldet sich an und sieht unter `/mitarbeiter`
   das Meldeformular.

### 3. App-Settings ergänzen

1. `TZ` auf `Europe/Berlin` setzen, falls es fehlt.
2. `HR_USERS` anlegen. Die Rolle ist seit 1.5.0 in der Produktion. Welche
   Konten hineingehören, weiß Jonathan oder Moritz. Fragen, nicht raten.
3. Prüfen, ob `TEAM_USERS` und `ADMIN_USERS` die richtigen Konten enthalten.
   Dafür darf Jonathan sich die Werte im Portal selbst ansehen, Claude
   bekommt sie nicht zu sehen.

Alle drei Punkte zusammen als einen Plan zeigen. Nach jeder Änderung startet
die App von selbst neu. Danach die Startseite noch einmal öffnen.

### 4. E-Mail-Benachrichtigung einrichten

Die vollständige Anleitung steht in `docs/email-benachrichtigung-einrichten.md`,
dort ist am Ende ein eigener Auftrag für Claude. Den genau so abarbeiten. Neu
seit dem 25.11. sind zwei Werte im Feld `anlass`, die an den Melder gehen:

- `melder_zuweisung`, wenn ein Ticket einen neuen Haupt-Bearbeiter bekommt
- `melder_erledigt`, wenn ein Ticket erledigt ist. Nur hier steht der
  Lösungstext im Feld `ticket.loesung`.

Beide sind noch nicht in der Produktion, sie liegen auf dem Arbeits-Branch
und kommen mit dem nächsten Release. Der Flow soll sie trotzdem schon kennen,
Textvorschläge stehen in der Anleitung. Getestet werden sie mit dem
PowerShell-Aufruf aus Schritt 5 der Anleitung, einmal mit
`anlass = "melder_zuweisung"` und einmal mit `anlass = "melder_erledigt"`
und einem Feld `loesung` im Ticket.

Vorher mit Jonathan klären, aus welchem Postfach gesendet wird, ob ein
Verteiler (`SUPPORT_TEAM_EMAIL`) jede Mail mitbekommt und ob es schon einen
Flow für die App gibt.

### 5. Offene Fragen beantworten

Diese Punkte sind Fragen, keine Änderungen. Antworten in `HANDOVER.md`
eintragen.

1. Gibt es Plattform-Sicherungen der Web App? Portal, App Service,
   „Sicherungen". Wann lief die letzte? Unabhängig davon können Admins auf
   der Seite „Verwaltung" der App ein Backup der Datenbank und des
   Langzeitarchivs herunterladen. Alle Wissenseinträge älter als 90 Tage
   liegen im Langzeitarchiv.
2. Soll die App einen Prüfpfad bekommen, den Easy Auth ohne Anmeldung
   durchlässt? Den bräuchte ein automatischer Test nach dem Deploy. Das ist
   eine Entscheidung für Jonathan, ja oder nein.
3. Ist das Repo-Secret `TEAMS_DEV_WEBHOOK_URL` gesetzt? Nur den Namen prüfen:
   `gh secret list`. Ohne das Secret gibt es keine Teams-Meldung bei Pushes
   auf `main`, `Ready-to-publish` und `roadmap`.
4. Optional: Ein Dashboard-Tab bleibt offen, bis die Anmeldung abläuft. Lädt
   die Seite dann von selbst neu und führt zum Login? Jonathan beobachtet das
   nebenbei.

### 6. Ergebnis eintragen

1. In `HANDOVER.md` unter „Als Nächstes" die Punkte 2, 8, 9 und 10
   aktualisieren. Hinein gehören das Datum, die zugewiesene Gruppe, das
   sendende Postfach und ob ein Verteiler gesetzt ist. Keine URLs.
2. In `TODO.md` die erledigten Kästchen abhaken. Betroffen sind „App-Setting
   `HR_USERS` im Azure-Portal anlegen", „Power-Automate-Flow um die beiden
   neuen `anlass`-Werte erweitern", „Power-Automate-Flow an die beiden neuen
   Anlässe anpassen" und „E-Mail-Benachrichtigung einschalten".
3. `python -m pytest` ist hier nicht nötig, es ändert sich kein Code.
4. Commit auf `roadmap` mit einer deutschen Nachricht, etwa
   „Docs: Azure-Aufgaben von Jonathan erledigt". Vor dem Push Jonathan fragen.

## Fertig, wenn

- jedes Konto der Mitarbeitergruppe sich anmelden und ein Ticket melden kann,
- `TZ` und `HR_USERS` gesetzt sind,
- die Testmails aller sechs `anlass`-Werte an Jonathans Adresse angekommen
  sind und eine echte Zuweisung in der Produktion eine Mail auslöst,
- die Fragen aus Aufgabe 5 in `HANDOVER.md` beantwortet sind.

Was nicht geht, bleibt offen und steht mit Grund im `HANDOVER.md`. Passt das
Verhalten der App nicht zu dieser Anleitung, bitte an Moritz melden, statt es
in Azure oder im Flow zu umgehen.
