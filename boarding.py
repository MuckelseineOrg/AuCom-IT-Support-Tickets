"""Onboarding and offboarding: forms, templates, validation and their
API.
"""
from flask import jsonify, redirect, render_template, request, url_for
import re
import uuid

import db
import auth
import notify
from core import app, _data_lock, berlin_now, utc_stamp
from auth import (admin_required, audit, current_user, hr_or, login_required,
                  reporter_name, team_required, _upn_titlecase,
                  user_can_onboard, user_in_team, user_is_admin, user_is_hr)
from notify import _de_date
from tickets import UNASSIGNED, _valid_date, claim_conflict, normalize_ticket


# ---------------------------------------------------------------------------
# Onboarding module (v1.2.0): app-internal replacement for the MS-Forms
# "IT-Onboarding". The field definition is admin-editable (kv-store); each
# submission is its own record with a simple status workflow.
# ---------------------------------------------------------------------------

ONBOARDING_STATUS = ["Neu", "In Bearbeitung", "Erledigt"]
ONBOARDING_FIELD_TYPES = ["text", "textarea", "datum",
                          "einfachauswahl", "mehrfachauswahl"]
MAX_ONBOARDING_FIELD_LEN = 2000
_ABTEILUNGEN = [
    "Business Unit - Products", "Marketing", "Sales Europe",
    "Sales Middle East & Africa", "Sales Asia",
    "Business Development & Sales Mining", "Production", "Business Unit - Metal",
    "Project Management", "Project Engineering", "Purchasing",
    "Business Unit - Service", "Accounting", "Team Assistance",
    "ERP / IT Management", "People & Culture", "Quality Management", "Logistics",
    "Production Internal", "Production Mechanic", "Production Electronic",
    "Material Management", "Manufacturing Engineering", "Commercial Sector",
]


def _ob_field(fid, label, typ, pflicht=True, hinweis="", optionen=None, bedingung=None):
    return {"id": fid, "label": label, "typ": typ, "pflicht": pflicht,
            "hinweis": hinweis, "optionen": optionen or [], "bedingung": bedingung}


# Default definition, seeded from the former MS-Form (fields 1-15, 17, 18;
# the VPN question, field 16, was dropped by request).
DEFAULT_ONBOARDING_FORM = [
    _ob_field("vorname", "Vorname", "text"),
    _ob_field("nachname", "Nachname", "text"),
    _ob_field("geburtsdatum", "Geburtsdatum", "datum"),
    _ob_field("startdatum", "Startdatum", "datum", hinweis="Datum des 1. Arbeitstags"),
    _ob_field("job_titel", "Job-Titel", "text", hinweis="auf Englisch"),
    _ob_field("abteilung", "Abteilung", "einfachauswahl", optionen=_ABTEILUNGEN),
    _ob_field("vorgesetzter", "Direkter Vorgesetzter", "text"),
    _ob_field("epicor_ref", "Referenzbenutzer Epicor", "text"),
    _ob_field("teams", "Mitgliedschaft in welchen Teams?", "textarea", pflicht=False),
    _ob_field("notebook", "Welches Notebook?", "mehrfachauswahl",
              optionen=["Normales office Notebook", "Sonstiges"]),
    _ob_field("zubehoer", "Zubehör", "mehrfachauswahl",
              optionen=["Smartphone", "Maus", "Tastatur", "Sonstiges"]),
    _ob_field("headset", "Headset?", "einfachauswahl", optionen=["Ja", "Nein"]),
    _ob_field("headset_typ", "Welches Headset?", "einfachauswahl",
              optionen=["Over Ear - Kabelgebunden", "Over Ear - Kabellos", "In Ear - Kabellos"],
              bedingung={"feld": "headset", "wert": "Ja"}),
    _ob_field("arbeitsplatz", "Arbeitsplatz", "einfachauswahl", optionen=["Bestehend", "Neu"]),
    _ob_field("arbeitsplatz_wo", "Wo ist der neue Arbeitsplatz?", "textarea",
              bedingung={"feld": "arbeitsplatz", "wert": "Neu"}),
    _ob_field("m365_lizenz", "Microsoft 365 Lizenz", "einfachauswahl",
              optionen=["Business Premium (Office Software + Teams)",
                        "Exchange Online (Nur Mailing)"]),
    _ob_field("sonstige_infos", "Sonstige Informationen", "textarea", pflicht=False),
]


def get_onboarding_form():
    """Admin-editable field definition; falls back to the default (seeded from
    the former MS-Form) when nothing is stored yet."""
    stored = db.get_kv("onboarding_form")
    if isinstance(stored, list) and stored:
        return stored
    return DEFAULT_ONBOARDING_FORM


