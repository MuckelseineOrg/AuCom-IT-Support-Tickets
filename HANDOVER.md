# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · Branch `hashtags-anzeige-entfernen` · zuletzt: Moritz

## Aktueller Stand

- `main` ist auf **v0.9.3**, per PR #10 gemergt und automatisch deployt:
  Teams-Push-Benachrichtigung, Bearbeiter-@Mention, Arbeitsrichtlinie,
  Handover-Prozess.
- Aktueller Branch **`hashtags-anzeige-entfernen`** (von `main`, **noch nicht
  gepusht**): **v0.9.4** — Hashtag-Anzeige (`#`-Pills) aus Dashboard-Karten und
  Detail-Dialog entfernt; `keywords` bleiben intern (Typ-Klassifizierung + Suche).
- Tests grün: `python -m pytest`. Working Tree sauber.

## Als Nächstes

1. **Diesen Branch nach `main`** (PR) — löst Prod-Deploy aus.
2. **Teams-Benachrichtigungen aktivieren (Setup, kein Code)** — erst dann feuern
   sie:
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) → Azure-App-Setting.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) → GitHub-Repo-Secret.
   - `ASSIGNEE_UPNS` (@Mention) → Azure-App-Setting.
   - Ob der @Mention-Ping ankommt, am Power-Automate-Flow testen.
   - URLs sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.
3. **Roadmap** ([TODO.md](TODO.md), offen): MS-Login für alle, Auto-Prio,
   Itemea-Mails, Wissensdatenbank, Onboarding-Forms.

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
