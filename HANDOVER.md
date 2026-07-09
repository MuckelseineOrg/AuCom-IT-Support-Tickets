# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · Branch `new-features-v2` (auf `origin` gepusht) · zuletzt: Moritz

## Aktueller Stand

- Branch `new-features-v2`, **auf `origin` gepusht**, mehrere Commits über
  `main` (#9) — PR nach `main` noch offen (erst nach Rücksprache):
  - `v0.9.1` — Abschnitt „Arbeitsrichtlinie" in CLAUDE.md, TODO.md angelegt.
  - `v0.9.2` — Teams-Push-Benachrichtigung (`.github/workflows/notify-push.yml`
    + `scripts/notify_push.py`).
  - `v0.9.3` — Bearbeiter-@Mention im Teams-Ticket (`ASSIGNEE_UPNS` +
    `msteams`-Mention in `_teams_payload`).
  - Doku/Prozess: DEPLOY-AZURE um beide Webhooks, HANDOVER-Prozess eingeführt.
- Tests grün: `python -m pytest`. Working Tree sauber.

## Als Nächstes

1. **Teams-Webhooks + Mentions einrichten (Setup, kein Code):**
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) als **Azure-App-Setting** — Rolle
     „Website Contributor" nötig, ggf. über Jonathan.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) als **GitHub-Repo-Secret**.
   - `ASSIGNEE_UPNS` als **Azure-App-Setting** (`Name=upn;…`), damit der
     Bearbeiter im Ticket-Kanal angepingt wird. Ob der Ping ankommt, am
     Power-Automate-Flow testen (Mention-Entities durchreichen) — ggf. Flow
     anpassen.
   - Die URLs sind Geheimnisse — **nicht hier ablegen**, direkt in Portal/GitHub.
2. **Roadmap:** siehe [TODO.md](TODO.md) (Hashtags, MS-Login für alle,
   Auto-Prio, Itemea-Mails, Wissensdatenbank, Onboarding-Forms).

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