def _field_visible(field, answers, form):
    """A conditional field only applies when its trigger field is itself
    visible and has the value; for a multiple-choice trigger the value must
    be among the ticked ones. A cycle counts as hidden. Same rule as
    isShown() in onboarding_neu.html."""
    by_id = {f["id"]: f for f in form}
    seen = set()
    while field.get("bedingung"):
        cond = field["bedingung"]
        if field["id"] in seen:
            return False
        seen.add(field["id"])
        value = answers.get(cond.get("feld"))
        if isinstance(value, list):
            hit = cond.get("wert") in value
        else:
            hit = ("" if value is None else str(value)) == cond.get("wert")
        if not hit:
            return False
        field = by_id.get(cond.get("feld"), {})
    return True


def validate_onboarding_answers(form, answers):
    """Returns an error string or None. Checks required (respecting conditions),
    option membership, dates and length."""
    if not isinstance(answers, dict):
        return "Ungültige Antworten."
    for field in form:
        if not _field_visible(field, answers, form):
            continue
        typ = field["typ"]
        raw = answers.get(field["id"])
        if typ == "mehrfachauswahl":
            if raw in (None, ""):
                values = []
            elif isinstance(raw, list):
                values = raw
            else:
                return f"Feld „{field['label']}“ muss eine Liste sein."
            if field["pflicht"] and not values:
                return f"Feld „{field['label']}“ ist erforderlich."
            if any(v not in field["optionen"] for v in values):
                return f"Ungültige Auswahl bei „{field['label']}“."
            if len(set(values)) != len(values):
                return f"Doppelte Auswahl bei „{field['label']}“."
            if any(len(str(v)) > MAX_ONBOARDING_FIELD_LEN for v in values):
                return f"Feld „{field['label']}“ zu lang."
        else:
            value = "" if raw is None else str(raw).strip()
            if field["pflicht"] and not value:
                return f"Feld „{field['label']}“ ist erforderlich."
            if value:
                if typ == "einfachauswahl" and value not in field["optionen"]:
                    return f"Ungültige Auswahl bei „{field['label']}“."
                if typ == "datum" and not _valid_date(value):
                    return f"Feld „{field['label']}“ muss ein Datum sein (JJJJ-MM-TT)."
                if len(value) > MAX_ONBOARDING_FIELD_LEN:
                    return f"Feld „{field['label']}“ zu lang."
    return None


def _clean_onboarding_answers(form, answers):
    """Keep only defined + currently visible fields; trim strings."""
    out = {}
    for field in form:
        if not _field_visible(field, answers, form):
            continue
        raw = answers.get(field["id"])
        if field["typ"] == "mehrfachauswahl":
            out[field["id"]] = [str(v) for v in raw] if isinstance(raw, list) else []
        else:
            out[field["id"]] = ("" if raw is None else str(raw).strip())[:MAX_ONBOARDING_FIELD_LEN]
    return out


# Checklist the team works through per submission, like offboarding: tasks
# from an admin-editable template, ticks per task and work step, the status
# follows from the ticks. The checklist helpers are in the offboarding part.
ONBOARDING_BUCKETS = ["Benutzer Zugänge", "Lizenzen", "Geräte", "Arbeitsplatz"]

# Starting point only; the admins adapt it under /onboarding/vorlage.
DEFAULT_ONBOARDING_VORLAGE = [
    {"bucket": "Benutzer Zugänge", "titel": "Benutzerkonto anlegen",
     "arbeitsschritte": "• Konto in Entra / M365 anlegen\n"
                        "• Mitgliedschaft in Teams laut Formular\n"
                        "• Epicor-Benutzer nach Referenzbenutzer anlegen",
     "notiz": ""},
    {"bucket": "Lizenzen", "titel": "Lizenzen zuweisen",
     "arbeitsschritte": "• Microsoft 365 Lizenz laut Formular", "notiz": ""},
    {"bucket": "Geräte", "titel": "Geräte vorbereiten",
     "arbeitsschritte": "• Notebook einrichten\n• Zubehör und Headset laut Formular",
     "notiz": ""},
    {"bucket": "Arbeitsplatz", "titel": "Arbeitsplatz einrichten",
     "arbeitsschritte": "• Arbeitsplatz laut Formular vorbereiten", "notiz": ""},
    {"bucket": "", "titel": "Übergabe am ersten Arbeitstag",
     "arbeitsschritte": "• Geräte und Zugangsdaten übergeben", "notiz": ""},
]


def get_onboarding_vorlage():
    """Admin-editable task template; falls back to the default."""
    stored = db.get_kv("onboarding_vorlage")
    if isinstance(stored, list) and stored:
        return stored
    return DEFAULT_ONBOARDING_VORLAGE


def migrate_onboarding_tasks():
    """One-off: submissions from before the checklist get tasks from the
    current template. A finished one gets them all ticked; the others keep
    their status until the first tick. Entries with tasks are left alone,
    so a second run changes nothing. Returns the number of entries."""
    with _data_lock:
        items = db.get_onboardings()
        old = [o for o in items if not isinstance(o.get('tasks'), list)]
        for o in old:
            o['tasks'] = _instantiate_tasks(get_onboarding_vorlage())
            if o.get('status') == "Erledigt":
                for t in o['tasks']:
                    t['erledigt'] = True
                    t['schritte'] = [True] * len(t['schritte'])
        if old:
            db.save_onboardings(items)
    return len(old)


