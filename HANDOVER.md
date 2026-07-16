# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-07-16 · Branch `implement+bugfix` · zuletzt: Moritz

## Aktueller Stand

- `main` = **v1.1.0** (deployt): Bearbeiter aus den Rollenlisten
  (`TEAM_USERS` + `ADMIN_USERS`) statt fester Namensliste.
- `implement+bugfix` (aktueller Arbeitsbranch, **nur lokal, nicht gepusht**):
  sammelt mehrere Features in `CHANGELOG.md` unter **[Unreleased]**. `version.py`
  steht noch auf **1.1.0** — beim nächsten Release auf **1.2.0** (Minor) heben.

Umgesetzt in dieser Session (auf `implement+bugfix`, jeweils Test-grün committet):

- **„Erledigt" ohne Lösung: auffälliger Hinweis** + **„Erledigt"-Button im
  Detail-Dialog** (Commit `0f9ace9`). Nur UI.
- **Betreff & Nachricht nachträglich editierbar** (Commit `f680cf9`): Server
  (PATCH `fehler`/`nachricht` + Validierung + Audit) und inline Auto-Speichern
  im Detail-Dialog; Archiv bleibt schreibgeschützt. Tests `test_edit_fields.py`.
- **Deadline (Fälligkeitsdatum, nur Team)** (Commit `71cf574`): optionales
  ISO-Datum, setzbar im Detail-Dialog, auf den Karten sichtbar, überfällige
  hervorgehoben. Überfällig-Erinnerung `notify_overdue()` läuft im **täglichen
  Job** (`_daily_sweep`) und sendet je überfälligem offenen Ticket **einmalig**
  eine Teams-Karte (Dedup via `deadline_notified`). Tests `test_deadline.py`.
- **Mehrere Bearbeiter je Ticket** (Commit `5b91fd2`): Primär bleibt
  `bearbeiter`, neue Liste `mitbearbeiter`. Server-Validierung (nur bekannte
  Assignees, Primär/Duplikate raus), Teams-@Mention erwähnt alle (Helfer
  `_assignee_mentions`), Summary/Filter „nach Bearbeiter" zählen mit; UI:
  Mehrfachauswahl auf Karten + Dialog. Tests `test_mitbearbeiter.py`.
- **E-Mail-Benachrichtigung** (Commit `c76b7ca`, Power-Automate-Webhook): bei
  **Zuweisung** und **Erledigt** E-Mail an zugewiesene Bearbeiter +
  Team-Verteiler. `notify_email` postet an `EMAIL_WEBHOOK_URL` (fire-and-forget,
  no-op ohne URL/Empfänger). Tests `test_email_notify.py`.
- **Onboarding-Modul** (Commits `b72aeff`, `5f0490d`, `086539d`): löst das
  MS-Forms ab. Einreichung `/onboarding/neu` (alle), Team-Übersicht
  `/onboarding` mit Detail + Status, Admin-Editor `/onboarding/formular`
  (Felddefinition in kv, Default aus dem MS-Form ohne VPN). Neue Tabelle
  `onboarding_t`. Tests `test_onboarding.py`. Spec:
  [docs/superpowers/specs/2026-07-16-onboarding-design.md](docs/superpowers/specs/2026-07-16-onboarding-design.md).

Davor bereits in [Unreleased]: Dashboard-Filter „Nutzer"/„Betreff" einklappbar,
Mindestbreite „Ticket erstellen"-Bereich.

Tests grün: `python -m pytest` (**155**). Working Tree sauber.

> Hinweis: Die Roadmap-Doku liegt zusätzlich auf dem Orphan-Branch `roadmap`.
> Dessen `TODO.md` ist ggü. `implement+bugfix` **veraltet** (hakt #1/#2 nicht ab).
> Die maßgebliche offene Liste steht in `TODO.md` auf `implement+bugfix`.

## Als Nächstes

Alle geplanten TODO-Features sind umgesetzt. Offen bleibt nur:

1. **Itemea-Mails → Tickets** — *zurückgestellt* (HTTP-Endpoint für per Power
   Automate weitergeleitete Mails; erst bei Bedarf angehen).

**Release:** Die gesammelten [Unreleased]-Features sind ein **Minor-Release
1.2.0** (neue Module/Endpoints). Vor dem Release: `version.py` auf 1.2.0,
CHANGELOG-Überschrift + Datum setzen, Release-Commit + Tag `v1.2.0`, dann PR
nach `main` (Deploy) — **erst nach Rücksprache** (kein eigenständiger Push/Merge).

## Hinweise

- **Nicht** eigenständig nach `main` mergen/pushen; Push/PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- **Benachrichtigungen aktivieren (Setup, kein Code)** — ohne diese App-Settings
  feuern die jeweiligen Kanäle nicht:
  - `TEAMS_WEBHOOK_URL` (Ticket-Meldung + Deadline-Erinnerung) → Azure-App-Setting.
  - `TEAMS_DEV_WEBHOOK_URL` (Push-Meldungen) → GitHub-Repo-Secret.
  - `ASSIGNEE_UPNS` (@Mention) → Azure-App-Setting.
  - `EMAIL_WEBHOOK_URL` (E-Mail bei Zuweisung/Erledigt) → Azure-App-Setting;
    dahinter ein Power-Automate-Flow, der die E-Mail versendet (Empfänger +
    Ticketdaten kommen im JSON).
  - `SUPPORT_TEAM_EMAIL` (Team-Verteiler als E-Mail-Empfänger) → Azure-App-Setting.
  - URLs/Adressen sind Geheimnisse — nicht hier ablegen, direkt in Portal/GitHub.
