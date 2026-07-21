# Offboarding-Modul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App-internes Offboarding als Checklisten-/Planner-Modul (nur Team/Admin), Dashboard-Einstieg statt der Fehler/Aufgabe-Zähler, plus 90-Tage-Langzeitarchiv für On- und Offboarding.

**Architecture:** Spiegelt das bestehende Onboarding-Modul: eigene Tabelle `offboarding_t` (JSON je Zeile), admin-editierbare Task-Vorlage im kv-Store, Server-gerenderte Templates mit Inline-JS. Ein Offboarding-Fall snapshottet beim Anlegen die Vorlagen-Tasks; das Team hakt sie ab; der Gesamt-Status wird serverseitig aus dem Fortschritt abgeleitet. Erledigte On-/Offboardings wandern über den bestehenden `run_sweep` nach `archive.db`.

**Tech Stack:** Python/Flask (WSGI, `dev:app`), SQLAlchemy Core (SQLite), pytest, server-rendered Jinja2 + Vanilla-JS. Keine neuen Abhängigkeiten.

## Global Constraints

- Persistenz ausschließlich über `db.py` (SQLAlchemy Core, JSON-`data`-Spalte); alle Schreibzugriffe unter `dev._data_lock`.
- Zeitstempel/Identität immer serverseitig (`datetime.now().isoformat()`, `reporter_name()`, `current_user()`); Client-Werte dafür ignorieren.
- Rollen-Gating über Decorators: Seiten/APIs `@team_required`, Vorlagen-Editor `@admin_required`. Kein Einreichen durch Abteilungsleiter (anders als Onboarding).
- Terminal-Status heißt exakt `"Erledigt"` (setzt `geloest_am`); Archiv-Frist `SWEEP_AFTER_DAYS = 90`.
- Sprachen: UI-Texte/Doku/Commits Deutsch; Code-Identifier/-Kommentare Englisch.
- Vor jedem Commit `python -m pytest` — nur mit grünen Tests committen.
- Nie nach `main` mergen/pushen; kein `git push`/PR ohne Rückfrage. Arbeit auf Branch `offboarding-imp`.
- Version: Minor → `v1.3.0` (erst im Release-Task, einmalig).

---

### Task 1: Persistenz (`db.py`) — Offboarding-Tabelle + Archiv-Tabellen

**Files:**
- Modify: `db.py` (Tabellen-Definitionen ~Zeile 36-51; Counter-Keys ~68-69; neue Offboarding-Sektion nach der Onboarding-Sektion ~198; Archiv-Sektion ~355-409)
- Test: `tests/test_offboarding.py` (neu)

**Interfaces:**
- Consumes: bestehende `db.engine()`, `db.archive_engine()`, `db._dumps`, `db.metadata`, `db.archive_metadata`, `db.kv_t`.
- Produces:
  - `db.offboarding_t` (Table: `id` PK String, `data` Text)
  - `db.next_offboarding_nr() -> int`
  - `db.get_offboardings() -> list[dict]`
  - `db.save_offboardings(items: list[dict]) -> None`
  - `db.archive_onboarding_t`, `db.archive_offboarding_t` (Tables in `archive_metadata`)
  - `db.copy_onboardings_to_archive(items) -> int`
  - `db.copy_offboardings_to_archive(items) -> int`
  - `db.get_archive_onboardings() -> list[dict]`
  - `db.get_archive_offboardings() -> list[dict]`

- [ ] **Step 1: Failing test schreiben** — `tests/test_offboarding.py` anlegen:

```python
"""Tests fuer das Offboarding-Modul: Persistenz, Kern (Fall + Auto-Status),
Vorlagen-Editor und Retention/Archiv."""
from datetime import datetime, timedelta

import pytest

import db
import dev


# --- Phase 1: Persistenz ---

def test_offboarding_roundtrip_and_counter():
    n1 = db.next_offboarding_nr()
    n2 = db.next_offboarding_nr()
    assert n2 == n1 + 1
    db.save_offboardings([{"id": "off-1", "nr": n1, "name": "Max", "status": "Offen"}])
    got = db.get_offboardings()
    assert any(o["id"] == "off-1" and o["name"] == "Max" for o in got)


def test_copy_records_to_archive_idempotent():
    rec = {"id": "off-arch-1", "nr": 1, "name": "Erika", "status": "Erledigt"}
    assert db.copy_offboardings_to_archive([rec]) == 1
    assert db.copy_offboardings_to_archive([rec]) == 1  # kein Duplikat
    archived = db.get_archive_offboardings()
    assert sum(1 for x in archived if x["id"] == "off-arch-1") == 1
```

- [ ] **Step 2: Test läuft rot**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: FAIL (`AttributeError: module 'db' has no attribute 'next_offboarding_nr'`).

- [ ] **Step 3: `db.py` — Tabelle + Counter-Key**

Nach `onboarding_t` (Zeile 36-40) ergänzen:

```python
offboarding_t = Table(
    "offboarding", metadata,
    Column("id", String, primary_key=True),
    Column("data", Text, nullable=False),
)
```

Bei den Counter-Keys (nach `ONBOARDING_SEQ_KEY`, Zeile 69) ergänzen:

```python
OFFBOARDING_SEQ_KEY = "offboarding_seq"
```

- [ ] **Step 4: `db.py` — Offboarding-Zugriffe**

Nach der Onboarding-Sektion (nach `save_onboardings`, Zeile ~197) einfügen:

```python
# ---------------------------------------------------------------------------
# Offboarding cases
# ---------------------------------------------------------------------------

def next_offboarding_nr():
    """Allocate and persist the next running offboarding number (monotonic)."""
    with engine().begin() as conn:
        row = conn.execute(
            select(kv_t.c.data).where(kv_t.c.key == OFFBOARDING_SEQ_KEY)).first()
        nxt = (int(json.loads(row[0])) if row else 0) + 1
        if row:
            conn.execute(update(kv_t).where(kv_t.c.key == OFFBOARDING_SEQ_KEY)
                         .values(data=_dumps(nxt)))
        else:
            conn.execute(insert(kv_t).values(key=OFFBOARDING_SEQ_KEY, data=_dumps(nxt)))
        return nxt


def get_offboardings():
    """All offboarding cases as a list of dicts, in insertion order."""
    with engine().connect() as conn:
        rows = conn.execute(
            select(offboarding_t.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def save_offboardings(items):
    """Persist the full offboarding list atomically (replace-all)."""
    payload = []
    for o in items:
        if not o.get("id"):
            o["id"] = uuid.uuid4().hex
        payload.append({"id": str(o["id"]), "data": _dumps(o)})
    with engine().begin() as conn:
        conn.execute(delete(offboarding_t))
        if payload:
            conn.execute(insert(offboarding_t), payload)
```

- [ ] **Step 5: `db.py` — Archiv-Tabellen für On-/Offboarding**

In der Archiv-Sektion nach `archive_attachments_t = attachments_t.to_metadata(archive_metadata)` (Zeile 361) ergänzen:

```python
archive_onboarding_t = onboarding_t.to_metadata(archive_metadata)
archive_offboarding_t = offboarding_t.to_metadata(archive_metadata)
```

Am Ende der Datei (nach `backup_archive_to`) ergänzen:

```python
def _copy_records_to_archive(table, items):
    """Copy plain JSON records (onboarding/offboarding, no attachments) into
    archive.db. Idempotent: rows that already exist are skipped. Does NOT delete
    from the live DB - the caller removes live rows only after this returns."""
    ids = [str(i["id"]) for i in items]
    if not ids:
        return 0
    with archive_engine().begin() as conn:
        have = set(conn.execute(
            select(table.c.id).where(table.c.id.in_(ids))).scalars())
        payload = [{"id": str(i["id"]), "data": _dumps(i)}
                   for i in items if str(i["id"]) not in have]
        if payload:
            conn.execute(insert(table), payload)
    return len(ids)


def copy_onboardings_to_archive(items):
    return _copy_records_to_archive(archive_onboarding_t, items)


def copy_offboardings_to_archive(items):
    return _copy_records_to_archive(archive_offboarding_t, items)


def _get_archive_records(table):
    with archive_engine().connect() as conn:
        rows = conn.execute(select(table.c.data).order_by(text("rowid"))).all()
    return [json.loads(r[0]) for r in rows]


def get_archive_onboardings():
    return _get_archive_records(archive_onboarding_t)


def get_archive_offboardings():
    return _get_archive_records(archive_offboarding_t)
```

- [ ] **Step 6: Tests grün**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: PASS (2 Tests).

- [ ] **Step 7: Volle Suite grün + Commit**

```bash
python -m pytest -q
git add db.py tests/test_offboarding.py
git commit -m "Offboarding: Persistenz + Archiv-Tabellen (db.py)"
```

---

### Task 2: Offboarding-Kern (`dev.py`) — Vorlage-Default, Fall anlegen, PATCH mit Auto-Status

**Files:**
- Modify: `dev.py` (neue Offboarding-Sektion nach der Onboarding-Sektion, vor `@app.route('/archiv')` ~Zeile 1480)
- Create: `templates/offboarding_neu.html`
- Create: `templates/offboarding.html`
- Test: `tests/test_offboarding.py` (ergänzen)