def add_onboarding(answers):
    form = get_onboarding_form()
    tasks = _instantiate_tasks(get_onboarding_vorlage())
    entry = {
        "id": uuid.uuid4().hex,
        "datum": utc_stamp(),
        "eingereicht_von": reporter_name(),
        "status": _task_status(tasks, ONBOARDING_STATUS),
        "geloest_am": None,
        "antworten": _clean_onboarding_answers(form, answers),
        # The fields as they were when this was submitted. The form can be
        # edited later; the submission stays readable with its own labels.
        "felder": [{"id": f["id"], "label": f["label"], "typ": f["typ"]}
                   for f in form],
        "tasks": tasks,
    }
    with _data_lock:
        items = db.get_onboardings()
        entry["nr"] = db.next_onboarding_nr()
        items.append(entry)
        db.save_onboardings(items)
    name = f"{entry['antworten'].get('vorname', '')} {entry['antworten'].get('nachname', '')}".strip()
    audit("Onboarding eingereicht", f"#{entry['nr']} {name}".strip(), entry["id"])
    notify.notify_boarding_new("Onboarding", entry, name, "/onboarding")
    return entry


@app.route('/onboarding/neu')
def onboarding_neu():
    """Onboarding submission form (Abteilungsleiter, Team, Admin)."""
    if not user_can_onboard():
        return redirect(url_for('landing'))
    return render_template('onboarding_neu.html', form=get_onboarding_form())


