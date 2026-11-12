# Handover

Lebendes Übergabedokument. **Wer zuletzt arbeitet, aktualisiert es** (in place,
kein neues anlegen), damit die/der jeweils andere ohne Rückfragen weitermachen
kann. Beschreibt den *aktuellen Arbeitsstand und die nächsten Schritte* —
ergänzt [TODO.md](TODO.md) (Roadmap) und [CHANGELOG.md](CHANGELOG.md) (Releases).

**Stand:** 2026-11-12 · Arbeits-Branch `technische-ueberarbeitung` (lokal,
**noch nicht** gepusht) · zuletzt: Moritz (mit Claude)

## Aktueller Stand

Seit dem 12.11.2026 läuft die technische Überarbeitung. Ein Audit von `main`
(v1.4.1) hat 55 Befunde ergeben, darunter doppelter Code, Logiklücken und
Schwachstellen im Betrieb. Befunde mit Belegen und der Plan in sieben Phasen
stehen in `docs/superpowers/plans/2026-11-12-technische-ueberarbeitung.md` auf
dem Arbeits-Branch. Inhaltliche Arbeit kommt erst danach.

- `main` = **v1.4.1**, unverändert, in Produktion.
- `new-featuers-3` → `main`: **Pull Request #17** ist als Entwurf offen
  (On-/Offboarding-Bearbeiter, Emoji-Bereinigung, Workflow-Filter).
  Automatisch geprüft sind 211 Tests, das Rendern aller 15 Seiten und die
  Syntax aller Inline-Skripte. Es fehlt der Klicktest im Browser. Der Merge
  löst das Produktions-Deploy aus.
- `technische-ueberarbeitung` setzt auf `new-featuers-3` auf und hat vier
  Commits, bisher nur lokal:
  - `.github/workflows/tests.yml` führt `pytest` bei jedem Pull Request und
    bei jedem Push auf einen Arbeits-Branch aus.
  - Die Tests schalten den Prod-Modus nur noch über die Fixture `prod_mode`
    in `tests/conftest.py`.
  - 135 neue Tests, zusammen 346, alle grün. `test_seiten.py` rendert jede
    Seite je Rolle, `test_wissen_vertrag.py` hält das Verhalten der
    Wissensdatenbank fest, `test_detail_felder.py` deckt die Dialog-Logik ab.
    Die Abdeckung von `dev.py` liegt bei 92,2 %.
  - Plan-Dokument und Changelog-Einträge unter [Unreleased].
- Gelöscht wurden `offboarding-imp` (lokal, zuletzt `d968e39`) und
  `origin/impeccable-design` (zuletzt `0fbfe47`). Beide enthielten gegenüber
  `main` nur den Doku-Verweis-Commit.

## Entscheidungen vom 12.11.2026 (Moritz)

1. Die Wissensdatenbank wird als Funktion ausgebaut. Einzelne Stichwörter
   sollen alle passenden Einträge finden, und die App soll inhaltlich passende
   Einträge vorschlagen. Artikel als Dateien im Repo kommen nicht.
2. `new-featuers-3` geht zuerst nach `main`.
3. Admins dürfen Archiveinträge korrigieren und löschen. Eine
   Aufbewahrungsfrist ist nicht nötig.
4. Der Changelog kommt zurück in die Code-Branches.
5. `DATABASE_URL` wird gestrichen, die App bleibt bei SQLite.
6. Versionsnummern steigen künftig deutlich langsamer, überwiegend in der
   Patch-Stelle. Alte Tags werden nicht nachgezogen.

## Als Nächstes

1. **Moritz:** Pull Request #17 im Browser durchklicken (Checkliste steht im
   PR), auf „Ready for review" stellen und mergen.
2. **Jonathan, bitte im Azure-Portal nachsehen** und die Antworten hier
   eintragen:
   - Ist das App-Setting `TZ` gesetzt? Ohne `TZ=Europe/Berlin` zeigt die App
     alle Uhrzeiten eine bis zwei Stunden zu früh.
   - Gibt es im B1-Plan Plattform-Backups, und wann wurde zuletzt ein Backup
     von `app.db` und `archive.db` gezogen? Alle Wissenseinträge älter als
     90 Tage liegen in `archive.db`.
   - Was passiert in einem Dashboard-Tab, wenn die Easy-Auth-Sitzung abläuft?
     Vermutung aus dem Code ist, dass die Liste still stehen bleibt.
   - Sind `REQUIRE_LOGIN=true` und `DATA_DIR=/home/data` korrekt geschrieben?
     Ein Tippfehler bei `REQUIRE_LOGIN` schaltet den Rollenschutz ab.
3. **Zwei offene Fragen an Moritz** vor Phase 2: Darf der Melder im
   Meldeformular einen Bearbeiter wählen? Soll der Melder die Lösung erst bei
   „Erledigt" sehen?
4. **Arbeits-Branch pushen** (noch nicht freigegeben). Erst dann läuft
   `tests.yml` zum ersten Mal.
5. **Phase 2** nach Plan: Fehler, die Wissen oder Daten kosten. Jeder Fehler
   bekommt zuerst einen Test, der ihn zeigt.
6. Nach dem Merge von #17 liegen Kopien von `TODO.md` und `HANDOVER.md` auf
   `main`. Sie werden mit der Doku-Angleichung (Phase 6) entfernt, samt
   Anpassung von `DOCS-AUF-ROADMAP.md` und `CLAUDE.md`.
7. Aus der Sitzung vom 27.07. übernommen, Stand unbekannt: App-Settings
   `DEPARTMENT_HEAD_USERS`, `EMAIL_WEBHOOK_URL` mit `SUPPORT_TEAM_EMAIL`,
   `ASSIGNEE_UPNS` und das Repo-Secret `TEAMS_DEV_WEBHOOK_URL` setzen.
   Prüfen, ob `TEAM_USERS` gesetzt ist, sonst hat das Team keinen
   Dashboard-Zugriff.

## Hinweise

- `TODO.md` und `HANDOVER.md` werden auf Branch `roadmap` gepflegt und nach
  jeder Sitzung aktualisiert. Für `TODO.md`, `HANDOVER.md` und `CHANGELOG.md`
  auf `roadmap` gilt eine Dauerfreigabe für Commit und Push.
- Der Changelog gehört laut Entscheidung 4 in die Code-Branches. Bis zur
  Doku-Angleichung wird die Kopie auf `roadmap` mitgepflegt.
- **Nicht** eigenständig nach `main` mergen/pushen; Push/PR erst nach Rücksprache.
- Vor Commits `python -m pytest` (siehe CLAUDE.md).
- Geheimnisse (Webhook-URLs, Adressen) nie einchecken — nur als App-Setting in
  Portal/GitHub.
