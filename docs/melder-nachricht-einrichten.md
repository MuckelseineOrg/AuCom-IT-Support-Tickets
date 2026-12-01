# Direktnachricht an den Melder einrichten

Die App kann dem Melder eine Direktnachricht in Teams schicken, wenn sich an
seinem Ticket etwas tut. Dafür braucht es einen zweiten Teams-Workflow neben
dem für den IT-Kanal. Er postet die Karte als Flow-Bot in den Chat mit dem
Melder. Die Funktion ist optional. Solange das App-Setting
`TEAMS_DM_WEBHOOK_URL` fehlt, ist sie aus und alles andere läuft unverändert.

Stand: 27.11.2026, nach App-Version 1.5.1. Bis dahin war an dieser Stelle
ein Versand per E-Mail vorgesehen (`EMAIL_WEBHOOK_URL`). Er war in der
Produktion nie eingerichtet und ist entfernt.

## Was die Funktion tut

| Anlass im Code | Auslöser in der App | Titel der Karte |
|---|---|---|
| `antwort` | Die IT schreibt einen Kommentar mit Haken „für Melder sichtbar" | IT-Support: Antwort zu Ihrem Ticket #7 |
| `melder_zuweisung` | Ein Ticket bekommt einen (neuen) Haupt-Bearbeiter | IT-Support: Ihr Ticket #7 wird bearbeitet |
| `melder_erledigt` | Ein Ticket wechselt auf „Erledigt" | IT-Support: Ihr Ticket #7 ist erledigt |

Absender der Nachricht ist in Teams der Bot „Workflows". So heißt die
Teams-App von Power Automate, der Name lässt sich je Flow nicht ändern.
Deshalb nennt jeder Titel den IT-Support.

Jede Karte zeigt Betreff und Status, dazu einen Satz, der den Melder ins
Ticketsystem schickt, und den Button „Meine Tickets öffnen". Bei der
Zuweisung steht der Bearbeiter dabei, bei „Erledigt" die Lösung, gekürzt auf
300 Zeichen. Der Text eines Kommentars steht nicht in der Karte, der Melder
soll ihn in der App lesen.

Der Hinweis „nicht in diesem Chat" hat einen Grund. Auf die Nachricht des
Flow-Bots kann man in Teams antworten, aber diese Antwort liest niemand.

Empfänger ist das Konto, mit dem das Ticket gemeldet wurde. Tickets, die das
Team für jemanden angelegt hat, und Tickets von vor Version 1.5.0 haben kein
gespeichertes Konto und lösen keine Nachricht aus. Bearbeiter bekommen keine
Direktnachricht, für sie gibt es die Karten im IT-Kanal.

## Vertrag zwischen App und Flow

Die App sendet je Ereignis einen HTTP-POST an die URL aus
`TEAMS_DM_WEBHOOK_URL`.

- Inhalt ist JSON in UTF-8, Kopfzeile `Content-Type: application/json`.
- Die App sendet kein Token und keine weitere Kopfzeile. Die URL selbst ist
  der Schlüssel.
- Ein Versuch, Zeitlimit 5 Sekunden, im Hintergrund. Die Antwort des Flows
  wird nicht ausgewertet. Ein Fehlschlag steht nur im App-Log und stört den
  Vorgang in der App nicht.

Felder:

| Feld | Typ | Inhalt |
|---|---|---|
| `empfaenger` | Text | Konto (UPN) des Melders, immer genau eines |
| `type` | Text | immer `message` |
| `attachments` | Liste | genau ein Eintrag, die Adaptive Card steht unter `content` |

`type` und `attachments` haben denselben Aufbau wie bei den Karten für den
IT-Kanal. Neu ist nur `empfaenger`.

Beispiel für „Erledigt":

```json
{
  "type": "message",
  "attachments": [
    {
      "contentType": "application/vnd.microsoft.card.adaptive",
      "content": {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
          { "type": "TextBlock", "weight": "Bolder", "size": "Medium",
            "text": "IT-Support: Ihr Ticket #7 ist erledigt" },
          { "type": "FactSet", "facts": [
            { "title": "Betreff", "value": "Drucker offline" },
            { "title": "Status", "value": "Erledigt" },
            { "title": "Lösung", "value": "Treiber neu installiert" } ] },
          { "type": "TextBlock", "wrap": true,
            "text": "Besteht das Problem weiter, schreiben Sie bitte im Ticketsystem unter „Meine Tickets“ einen Kommentar, nicht in diesem Chat. Das Ticket wird dann wieder geöffnet." }
        ],
        "actions": [
          { "type": "Action.OpenUrl", "title": "Meine Tickets öffnen",
            "url": "https://aucom-it-tickets.azurewebsites.net/meine" }
        ]
      }
    }
  ],
  "empfaenger": "erika.beispiel@aucom.com"
}
```

## Voraussetzungen