@app.route('/api/onboarding', methods=['POST'])
@login_required
def api_onboarding_create():
    """Create an onboarding submission (Abteilungsleiter, Team, Admin)."""
    if not user_can_onboard():
        return jsonify({"error": "Nur für Abteilungsleiter, Team oder Admin"}), 403
    data = request.get_json(silent=True)
    answers = data.get("antworten") if isinstance(data, dict) else None
    if not isinstance(answers, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    err = validate_onboarding_answers(get_onboarding_form(), answers)
    if err:
        return jsonify({"error": err}), 400
    entry = add_onboarding(answers)
    return jsonify({"ok": True, "id": entry["id"], "nr": entry["nr"]}), 201


@app.route('/onboarding')
@team_required
def onboarding_overview():
    """Team overview of onboarding submissions."""
    return render_template('onboarding.html', form=get_onboarding_form(),
                           status_list=ONBOARDING_STATUS, is_admin=user_is_admin(),
                           buckets=ONBOARDING_BUCKETS, bearbeiter=auth.ASSIGNEES)


@app.route('/api/onboarding', methods=['GET'])
@team_required
def api_onboarding_list():
    return jsonify(db.get_onboardings())


@app.route('/api/onboarding/archiv', methods=['GET'])
@team_required
def api_onboarding_archive():
    return jsonify(db.get_archive_onboardings())


def _apply_boarding_assignment(entry, new_bearbeiter, changes):
    """Sets bearbeiter + the automatic info note (zuweisung_info) on an
    on-/offboarding case. Returns True when a non-empty new assignee was set
    (that triggers the notification)."""
    if (entry.get('bearbeiter') or '') == new_bearbeiter:
        return False
    entry['bearbeiter'] = new_bearbeiter
    if new_bearbeiter:
        actor = _upn_titlecase(current_user() or '')
        entry['zuweisung_info'] = (
            f"Zugewiesen an {new_bearbeiter} am "
            f"{berlin_now().strftime('%d.%m.%Y')} durch {actor}")
        changes.append(f"Bearbeiter: {new_bearbeiter}")
        return True
    entry['zuweisung_info'] = ""
    changes.append("Bearbeiter entfernt")
    return False


@app.route('/api/onboarding/<onboarding_id>', methods=['PATCH'])
@team_required
def api_onboarding_update(onboarding_id):
    """Team ticks tasks, writes task notes and sets the assignee (answers
    stay read-only). 'tasks' works as for offboarding (null = unchanged);
    status and geloest_am follow from the ticks."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if 'status' in data:
        return jsonify({"error": "Der Status ergibt sich aus den Aufgaben."}), 400
    if ('bearbeiter' in data and data['bearbeiter'] not in auth.ASSIGNEES
            and data['bearbeiter'] != UNASSIGNED):
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400
    with _data_lock:
        items = db.get_onboardings()
        entry = next((o for o in items if str(o['id']) == onboarding_id), None)
        if entry is None:
            return jsonify({"error": "Onboarding nicht gefunden"}), 404
        conflict = claim_conflict(entry, data)
        if conflict:
            return conflict
        changes = []
        assigned = False
        if 'tasks' in data:
            entry.setdefault('tasks', [])
            before = _task_snapshot(entry['tasks'])
            err = _apply_task_updates(entry['tasks'], data['tasks'])
            if err:
                return jsonify({"error": err}), 400
            task_lines = _task_changes(entry['tasks'], before)
            if task_lines:
                # Only ticks move the status: a submission from before the
                # checklist keeps its status when it is merely reassigned.
                changes += task_lines
                _set_task_status(entry, ONBOARDING_STATUS, changes)
        if 'bearbeiter' in data:
            assigned = _apply_boarding_assignment(entry, data['bearbeiter'],
                                                  changes)
        if changes:
            db.save_onboardings(items)
    name = f"{entry['antworten'].get('vorname', '')} {entry['antworten'].get('nachname', '')}".strip()
    if changes:
        audit("Onboarding geändert",
              f"#{entry.get('nr')} {name}: {', '.join(changes)}", onboarding_id)
    if assigned:
        notify.notify_boarding_assigned("Onboarding", entry, name, "/onboarding")
    return jsonify(entry)


_FORM_FIELD_ID_RE = re.compile(r'\A[a-z][a-z0-9_]*\Z')


def validate_form_definition(fields):
    """Returns an error string or None for an onboarding form definition."""
    if not isinstance(fields, list) or not fields:
        return "Das Formular braucht mindestens ein Feld."
    ids = {f.get("id") for f in fields if isinstance(f, dict)}
    seen = set()
    for f in fields:
        if not isinstance(f, dict):
            return "Ungültiges Feld."
        fid = f.get("id")
        if not isinstance(fid, str) or not _FORM_FIELD_ID_RE.match(fid):
            return "Feld-ID ungültig (nur Kleinbuchstaben, Ziffern, _; Start Buchstabe)."
        if fid in seen:
            return f"Doppelte Feld-ID „{fid}“."
        seen.add(fid)
        if not isinstance(f.get("label"), str) or not f["label"].strip():
            return "Jedes Feld braucht eine Beschriftung."
        if f.get("typ") not in ONBOARDING_FIELD_TYPES:
            return f"Unbekannter Feldtyp bei „{fid}“."
        if not isinstance(f.get("pflicht"), bool):
            return f"Pflicht muss true/false sein (Feld „{fid}“)."
        opts = f.get("optionen", [])
        if not isinstance(opts, list) or any(not isinstance(o, str) for o in opts):
            return f"Optionen müssen eine Liste von Texten sein (Feld „{fid}“)."
        if f["typ"] in ("einfachauswahl", "mehrfachauswahl") and not [o for o in opts if o.strip()]:
            return f"Auswahlfeld „{fid}“ braucht mindestens eine Option."
        cond = f.get("bedingung")
        if cond is not None:
            if (not isinstance(cond, dict) or cond.get("feld") not in ids
                    or cond.get("feld") == fid
                    or not isinstance(cond.get("wert"), str) or not cond.get("wert").strip()):
                return f"Ungültige Bedingung bei „{fid}“."
    # Conditions must not depend on each other in a circle (a -> b -> a):
    # such fields could never be shown.
    trigger_of = {f["id"]: f["bedingung"]["feld"] for f in fields if f.get("bedingung")}
    for fid in trigger_of:
        seen, cur = set(), fid
        while cur in trigger_of:
            if cur in seen:
                return f"Bedingungen bilden einen Kreis (Feld „{fid}“)."
            seen.add(cur)
            cur = trigger_of[cur]
    return None


def _normalize_form_definition(fields):
    """Coerce a validated definition into the canonical field shape."""
    out = []
    for f in fields:
        cond = f.get("bedingung")
        cond = {"feld": cond["feld"], "wert": cond["wert"]} if isinstance(cond, dict) else None
        out.append(_ob_field(
            f["id"].strip(), f["label"].strip(), f["typ"],
            pflicht=bool(f.get("pflicht", True)),
            hinweis=(f.get("hinweis") or "").strip(),
            optionen=[str(o).strip() for o in (f.get("optionen") or []) if str(o).strip()],
            bedingung=cond))
    return out


@app.route('/onboarding/formular')
@admin_required
def onboarding_editor():
    """Admin editor for the onboarding form definition."""
    return render_template('onboarding_editor.html', form=get_onboarding_form(),
                           feldtypen=ONBOARDING_FIELD_TYPES)


@app.route('/api/onboarding/form', methods=['GET'])
@admin_required
def api_onboarding_form_get():
    return jsonify(get_onboarding_form())


@app.route('/api/onboarding/form', methods=['PUT'])
@admin_required
def api_onboarding_form_put():
    data = request.get_json(silent=True)
    fields = data.get("felder") if isinstance(data, dict) else None
    err = validate_form_definition(fields)
    if err:
        return jsonify({"error": err}), 400
    clean = _normalize_form_definition(fields)
    db.set_kv("onboarding_form", clean)
    audit("Onboarding-Formular geändert", f"{len(clean)} Feld(er)")
    return jsonify(clean)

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

_AUTO_REPLY = (
    "Dear sender,\n\n"
    "Thank you for your message. Please be informed that [] is no longer with "
    "AuCom MCS GmbH & Co. KG.\n\n"
    "Your e-mail is not forwarded. For any inquiries please contact "
    "info@aucom.com or +49 2526 93880 0\n\n"
    "Thank you for your understanding.\n\nBest regards"
)


def _off_task(bucket, titel, arbeitsschritte, notiz=""):
    return {"bucket": bucket, "titel": titel, "arbeitsschritte": arbeitsschritte,
            "notiz": notiz}


# Default template seeded from "Offboarding Planner IT - BackUp.csv".
DEFAULT_OFFBOARDING_VORLAGE = [
    _off_task("", "Mail an Vorgesetzten",
              "• Hatte der Mitarbeiter weitere Zugänge auf externen Plattformen?\n"
              "• Was hatte der Mitarbeiter alles für Hardware?",
              notiz="(Abteilungsleiter)"),
    _off_task("Geräte Rückgabe", "Rückgabe Arbeitsmittel und -geräte",
              "• Rückgabe Laptop, Zubehör, Handy"),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Postfach umwandeln\n• Automatische Antwort erstellen",
              notiz=_AUTO_REPLY),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Anmeldung in M365 Admin Center sperren / in Entra prüfen"),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Epicor"),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• d.velop\n• Pipedrive\n• Tepcon - Instructor"),
    _off_task("Benutzer Zugänge", "Datenzugriffe und Zugänge sperren",
              "• Kenntnisse über Admin-Zugänge oder Shared User"),
    _off_task("Lizenzen", "Lizenzen entziehen", "• M365 Lizenzen"),
    _off_task("Lizenzen", "Lizenzen entziehen",
              "• Acrobat Pro\n• ChatGPT\n• CoPilot\n• Claude"),
    _off_task("Lizenzen", "Lizenzen entziehen",
              "• Watchguard deinstallieren\n• NinjaOne deinstallieren"),
    _off_task("Geräte Bereinigung", "Geräte zurücksetzen",
              "• iPhone zurücksetzen"),
    _off_task("Geräte Bereinigung", "Geräte zurücksetzen",
              "• Primären Benutzer entfernen\n• Laptop wipen"),
]


def get_offboarding_vorlage():
    """Admin-editable task template; falls back to the CSV-seeded default."""
    stored = db.get_kv("offboarding_vorlage")
    if isinstance(stored, list) and stored:
        return stored
    return DEFAULT_OFFBOARDING_VORLAGE


def _task_steps(task):
    """Work steps of a task: one per non-empty line of arbeitsschritte,
    without the leading bullet. Must match stepsOf() in offboarding.html."""
    lines = (l.strip().lstrip("•-").strip()
             for l in (task.get("arbeitsschritte") or "").split("\n"))
    return [l for l in lines if l]


def _instantiate_tasks(vorlage):
    """Snapshot the template into per-case tasks (titel/bucket/arbeitsschritte
    stay fixed; erledigt and one tick per work step are added, notiz starts
    from the template and stays editable per case)."""
    out = []
    for t in vorlage:
        out.append({
            "bucket": t.get("bucket", ""), "titel": t.get("titel", ""),
            "arbeitsschritte": t.get("arbeitsschritte", ""),
            "erledigt": False, "schritte": [False] * len(_task_steps(t)),
            "notiz": t.get("notiz", ""),
        })
    return out


def _task_changes(tasks, before):
    """Log lines for the ticks and notes that changed, compared with
    `before` (erledigt, schritte, notiz per task). A whole task that flips is
    one line, otherwise one line per step. Note texts are never copied."""
    lines = []
    for task, (was_done, was_steps, was_notiz) in zip(tasks, before):
        titel = task.get('titel') or "Aufgabe"
        steps = _task_steps(task)
        # Cases from before step ticks: their old step state follows erledigt.
        old = was_steps if len(was_steps) == len(steps) else [bool(was_done)] * len(steps)
        now = task.get('schritte') or old
        if bool(task.get('erledigt')) != bool(was_done):
            lines.append(f"„{titel}“ " + ("erledigt" if task.get('erledigt') else "wieder offen"))
        else:
            lines += [f"„{titel}“: „{s}“ " + ("erledigt" if b else "wieder offen")
                      for s, a, b in zip(steps, old, now) if a != b]
        if (task.get('notiz') or "") != (was_notiz or ""):
            lines.append(f"Notiz an „{titel}“ geändert")
    return lines


def _task_snapshot(tasks):
    """What _task_changes compares against: erledigt, steps, note per task."""
    return [(t.get('erledigt'), list(t.get('schritte') or []), t.get('notiz'))
            for t in tasks]


def _apply_task_updates(tasks, incoming):
    """Take ticks and notes from the client into `tasks` (on-/offboarding).
    One entry per task, null (or a key left out) means unchanged, so two
    people on the same case do not overwrite each other. titel/bucket/
    arbeitsschritte stay fixed. A task with work steps is done exactly when
    all its steps are ticked. Returns an error string or None."""
    if not isinstance(incoming, list) or len(incoming) != len(tasks):
        return "Task-Liste passt nicht zum Fall."
    for task, up in zip(tasks, incoming):
        if not isinstance(up, dict):
            continue
        n = len(_task_steps(task))
        if n:
            # Cases from before step ticks: derive them from erledigt.
            steps = task.get('schritte')
            if not isinstance(steps, list) or len(steps) != n:
                steps = [bool(task.get('erledigt'))] * n
            if 'schritte' in up:
                incoming_steps = up['schritte']
                if not isinstance(incoming_steps, list) or len(incoming_steps) != n:
                    return "Arbeitsschritte passen nicht zur Aufgabe."
                # Per step: null means unchanged, like the task list.
                steps = [cur if s is None else bool(s)
                         for cur, s in zip(steps, incoming_steps)]
            # Ticking the task itself ticks (or clears) all its steps.
            if 'erledigt' in up and bool(up['erledigt']) != all(steps):
                steps = [bool(up['erledigt'])] * n
            task['schritte'] = steps
            task['erledigt'] = all(steps)
        elif 'erledigt' in up:
            task['erledigt'] = bool(up['erledigt'])
        if 'notiz' in up:
            task['notiz'] = (str(up['notiz'] or "")).strip()[:MAX_OFFBOARDING_TEXT]
    return None


def _task_status(tasks, statuses):
    """Overall status from task progress: statuses[0] while nothing is done,
    statuses[1] in between, statuses[2] when all tasks are done."""
    done = sum(1 for t in tasks if t.get("erledigt"))
    if not tasks or done == 0:
        return statuses[0]
    return statuses[2] if done == len(tasks) else statuses[1]


def _set_task_status(entry, statuses, changes):
    """Recompute status and geloest_am of a case after its tasks changed and
    log a status change in `changes`."""
    new_status = _task_status(entry['tasks'], statuses)
    if new_status != entry.get('status'):
        changes.append(f"Status: {new_status}")
    if new_status == statuses[2] and not entry.get('geloest_am'):
        entry['geloest_am'] = utc_stamp()
    elif new_status != statuses[2]:
        entry['geloest_am'] = None
    entry['status'] = new_status


def _offboarding_status(tasks):
    """Derive the overall status from task progress."""
    return _task_status(tasks, OFFBOARDING_STATUS)


def add_offboarding(name, austrittsdatum, letzter_arbeitstag, notiz):
    vorlage = get_offboarding_vorlage()
    entry = {
        "id": uuid.uuid4().hex,
        "datum": utc_stamp(),
        "erstellt_von": reporter_name(),
        "name": name, "austrittsdatum": austrittsdatum,
        "letzter_arbeitstag": letzter_arbeitstag, "notiz": notiz,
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
    notify.notify_boarding_new("Offboarding", entry, name, "/offboarding")
    return entry


def _offboarding_text_ok(data):
    """The header fields must be text (or absent/null); any other JSON type
    would crash on .strip()."""
    return all(isinstance(data.get(k), (str, type(None)))
               for k in ("name", "austrittsdatum", "letzter_arbeitstag", "notiz"))


def _valid_offboarding_name(name):
    """Returns an error string or None."""
    if not name or not name.strip():
        return "Name ist erforderlich."
    if len(name) > MAX_OFFBOARDING_NAME:
        return "Name zu lang."
    return None


def _valid_last_day(letzter_arbeitstag):
    """Returns an error string or None. The last working day may stay empty."""
    if letzter_arbeitstag and not _valid_date(letzter_arbeitstag):
        return "Letzter Arbeitstag muss ein Datum sein (JJJJ-MM-TT)."
    return None


def _valid_offboarding_case(name, austrittsdatum, letzter_arbeitstag):
    """Returns an error string or None for the header fields of a new case.
    The leaving date is required: it is fixed once the case exists."""
    if not austrittsdatum:
        austritt_err = "Austrittsdatum ist erforderlich."
    elif not _valid_date(austrittsdatum):
        austritt_err = "Austrittsdatum muss ein Datum sein (JJJJ-MM-TT)."
    else:
        austritt_err = None
    return (_valid_offboarding_name(name) or austritt_err
            or _valid_last_day(letzter_arbeitstag))


@app.route('/offboarding')
@hr_or(team_required)
def offboarding_overview():
    """Overview of offboarding cases (Personalabteilung/Team/Admin)."""
    return render_template('offboarding.html',
                           status_list=OFFBOARDING_STATUS,
                           buckets=OFFBOARDING_BUCKETS,
                           show_dashboard=user_in_team(),
                           can_edit_vorlage=user_is_admin() or user_is_hr(),
                           bearbeiter=auth.ASSIGNEES)


@app.route('/offboarding/neu')
@hr_or(team_required)
def offboarding_neu():
    """Form to create a new offboarding case (Personalabteilung/Team/Admin)."""
    return render_template('offboarding_neu.html')


@app.route('/api/offboarding', methods=['POST'])
@hr_or(team_required)
def api_offboarding_create():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if not _offboarding_text_ok(data):
        return jsonify({"error": "Name, Datumsfelder und Notiz müssen Text sein."}), 400
    name = (data.get("name") or "").strip()
    austrittsdatum = (data.get("austrittsdatum") or "").strip()
    letzter_arbeitstag = (data.get("letzter_arbeitstag") or "").strip()
    notiz = (data.get("notiz") or "").strip()[:MAX_OFFBOARDING_TEXT]
    err = _valid_offboarding_case(name, austrittsdatum, letzter_arbeitstag)
    if err:
        return jsonify({"error": err}), 400
    entry = add_offboarding(name, austrittsdatum, letzter_arbeitstag, notiz)
    return jsonify({"ok": True, "id": entry["id"], "nr": entry["nr"]}), 201


@app.route('/api/offboarding', methods=['GET'])
@hr_or(team_required)
def api_offboarding_list():
    return jsonify(db.get_offboardings())


@app.route('/api/offboarding/archiv', methods=['GET'])
@hr_or(team_required)
def api_offboarding_archive():
    return jsonify(db.get_archive_offboardings())


@app.route('/api/offboarding/<offboarding_id>', methods=['PATCH'])
@hr_or(team_required)
def api_offboarding_update(offboarding_id):
    """Update case header and/or task details. The leaving date is fixed once
    the case exists; the last working day stays editable. titel/bucket/
    arbeitsschritte stay fixed (from the snapshot); only erledigt/schritte/
    notiz are taken from the client. A task with work steps is done exactly
    when all its steps are ticked.
    'tasks' has one entry per task: null (or a key left out) means unchanged,
    so two people working on the same case do not overwrite each other.
    Status + geloest_am are recomputed server-side."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if ('bearbeiter' in data and data['bearbeiter'] not in auth.ASSIGNEES
            and data['bearbeiter'] != UNASSIGNED):
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400
    if not _offboarding_text_ok(data):
        return jsonify({"error": "Name, Datumsfelder und Notiz müssen Text sein."}), 400
    with _data_lock:
        items = db.get_offboardings()
        entry = next((o for o in items if str(o['id']) == offboarding_id), None)
        if entry is None:
            return jsonify({"error": "Offboarding nicht gefunden"}), 404
        conflict = claim_conflict(entry, data)
        if conflict:
            return conflict
        if ('austrittsdatum' in data and (data['austrittsdatum'] or "").strip()
                != (entry.get('austrittsdatum') or "")):
            return jsonify({"error": "Das Austrittsdatum steht nach dem Anlegen fest."}), 400
        # For the log: what changed, so ticks and assignments can be traced.
        # Notes are named, never copied (they can hold confidential text).
        changes = []
        if 'name' in data:
            name = (data['name'] or "").strip()
            err = _valid_offboarding_name(name)
            if err:
                return jsonify({"error": err}), 400
            if name != entry.get('name'):
                changes.append("Name geändert")
            entry['name'] = name
        if 'letzter_arbeitstag' in data:
            letzter = (data['letzter_arbeitstag'] or "").strip()
            err = _valid_last_day(letzter)
            if err:
                return jsonify({"error": err}), 400
            old_letzter = entry.get('letzter_arbeitstag') or ""
            if letzter != old_letzter:
                changes.append(f"letzter Arbeitstag {_de_date(old_letzter)}"
                               f" → {_de_date(letzter)}")
            entry['letzter_arbeitstag'] = letzter
        if 'notiz' in data:
            notiz = (data.get('notiz') or "").strip()[:MAX_OFFBOARDING_TEXT]
            if notiz != (entry.get('notiz') or ""):
                changes.append("Notiz zum Fall geändert")
            entry['notiz'] = notiz
        before = _task_snapshot(entry['tasks'])
        if 'tasks' in data:
            err = _apply_task_updates(entry['tasks'], data['tasks'])
            if err:
                return jsonify({"error": err}), 400
        changes += _task_changes(entry['tasks'], before)
        assigned = False
        if 'bearbeiter' in data:
            assigned = _apply_boarding_assignment(entry, data['bearbeiter'], changes)
        if not changes:
            return jsonify(entry)  # nothing changed: no save, no log entry
        _set_task_status(entry, OFFBOARDING_STATUS, changes)
        db.save_offboardings(items)
    audit("Offboarding geändert",
          f"#{entry.get('nr')} {entry['name']}: {', '.join(changes)}",
          offboarding_id)
    if assigned:
        notify.notify_boarding_assigned("Offboarding", entry, entry.get('name', ''),
                                 "/offboarding")
    return jsonify(entry)


