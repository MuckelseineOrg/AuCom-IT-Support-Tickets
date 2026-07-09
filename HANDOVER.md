# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-09 · `main` = **v1.0.0** · zuletzt: Moritz

## Aktueller Stand

`main` ist auf **v1.0.0** (PR #11 gemergt und automatisch deployt). Enthält
v0.9.4 (Hashtag-Anzeige entfernt), v0.10.0 (MS-Login für alle: Mitarbeiter-
Passwort abgeschafft, Melder = feste Entra-Identität, Feld „Ansprechpartner"),
v0.11.0 (automatische Prio: Fehler mit Schwere-Stichwort → „Hoch") und v1.0.0
(Wissensdatenbank: Lösungstext-Pflicht bei „Erledigt", `/wissen` durchsucht
gelöste Tickets samt Lösung inkl. Langzeitarchiv). Die Feature-Branches sind
gemergt und lokal aufgeräumt. Tests grün: `python -m pytest` (**101**).

Planungs-Doku (TODO/HANDOVER/CHANGELOG) liegt zusätzlich auf dem Orphan-Branch
**`roadmap`** (nur diese drei Dateien, wird **nicht** nach `main` gemergt) — dort
manuell aktuell halten (Branch = Quelle).

## Als Nächstes

1. **Roadmap** ([TODO.md](TODO.md), offen): Bearbeiter aus
   `ADMIN_USERS`/`TEAM_USERS` statt fester Liste *(eigener Minor)*, Dashboard-
   Filter einklappbar, Hinweismeldung + „Erledigt"-Button im Detail-Dialog,
   Onboarding-Forms; **Itemea-Mails** zurückgestellt.
2. **Offene Aufräum-Fragen:** Release-Tags `v0.9.4` … `v1.0.0` setzen?
   Remote-Branches löschen (`origin/wissensdatenbank`, `feature/*`,
   `new-features*`)? Lokaler Branch `Azure-implementation` (nicht gemergt)
   behalten oder weg?
3. **Teams-Benachrichtigungen aktivieren (Setup, kein Code)** — erst dann feuern
   sie:
   - `TEAMS_WEBHOOK_URL` (Ticket-Meldungen) → Azure-App-Setting.
   - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) → GitHub-Repo-Secret.
   - `ASSIGNEE_UPNS` (@Mention) → Azure-App-Setting.
   - URLs sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
