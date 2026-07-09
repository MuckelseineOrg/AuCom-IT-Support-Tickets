# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · Branch `ms-login-fuer-alle` · zuletzt: Moritz

## Aktueller Stand

- `main` ist auf **v0.9.3**, per PR #10 gemergt und automatisch deployt:
  Teams-Push-Benachrichtigung, Bearbeiter-@Mention, Arbeitsrichtlinie,
  Handover-Prozess.
- Branch **`hashtags-anzeige-entfernen`** (von `main`, **noch nicht gepusht**):
  **v0.9.4** — Hashtag-Anzeige entfernt.
- Aktueller Branch **`ms-login-fuer-alle`** (von `hashtags-anzeige-entfernen`,
  **noch nicht gepusht**): **v0.10.0** — geteiltes Mitarbeiter-Passwort
  abgeschafft; jede*r im Tenant meldet direkt über die Entra-Identität; Melder-
  Name fest aus der Identität; optionales Feld „Ansprechpartner" (Melder- und
  Team-Formular). Spec: [docs/superpowers/specs/2026-07-09-ms-login-fuer-alle-design.md](docs/superpowers/specs/2026-07-09-ms-login-fuer-alle-design.md).
- Da `ms-login-fuer-alle` **auf** `hashtags-anzeige-entfernen` aufsetzt, enthält
  es auch v0.9.4. Beim PR entweder v0.9.4 zuerst mergen oder beide zusammen.
- Tests grün: `python -m pytest` (**87**). Working Tree sauber.

## Als Nächstes

1. **Nach `main`** (PR): v0.9.4 + v0.10.0 — löst Prod-Deploy aus.
2. **Teams-Benachrichtigungen aktivieren (Setup, kein Code)** — erst dann feuern
   sie:
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) → Azure-App-Setting.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) → GitHub-Repo-Secret.
   - `ASSIGNEE_UPNS` (@Mention) → Azure-App-Setting.
   - Ob der @Mention-Ping ankommt, am Power-Automate-Flow testen.
   - URLs sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.
3. **Roadmap** ([TODO.md](TODO.md), offen): Auto-Prio, Itemea-Mails,
   Wissensdatenbank, Onboarding-Forms.

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