POPUP_TEXT_MAX = 300  # the pop-up shows four lines of the message at most


@app.route('/api/vorgaenge/kurz')
@team_required
def api_cases_brief():
    """What the pop-up for new cases (ticket-notify.js) needs, in one call
    instead of three: per ticket, onboarding and offboarding the id, the
    creation time, the assignee and the few fields it shows. No comments,
    no form answers beyond name, start and department."""
    with _data_lock:
        tickets = db.get_tickets()
        onboardings = db.get_onboardings()
        offboardings = db.get_offboardings()
    def brief(item, **fields):
        return {"id": item["id"], "datum": item.get("datum"),
                "bearbeiter": item.get("bearbeiter") or "", **fields}
    return jsonify({
        "ticket": [brief(t, typ=t["typ"], fehler=t.get("fehler") or "",
                         nutzer=t.get("nutzer") or "",
                         nachricht=(t.get("nachricht") or "")[:POPUP_TEXT_MAX])
                   for t in map(normalize_ticket, tickets)],
        "onboarding": [brief(o, status=o.get("status"),
                             eingereicht_von=o.get("eingereicht_von") or "",
                             vorname=(o.get("antworten") or {}).get("vorname", ""),
                             nachname=(o.get("antworten") or {}).get("nachname", ""),
                             startdatum=(o.get("antworten") or {}).get("startdatum", ""),
                             abteilung=(o.get("antworten") or {}).get("abteilung", ""))
                       for o in onboardings],
        "offboarding": [brief(o, status=o.get("status"), name=o.get("name") or "",
                              erstellt_von=o.get("erstellt_von") or "",
                              letzter_arbeitstag=o.get("letzter_arbeitstag") or "")
                        for o in offboardings],
    })