- Recht, in Teams oder Power Automate einen Workflow anzulegen.
- Der Trigger „Beim Empfang einer Teams-Webhookanforderung". Der Flow für den
  IT-Kanal nutzt ihn schon, eine Premium-Lizenz braucht er nicht. Er muss
  Aufrufe ohne Anmeldung annehmen („Jeder" darf auslösen), die App meldet
  sich nicht an.
- Recht, die Umgebungsvariablen des App Service zu ändern (Web App
  `aucom-it-tickets`, Resource Group `rg-aucom-it-tickets`).

Zwei Punkte sind im Tenant noch nicht geprüft. Der Test in Schritt 4 klärt
beide.

- Reicht der Trigger das zusätzliche Feld `empfaenger` an den Flow durch?
- Darf der Flow-Bot jedes Konto im Tenant anschreiben? Eine App-Richtlinie
  für „Workflows" kann das sperren.

## Schritt für Schritt

Die Namen der Aktionen und Felder können je nach Sprache und Stand von Power
Automate leicht abweichen.

1. Den Flow für den IT-Kanal kopieren („Speichern unter"), Name zum Beispiel
   „IT-Support-Tickets Direktnachricht". Das spart den Aufbau von Trigger
   und Schleife. Ein neuer Flow von Hand geht auch, dann mit dem Trigger aus
   den Voraussetzungen.
2. In der Aktion „Karte in einem Chat oder Kanal veröffentlichen" (englisch
   „Post card in a chat or channel") umstellen:
   - Veröffentlichen als: Flow-Bot
   - Veröffentlichen in: Chat mit Flow-Bot
   - Empfänger: Ausdruck `triggerBody()?['empfaenger']`
   - Adaptive Karte: bleibt in der Kopie, wie sie ist. In einem neuen Flow
     ohne Schleife ist es der Ausdruck
     `triggerBody()?['attachments']?[0]?['content']`.
3. Flow speichern und einschalten, dann die URL des Triggers kopieren. Sie
   ist ein Geheimnis (siehe Regeln unten).
4. Flow allein testen, noch ohne die App. In PowerShell, die URL wird
   abgefragt und landet so nicht im Befehlsverlauf:

   ```powershell
   $url  = Read-Host "URL des Flows"
   $card = @{
       type = "AdaptiveCard"; version = "1.4"
       '$schema' = "http://adaptivecards.io/schemas/adaptive-card.json"
       body = @(@{ type = "TextBlock"; wrap = $true; text = "Test: Direktnachricht aus dem Ticketsystem" })
       actions = @(@{ type = "Action.OpenUrl"; title = "Meine Tickets öffnen"
                      url = "https://aucom-it-tickets.azurewebsites.net/meine" })
   }
   $body = @{
       type = "message"
       empfaenger = "<eigenes Konto>"
       attachments = @(@{ contentType = "application/vnd.microsoft.card.adaptive"; content = $card })
   } | ConvertTo-Json -Depth 8
   Invoke-RestMethod -Method Post -Uri $url -ContentType "application/json; charset=utf-8" `
       -Body ([Text.Encoding]::UTF8.GetBytes($body))
   ```

   Erwartet: In Teams kommt eine Nachricht vom Bot „Workflows" im eigenen
   Chat an, mit Text und Button. Kommt nichts, den Verlauf des Flows in Power
   Automate ansehen (siehe Fehlersuche).
5. App-Setting setzen. Portal: App Service `aucom-it-tickets`, Einstellungen,
   Umgebungsvariablen, neue Variable `TEAMS_DM_WEBHOOK_URL` mit der URL als
   Wert, speichern. Die App startet danach von selbst neu. Das Portal ist
   der sichere Weg, weil die URL Sonderzeichen enthält. Per CLI geht es auch:
   `az webapp config appsettings set -g rg-aucom-it-tickets -n aucom-it-tickets --settings TEAMS_DM_WEBHOOK_URL="<URL>"`
6. In der App prüfen, mit einem Testticket über das Meldeformular unter dem
   eigenen Konto:
   - Ticket im Dashboard sich selbst zuweisen. Erwartet: „Ihr Ticket wird
     bearbeitet", mit Bearbeiter.
   - Mit Haken „für Melder sichtbar" kommentieren. Erwartet: „Neue Antwort
     der IT".
   - Mit Lösungstext auf „Erledigt" setzen. Erwartet: „Ihr Ticket ist
     erledigt", mit Lösung.
   - Der Button führt in allen drei Karten auf „Meine Tickets".
7. Ergebnis im `HANDOVER.md` auf dem Branch `roadmap` eintragen: eingerichtet
   am und unter welchem Konto der Flow läuft. Die URL gehört nicht hinein.

## Fehlersuche

| Beobachtung | Ursache und Abhilfe |
|---|---|
| Es kommt gar keine Nachricht | `TEAMS_DM_WEBHOOK_URL` fehlt oder ist abgeschnitten. Im Portal prüfen. |
| Ein einzelnes Ticket löst nichts aus | Das Ticket hat kein gespeichertes Konto (vom Team angelegt oder vor Version 1.5.0 gemeldet), oder der Kommentar war intern. |
| Flow läuft nicht an | Im App-Log steht dann „Teams-Benachrichtigung fehlgeschlagen". Log ansehen mit `az webapp log tail -g rg-aucom-it-tickets -n aucom-it-tickets`. |
| Flow läuft an, Nachricht fehlt | Verlauf des Flows in Power Automate ansehen. Ist der Empfänger leer, reicht der Trigger `empfaenger` nicht durch. Meldet die Aktion einen Fehler beim Konto, darf der Flow-Bot es nicht anschreiben. |
| Die Karte landet im IT-Kanal | Im Setting steht die URL des Kanal-Flows, oder die Kopie postet noch in den Kanal. |

Abschalten: das App-Setting `TEAMS_DM_WEBHOOK_URL` löschen. Die App startet
neu und sendet keine Direktnachrichten mehr.

## Regeln

- Die URL des Flows ist ein Geheimnis. Sie steht nur im App-Setting, nicht im
  Repository, nicht in einem Ticket, nicht in einem Chat-Verlauf und nicht in
  dieser Anleitung.
- Namen von Kolleginnen und Kollegen und interne Daten gehören nicht in
  Websuchen oder in Dienste außerhalb von Microsoft 365.
- Testnachrichten nur an das eigene Konto.
- Änderungen in Azure, Entra oder Power Automate erst als Plan zeigen und auf
  die Freigabe warten.

Der Code dazu steht in `notify.py` (`notify_reporter`, `_reporter_payload`),
die Auslöser in `tickets.py`.
