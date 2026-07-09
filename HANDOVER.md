# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · Branch `new-features-v2` · zuletzt: Moritz

## Aktueller Stand

- Branch `new-features-v2`, **noch nicht gepusht** (kein Upstream). 3 neue
  lokale Commits über `main` (#9):
  - `v0.9.1` — Abschnitt „Arbeitsrichtlinie" in CLAUDE.md, TODO.md angelegt.
  - `v0.9.2` — Teams-Push-Benachrichtigung: `.github/workflows/notify-push.yml`
    + `scripts/notify_push.py` (+ Tests). Meldet bei jedem Push eine
    Zusammenfassung nach Teams.
  - Doku: DEPLOY-AZURE um beide Teams-Webhooks ergänzt.
- Tests grün: `python -m pytest` → 79 passed. Working Tree sauber.

## Als Nächstes

1. **Bearbeiter-@Mention im Teams-Ticket** — *Design abgestimmt, noch nicht
   implementiert*: neues App-Setting `ASSIGNEE_UPNS` (`Name=upn;…`),
   `_teams_payload` ([dev.py:616](dev.py)) um `msteams.entities`-Mention
   erweitern (`<at>Name</at>` + UPN aus dem Mapping), Tests in
   `tests/test_teams.py`, Doku (`config.example.ini`, README, DEPLOY-AZURE),
   Version 0.9.3. **Vorbehalt:** ob der Ping ankommt, hängt am
   Power-Automate-Flow → am echten Kanal testen, ggf. Flow anpassen.
2. **Teams-Webhooks einrichten (Setup, kein Code):**
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) als **Azure-App-Setting** — Rolle
     „Website Contributor" nötig, ggf. über Jonathan.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) als **GitHub-Repo-Secret**.
   - Die URLs sind Geheimnisse — **nicht hier ablegen**, direkt in Portal/GitHub.
3. **Roadmap:** siehe [TODO.md](TODO.md) (Hashtags, MS-Login für alle,
   Auto-Prio, Itemea-Mails, Wissensdatenbank, Onboarding-Forms).

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
