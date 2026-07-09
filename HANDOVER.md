# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · Branch `wissensdatenbank` · zuletzt: Moritz

## Aktueller Stand

Lokaler **Branch-Stapel** (alle von `main` abgeleitet, **noch nichts gepusht**,
Release bewusst zurückgestellt):

- `main` = **v0.9.3** (PR #10, deployt).
- `hashtags-anzeige-entfernen` (auf `main`): **v0.9.4** — Hashtag-Anzeige entfernt.
- `ms-login-fuer-alle` (auf `hashtags-…`): **v0.10.0** — Mitarbeiter-Passwort
  abgeschafft, Melder = feste Entra-Identität, Feld „Ansprechpartner".
- `auto-prio-einschaetzung` (auf `ms-login-…`): **v0.11.0** — automatische Prio:
  Fehler-Ticket mit Schwere-Stichwort → „Hoch", sonst „Mittel"; nur bei Erstellung.
- `wissensdatenbank` (auf `auto-prio-…`, **aktuell**): **v1.0.0** — Lösungstext
  (Pflicht bei „Erledigt"); Wissensdatenbank `/wissen` durchsucht gelöste Tickets
  samt Lösung inkl. Langzeitarchiv. Spec:
  [docs/superpowers/specs/2026-07-09-wissensdatenbank-design.md](docs/superpowers/specs/2026-07-09-wissensdatenbank-design.md).

Da die Branches aufeinander aufsetzen, enthält der oberste alle darunter. Beim
Weg nach `main` entweder der Reihe nach mergen oder zusammen. Tests grün:
`python -m pytest` (**101**). Working Tree sauber.

## Als Nächstes

1. **Nach `main`** (PR): Branch-Stapel v0.9.4 → v1.0.0 — löst Prod-Deploy aus.
   Erst nach Rücksprache. (Release-Tags `vX.Y.Z` noch nicht gesetzt.)
2. **Roadmap** ([TODO.md](TODO.md), offen): **Onboarding-Forms**;
   **Itemea-Mails** ist zurückgestellt.
3. **Teams-Benachrichtigungen aktivieren (Setup, kein Code)** — erst dann feuern
   sie:
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) → Azure-App-Setting.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) → GitHub-Repo-Secret.
   - `ASSIGNEE_UPNS` (@Mention) → Azure-App-Setting.
   - Ob der @Mention-Ping ankommt, am Power-Automate-Flow testen.
   - URLs sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