**Interfaces:**
- Consumes (aus `dev.py`): `_data_lock`, `audit`, `reporter_name`, `_valid_date`, `team_required`, `REQUIRE_LOGIN`, `principal_name`, `user_in_team`, `user_is_admin`; aus Task 1: `db.get_offboardings`, `db.save_offboardings`, `db.next_offboarding_nr`, `db.get_kv`, `db.set_kv`.
- Produces:
  - `dev.OFFBOARDING_STATUS = ["Offen", "In Bearbeitung", "Erledigt"]`
  - `dev.OFFBOARDING_BUCKETS = [...]`
  - `dev.DEFAULT_OFFBOARDING_VORLAGE: list[dict]`
  - `dev.get_offboarding_vorlage() -> list[dict]`
  - `dev._offboarding_status(tasks) -> str`
  - `dev.add_offboarding(name, austrittsdatum, notiz) -> dict`
  - Routen: `GET /offboarding`, `GET /offboarding/neu`, `POST /api/offboarding`, `GET /api/offboarding`, `PATCH /api/offboarding/<id>`

- [ ] **Step 1: Failing tests ergänzen** — an `tests/test_offboarding.py` anhängen:

```python
# --- Phase 2: Kern (Fall + Auto-Status) ---

def _new_case(client, name="Max Muster", austritt="2026-08-01"):
    return client.post("/api/offboarding",
                       json={"name": name, "austrittsdatum": austritt, "notiz": ""})


def test_create_case_seeds_tasks_from_template(client):
    r = _new_case(client)
    assert r.status_code == 201, r.get_data(as_text=True)
    body = r.get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert entry["name"] == "Max Muster"
    assert entry["status"] == "Offen"
    assert entry["geloest_am"] is None
    assert len(entry["tasks"]) == len(dev.get_offboarding_vorlage())
    assert entry["tasks"][0]["erledigt"] is False


def test_create_requires_name(client):
    assert client.post("/api/offboarding", json={"name": "  "}).status_code == 400


def test_create_rejects_bad_date(client):
    assert _new_case(client, austritt="2026-99-99").status_code == 400


def test_status_auto_from_progress(client):
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    tasks = entry["tasks"]
    # eine Task erledigt -> In Bearbeitung
    tasks[0]["erledigt"] = True
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None
    # alle Tasks erledigt -> Erledigt + geloest_am
    for t in tasks:
        t["erledigt"] = True
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "Erledigt"
    assert r.get_json()["geloest_am"]
    # Haken zurueck -> reopen, geloest_am geloescht
    tasks[0]["erledigt"] = False
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None


def test_patch_keeps_titel_fixed_edits_details(client):
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    tasks = entry["tasks"]
    orig_titel = tasks[0]["titel"]
    tasks[0]["titel"] = "GEHACKT"
    tasks[0]["notiz"] = "Notiz gesetzt"
    tasks[0]["ansprechpartner"] = ["x@aucom.com"]
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    t0 = r.get_json()["tasks"][0]
    assert t0["titel"] == orig_titel          # Titel bleibt aus Snapshot
    assert t0["notiz"] == "Notiz gesetzt"     # Detail uebernommen
    assert t0["ansprechpartner"] == ["x@aucom.com"]


def test_patch_unknown_case_404(client):
    assert client.patch("/api/offboarding/nope", json={"tasks": []}).status_code == 404


def test_list_returns_cases(client):
    _new_case(client, name="Erika Beispiel")
    r = client.get("/api/offboarding")
    assert r.status_code == 200
    assert any(o["name"] == "Erika Beispiel" for o in r.get_json())
```

- [ ] **Step 2: Tests rot**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: FAIL (Routen/Funktionen fehlen).

- [ ] **Step 3: `dev.py` — Offboarding-Kern einfügen** (direkt vor `@app.route('/archiv')`, Zeile ~1480):

```python
# ---------------------------------------------------------------------------
# Offboarding module (v1.3.0): app-internal replacement for the SharePoint
# "Offboarding Planner IT". A case snapshots the admin-editable task template;
# the team ticks tasks off, the overall status is derived from the progress.
# Team/Admin only. Completed cases are swept into the long-term archive.
# ---------------------------------------------------------------------------

OFFBOARDING_STATUS = ["Offen", "In Bearbeitung", "Erledigt"]
OFFBOARDING_BUCKETS = ["Geräte Rückgabe", "Benutzer Zugänge", "Lizenzen",
                       "Geräte Bereinigung"]
MAX_OFFBOARDING_NAME = 200
MAX_OFFBOARDING_TEXT = 2000

_OFF_UPN = {
    "moritz": "moritz.fleuter@aucom.com", "jonathan": "jonathan.huerkamp@aucom.com",
    "tobias": "tobias.steltig@aucom.com", "alex": "alex.neemann@aucom.com",
}
_AUTO_REPLY = (
    "Dear sender,\n\n"
    "Thank you for your message. Please be informed that [] is no longer with "
    "AuCom MCS GmbH & Co. KG.\n\n"
    "Your e-mail is not forwarded. For any inquiries please contact "
    "info@aucom.com or +49 2526 93880 0\n\n"
    "Thank you for your understanding.\n\nBest regards"
)


def _off_task(bucket, titel, arbeitsschritte, ansprechpartner=None, notiz=""):
    return {"bucket": bucket, "titel": titel, "arbeitsschritte": arbeitsschritte,
            "ansprechpartner": [_OFF_UPN[k] for k in (ansprechpartner or [])],
            "notiz": notiz}


# Default template seeded from "Offboarding Planner IT - BackUp.csv".
DEFAULT_OFFBOARDING_VORLAGE = [
    _off_task("", "Mail an Vorgesetzten",
              "• Hatte der Mitarbeiter weitere Zugänge auf externen Plattformen?\n"
              "• Was hatte der Mitarbeiter alles für Hardware?",
              notiz="(Abteilungsleiter)"),
    _off_task("Geräte Rückgabe", "Rückgabe Arbeitsmittel und -geräte",
              "• Rückgabe Laptop, Zubehör, Handy",
              ["moritz", "jonathan", "tobias", "alex"]),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Postfach umwandeln\n• Automatische Antwort erstellen",
              ["moritz", "jonathan", "tobias"], notiz=_AUTO_REPLY),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Anmeldung in M365 Admin Center sperren / in Entra prüfen",
              ["moritz", "jonathan", "tobias"]),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Epicor", ["moritz", "jonathan", "tobias"]),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• d.velop\n• Pipedrive\n• Tepcon - Instructor",
              ["moritz", "jonathan", "tobias"]),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Kenntnisse über Admin-Zugänge oder Shared User",
              ["jonathan", "tobias"]),
    _off_task("Lizenzen", "Lizenzen entziehen", "• M365 Lizenzen",
              ["moritz", "jonathan", "tobias"]),
    _off_task("Lizenzen", "Lizenzen entziehen",
              "• Acrobat Pro\n• ChatGPT\n• CoPilot\n• Claude",
              ["jonathan", "tobias"]),
    _off_task("Lizenzen", "Lizenzen entziehen",
              "• Watchguard deinstallieren\n• NinjaOne deinstallieren",
              ["moritz", "jonathan", "tobias"]),
    _off_task("Geräte Bereinigung", "Geräte zurücksetzen",
              "• iPhone zurücksetzen", ["moritz", "jonathan"]),
    _off_task("Geräte Bereinigung", "Geräte zurücksetzen",
              "• Primären Benutzer entfernen\n• Laptop wipen",
              ["moritz", "alex"]),
]


def get_offboarding_vorlage():
    """Admin-editable task template; falls back to the CSV-seeded default."""
    stored = db.get_kv("offboarding_vorlage")
    if isinstance(stored, list) and stored:
        return stored
    return DEFAULT_OFFBOARDING_VORLAGE


def _instantiate_tasks(vorlage):
    """Snapshot the template into per-case tasks (titel/bucket/arbeitsschritte
    stay fixed; erledigt/deadline are added, notiz/ansprechpartner start from
    the template and stay editable per case)."""
    out = []
    for t in vorlage:
        out.append({
            "bucket": t.get("bucket", ""), "titel": t.get("titel", ""),
            "arbeitsschritte": t.get("arbeitsschritte", ""),
            "ansprechpartner": list(t.get("ansprechpartner") or []),
            "deadline": "", "erledigt": False, "notiz": t.get("notiz", ""),
        })
    return out


def _offboarding_status(tasks):
    """Derive the overall status from task progress."""
    if not tasks:
        return "Offen"
    done = sum(1 for t in tasks if t.get("erledigt"))
    if done == 0:
        return "Offen"
    if done == len(tasks):
        return "Erledigt"
    return "In Bearbeitung"


def add_offboarding(name, austrittsdatum, notiz):
    vorlage = get_offboarding_vorlage()
    entry = {
        "id": uuid.uuid4().hex,
        "datum": datetime.now().isoformat(),
        "erstellt_von": reporter_name(),
        "name": name, "austrittsdatum": austrittsdatum, "notiz": notiz,
        "tasks": _instantiate_tasks(vorlage),
        "geloest_am": None,
    }
    entry["status"] = _offboarding_status(entry["tasks"])
    with _data_lock:
        items = db.get_offboardings()
        entry["nr"] = db.next_offboarding_nr()
        items.append(entry)
        db.save_offboardings(items)
    audit("Offboarding angelegt", f"#{entry['nr']} {name}".strip(), entry["id"])
    return entry


def _valid_offboarding_case(name, austrittsdatum):
    """Returns an error string or None for the case header fields."""
    if not name or not name.strip():
        return "Name ist erforderlich."
    if len(name) > MAX_OFFBOARDING_NAME:
        return "Name zu lang."
    if austrittsdatum and not _valid_date(austrittsdatum):
        return "Austrittsdatum muss ein Datum sein (JJJJ-MM-TT)."
    return None


@app.route('/offboarding')
@team_required
def offboarding_overview():
    """Team overview of offboarding cases."""
    return render_template('offboarding.html',
                           status_list=OFFBOARDING_STATUS,
                           buckets=OFFBOARDING_BUCKETS,
                           is_admin=user_is_admin())


@app.route('/offboarding/neu')
@team_required
def offboarding_neu():
    """Form to create a new offboarding case (Team/Admin)."""
    return render_template('offboarding_neu.html')


@app.route('/api/offboarding', methods=['POST'])
@team_required
def api_offboarding_create():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    name = (data.get("name") or "").strip()
    austrittsdatum = (data.get("austrittsdatum") or "").strip()
    notiz = (data.get("notiz") or "").strip()[:MAX_OFFBOARDING_TEXT]
    err = _valid_offboarding_case(name, austrittsdatum)
    if err:
        return jsonify({"error": err}), 400
    entry = add_offboarding(name, austrittsdatum, notiz)
    return jsonify({"ok": True, "id": entry["id"], "nr": entry["nr"]}), 201


@app.route('/api/offboarding', methods=['GET'])
@team_required
def api_offboarding_list():
    return jsonify(db.get_offboardings())


@app.route('/api/offboarding/<offboarding_id>', methods=['PATCH'])
@team_required
def api_offboarding_update(offboarding_id):
    """Update case header and/or task details. titel/bucket/arbeitsschritte stay
    fixed (from the snapshot); only erledigt/notiz/ansprechpartner/deadline are
    taken from the client. Status + geloest_am are recomputed server-side."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    with _data_lock:
        items = db.get_offboardings()
        entry = next((o for o in items if str(o['id']) == offboarding_id), None)
        if entry is None:
            return jsonify({"error": "Offboarding nicht gefunden"}), 404
        if 'name' in data or 'austrittsdatum' in data:
            name = (data.get('name', entry['name']) or "").strip()
            austritt = (data.get('austrittsdatum', entry.get('austrittsdatum', '')) or "").strip()
            err = _valid_offboarding_case(name, austritt)
            if err:
                return jsonify({"error": err}), 400
            entry['name'] = name
            entry['austrittsdatum'] = austritt
        if 'notiz' in data:
            entry['notiz'] = (data.get('notiz') or "").strip()[:MAX_OFFBOARDING_TEXT]
        if 'tasks' in data:
            incoming = data['tasks']
            if not isinstance(incoming, list) or len(incoming) != len(entry['tasks']):
                return jsonify({"error": "Task-Liste passt nicht zum Fall."}), 400
            for i, task in enumerate(entry['tasks']):
                up = incoming[i] if isinstance(incoming[i], dict) else {}
                deadline = (up.get('deadline') or "").strip()
                if deadline and not _valid_date(deadline):
                    return jsonify({"error": "Task-Deadline ungültig (JJJJ-MM-TT)."}), 400
                ap = up.get('ansprechpartner') or []
                if not isinstance(ap, list):
                    return jsonify({"error": "Ansprechpartner muss eine Liste sein."}), 400
                task['erledigt'] = bool(up.get('erledigt'))
                task['notiz'] = (str(up.get('notiz') or "")).strip()[:MAX_OFFBOARDING_TEXT]
                task['deadline'] = deadline
                task['ansprechpartner'] = [str(x).strip()[:MAX_OFFBOARDING_NAME]
                                           for x in ap if str(x).strip()]
        new_status = _offboarding_status(entry['tasks'])
        if new_status == "Erledigt" and not entry.get('geloest_am'):
            entry['geloest_am'] = datetime.now().isoformat()
        elif new_status != "Erledigt":
            entry['geloest_am'] = None
        entry['status'] = new_status
        db.save_offboardings(items)
    audit("Offboarding geändert", f"#{entry.get('nr')} {entry['name']}: {entry['status']}",
          offboarding_id)
    return jsonify(entry)
```

