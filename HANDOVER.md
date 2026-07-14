# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-14 · Branch `main` · zuletzt: Jonathan

## Aktueller Stand

- `main` = **v1.0.0** — PR #11 („Wissensdatenbank") ist gemerged und deployt.
  Der Branch-Stapel aus dem letzten Handover (v0.9.4 → v1.0.0) ist damit
  vollständig in `main`; die Zwischen-Branches werden nicht mehr gebraucht.
- **Teams-Ticket-Benachrichtigung ist aktiv** (14.07., Setup ohne Code):
  Power-Automate-Flow („Webhookbenachrichtigungen an einen Kanal senden") im
  Teams-Kanal **Tickets** angelegt und dessen URL als App-Setting
  `TEAMS_WEBHOOK_URL` auf `aucom-it-tickets` gesetzt. Direkter Webhook-Test:
  202 Accepted, Karte kam im Kanal an; App nach Setting-Änderung neu
  gestartet und erreichbar. Neue Tickets posten ab jetzt eine Karte in den
  Kanal.

## Als Nächstes

1. **Teams-Setup vervollständigen** (Setup, kein Code):
   - `ASSIGNEE_UPNS` (Azure-App-Setting, Format `Name=upn;…`) setzen, damit
     der Bearbeiter per @Mention markiert wird; danach prüfen, ob der Ping
     am Power-Automate-Flow ankommt (Flow muss Mention-Entities durchreichen).
   - `TEAMS_DEV_WEBHOOK_URL` (GitHub-Repo-Secret) für die
     Push-Benachrichtigungen — braucht einen eigenen Workflow/Webhook in
     einem separaten Dev-Kanal.
   - URLs sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.
2. **`TEAM_USERS` prüfen**: Das App-Setting fehlt aktuell komplett (nur
   `ADMIN_USERS` ist gesetzt). Laut [DEPLOY-AZURE.md](DEPLOY-AZURE.md) sollte
   dort `alex.neemann@aucom.com` stehen — ohne Eintrag kein Dashboard-Zugriff.
3. **Release-Tags nachziehen**: Letzter Tag ist `v0.5.0`; die Tags `v0.6.0`
   … `v1.0.0` fehlen auf den jeweiligen Release-Commits.
4. **Roadmap** ([TODO.md](TODO.md), offen): **Onboarding-Forms**;
   **Itemea-Mails** ist zurückgestellt.

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
