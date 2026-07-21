# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-21 · Branch `normale-nutzer` (v1.4.1, **noch nicht** nach
`main` gemergt/gepusht; baut auf `offboarding-imp` auf) · zuletzt: Moritz

## Aktueller Stand

- `main` = **v1.2.0** (deployt): großes Funktions-Release. Enthält auch das
  zuvor nie separat nach `main` gemergte **v1.1.0** (Bearbeiter aus den
  Rollenlisten `TEAM_USERS` + `ADMIN_USERS`).
- Der bisherige Arbeitsbranch `implement+bugfix` ist damit vollständig in `main`
  aufgegangen.
- **Branch `offboarding-imp`** (nicht gemergt): **v1.3.0** — neues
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
- **v1.4.0** (auf `offboarding-imp`, noch nicht gemergt): drei TODO-
  Punkte umgesetzt — Wissensdatenbank-Suche zusätzlich über **Melder** und
  **Bearbeiter**; Wissenstreffer per Klick als **Detail-Dialog** (volle
  Ticketdaten aus `/api/wissen`); Archiv-Ansicht `/archiv` zeigt nur noch
  **„Nicht lösbar"** (umbenannt), Erledigte laufen über die Wissensdatenbank.
  Sweep und Lösch-Button unverändert.
- **Branch `normale-nutzer`** (baut auf `offboarding-imp` auf, nicht gemergt):
  **v1.4.1** — **„Meine Tickets"** (`/meine`) für jeden angemeldeten Nutzer:
  eigene gemeldete Tickets mit Status/Lösung/Bearbeiter + sichtbarem
  Kommentarverlauf (Zuordnung über Anzeigenamen). Ticket-Kommentare sind jetzt
  **intern/extern** (Team markiert je Kommentar „für Melder sichtbar", Default
  intern) und **append-only** (nach dem Speichern nicht mehr editier-/löschbar,
  rückwirkend). Melder kann externe Kommentare schreiben → Teams-Ping an die
  Bearbeiter. Neue Routen `/api/meine/tickets`, `/api/meine/bilder/<id>`,
  `POST /api/meine/tickets/<id>/kommentar`. Keine neuen App-Settings. Spec:
  [docs/superpowers/specs/2026-07-21-normale-nutzer-design.md](docs/superpowers/specs/2026-07-21-normale-nutzer-design.md),
  Plan: [docs/superpowers/plans/2026-07-21-normale-nutzer.md](docs/superpowers/plans/2026-07-21-normale-nutzer.md).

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

1. **Branch-Stapel manuell testen → nach `main` mergen** (nach Freigabe).
   Reihenfolge: `offboarding-imp` (v1.3.0/1.3.1/1.4.0) → `normale-nutzer`
   (v1.4.1, baut darauf auf). v1.3.0/1.3.1/1.4.0 sind auf `offboarding-imp`
   getaggt (v1.4.0 noch nicht), v1.4.1 auf `normale-nutzer`. Alles **noch nicht
   gepusht/gemergt**. Kein zusätzliches Setup nötig (keine neuen App-Settings).
   Umgesetzt: v1.3.1 (Onboarding-Felder optional, Kachel „Gesamt" weg,
   Offboarding ohne Ansprechpartner/Deadline, Button „Archivierte Tickets"),
   v1.4.0 (Wissenssuche Melder/Bearbeiter + Detail-Dialog, Archiv → „Nicht
   lösbar"), v1.4.1 („Meine Tickets" + intern/extern-Kommentare + Sperre).
2. **Feature „Normale Nutzer" ist umgesetzt** (v1.4.1, s. o.). Beim Testen
   prüfen: Melder sieht nur externe/eigene Kommentare; interne Team-Notizen
   bleiben verborgen; gespeicherte Kommentare sind nicht mehr editier-/löschbar.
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
