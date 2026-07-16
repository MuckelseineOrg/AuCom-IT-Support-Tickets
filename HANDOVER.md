# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-16 · Branch `main` (Release v1.2.0) · zuletzt: Moritz

## Aktueller Stand

- `main` = **v1.2.0** (deployt): großes Funktions-Release. Enthält auch das
  zuvor nie separat nach `main` gemergte **v1.1.0** (Bearbeiter aus den
  Rollenlisten `TEAM_USERS` + `ADMIN_USERS`).
- Der bisherige Arbeitsbranch `implement+bugfix` ist damit vollständig in `main`
  aufgegangen.

Wesentliche Features dieses Release (Details siehe [CHANGELOG.md](CHANGELOG.md)):

- „Erledigt"-Hinweis bei fehlender Lösung + „Erledigt"-Button im Detail-Dialog.
- Betreff und Nachricht im Detail-Dialog nachträglich editierbar (Team).
- **Deadline** (Fälligkeitsdatum, nur Team) mit **einmaliger Teams-Erinnerung**
  über den täglichen Job (`notify_overdue` in `_daily_sweep`).
- **Mehrere Bearbeiter** je Ticket (Primär `bearbeiter` + `mitbearbeiter`);
  Teams-@Mention und Filter „nach Bearbeiter" berücksichtigen alle.
- **E-Mail-Benachrichtigung** bei Zuweisung/Erledigt (Power-Automate-Webhook).
- **Onboarding-Modul** (`/onboarding`, löst das MS-Forms ab) mit Team-Übersicht,
  Status und admin-editierbarer Feldliste. Spec:
  [docs/superpowers/specs/2026-07-16-onboarding-design.md](docs/superpowers/specs/2026-07-16-onboarding-design.md).

**Betrieb (Stand Jonathan, 14.07.):** Die **Teams-Ticket-Benachrichtigung ist
aktiv** — `TEAMS_WEBHOOK_URL` ist auf `aucom-it-tickets` gesetzt (Power-Automate-
Flow im Kanal „Tickets"). Die neue Deadline-Erinnerung nutzt **denselben**
Webhook, feuert also ohne weiteres Setup mit.

## Als Nächstes

1. **Neue App-Settings setzen** (Setup, kein Code) — sonst sind die Funktionen aus:
   - `DEPARTMENT_HEAD_USERS` (Abteilungsleiter, UPN-Liste aus Entra) → dürfen
     Onboarding einreichen und sehen den „Onboarding"-Button auf der Startseite
     (Team/Admin ohnehin). Ohne Eintrag kann außer Team/Admin niemand einreichen.
   - `EMAIL_WEBHOOK_URL` (+ `SUPPORT_TEAM_EMAIL`) → E-Mail-Benachrichtigung;
     dahinter ein Power-Automate-Flow, der die Mail versendet (Empfänger +
     Ticketdaten kommen als JSON). Details: [DEPLOY-AZURE.md](DEPLOY-AZURE.md).
   - `ASSIGNEE_UPNS` → @Mention des Bearbeiters in der Teams-Karte (prüfen, ob
     der Ping am Flow ankommt).
   - `TEAMS_DEV_WEBHOOK_URL` (GitHub-Repo-Secret) → Push-Benachrichtigungen.
2. **`TEAM_USERS` prüfen**: fehlte zuletzt (nur `ADMIN_USERS` gesetzt) — ohne
   Eintrag hat das Team keinen Dashboard-Zugriff (laut DEPLOY-AZURE
   z. B. `alex.neemann@aucom.com`).
3. **Release-Tags nachziehen**: letzter gesetzter Tag war `v0.5.0`; `v0.6.0` …
   `v1.1.0` fehlen auf ihren Release-Commits. `v1.2.0` ist mit diesem Release
   getaggt.
4. **Itemea-Mails → Tickets** — *zurückgestellt* (HTTP-Endpoint für per Power
   Automate weitergeleitete Mails; erst bei Bedarf).

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; Push/PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- Geheimnisse (Webhook-URLs, Adressen) nie einchecken — nur als App-Setting in
  Portal/GitHub.