- [ ] **Step 4: `templates/offboarding_neu.html` erstellen:**

```html
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Neues Offboarding – IT Support Tickets</title>
    <link rel="stylesheet" href="/static/css/aucom.css">
    <style>
        @font-face {
            font-family: 'DIN Round Pro';
            src: url('/static/fonts/DINRoundPro-Medi.woff2') format('woff2'),
                 url('/static/fonts/DINRoundPro-Medi.woff') format('woff');
            font-weight: 500; font-style: normal; font-display: swap;
        }
        :root { --aucom-grey: #696158; --aucom-orange: #EB5D0B;
                --aucom-light: #ECEBE9; --white: #FFFFFF; --black: #000000; }
        body { font-family: 'DIN Round Pro', Arial, sans-serif;
               background: var(--aucom-light); color: var(--black); padding: 30px 16px; }
        .card { background: var(--white); border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.08);
                padding: 36px; width: 100%; max-width: 520px; margin: 0 auto; }
        .card img.logo { display: block; height: 60px; width: auto; margin: 0 auto 22px; }
        h1 { color: var(--aucom-grey); font-weight: 700; font-size: 20px; text-align: center; margin-bottom: 6px; }
        .subtitle { color: var(--aucom-grey); font-size: 13px; text-align: center; margin-bottom: 24px; }
        .form-group { margin-bottom: 16px; }
        .form-group > label { display: block; margin-bottom: 5px; color: var(--aucom-grey); font-weight: 500; font-size: 13px; }
        .form-group .req { color: var(--aucom-orange); }
        .form-group input[type=text], .form-group input[type=date], .form-group textarea {
            width: 100%; padding: 10px; border: 1px solid #cfcac3; border-radius: 4px;
            font-family: inherit; font-size: 14px; background: var(--white); box-sizing: border-box; }
        .form-group textarea { min-height: 80px; resize: vertical; }
        .form-group input:focus, .form-group textarea:focus { outline: none; border-color: var(--aucom-orange); }
        .btn { width: 100%; background: var(--aucom-orange); color: var(--white); padding: 11px;
               border: none; border-radius: 4px; cursor: pointer; font-family: inherit;
               font-size: 15px; font-weight: 700; margin-top: 8px; }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        .error { background: #fdf0e8; border: 1px solid var(--aucom-orange); color: #b34708;
                 border-radius: 4px; padding: 10px 12px; font-size: 13px; margin-bottom: 16px; display: none; }
        .links { display: flex; justify-content: space-between; margin-top: 18px; font-size: 13px; }
        .links a { color: var(--aucom-grey); text-decoration: none; }
        .links a:hover { color: var(--aucom-orange); }
        .success { text-align: center; }
        .success .check { font-size: 46px; color: var(--aucom-orange); margin-bottom: 10px; }
        .success p { color: var(--aucom-grey); font-size: 14px; margin-bottom: 12px; }
        .btn-secondary { display: block; text-decoration: none; text-align: center; background: var(--white);
            color: var(--aucom-grey); border: 1px solid #cfcac3; padding: 11px; border-radius: 4px;
            font-weight: 700; font-size: 15px; margin-top: 12px; }
        .btn-secondary:hover { border-color: var(--aucom-orange); color: var(--aucom-orange); }
        .hidden { display: none; }
    </style>
</head>
<body>
    <div class="card">
        <img class="logo" src="/static/img/Logo_Primary_Light.png" alt="AuCom">
        <div id="formView">
            <h1>👋 Neues Offboarding</h1>
            <p class="subtitle">Fall für eine austretende Person anlegen. Die Aufgaben
               kommen aus der Vorlage und werden anschließend abgehakt.</p>
            <div id="errorBox" class="error"></div>
            <div class="form-group">
                <label>Name der austretenden Person <span class="req">*</span></label>
                <input type="text" id="name" maxlength="200">
            </div>
            <div class="form-group">
                <label>Austrittsdatum</label>
                <input type="date" id="austrittsdatum">
            </div>
            <div class="form-group">
                <label>Notiz</label>
                <textarea id="notiz" maxlength="2000"></textarea>
            </div>
            <button class="btn" id="submitBtn" onclick="submitOffboarding()">Fall anlegen</button>
            <div class="links">
                <a href="/offboarding">← Übersicht</a>
                {% if auth_logout_url %}<a href="{{ auth_logout_url }}">Abmelden</a>{% endif %}
            </div>
        </div>
        <div id="successView" class="success hidden">
            <div class="check">✓</div>
            <h1>Angelegt</h1>
            <p id="offNr"></p>
            <a class="btn-secondary" href="/offboarding">Zur Übersicht</a>
        </div>
    </div>
    <script src="/static/js/common.js"></script>
    <script>
        function showError(text) {
            const el = document.getElementById('errorBox');
            el.textContent = text; el.style.display = 'block';
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        async function submitOffboarding() {
            document.getElementById('errorBox').style.display = 'none';
            const btn = document.getElementById('submitBtn');
            btn.disabled = true;
            try {
                const resp = await apiFetch('/api/offboarding', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        name: document.getElementById('name').value,
                        austrittsdatum: document.getElementById('austrittsdatum').value,
                        notiz: document.getElementById('notiz').value,
                    })
                });
                const data = await resp.json().catch(() => ({}));
                if (resp.ok) {
                    document.getElementById('formView').classList.add('hidden');
                    document.getElementById('successView').classList.remove('hidden');
                    document.getElementById('offNr').textContent = data.nr ? ('Offboarding #' + data.nr) : '';
                    window.scrollTo({ top: 0 });
                } else { showError(data.error || 'Anlegen fehlgeschlagen.'); }
            } catch (e) { showError('Netzwerkfehler.'); }
            finally { btn.disabled = false; }
        }
    </script>
</body>
</html>
```

