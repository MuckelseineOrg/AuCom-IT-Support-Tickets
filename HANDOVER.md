# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-27 · Branch `new-featuers-3` (v1.4.1, gepusht, **noch
nicht** gemergt) · zuletzt: Moritz

## Aktueller Stand

- **Branch `new-featuers-3`** (basiert auf `main` nach PR #16, v1.4.1;
  Version bleibt vorerst 1.4.1, Änderungen im CHANGELOG unter
  [Unreleased]) — vier TODO-Punkte umgesetzt:
  - **On-/Offboarding: Bearbeiter zuweisen** — je Vorgang ein Bearbeiter
    (Dropdown in beiden Team-Übersichten), automatische **Info-Notiz**
    (`zuweisung_info`) im Vorgang, **Teams-Karte + E-Mail** bei Zuweisung
    (gleiche Webhooks/Payload-Form wie Tickets). Entscheidungen: Info-Notiz
    statt eigenem Ticket; ein Bearbeiter (keine Mitbearbeiter).
  - **Dekorative Emojis/Icons entfernt** (Überschriften, Nav-Buttons, Chips,
    beschriftete Labels); funktionale Icons bleiben.
  - **notify-push.yml** feuert nur noch bei Push/Merge auf `main`,
    `Ready-to-publish`, `roadmap`.
  - TODO.md abgeglichen: „Normale Nutzer" + „Kommentar-Sperre" waren auf
    diesem Stand bereits umgesetzt (v1.4.1) und sind jetzt abgehakt.
