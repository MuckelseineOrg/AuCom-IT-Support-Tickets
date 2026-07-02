# Teams-Benachrichtigung bei neuen Tickets — Design

Datum: 2026-07-02 · Zielversion: **v0.8.0** (gemeinsames Release mit
Umbenennung Mitarbeiter-Zugang, Screenshots, Langzeitarchiv)

## Problem

Der bestehende Hinweis auf neue Tickets (`static/js/ticket-notify.js`) ist ein
Browser-Polling: Das Popup erscheint nur, solange ein Team-Mitglied eine
App-Seite offen hat. Ist niemand im Dashboard, bleibt ein neues Ticket
unbemerkt.

## Ziel

Bei jedem neu erstellten Ticket (Team-Erfassung **und** Mitarbeiter-Zugang)
zusätzlich eine Nachricht in einen Teams-Kanal/Chat senden. Das Browser-Popup
bleibt unverändert bestehen.

## Ansatz

**Teams Workflows (Power Automate) mit Webhook-Trigger** — der offizielle
Nachfolger der abgekündigten „Incoming Webhooks"/Office-365-Connectors
(Abschaltung Ende 2025). Kein neuer Azure-Dienst, keine App-Registrierung,
in der M365-Lizenz enthalten. Der Flow wird einmalig in Teams angelegt
(Vorlage „Webhookbenachrichtigungen an einen Kanal senden" bzw. Trigger
„Wenn eine Teams-Webhookanforderung empfangen wird") und liefert eine
HTTPS-URL; die App sendet dorthin per POST eine Adaptive Card.

Verworfene Alternativen: Microsoft Graph (Chat-Nachrichten mit reinen
App-Berechtigungen nicht erlaubt), eigener Teams-Bot (proaktive 1:1-Chats
möglich, aber eigenes Projekt — überdimensioniert).

## Entwurf

### Konfiguration

- Neues Setting **`TEAMS_WEBHOOK_URL`** (App-Setting in Azure bzw.
  `config.ini` lokal). Nicht gesetzt → Feature aus, kein Versand, kein Log.
- Die URL ist ein Geheimnis (wer sie hat, kann in den Kanal posten):
  nur als App-Setting, nie ins Repo.

### Versand

- Zentral in `add_ticket()` nach erfolgreichem Speichern — deckt beide
  Erstellwege ab (Team-Erfassung und Mitarbeiter-Zugang).
- **Fire-and-forget im Hintergrund-Thread**: Timeout 5 s, eine
  Zustellung, kein Retry. Fehler werden nur geloggt
  (`app.logger.warning`) — die Ticket-Erstellung schlägt niemals wegen
  Teams fehl.
- Dev-Modus verhält sich gleich: gesetzt = senden, sonst nicht.

### Nachrichtenformat

POST mit Adaptive Card im Bot-Framework-Umschlag (das Format, das die
Workflows-Vorlage erwartet):

```json
{
  "type": "message",
  "attachments": [{
    "contentType": "application/vnd.microsoft.card.adaptive",
    "content": { "type": "AdaptiveCard", "version": "1.4", "body": [ … ] }
  }]
}
```

Karteninhalt: „Neues Support-Ticket #<nr>", Art, Betreff, Melder,
Nachricht (gekürzt auf ~300 Zeichen), Bearbeiter (falls zugewiesen) und ein
Link „Im Dashboard öffnen" (Basis-URL aus dem Request beim Erstellen
übernommen; beim Mitarbeiter-Weg ist das dieselbe Instanz). Nur Ticketdaten,
keine Geheimnisse.

### Kein Versand bei

- Statuswechseln, Kommentaren, Archivierung, Auslagerung — bewusst nur
  **neue Tickets** (Umfang der Anfrage; alles Weitere wäre Folge-Feature).

## Randfälle

- Teams/Flow nicht erreichbar oder URL ungültig (410 nach Flow-Löschung) →
  Warnung im Log, sonst keine Wirkung.
- `TEAMS_WEBHOOK_URL` nachträglich entfernt → Feature still aus.
- Sehr lange Nachrichten → Kürzung mit „…"; Betreff/Namen wie im Popup
  (reiner Text, kein Markup aus Nutzereingaben interpretieren).

## Einrichtung (einmalig, manuell in Teams)

Anleitung in `DEPLOY-AZURE.md` ergänzen: Workflow aus Vorlage im Zielkanal
anlegen, URL kopieren, als App-Setting `TEAMS_WEBHOOK_URL` setzen
(`az webapp config appsettings set …`). Doku-Quelle:
<https://learn.microsoft.com/microsoftteams/platform/webhooks-and-connectors/how-to/add-incoming-webhook>

## Tests

- `add_ticket()` stößt den Versand an, wenn `TEAMS_WEBHOOK_URL` gesetzt ist
  (HTTP gemockt), und sendet nichts, wenn nicht.
- Payload enthält Nr., Betreff, Melder und gekürzte Nachricht; Kürzung
  greift.
- Versandfehler (Timeout/5xx) lässt die Ticket-Erstellung unberührt.