- [ ] **Step 5: `templates/offboarding.html` erstellen** (Übersicht + Detail-Modal mit nach Bucket gruppierten, abhakbaren Tasks):

```html
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Offboarding – IT Support Tickets</title>
    <link rel="stylesheet" href="/static/css/aucom.css">
    <style>
        @font-face {
            font-family: 'DIN Round Pro';
            src: url('/static/fonts/DINRoundPro-Medi.woff2') format('woff2'),
                 url('/static/fonts/DINRoundPro-Medi.woff') format('woff');
            font-weight: 500; font-style: normal; font-display: swap;
        }
        :root { --aucom-grey: #696158; --aucom-orange: #EB5D0B;
                --aucom-light: #ECEBE9; --white: #FFFFFF; --black: #000000; }
        body { font-family: 'DIN Round Pro', Arial, sans-serif;
               background: var(--aucom-light); color: var(--black); padding: 24px; }
        .container { max-width: 900px; margin: 0 auto; }
        header { margin-bottom: 14px; }
        h1 { color: var(--aucom-grey); font-size: 22px; margin-bottom: 4px; }
        header p { color: var(--aucom-grey); font-size: 13px; }
        .btn-nav { display: inline-block; margin-top: 10px; margin-right: 8px; background: var(--white);
                   color: var(--aucom-grey); border: 1px solid #cfcac3; border-radius: 4px;
                   padding: 8px 14px; text-decoration: none; font-size: 13px; }
        .btn-nav:hover { border-color: var(--aucom-orange); color: var(--aucom-orange); }
        .filters { display: flex; gap: 8px; flex-wrap: wrap; margin: 14px 0; }
        .filter-btn { background: var(--white); border: 1px solid #cfcac3; border-radius: 4px;
                      padding: 6px 12px; font-family: inherit; font-size: 13px; cursor: pointer; color: var(--aucom-grey); }
        .filter-btn.active { background: var(--aucom-orange); color: var(--white); border-color: var(--aucom-orange); }
        .row { background: var(--white); border-left: 3px solid var(--aucom-orange);
               border-radius: 4px; padding: 12px 14px; margin-bottom: 8px; cursor: pointer; }
        .row .head { display: flex; gap: 10px; flex-wrap: wrap; align-items: baseline; }
        .row .nr { color: var(--aucom-grey); font-weight: 700; }
        .row .name { font-weight: 700; }
        .row .meta { color: var(--aucom-grey); font-size: 12px; margin-top: 4px; }
        .status-badge { font-size: 12px; padding: 2px 8px; border-radius: 4px; border: 1px solid #cfcac3; }
        .status-offen { background: var(--aucom-orange); color: var(--white); border-color: var(--aucom-orange); }
        .status-inbearbeitung { background: var(--white); color: var(--aucom-orange); border-color: var(--aucom-orange); }
        .status-erledigt { background: var(--aucom-grey); color: var(--white); border-color: var(--aucom-grey); }
        .progress { color: var(--aucom-grey); font-size: 12px; }
        .empty { color: var(--aucom-grey); text-align: center; padding: 40px 0; }
        .app-version { text-align: center; color: var(--aucom-grey); font-size: 11px; opacity: 0.6; margin-top: 24px; }
        .modal-overlay { position: fixed; inset: 0; background: rgba(40,36,32,0.5);
                         display: none; align-items: flex-start; justify-content: center;
                         padding: 40px 16px; z-index: 1000; overflow-y: auto; }
        .modal-overlay.open { display: flex; }
        .modal { background: var(--white); border-radius: 6px; width: 100%; max-width: 680px;
                 box-shadow: 0 10px 40px rgba(0,0,0,0.28); }
        .modal-head { display: flex; justify-content: space-between; align-items: flex-start;
                      padding: 16px 20px; background: var(--aucom-light); border-bottom: 1px solid #e2ddd6; }
        .modal-head h2 { color: var(--aucom-grey); font-size: 18px; }
        .modal-close { background: transparent; border: none; font-size: 24px; color: var(--aucom-grey); cursor: pointer; }
        .modal-body { padding: 20px; }
        .bucket { margin-bottom: 18px; }
        .bucket h3 { color: var(--aucom-grey); font-size: 14px; text-transform: uppercase;
                     letter-spacing: 0.03em; margin-bottom: 8px; border-bottom: 1px solid #e2ddd6; padding-bottom: 4px; }
        .task { border-left: 3px solid #cfcac3; padding: 8px 12px; margin-bottom: 8px; background: #faf9f7; border-radius: 4px; }
        .task.done { border-left-color: #5a9e5a; }
        .task .top { display: flex; align-items: flex-start; gap: 8px; }
        .task .titel { font-weight: 700; font-size: 14px; }
        .task .steps { font-size: 13px; color: var(--black); white-space: pre-wrap; margin: 4px 0 4px 24px; }
        .task .detail { margin: 6px 0 0 24px; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
        .task label { display: block; font-size: 11px; color: var(--aucom-grey); margin-bottom: 2px; }
        .task input[type=text], .task input[type=date], .task textarea {
            width: 100%; padding: 6px 8px; border: 1px solid #cfcac3; border-radius: 4px;
            font-family: inherit; font-size: 13px; box-sizing: border-box; }
        .task textarea { min-height: 44px; resize: vertical; grid-column: 1 / -1; }
        .savebar { position: sticky; bottom: 0; background: var(--white); padding: 12px 0 0;
                   display: flex; gap: 10px; align-items: center; }
        .btn { background: var(--aucom-orange); color: var(--white); padding: 10px 18px; border: none;
               border-radius: 4px; cursor: pointer; font-family: inherit; font-size: 14px; font-weight: 700; }
        .savehint { font-size: 12px; color: var(--aucom-grey); }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>👋 Offboarding</h1>
            <p>Checklisten für austretende Mitarbeiter.</p>
            <a href="/dashboard" class="btn-nav">← Zurück zum Dashboard</a>
            <a href="/offboarding/neu" class="btn-nav">+ Neues Offboarding</a>
            {% if is_admin %}<a href="/offboarding/vorlage" class="btn-nav">⚙️ Vorlage bearbeiten</a>{% endif %}
        </header>
        <div class="filters" id="filters"></div>
        <div id="list"><div class="empty">Lade…</div></div>
    </div>

    <div class="modal-overlay" id="modal">
        <div class="modal">
            <div class="modal-head">
                <h2 id="modalTitle"></h2>
                <button class="modal-close" onclick="closeModal()">×</button>
            </div>
            <div class="modal-body" id="modalBody"></div>
        </div>
    </div>

    <footer class="app-version">Version {{ app_version }}</footer>
    <script src="/static/js/common.js"></script>
    <script>
        const STATUS = {{ status_list|tojson }};
        const BUCKETS = {{ buckets|tojson }};
        let items = [];
        let filter = 'Alle';
        let current = null;  // offen im Modal

        function escapeHtml(s) {
            return String(s == null ? '' : s)
                .replaceAll('&', '&amp;').replaceAll('<', '&lt;')
                .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
        }
        function fmtDate(iso) {
            if (!iso) return '';
            const [y, m, d] = String(iso).split('-');
            return (d && m && y) ? `${d}.${m}.${y}` : iso;
        }
        function statusClass(s) { return 'status-' + (s || '').toLowerCase().replaceAll(' ', ''); }
        function progress(o) {
            const t = o.tasks || [];
            return `${t.filter(x => x.erledigt).length}/${t.length}`;
        }

        function renderFilters() {
            const el = document.getElementById('filters');
            const opts = ['Alle', ...STATUS];
            el.innerHTML = opts.map(s =>
                `<button class="filter-btn${filter === s ? ' active' : ''}" onclick="setFilter('${s}')">${escapeHtml(s)}</button>`
            ).join('');
        }
        function setFilter(s) { filter = s; renderFilters(); renderList(); }

        function renderList() {
            const el = document.getElementById('list');
            const shown = items.filter(o => filter === 'Alle' || o.status === filter);
            if (!shown.length) { el.innerHTML = '<div class="empty">Keine Fälle.</div>'; return; }
            shown.sort((a, b) => (b.nr || 0) - (a.nr || 0));
            el.innerHTML = shown.map(o => `
                <div class="row" onclick="openModal('${o.id}')">
                    <div class="head">
                        <span class="nr">#${o.nr}</span>
                        <span class="name">${escapeHtml(o.name || '(ohne Namen)')}</span>
                        <span class="status-badge ${statusClass(o.status)}">${escapeHtml(o.status)}</span>
                        <span class="progress">${progress(o)} erledigt</span>
                    </div>
                    <div class="meta">Austritt: ${escapeHtml(fmtDate(o.austrittsdatum))} · angelegt von ${escapeHtml(o.erstellt_von || '')}</div>
                </div>`).join('');
        }

        // Sammelt den aktuellen Task-Zustand aus dem Modal.
        function collectTasks() {
            return current.tasks.map((t, i) => ({
                erledigt: document.getElementById(`erl-${i}`).checked,
                notiz: document.getElementById(`notiz-${i}`).value,
                deadline: document.getElementById(`dl-${i}`).value,
                ansprechpartner: document.getElementById(`ap-${i}`).value
                    .split(/[;,]/).map(s => s.trim()).filter(Boolean),
            }));
        }

        function taskHtml(t, i) {
            return `<div class="task ${t.erledigt ? 'done' : ''}" id="task-${i}">
                <div class="top">
                    <input type="checkbox" id="erl-${i}" ${t.erledigt ? 'checked' : ''}
                           onchange="document.getElementById('task-${i}').classList.toggle('done', this.checked)">
                    <span class="titel">${escapeHtml(t.titel)}</span>
                </div>
                <div class="steps">${escapeHtml(t.arbeitsschritte)}</div>
                <div class="detail">
                    <div><label>Ansprechpartner (mit ; trennen)</label>
                        <input type="text" id="ap-${i}" value="${escapeHtml((t.ansprechpartner || []).join('; '))}"></div>
                    <div><label>Deadline</label>
                        <input type="date" id="dl-${i}" value="${escapeHtml(t.deadline || '')}"></div>
                    <textarea id="notiz-${i}" placeholder="Notiz">${escapeHtml(t.notiz || '')}</textarea>
                </div>
            </div>`;
        }

        function openModal(id) {
            const o = items.find(x => x.id === id);
            if (!o) return;
            current = o;
            document.getElementById('modalTitle').textContent = `#${o.nr} ${o.name}`;
            const groups = [...BUCKETS, ''];  // definierte Buckets, leere zuletzt
            let html = '';
            groups.forEach(b => {
                const tasksInBucket = o.tasks
                    .map((t, i) => ({ t, i }))
                    .filter(x => (x.t.bucket || '') === b);
                if (!tasksInBucket.length) return;
                html += `<div class="bucket"><h3>${escapeHtml(b || 'Allgemein')}</h3>
                    ${tasksInBucket.map(x => taskHtml(x.t, x.i)).join('')}</div>`;
            });
            html += `<div class="savebar">
                <button class="btn" onclick="saveCase()">Speichern</button>
                <span class="savehint" id="savehint"></span></div>`;
            document.getElementById('modalBody').innerHTML = html;
            document.getElementById('modal').classList.add('open');
        }
        function closeModal() { document.getElementById('modal').classList.remove('open'); current = null; }

        async function saveCase() {
            const hint = document.getElementById('savehint');
            try {
                const resp = await apiFetch(`/api/offboarding/${current.id}`, {
                    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ tasks: collectTasks() })
                });
                if (resp.ok) {
                    await loadList();
                    closeModal();
                } else {
                    const data = await resp.json().catch(() => ({}));
                    hint.textContent = data.error || 'Speichern fehlgeschlagen.';
                }
            } catch (e) { hint.textContent = 'Netzwerkfehler.'; }
        }

        async function loadList() {
            try {
                const resp = await apiFetch('/api/offboarding');
                items = resp.ok ? await resp.json() : [];
            } catch (e) { items = []; }
            renderFilters();
            renderList();
        }
        loadList();
    </script>
