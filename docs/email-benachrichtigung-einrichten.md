# E-Mail-Benachrichtigung einrichten

Die App kann bei bestimmten Ereignissen eine E-Mail auslösen. Der Versand
läuft über einen Power-Automate-Flow, die App selbst hat keine Zugangsdaten
für ein Postfach. Die Funktion ist optional. Solange das App-Setting
`EMAIL_WEBHOOK_URL` fehlt, ist sie aus und alles andere läuft unverändert.

Diese Anleitung enthält alles, was zum Einrichten nötig ist, auch für eine
Claude-Instanz, die das im Auftrag erledigt. Der Auftrag dafür steht am Ende.

Stand: 12.11.2026, App-Version 1.4.1 mit der technischen Überarbeitung
(Pull Request #18).

## Was die Funktion tut

| Anlass (`anlass`) | Auslöser in der App | Empfänger | Betreff der Mail |
|---|---|---|---|
| `zuweisung` | Ein Ticket bekommt einen Bearbeiter oder einen weiteren Mitbearbeiter | Bearbeiter und Mitbearbeiter, dazu der Team-Verteiler | `[Support #7] Ticket zugewiesen: Drucker offline` |
| `erledigt` | Ein Ticket wechselt auf „Erledigt" | wie oben | `[Support #7] Ticket erledigt: Drucker offline` |
| `melder_kommentar` | Der Melder schreibt unter „Meine Tickets" einen Kommentar | wie oben | `[Support #7] Neue Rückmeldung vom Melder: Drucker offline` |
| `antwort` | Die IT schreibt einen Kommentar mit Haken „für Melder sichtbar" | nur das Konto des Melders | `[Support #7] Neue Antwort der IT: Drucker offline` |
| `melder_zuweisung` | Ein Ticket bekommt einen (neuen) Haupt-Bearbeiter | nur das Konto des Melders | `[Support #7] Ihr Ticket wird bearbeitet: Drucker offline` |
| `melder_erledigt` | Ein Ticket wechselt auf „Erledigt" | nur das Konto des Melders | `[Support #7] Ihr Ticket ist erledigt: Drucker offline` |
| `zuweisung` | Ein Onboarding oder Offboarding bekommt einen Bearbeiter | der Bearbeiter, dazu der Team-Verteiler | `[Onboarding #3] Zugewiesen: Max Muster` |

Der Link in der Mail führt bei `antwort`, `melder_zuweisung` und
`melder_erledigt` auf „Meine Tickets", bei On- und
Offboarding auf deren Übersicht, sonst auf das Dashboard.

Drei Dinge sind gut zu wissen:

- Die Adresse eines Bearbeiters ist sein Anmeldekonto (UPN). Die App leitet
  sie aus `ADMIN_USERS` und `TEAM_USERS` ab. Postfach und UPN müssen also
  übereinstimmen. Für Namen, die nicht aus diesen Listen stammen (ältere
  Zuweisungen), gilt zusätzlich das App-Setting `ASSIGNEE_UPNS` im Format
  `Name=upn;Name2=upn2`.
- Der Team-Verteiler ist das App-Setting `SUPPORT_TEAM_EMAIL`. Ist es gesetzt,
  bekommt diese Adresse jede Mail außer `antwort`.
- Eine Mail an den Melder gibt es nur für Tickets, die über das
  Meldeformular entstanden sind, seit die App das Konto des Melders
  speichert (ab 12.11.2026). Tickets, die das Team für jemanden angelegt hat,
  lösen keine aus.

Hat ein Ticket keinen Bearbeiter und ist kein Team-Verteiler gesetzt, geht
keine Mail raus. Die Teams-Karten sind von alldem unabhängig.

## Vertrag zwischen App und Flow

Die App sendet je Ereignis einen HTTP-POST an die URL aus `EMAIL_WEBHOOK_URL`.

- Inhalt ist JSON in UTF-8, Kopfzeile `Content-Type: application/json`.
- Die App sendet kein Token und keine weitere Kopfzeile. Die URL selbst ist
  der Schlüssel.
- Ein Versuch, Zeitlimit 5 Sekunden, im Hintergrund. Die Antwort des Flows
  wird nicht ausgewertet. Ein Fehlschlag steht nur im App-Log und stört den
  Vorgang in der App nicht.

Felder:

| Feld | Typ | Inhalt |
|---|---|---|
| `empfaenger` | Liste von Texten | E-Mail-Adressen, mindestens eine |
| `betreff` | Text | fertiger Betreff der Mail |
| `anlass` | Text | `zuweisung`, `erledigt`, `melder_kommentar`, `antwort`, `melder_zuweisung` oder `melder_erledigt` |
| `ticket.nr` | Zahl oder `null` | laufende Nummer |
| `ticket.betreff` | Text | Betreff des Tickets |
| `ticket.melder` | Text | Anzeigename des Melders |
| `ticket.status` | Text | zum Beispiel `Offen`, `In Arbeit`, `Erledigt` |
| `ticket.bearbeiter` | Text | Name des Bearbeiters, kann leer sein |
| `ticket.mitbearbeiter` | Liste von Texten | weitere Bearbeiter, kann leer sein |
| `ticket.link` | Text | Adresse der passenden Seite in der App |
| `ticket.loesung` | Text | nur bei `melder_erledigt`: Lösungstext des Tickets. Bei Tickets der Art „Aufgabe" kann er leer sein. |

Kommentartext und Bilder stehen nicht im Payload, die Lösung nur bei
`melder_erledigt`. Wer die Mail
bekommt, liest den Inhalt in der App.

Beispiel `zuweisung`:

```json
{
  "empfaenger": ["bearbeiter@example.com", "support@example.com"],
  "betreff": "[Support #7] Ticket zugewiesen: Drucker offline",
  "anlass": "zuweisung",
  "ticket": {
    "nr": 7,
    "betreff": "Drucker offline",
    "melder": "Max Muster",
    "status": "In Arbeit",
    "bearbeiter": "Erika Beispiel",
    "mitbearbeiter": [],
    "link": "https://aucom-it-tickets.azurewebsites.net/dashboard"
  }
}
```

Beispiel `antwort` (geht an den Melder):

```json
{
  "empfaenger": ["melder@example.com"],
  "betreff": "[Support #7] Neue Antwort der IT: Drucker offline",
  "anlass": "antwort",
  "ticket": {
    "nr": 7,
    "betreff": "Drucker offline",
    "melder": "Max Muster",
    "status": "In Arbeit",
    "bearbeiter": "Erika Beispiel",
    "mitbearbeiter": [],
    "link": "https://aucom-it-tickets.azurewebsites.net/meine"
  }
}
```

Schema für den Trigger des Flows:

```json
{
  "type": "object",
  "properties": {
    "empfaenger": { "type": "array", "items": { "type": "string" } },
    "betreff": { "type": "string" },
    "anlass": { "type": "string" },
    "ticket": {
      "type": "object",
      "properties": {
        "nr": { "type": ["integer", "null"] },
        "betreff": { "type": "string" },
        "melder": { "type": "string" },
        "status": { "type": "string" },
        "bearbeiter": { "type": "string" },
        "mitbearbeiter": { "type": "array", "items": { "type": "string" } },
        "link": { "type": "string" }
      }
    }
  }
}
```

Der Flow soll unbekannte Werte in `anlass` nicht ablehnen, sondern mit einem
allgemeinen Text versenden. Dann bricht ein später ergänzter Anlass nichts.

## Voraussetzungen

- Recht, in Power Automate einen Flow anzulegen, und ein Postfach, aus dem
  der Flow senden darf. Sinnvoll ist ein geteiltes Postfach des IT-Supports,
  damit Antworten nicht bei einer einzelnen Person landen.
- Recht, die Umgebungsvariablen des App Service zu ändern (Web App
  `aucom-it-tickets`, Resource Group `rg-aucom-it-tickets`).
- Der Trigger „Beim Empfang einer HTTP-Anforderung" braucht je nach Lizenz
  Power Automate Premium. Die Teams-Karten der App laufen schon über einen
  Workflow mit dem Trigger „Beim Empfang einer Teams-Webhookanforderung".
  Vor dem Bau im Tenant prüfen, welcher der beiden Trigger ohne Zusatzlizenz
  verfügbar ist und einen beliebigen JSON-Inhalt annimmt.
- Der Trigger muss Aufrufe ohne Anmeldung annehmen („Jeder" darf auslösen).
  Die App meldet sich nicht an.

## Schritt für Schritt

1. Mit Jonathan klären: Aus welchem Postfach wird gesendet? Soll ein
   Team-Verteiler jede Mail mitbekommen (`SUPPORT_TEAM_EMAIL`)? Gibt es schon
   einen Flow für diese App? Falls ja, diesen erweitern statt einen zweiten
   zu bauen.
2. Flow anlegen, Name zum Beispiel „IT-Support-Tickets E-Mail". Trigger wie
   oben, das Schema von oben einfügen.
3. Aktion zum Senden einer E-Mail ergänzen („E-Mail senden (V2)" oder „E-Mail
   aus einem freigegebenen Postfach senden (V2)").
   - An: `join(triggerBody()?['empfaenger'], ';')`
   - Betreff: `triggerBody()?['betreff']`
   - Text: nach `triggerBody()?['anlass']` unterscheiden, Vorschläge stehen
     im nächsten Abschnitt. Der Link ist `triggerBody()?['ticket']?['link']`.
4. Flow speichern und die URL des Triggers kopieren. Sie ist ein Geheimnis
   (siehe Regeln unten).
5. Flow allein testen, noch ohne die App. In PowerShell, die URL wird
   abgefragt und landet so nicht im Befehlsverlauf:

   ```powershell
   $url  = Read-Host "URL des Flows"
   $body = @{
       empfaenger = @("<eigene Adresse>")
       betreff    = "[Support #0] Test: E-Mail-Flow"
       anlass     = "zuweisung"
       ticket     = @{ nr = 0; betreff = "Test"; melder = "Test"; status = "Offen"
                       bearbeiter = "Test"; mitbearbeiter = @()
                       link = "https://aucom-it-tickets.azurewebsites.net/dashboard" }
   } | ConvertTo-Json -Depth 5
   Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json; charset=utf-8" `
       -Body ([Text.Encoding]::UTF8.GetBytes($body))
   ```

   Erwartet: Die Mail kommt an der eigenen Adresse an, mit Betreff und Link.
   Danach denselben Test mit `anlass = "antwort"` wiederholen.
6. App-Setting setzen. Portal: App Service `aucom-it-tickets`, Einstellungen,
   Umgebungsvariablen, neue Variable `EMAIL_WEBHOOK_URL` mit der URL als
   Wert, speichern. Die App startet danach von selbst neu. Das Portal ist
   der sichere Weg, weil die URL Sonderzeichen enthält. Per CLI geht es auch:
   `az webapp config appsettings set -g rg-aucom-it-tickets -n aucom-it-tickets --settings EMAIL_WEBHOOK_URL="<URL>"`
7. Wenn gewünscht, auf demselben Weg `SUPPORT_TEAM_EMAIL` setzen.
8. In der App prüfen, am besten mit einem Testticket:
   - Ticket sich selbst zuweisen. Erwartet: Mail „Ticket zugewiesen".
   - Über das Meldeformular ein Ticket melden, im Dashboard mit Haken „für
     Melder sichtbar" antworten. Erwartet: Mail „Neue Antwort der IT" an das
     Konto, das gemeldet hat, mit Link auf „Meine Tickets".
   - Unter „Meine Tickets" einen Kommentar schreiben. Erwartet: Mail „Neue
     Rückmeldung vom Melder" an den Bearbeiter.
9. Ergebnis im `HANDOVER.md` auf dem Branch `roadmap` eintragen: eingerichtet
   am, Absender-Postfach, Team-Verteiler ja oder nein. Die URL gehört nicht
   hinein.

## Mailtexte (Vorschlag)

Kurz halten, der Inhalt steht in der App.

- `zuweisung`: „Dir wurde ein Vorgang zugewiesen. Melder ist
  {ticket.melder}, Status {ticket.status}. Öffnen: {ticket.link}"
- `erledigt`: „Das Ticket ist erledigt. Die Lösung steht in der App:
  {ticket.link}"
- `melder_kommentar`: „{ticket.melder} hat eine Rückmeldung geschrieben und
  wartet auf Antwort. Öffnen: {ticket.link}"
- `antwort`: „Die IT hat auf Ihr Ticket geantwortet. Antwort lesen und bei
  Bedarf zurückschreiben: {ticket.link}"
- `melder_zuweisung`: „Ihr Ticket wird jetzt von {ticket.bearbeiter}
  bearbeitet. Status und Rückmeldungen: {ticket.link}"
- `melder_erledigt`: „Ihr Ticket ist erledigt. Lösung: {ticket.loesung}
  Falls das Problem weiter besteht, schreiben Sie bitte unter: {ticket.link}"
  Ist `ticket.loesung` leer (erledigte Aufgabe ohne Notiz), den Satz mit der
  Lösung weglassen.
- alles andere: „Es gibt eine Änderung an diesem Vorgang: {ticket.link}"

Die Mails an den Melder (`antwort`, `melder_zuweisung`, `melder_erledigt`)
gehen an Kolleginnen und Kollegen außerhalb der IT. Sie sollen deshalb ohne interne Begriffe auskommen und in der Sie-Form
stehen, wie die Seite „Meine Tickets".

## Fehlersuche

| Beobachtung | Ursache und Abhilfe |
|---|---|
| Es kommt gar keine Mail | `EMAIL_WEBHOOK_URL` fehlt oder ist abgeschnitten. Im Portal prüfen. |
| Zuweisung ohne Mail | Der Bearbeiter hat kein bekanntes Konto und `SUPPORT_TEAM_EMAIL` ist leer. Die App sendet dann nichts. |
| Antwort der IT ohne Mail an den Melder | Das Ticket hat kein gespeichertes Konto (vom Team angelegt oder vor dem 12.11.2026 gemeldet), oder der Kommentar war intern. |
| Flow läuft nicht an | Im App-Log steht dann „Teams-Benachrichtigung fehlgeschlagen". Die Meldung heißt so, weil Karten und Mails denselben Versandweg nutzen. Log ansehen mit `az webapp log tail -g rg-aucom-it-tickets -n aucom-it-tickets`. |
| Flow läuft an, Mail fehlt | Verlauf des Flows in Power Automate ansehen, meist Rechte am Postfach oder ein Fehler im Ausdruck für „An". |

Abschalten: das App-Setting `EMAIL_WEBHOOK_URL` löschen. Die App startet neu
und sendet keine Mails mehr.

## Regeln

- Die URL des Flows ist ein Geheimnis. Sie steht nur im App-Setting, nicht im
  Repository, nicht in einem Ticket, nicht in einem Chat-Verlauf und nicht in
  dieser Anleitung.
- Namen von Kolleginnen und Kollegen und interne Daten gehören nicht in
  Websuchen oder in Dienste außerhalb von Microsoft 365.
- Testmails nur an die eigene Adresse, bis Jonathan etwas anderes sagt.
- Änderungen in Azure, Entra, Exchange oder Power Automate erst als Plan
  zeigen und auf die Freigabe warten.

## Auftrag für eine Claude-Instanz

Ziel: Die E-Mail-Benachrichtigung der App „IT-Support-Tickets" läuft in der
Produktion, geprüft mit den drei Fällen aus Schritt 8.

Vorgehen:

1. Diese Anleitung ganz lesen, dazu den Abschnitt „E-Mail-Benachrichtigung"
   in `DEPLOY-AZURE.md`. Der Code dazu steht in `notify.py` (`notify_email`,
   `_email_payload`, `notify_boarding_assigned`).
2. Die Fragen aus Schritt 1 an Jonathan stellen und auf Antworten warten.
   Nichts annehmen, was dort offen ist.
3. Einen Plan mit den konkreten Änderungen zeigen (Flow, Postfach,
   App-Settings) und die Freigabe abwarten.
4. Schritte 2 bis 8 ausführen. Nach jedem Test sagen, was gesendet wurde und
   was angekommen ist.
5. Zum Schluss Schritt 9 erledigen und berichten: was eingerichtet ist, was
   geprüft wurde, was offen bleibt.

Fertig ist die Aufgabe, wenn alle drei Mails aus Schritt 8 angekommen sind
und im App-Log kein Fehlversand steht. Am Code der App ist dafür nichts zu
ändern. Fällt beim Einrichten auf, dass der Vertrag oben nicht zum Verhalten
der App passt, das bitte melden statt den Flow darum herumzubauen.