- `main` = **v1.4.1** (deployt, Stand PR #16 „Ready to publish"): enthält
  Offboarding-Modul, Wissensdatenbank-Ausbau, Feature „Normale Nutzer"
  (Meine Tickets + interne/externe Kommentare inkl. Kommentar-Sperre) und das
  Impeccable-Design-Release (PR #15).
- **Branch `offboarding-imp`** (inzwischen in `main` aufgegangen): **v1.3.0** — neues
  **Offboarding-Modul** als App-interner Ersatz für den SharePoint-„Offboarding
  Planner IT". Routen `/offboarding` (Team-Übersicht), `/offboarding/neu`
  (neuer Fall) und `/offboarding/vorlage` (admin-editierbare Aufgaben-Vorlage).
  Checkliste je austretender Person mit Notiz pro Aufgabe, Gesamt-Status aus
  dem Fortschritt abgeleitet. Zusätzlich:
  Langzeitarchiv (90 Tage) jetzt auch für On- und Offboarding, Dashboard-
  Kacheln „Onboarding"/„Offboarding" ersetzen die bisherigen Fehler-/Aufgaben-
  Zähler. **Keine neuen App-Settings nötig** — nur Team/Admin, nutzt die
  bestehenden Rollenlisten (`TEAM_USERS`/`ADMIN_USERS`). Bei Bedarf lässt sich
  die Aufgaben-Vorlage im Admin-Editor unter `/offboarding/vorlage` anpassen.
  Details: [CHANGELOG.md](CHANGELOG.md),
  [docs/superpowers/specs/2026-07-17-offboarding-design.md](docs/superpowers/specs/2026-07-17-offboarding-design.md).
- **v1.4.0** (auf demselben Branch, ebenfalls noch nicht gemergt): drei TODO-
  Punkte umgesetzt — Wissensdatenbank-Suche zusätzlich über **Melder** und
  **Bearbeiter**; Wissenstreffer per Klick als **Detail-Dialog** (volle
  Ticketdaten aus `/api/wissen`); Archiv-Ansicht `/archiv` zeigt nur noch
  **„Nicht lösbar"** (umbenannt), Erledigte laufen über die Wissensdatenbank.
  Sweep und Lösch-Button unverändert.

Wesentliche Features dieses Release (Details siehe [CHANGELOG.md](CHANGELOG.md)):

- „Erledigt"-Hinweis bei fehlender Lösung + „Erledigt"-Button im Detail-Dialog.
- Betreff und Nachricht im Detail-Dialog nachträglich editierbar (Team).
- **Deadline** (Fälligkeitsdatum, nur Team) mit **einmaliger Teams-Erinnerung**
  über den täglichen Job (`notify_overdue` in `_daily_sweep`).
- **Mehrere Bearbeiter** je Ticket (Primär `bearbeiter` + `mitbearbeiter`);
  Zuweisung per Dropdown (Default „Nicht zugewiesen") + entfernbare Chips;
  Teams-@Mention und Filter „nach Bearbeiter" berücksichtigen alle.
- **E-Mail-Benachrichtigung** bei Zuweisung/Erledigt (Power-Automate-Webhook).
- **Onboarding-Modul** (`/onboarding`, löst das MS-Forms ab): Einreichen durch
  **Abteilungsleiter/Team/Admin** (neue Rolle `DEPARTMENT_HEAD_USERS`),
  Team-Übersicht mit Status, admin-editierbare Feldliste; auf der Startseite
  eigener „Onboarding"-Button (Abteilungsleiter → Einreichen, Team/Admin →
  Übersicht). Spec:
  [docs/superpowers/specs/2026-07-16-onboarding-design.md](docs/superpowers/specs/2026-07-16-onboarding-design.md).

**Nacharbeiten nach dem Release** (auf `main`, **gleiche Version 1.2.0**,
gepusht/deployt): `b986313` Mitbearbeiter-Dropdown statt Mehrfachauswahl;
`f342d82` Rolle Abteilungsleiter + Onboarding-Button auf der Startseite,
Einreichen auf Abteilungsleiter/Team/Admin beschränkt.

**Betrieb (Stand Jonathan, 14.07.):** Die **Teams-Ticket-Benachrichtigung ist
aktiv** — `TEAMS_WEBHOOK_URL` ist auf `aucom-it-tickets` gesetzt (Power-Automate-
Flow im Kanal „Tickets"). Die neue Deadline-Erinnerung nutzt **denselben**
Webhook, feuert also ohne weiteres Setup mit.

## Als Nächstes

1. **`new-featuers-3` manuell testen → PR nach Freigabe.** Enthält
   On-/Offboarding-Bearbeiter, Emoji-Bereinigung, Workflow-Filter
   (alles unter [Unreleased], Versions-Bump erst zum Release).
   Kein zusätzliches Setup nötig — nutzt die bestehenden Webhooks
   (`TEAMS_WEBHOOK_URL`, `EMAIL_WEBHOOK_URL`).
2. **Verbleibende TODOs** sind zurückgestellt/„später": Itemea-Mails →
   Tickets, MCP-Server, Resourcenmanagement-Liste (siehe [TODO.md](TODO.md)).
3. **Neue App-Settings setzen** (Setup, kein Code) — sonst sind die Funktionen aus:
   - `DEPARTMENT_HEAD_USERS` (Abteilungsleiter, UPN-Liste aus Entra) → dürfen
     Onboarding einreichen und sehen den „Onboarding"-Button auf der Startseite
     (Team/Admin ohnehin). Ohne Eintrag kann außer Team/Admin niemand einreichen.
   - `EMAIL_WEBHOOK_URL` (+ `SUPPORT_TEAM_EMAIL`) → E-Mail-Benachrichtigung;
     dahinter ein Power-Automate-Flow, der die Mail versendet (Empfänger +
     Ticketdaten kommen als JSON). Details: [DEPLOY-AZURE.md](DEPLOY-AZURE.md).
   - `ASSIGNEE_UPNS` → @Mention des Bearbeiters in der Teams-Karte (prüfen, ob
     der Ping am Flow ankommt).
   - `TEAMS_DEV_WEBHOOK_URL` (GitHub-Repo-Secret) → Push-Benachrichtigungen.
4. **`TEAM_USERS` prüfen**: fehlte zuletzt (nur `ADMIN_USERS` gesetzt) — ohne
   Eintrag hat das Team keinen Dashboard-Zugriff (laut DEPLOY-AZURE
   z. B. `alex.neemann@aucom.com`).
5. **Release-Tags nachziehen**: getaggt sind `v0.8.0`, `v1.1.0`, `v1.2.0` und
   `v1.3.0` (plus alle bis `v0.5.0`); es fehlen noch `v0.5.1`, `v0.6.0`,
   `v0.7.0`, `v0.9.0`–`v0.11.0` und `v1.0.0` auf ihren Release-Commits.
6. **Später** (erst bei Bedarf): Itemea-Mails → Tickets (HTTP-Endpoint für per
   Power Automate weitergeleitete Mails); **vollwertigen MCP-Server** fürs
   Ticketsystem prüfen; **Resourcenmanagement-Liste** (Hardware-Bestand) als
   letzter Punkt.

## Hinweise

- **TODO/HANDOVER/CHANGELOG** werden zentral auf Branch `roadmap` gepflegt
  (immer die neueste Version); alle anderen Branches verweisen nur darauf.
- **Nicht** eigenständig nach `main` mergen/pushen; Push/PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- Geheimnisse (Webhook-URLs, Adressen) nie einchecken — nur als App-Setting in
  Portal/GitHub.