</body>
</html>
```

- [ ] **Step 6: Tests grün**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: PASS (alle Kern-Tests).

- [ ] **Step 7: Smoke-Test der Seiten + Commit**

Run: `python -m pytest -q` (volle Suite grün).
Optional manuell: `python dev.py`, dann `/offboarding`, `/offboarding/neu` aufrufen.

```bash
git add dev.py templates/offboarding_neu.html templates/offboarding.html tests/test_offboarding.py
git commit -m "Offboarding: Kern (Fall anlegen, Auto-Status, Übersicht+Detail)"
```

---

### Task 3: Admin-Vorlagen-Editor

**Files:**
- Modify: `dev.py` (nach `api_offboarding_update`, in der Offboarding-Sektion)
- Create: `templates/offboarding_vorlage.html`
- Test: `tests/test_offboarding.py` (ergänzen)

**Interfaces:**
- Consumes: `dev.get_offboarding_vorlage`, `db.set_kv`, `admin_required`, `OFFBOARDING_BUCKETS`, `MAX_OFFBOARDING_TEXT`, `MAX_OFFBOARDING_NAME`.
- Produces:
  - `dev.validate_offboarding_vorlage(tasks) -> str|None`
  - `dev._normalize_offboarding_vorlage(tasks) -> list[dict]`
  - Routen: `GET /offboarding/vorlage`, `GET /api/offboarding/vorlage`, `PUT /api/offboarding/vorlage`

- [ ] **Step 1: Failing tests ergänzen** — an `tests/test_offboarding.py` anhängen:

```python
# --- Phase 3: Vorlagen-Editor ---

@pytest.fixture(autouse=True)
def _reset_offboarding_vorlage():
    dev.db.set_kv("offboarding_vorlage", None)
    yield
    dev.db.set_kv("offboarding_vorlage", None)


MINI_VORLAGE = [{"bucket": "Lizenzen", "titel": "Test-Task",
                 "arbeitsschritte": "• Schritt", "ansprechpartner": ["a@aucom.com"],
                 "notiz": ""}]


def test_vorlage_get_returns_default(client):
    r = client.get("/api/offboarding/vorlage")
    assert r.status_code == 200
    assert any(t["titel"] == "Mail an Vorgesetzten" for t in r.get_json())


def test_vorlage_save_valid(client):
    r = client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE})
    assert r.status_code == 200
    assert dev.get_offboarding_vorlage()[0]["titel"] == "Test-Task"


def test_saved_vorlage_drives_new_case(client):
    client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE})
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert len(entry["tasks"]) == 1
    assert entry["tasks"][0]["titel"] == "Test-Task"


def test_vorlage_empty_rejected(client):
    assert client.put("/api/offboarding/vorlage", json={"tasks": []}).status_code == 400


def test_vorlage_task_without_titel_rejected(client):
    bad = [{"bucket": "", "titel": "  ", "arbeitsschritte": "", "ansprechpartner": [], "notiz": ""}]
    assert client.put("/api/offboarding/vorlage", json={"tasks": bad}).status_code == 400
```

- [ ] **Step 2: Tests rot**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: FAIL (Routen fehlen). (Die `_reset_offboarding_vorlage`-Fixture greift ab jetzt für alle Tests der Datei — das ist gewollt.)

- [ ] **Step 3: `dev.py` — Validierung + Editor-Routen** (nach `api_offboarding_update` einfügen):

```python
def validate_offboarding_vorlage(tasks):
    """Returns an error string or None for an offboarding template."""
    if not isinstance(tasks, list) or not tasks:
        return "Die Vorlage braucht mindestens eine Aufgabe."
    for t in tasks:
        if not isinstance(t, dict):
            return "Ungültige Aufgabe."
        if not isinstance(t.get("titel"), str) or not t["titel"].strip():
            return "Jede Aufgabe braucht einen Titel."
        if len(t["titel"]) > MAX_OFFBOARDING_NAME:
            return "Aufgaben-Titel zu lang."
        for key in ("bucket", "arbeitsschritte", "notiz"):
            val = t.get(key, "")
            if val is not None and not isinstance(val, str):
                return f"Feld „{key}“ muss Text sein."
        ap = t.get("ansprechpartner", [])
        if not isinstance(ap, list) or any(not isinstance(x, str) for x in ap):
            return "Ansprechpartner müssen eine Liste von Texten sein."
    return None


def _normalize_offboarding_vorlage(tasks):
    """Coerce a validated template into the canonical task shape."""
    return [{
        "bucket": (t.get("bucket") or "").strip(),
        "titel": t["titel"].strip(),
        "arbeitsschritte": (t.get("arbeitsschritte") or "").strip()[:MAX_OFFBOARDING_TEXT],
        "ansprechpartner": [str(x).strip()[:MAX_OFFBOARDING_NAME]
                            for x in (t.get("ansprechpartner") or []) if str(x).strip()],
        "notiz": (t.get("notiz") or "").strip()[:MAX_OFFBOARDING_TEXT],
    } for t in tasks]


@app.route('/offboarding/vorlage')
@admin_required
def offboarding_vorlage_editor():
    """Admin editor for the offboarding task template."""
    return render_template('offboarding_vorlage.html',
                           vorlage=get_offboarding_vorlage(),
                           buckets=OFFBOARDING_BUCKETS)


@app.route('/api/offboarding/vorlage', methods=['GET'])
@admin_required
def api_offboarding_vorlage_get():
    return jsonify(get_offboarding_vorlage())


@app.route('/api/offboarding/vorlage', methods=['PUT'])
@admin_required
def api_offboarding_vorlage_put():
    data = request.get_json(silent=True)
    tasks = data.get("tasks") if isinstance(data, dict) else None
    err = validate_offboarding_vorlage(tasks)
    if err:
        return jsonify({"error": err}), 400
    clean = _normalize_offboarding_vorlage(tasks)
    db.set_kv("offboarding_vorlage", clean)
    audit("Offboarding-Vorlage geändert", f"{len(clean)} Aufgabe(n)")
    return jsonify(clean)