def validate_task_vorlage(tasks):
    """Returns an error string or None for an on-/offboarding template."""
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
                return f'Feld "{key}" muss Text sein.'
    return None


def _normalize_task_vorlage(tasks):
    """Coerce a validated template into the canonical task shape."""
    return [{
        "bucket": (t.get("bucket") or "").strip(),
        "titel": t["titel"].strip(),
        "arbeitsschritte": (t.get("arbeitsschritte") or "").strip()[:MAX_OFFBOARDING_TEXT],
        "notiz": (t.get("notiz") or "").strip()[:MAX_OFFBOARDING_TEXT],
    } for t in tasks]


@app.route('/offboarding/vorlage')
@hr_or(admin_required)
def offboarding_vorlage_editor():
    """Editor for the offboarding task template (Personalabteilung/Admin)."""
    return render_template('aufgaben_vorlage.html', art="Offboarding",
                           pfad="/offboarding", vorlage=get_offboarding_vorlage(),
                           buckets=OFFBOARDING_BUCKETS)


@app.route('/api/offboarding/vorlage', methods=['GET'])
@hr_or(admin_required)
def api_offboarding_vorlage_get():
    return jsonify(get_offboarding_vorlage())


@app.route('/api/offboarding/vorlage', methods=['PUT'])
@hr_or(admin_required)
def api_offboarding_vorlage_put():
    data = request.get_json(silent=True)
    tasks = data.get("tasks") if isinstance(data, dict) else None
    err = validate_task_vorlage(tasks)
    if err:
        return jsonify({"error": err}), 400
    clean = _normalize_task_vorlage(tasks)
    db.set_kv("offboarding_vorlage", clean)
    audit("Offboarding-Vorlage geändert", f"{len(clean)} Aufgabe(n)")
    return jsonify(clean)


@app.route('/onboarding/vorlage')
@admin_required
def onboarding_vorlage_editor():
    """Editor for the onboarding task template (Admin, like the form)."""
    return render_template('aufgaben_vorlage.html', art="Onboarding",
                           pfad="/onboarding", vorlage=get_onboarding_vorlage(),
                           buckets=ONBOARDING_BUCKETS)


@app.route('/api/onboarding/vorlage', methods=['GET'])
@admin_required
def api_onboarding_vorlage_get():
    return jsonify(get_onboarding_vorlage())


@app.route('/api/onboarding/vorlage', methods=['PUT'])
@admin_required
def api_onboarding_vorlage_put():
    data = request.get_json(silent=True)
    tasks = data.get("tasks") if isinstance(data, dict) else None
    err = validate_task_vorlage(tasks)
    if err:
        return jsonify({"error": err}), 400
    clean = _normalize_task_vorlage(tasks)
    db.set_kv("onboarding_vorlage", clean)
    audit("Onboarding-Vorlage geändert", f"{len(clean)} Aufgabe(n)")
    return jsonify(clean)