```

- [ ] **Step 4: `templates/offboarding_vorlage.html` erstellen:**

```html
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Offboarding-Vorlage bearbeiten – IT Support Tickets</title>
    <link rel="stylesheet" href="/static/css/aucom.css">
    <style>
        @font-face {
            font-family: 'DIN Round Pro';
            src: url('/static/fonts/DINRoundPro-Medi.woff2') format('woff2'),
                 url('/static/fonts/DINRoundPro-Medi.woff') format('woff');
            font-weight: 500; font-style: normal; font-display: swap;
        }
        :root { --aucom-grey: #696158; --aucom-orange: #EB5D0B;
                --aucom-light: #ECEBE9; --white: #FFFFFF; --black: #000000; }
        body { font-family: 'DIN Round Pro', Arial, sans-serif;
               background: var(--aucom-light); color: var(--black); padding: 24px; }
        .container { max-width: 820px; margin: 0 auto; }
        h1 { color: var(--aucom-grey); font-size: 22px; margin-bottom: 4px; }
        header p { color: var(--aucom-grey); font-size: 13px; }
        .btn-nav { display: inline-block; margin: 10px 8px 0 0; background: var(--white);
                   color: var(--aucom-grey); border: 1px solid #cfcac3; border-radius: 4px;
                   padding: 8px 14px; text-decoration: none; font-size: 13px; }
        .btn-nav:hover { border-color: var(--aucom-orange); color: var(--aucom-orange); }
        .field { background: var(--white); border-radius: 4px; border-left: 3px solid var(--aucom-orange);
                 padding: 14px; margin-bottom: 10px; }
        .field .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
        .field label { display: block; font-size: 12px; color: var(--aucom-grey); margin-bottom: 3px; }
        .field input[type=text], .field select, .field textarea {
            width: 100%; padding: 7px 9px; border: 1px solid #cfcac3; border-radius: 4px;
            font-family: inherit; font-size: 14px; background: var(--white); box-sizing: border-box; }
        .field textarea { min-height: 60px; resize: vertical; }
        .field .full { grid-column: 1 / -1; }
        .field .actions { margin-top: 10px; display: flex; gap: 8px; }
        .mini { background: var(--white); border: 1px solid #cfcac3; border-radius: 4px;
                padding: 5px 10px; font-family: inherit; font-size: 13px; cursor: pointer; color: var(--aucom-grey); }
        .mini:hover { border-color: var(--aucom-orange); color: var(--aucom-orange); }
        .btn { background: var(--aucom-orange); color: var(--white); padding: 11px 18px; border: none;
               border-radius: 4px; cursor: pointer; font-family: inherit; font-size: 15px; font-weight: 700; }
        .msg { border-radius: 4px; padding: 10px 12px; font-size: 13px; margin: 12px 0; display: none; }
        .msg.err { background: #fdf0e8; border: 1px solid var(--aucom-orange); color: #b34708; }
        .msg.ok { background: #eaf5ea; border: 1px solid #5a9e5a; color: #2f6b2f; }
        .app-version { text-align: center; color: var(--aucom-grey); font-size: 11px; opacity: 0.6; margin-top: 24px; }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>⚙️ Offboarding-Vorlage bearbeiten</h1>
            <p>Aufgaben pflegen. Änderungen gelten für neu angelegte Fälle.</p>
            <a href="/offboarding" class="btn-nav">← Zurück zur Übersicht</a>
        </header>
        <div id="msg" class="msg"></div>
        <div id="tasks"></div>
        <div style="margin-top:14px; display:flex; gap:10px; flex-wrap:wrap;">
            <button class="mini" onclick="addTask()">+ Aufgabe hinzufügen</button>
            <button class="btn" onclick="save()">Speichern</button>
        </div>
    </div>
    <footer class="app-version">Version {{ app_version }}</footer>
    <script src="/static/js/common.js"></script>
    <script>
        const BUCKETS = {{ buckets|tojson }};
        let tasks = JSON.parse(JSON.stringify({{ vorlage|tojson }}));

        function esc(s) {
            return String(s == null ? '' : s)
                .replaceAll('&', '&amp;').replaceAll('<', '&lt;')
                .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
        }
        function setField(i, k, v) { tasks[i][k] = v; }
        function setAnsprech(i, text) {
            tasks[i].ansprechpartner = text.split(/[;,\n]/).map(s => s.trim()).filter(Boolean);
        }
        function addTask() {
            tasks.push({ bucket: '', titel: '', arbeitsschritte: '', ansprechpartner: [], notiz: '' });
            render();
        }
        function removeTask(i) { tasks.splice(i, 1); render(); }
        function move(i, d) {
            const j = i + d;
            if (j < 0 || j >= tasks.length) return;
            [tasks[i], tasks[j]] = [tasks[j], tasks[i]];
            render();
        }

        function render() {
            const host = document.getElementById('tasks');
            const bucketOpts = ['', ...BUCKETS];
            host.innerHTML = tasks.map((t, i) => {
                const opts = bucketOpts.map(b =>
                    `<option value="${esc(b)}"${(t.bucket || '') === b ? ' selected' : ''}>${esc(b || '(Allgemein)')}</option>`).join('');
                return `<div class="field">
                    <div class="grid">
                        <div><label>Bucket</label>
                            <select onchange="setField(${i}, 'bucket', this.value)">${opts}</select></div>
                        <div><label>Titel</label>
                            <input type="text" value="${esc(t.titel)}" oninput="setField(${i}, 'titel', this.value)"></div>
                        <div class="full"><label>Arbeitsschritte</label>
                            <textarea oninput="setField(${i}, 'arbeitsschritte', this.value)">${esc(t.arbeitsschritte)}</textarea></div>
                        <div class="full"><label>Ansprechpartner (mit ; trennen)</label>
                            <input type="text" value="${esc((t.ansprechpartner || []).join('; '))}" oninput="setAnsprech(${i}, this.value)"></div>
                        <div class="full"><label>Standard-Notiz (optional)</label>
                            <textarea oninput="setField(${i}, 'notiz', this.value)">${esc(t.notiz)}</textarea></div>
                    </div>
                    <div class="actions">
                        <button class="mini" onclick="move(${i}, -1)">↑</button>
                        <button class="mini" onclick="move(${i}, 1)">↓</button>
                        <button class="mini" onclick="removeTask(${i})">✕ Entfernen</button>
                    </div>
                </div>`;
            }).join('');
        }

        function showMsg(text, isErr) {
            const el = document.getElementById('msg');
            el.textContent = text;
            el.className = 'msg ' + (isErr ? 'err' : 'ok');
            el.style.display = 'block';
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        async function save() {
            try {
                const resp = await apiFetch('/api/offboarding/vorlage', {
                    method: 'PUT', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ tasks })
                });
                const data = await resp.json().catch(() => ({}));
                if (resp.ok) { tasks = data; render(); showMsg('Gespeichert.', false); }
                else { showMsg(data.error || 'Speichern fehlgeschlagen.', true); }
            } catch (e) { showMsg('Netzwerkfehler.', true); }
        }

        render();
    </script>
</body>
</html>
```

- [ ] **Step 5: Tests grün**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: PASS.

- [ ] **Step 6: Volle Suite + Commit**

```bash
python -m pytest -q
git add dev.py templates/offboarding_vorlage.html tests/test_offboarding.py
git commit -m "Offboarding: Admin-Vorlagen-Editor"
```

---

### Task 4: Retention — Onboarding-`geloest_am` + Sweep beider Module

**Files:**
- Modify: `dev.py` (`add_onboarding` ~1315; `api_onboarding_update` ~1374; neue Backfill-Funktion + Aufruf nach `_backfill_geloest_am()` ~287; `run_sweep` ~326)
- Test: `tests/test_offboarding.py` (ergänzen)

**Interfaces:**
- Consumes: `db.get_onboardings/save_onboardings`, `db.get_offboardings/save_offboardings`, `db.copy_onboardings_to_archive`, `db.copy_offboardings_to_archive`, `SWEEP_AFTER_DAYS`, `_data_lock`, `audit`.
- Produces:
  - Onboarding-Einträge tragen `geloest_am` (gesetzt bei Status „Erledigt", sonst `None`).
  - `dev._backfill_onboarding_geloest_am()` (bei Import aufgerufen).
  - `dev.run_sweep()` lagert zusätzlich erledigte On-/Offboardings > 90 Tage aus.

- [ ] **Step 1: Failing tests ergänzen** — an `tests/test_offboarding.py` anhängen:

```python
# --- Phase 4: Retention / Archiv ---

def test_onboarding_geloest_am_set_and_cleared(client):
    # Onboarding anlegen (Default-Form) und auf Erledigt/zurueck schalten
    ans = {"vorname": "A", "nachname": "B", "geburtsdatum": "1990-01-01",
           "startdatum": "2026-09-01", "job_titel": "Eng", "abteilung": "Marketing",
           "vorgesetzter": "C", "epicor_ref": "ab", "teams": "T",
           "notebook": ["Sonstiges"], "zubehoer": ["Maus"], "headset": "Nein",
           "arbeitsplatz": "Bestehend", "m365_lizenz": "Exchange Online (Nur Mailing)",
           "sonstige_infos": "-"}
    nid = client.post("/api/onboarding", json={"antworten": ans}).get_json()["id"]
    r = client.patch(f"/api/onboarding/{nid}", json={"status": "Erledigt"})
    assert r.get_json()["geloest_am"]
    r = client.patch(f"/api/onboarding/{nid}", json={"status": "Neu"})
    assert r.get_json()["geloest_am"] is None


def _resolve_offboarding_days_ago(case_id, days):
    old = (datetime.now() - timedelta(days=days)).isoformat()
    with dev._data_lock:
        items = db.get_offboardings()
        me = next(o for o in items if o["id"] == case_id)
        for t in me["tasks"]:
            t["erledigt"] = True
        me["status"] = "Erledigt"
        me["geloest_am"] = old
        db.save_offboardings(items)


def test_sweep_moves_old_resolved_offboarding(client):
    old_id = _new_case(client).get_json()["id"]
    _resolve_offboarding_days_ago(old_id, 91)
    fresh_id = _new_case(client).get_json()["id"]  # bleibt Offen

    dev.run_sweep()

    live_ids = {o["id"] for o in db.get_offboardings()}
    assert old_id not in live_ids
    assert fresh_id in live_ids
    assert any(o["id"] == old_id for o in db.get_archive_offboardings())
```

- [ ] **Step 2: Tests rot**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: FAIL (`geloest_am` bei Onboarding fehlt; Sweep lagert Offboarding nicht aus).

- [ ] **Step 3: `dev.py` — `add_onboarding` stempelt `geloest_am`**

In `add_onboarding` (Zeile ~1317) das `entry`-Dict um `geloest_am` ergänzen:

```python
    entry = {
        "id": uuid.uuid4().hex,
        "datum": datetime.now().isoformat(),
        "eingereicht_von": reporter_name(),
        "status": ONBOARDING_STATUS[0],
        "geloest_am": None,
        "antworten": _clean_onboarding_answers(form, answers),
    }
```

- [ ] **Step 4: `dev.py` — `api_onboarding_update` setzt/löscht `geloest_am`**

Im Statuswechsel-Block von `api_onboarding_update` (Zeile ~1389) ergänzen:

```python
        if 'status' in data and entry.get('status') != data['status']:
            entry['status'] = data['status']
            changes.append(f"Status: {data['status']}")
            entry['geloest_am'] = (datetime.now().isoformat()
                                   if data['status'] == "Erledigt" else None)
```

- [ ] **Step 5: `dev.py` — Backfill für bestehende erledigte Onboardings**

Nach `_backfill_geloest_am()` (Zeile ~287) einfügen:

```python
def _backfill_onboarding_geloest_am():
    """Onboardings that were already 'Erledigt' before geloest_am existed get
    stamped NOW - they expire 90 days after this deploy instead of immediately."""
    with _data_lock:
        items = db.get_onboardings()
        stamp = datetime.now().isoformat()
        changed = False
        for o in items:
            if o.get('status') == "Erledigt" and not o.get('geloest_am'):
                o['geloest_am'] = stamp
                changed = True
        if changed:
            db.save_onboardings(items)


_backfill_onboarding_geloest_am()
```

- [ ] **Step 6: `dev.py` — `run_sweep` erweitern**

Am Ende von `run_sweep` (nach dem Ticket-Audit-Block, Zeile ~349) ergänzen:

```python
    _sweep_records(db.get_onboardings, db.save_onboardings,
                   db.copy_onboardings_to_archive, "Onboarding(s)")
    _sweep_records(db.get_offboardings, db.save_offboardings,
                   db.copy_offboardings_to_archive, "Offboarding(s)")
```

Und direkt vor `run_sweep` (Zeile ~326) die Helferfunktion einfügen:

```python
def _sweep_records(get_live, save_live, copy_fn, label):
    """Move resolved onboarding/offboarding records older than SWEEP_AFTER_DAYS
    into the archive (no attachments). Copy-then-delete, like tickets."""
    cutoff = (datetime.now() - timedelta(days=SWEEP_AFTER_DAYS)).isoformat()
    with _data_lock:
        items = get_live()
        keep, move = [], []
        for it in items:
            if (it.get('status') == "Erledigt" and it.get('geloest_am')
                    and it['geloest_am'] < cutoff):
                move.append(it)
            else:
                keep.append(it)
        if move:
            copy_fn(move)
            save_live(keep)
    if move:
        audit("Langzeitarchiv", f"{len(move)} {label} ausgelagert", actor="System")
```

- [ ] **Step 7: Tests grün**

Run: `python -m pytest tests/test_offboarding.py tests/test_archive.py tests/test_onboarding.py -q`
Expected: PASS (bestehende Ticket-/Onboarding-Tests bleiben grün).

- [ ] **Step 8: Volle Suite + Commit**

```bash
python -m pytest -q
git add dev.py tests/test_offboarding.py
git commit -m "Offboarding+Onboarding: 90-Tage-Langzeitarchiv (Sweep + geloest_am)"
```

---

### Task 5: Dashboard-Umbau — Zählerkacheln durch On-/Offboarding-Kacheln ersetzen

**Files:**
- Modify: `templates/dashboard.html` (Nav-Zeile ~688-692; Summary ~700-707; JS `updateSummary` ~995-1001; Modul-Counts-Fetch ergänzen)
- Test: `tests/test_offboarding.py` (ergänzen)

**Interfaces:**
- Consumes: bestehende `apiFetch` (aus `common.js`), `/api/onboarding`, `/api/offboarding` (Team-only), `page`-Variable.
- Produces: klickbare Kacheln `count-onboarding`/`count-offboarding`; keine `count-fehler`/`count-aufgabe` mehr.

- [ ] **Step 1: Failing test ergänzen** — an `tests/test_offboarding.py` anhängen:

```python
# --- Phase 5: Dashboard ---

def test_dashboard_has_offboarding_tile_not_type_counters(client):
    html = client.get("/dashboard").get_data(as_text=True)
    assert 'id="count-offboarding"' in html
    assert 'id="count-onboarding"' in html
    assert 'id="count-fehler"' not in html
    assert 'id="count-aufgabe"' not in html
```

- [ ] **Step 2: Test rot**

Run: `python -m pytest tests/test_offboarding.py::test_dashboard_has_offboarding_tile_not_type_counters -q`
Expected: FAIL.

- [ ] **Step 3: Nav-Zeile — Onboarding-Button entfernen**

In `templates/dashboard.html` (Zeile ~688-692) den Onboarding-Nav-Link löschen:

```html
            <div class="header-nav">
                <a href="/archiv" class="btn-nav">📦 Archiv ansehen</a>
                <a href="/wissen" class="btn-nav">🧠 Wissensdatenbank</a>
            </div>
```

- [ ] **Step 4: Summary — Fehler/Aufgabe-Kacheln durch Module ersetzen**

In `templates/dashboard.html` die beiden Kacheln `stat-fehler` und `stat-aufgabe` (Zeile ~700-707) ersetzen durch:

```html
                {% if page != 'archiv' %}
                <div class="stat-box clickable" onclick="location.href='/onboarding'"
                     title="Zur Onboarding-Übersicht">
                    <div class="number" id="count-onboarding">0</div>
                    <div class="label">🧑‍💼 Onboarding</div>
                </div>
                <div class="stat-box clickable" onclick="location.href='/offboarding'"
                     title="Zur Offboarding-Übersicht">
                    <div class="number" id="count-offboarding">0</div>
                    <div class="label">👋 Offboarding</div>
                </div>
                {% endif %}
```

- [ ] **Step 5: JS — verwaiste Typ-Counter entfernen**

In `templates/dashboard.html` in `updateSummary` (Zeile ~997-1000) die drei Zeilen löschen:

```javascript
            const byTyp = summary.by_typ || {};
            document.getElementById('total-tickets').textContent = summary.total;
            document.getElementById('count-fehler').textContent = byTyp['Fehler'] || 0;
            document.getElementById('count-aufgabe').textContent = byTyp['Aufgabe'] || 0;
```

ersetzen durch (nur noch die Gesamtzahl):

```javascript
            document.getElementById('total-tickets').textContent = summary.total;
```

- [ ] **Step 6: JS — Modul-Counts laden**

In `templates/dashboard.html` direkt vor dem Aufruf, der die Ticketliste initial lädt (Ende des `<script>`-Blocks, vor `</script>`), einfügen:

```javascript
        // Offene On-/Offboarding-Faelle fuer die Dashboard-Kacheln (nur main).
        async function loadModuleCounts() {
            const obEl = document.getElementById('count-onboarding');
            const offEl = document.getElementById('count-offboarding');
            if (!obEl && !offEl) return;
            const openCount = list => list.filter(x => x.status !== 'Erledigt').length;
            try {
                if (obEl) {
                    const r = await apiFetch('/api/onboarding');
                    if (r.ok) obEl.textContent = openCount(await r.json());
                }
                if (offEl) {
                    const r = await apiFetch('/api/offboarding');
                    if (r.ok) offEl.textContent = openCount(await r.json());
                }
            } catch (e) { /* Kacheln bleiben auf 0 */ }
        }
        loadModuleCounts();
```

- [ ] **Step 7: Test grün**

Run: `python -m pytest tests/test_offboarding.py -q`
Expected: PASS.

- [ ] **Step 8: Manueller Smoke-Test + Commit**

Optional: `python dev.py`, `/dashboard` — Kacheln 🧑‍💼 Onboarding / 👋 Offboarding zeigen offene Zahl und öffnen die Übersichten.

```bash
python -m pytest -q
git add templates/dashboard.html tests/test_offboarding.py
git commit -m "Dashboard: On-/Offboarding-Kacheln statt Fehler/Aufgabe-Zähler"
```

---

### Task 6: (Optional) Langzeitarchiv-Ansicht in beiden Übersichten

Nur umsetzen, wenn archivierte Fälle in der App sichtbar bleiben sollen (sonst nur im Backup-Download). Read-only.

**Files:**
- Modify: `dev.py` (zwei GET-Routen in der jeweiligen Sektion)
- Modify: `templates/offboarding.html`, `templates/onboarding.html` (Nav-Toggle „Langzeitarchiv")
- Test: `tests/test_offboarding.py` (ergänzen)

**Interfaces:**
- Consumes: `db.get_archive_onboardings`, `db.get_archive_offboardings`, `team_required`.
- Produces: `GET /api/offboarding/archiv`, `GET /api/onboarding/archiv` (JSON-Listen, read-only).

- [ ] **Step 1: Failing test ergänzen** — an `tests/test_offboarding.py` anhängen:

```python
# --- Phase 6: Langzeitarchiv-Ansicht ---

def test_archive_api_lists_swept_offboarding(client):
    old_id = _new_case(client).get_json()["id"]
    _resolve_offboarding_days_ago(old_id, 91)
    dev.run_sweep()
    r = client.get("/api/offboarding/archiv")
    assert r.status_code == 200
    assert any(o["id"] == old_id for o in r.get_json())
```

- [ ] **Step 2: Test rot**

Run: `python -m pytest tests/test_offboarding.py::test_archive_api_lists_swept_offboarding -q`
Expected: FAIL (404).

- [ ] **Step 3: `dev.py` — Archiv-Routen**

In der Offboarding-Sektion (nach `api_offboarding_list`) ergänzen:

```python
@app.route('/api/offboarding/archiv', methods=['GET'])
@team_required
def api_offboarding_archive():
    return jsonify(db.get_archive_offboardings())
```

In der Onboarding-Sektion (nach `api_onboarding_list`, Zeile ~1371) ergänzen:

```python
@app.route('/api/onboarding/archiv', methods=['GET'])
@team_required
def api_onboarding_archive():
    return jsonify(db.get_archive_onboardings())
```

- [ ] **Step 4: `templates/offboarding.html` — Archiv-Toggle**

Im `<header>` nach dem „Neues Offboarding"-Link einen Toggle-Button ergänzen:

```html
            <a href="#" class="btn-nav" id="archiveToggle" onclick="toggleArchive(event)">🗄️ Langzeitarchiv</a>
```

Im `<script>` vor `loadList()` einfügen (nutzt die vorhandene `renderList`; im Archiv werden nur die Daten getauscht und das Speichern bleibt deaktiviert, da alte Fälle read-only sind):

```javascript
        let showArchive = false;
        function toggleArchive(ev) {
            ev.preventDefault();
            showArchive = !showArchive;
            document.getElementById('archiveToggle').textContent =
                showArchive ? '↩ Aktuelle Fälle' : '🗄️ Langzeitarchiv';
            loadList();
        }
```

Und in `loadList()` die URL abhängig vom Modus wählen:

```javascript
        async function loadList() {
            const url = showArchive ? '/api/offboarding/archiv' : '/api/offboarding';
            try {
                const resp = await apiFetch(url);
                items = resp.ok ? await resp.json() : [];
            } catch (e) { items = []; }
            renderFilters();
            renderList();
        }
```

(Der Detail-Dialog bleibt nutzbar; „Speichern" eines archivierten Falls würde am 404 der Live-PATCH-Route scheitern — für die read-only-Ansicht akzeptabel. Bei Bedarf `saveCase` im Archivmodus ausblenden.)

- [ ] **Step 5: `templates/onboarding.html` — Archiv-Toggle** (analog)

Im `<header>` nach dem `formular`-Link ergänzen:

```html
            <a href="#" class="btn-nav" id="archiveToggle" onclick="toggleArchive(event)">🗄️ Langzeitarchiv</a>
```

Im `<script>` vor `loadList()`:

```javascript
        let showArchive = false;
        function toggleArchive(ev) {
            ev.preventDefault();
            showArchive = !showArchive;
            document.getElementById('archiveToggle').textContent =
                showArchive ? '↩ Aktuelle' : '🗄️ Langzeitarchiv';
            loadList();
        }
```

Und `loadList()` anpassen:

```javascript
        async function loadList() {
            const url = showArchive ? '/api/onboarding/archiv' : '/api/onboarding';
            try {
                const resp = await apiFetch(url);
                items = resp.ok ? await resp.json() : [];
            } catch (e) { items = []; }
            renderFilters();
            renderList();
        }
```

- [ ] **Step 6: Tests grün + Commit**

```bash
python -m pytest -q
git add dev.py templates/offboarding.html templates/onboarding.html tests/test_offboarding.py
git commit -m "Offboarding+Onboarding: Langzeitarchiv-Ansicht (read-only)"
```

---

### Task 7: Release v1.3.0

**Files:**
- Modify: `version.py`, `CHANGELOG.md`, `HANDOVER.md`, `TODO.md`

- [ ] **Step 1: Version erhöhen** — `version.py`:

```python
__version__ = "1.3.0"
```

- [ ] **Step 2: CHANGELOG-Eintrag** — unter `## [Unreleased]` in `CHANGELOG.md` einfügen:

```markdown
## [1.3.0] – 2026-07-17

Neues Offboarding-Modul (App-interner Ersatz für den SharePoint-„Offboarding
Planner IT") und Langzeitarchivierung für On- und Offboarding.

### Hinzugefügt
- **Offboarding-Modul** (`/offboarding`, nur Team/Admin): Checkliste je
  austretender Person, deren Aufgaben aus einer **admin-editierbaren Vorlage**
  (`/offboarding/vorlage`) kommen. Pro Aufgabe abhakbar mit Notiz,
  Ansprechpartner und Deadline; der **Gesamt-Status** (Offen / In Bearbeitung /
  Erledigt) wird aus dem Fortschritt abgeleitet. Default-Vorlage aus dem
  bisherigen Planner übernommen.
- **Dashboard-Kacheln** „🧑‍💼 Onboarding" und „👋 Offboarding" (mit Zahl offener
  Fälle) als Einstieg.

### Geändert
- **Langzeitarchiv** umfasst jetzt auch **On- und Offboarding**: erledigte Fälle
  wandern – wie Tickets – nach 90 Tagen nach `archive.db`. Bestehende erledigte
  Onboardings werden dafür einmalig gestempelt.
- Dashboard: die Zählerkacheln „Fehler" und „Aufgaben" wurden durch die
  On-/Offboarding-Kacheln ersetzt; der bisherige Onboarding-Nav-Button entfällt.
```

- [ ] **Step 3: HANDOVER.md + TODO.md nachziehen** — Stand/nächste Schritte aktualisieren (Offboarding umgesetzt; neue App-Settings nicht nötig — Rollen wie bisher; Vorlage bei Bedarf im Admin-Editor anpassen).

- [ ] **Step 4: Release-Commit + Tag**

```bash
python -m pytest -q
git add version.py CHANGELOG.md HANDOVER.md TODO.md
git commit -m "v1.3.0: Offboarding-Modul + Langzeitarchiv für On-/Offboarding"
git tag v1.3.0
```

(Kein Push/PR ohne Rückfrage — siehe Global Constraints.)

---

## Self-Review

**Spec-Abdeckung:**
- Checklisten-Datenmodell (Vorlage + Fall-Snapshot) → Task 1 (Persistenz), Task 2 (`_instantiate_tasks`, `add_offboarding`). ✓
- Admin-editierbare Vorlage, CSV-Default → Task 2 (`DEFAULT_OFFBOARDING_VORLAGE`, `get_offboarding_vorlage`), Task 3 (Editor). ✓
- Pro Fall pflegbar: erledigt/notiz/ansprechpartner/deadline, titel/bucket/arbeitsschritte fest → Task 2 (`api_offboarding_update` merge) + Test `test_patch_keeps_titel_fixed_edits_details`. ✓
- Auto-Status inkl. Reopen → Task 2 (`_offboarding_status`, geloest_am) + Test `test_status_auto_from_progress`. ✓
- Nur Team/Admin → alle Routen `@team_required` / `@admin_required`. ✓
- Dashboard: Kacheln tauschen, Nav-Button raus → Task 5. ✓
- Retention 90 Tage, beide Module, Onboarding erstmals + Backfill → Task 4. ✓
- Langzeitarchiv-Ansicht (optional) → Task 6. ✓
- Version v1.3.0 + CHANGELOG → Task 7. ✓

**Placeholder-Scan:** Keine TBD/TODO; jeder Code-Step enthält vollständigen Code. ✓

**Typ-Konsistenz:** `_sweep_records(get_live, save_live, copy_fn, label)` in Task 4 nutzt die in Task 1 erzeugten `db.copy_onboardings_to_archive`/`db.copy_offboardings_to_archive` und `db.get/save_*`. PATCH-Body `{name, austrittsdatum, notiz, tasks:[…]}` deckt sich zwischen Server (Task 2) und Client `collectTasks()`/`saveCase()` (Task 2 Template) sowie Tests. Task-Feldnamen (`bucket, titel, arbeitsschritte, ansprechpartner, deadline, erledigt, notiz`) konsistent über Vorlage, Snapshot, Editor und UI. ✓
