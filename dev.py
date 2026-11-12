from flask import (jsonify, redirect, render_template, request, send_file,
                   url_for)
from datetime import datetime, timedelta
import io
import os
import re
import tempfile
import threading
import uuid
from pathlib import Path

import db
import core
import auth
import notify
import tickets
from core import app, _data_lock
from auth import (admin_required, assignee_name, audit, _audit_lock,
                  current_user, login_required, reporter_name, team_required,
                  _upn_titlecase, user_can_onboard, user_in_team,
                  user_is_admin)
from notify import _base_url, _overdue_teams_payload
from tickets import (ARCHIVE_STATUS, _fold, _image_response, is_wissen_entry,
                     MAX_LOESUNG_LEN, normalize_ticket, PRIORITIES,
                     solution_missing, SOLUTION_REQUIRED, STATUS,
                     ticket_summary, TYPES, UNASSIGNED, _valid_date)


# ---------------------------------------------------------------------------
# Long-term archive sweep: once per day (on the first request), resolved
# tickets older than SWEEP_AFTER_DAYS move - with their attachments - into
# archive.db. No external cron needed (single instance / single worker).
# ---------------------------------------------------------------------------

SWEEP_AFTER_DAYS = 90
ORPHAN_ATTACHMENT_HOURS = 24  # grace period for uploads never saved to a comment

SWEEP_RETRY_MINUTES = 15       # pause before a failed sweep is tried again

_sweep_lock = threading.Lock()
_last_sweep_date = None  # process-local cache to spare a kv read per request
_sweep_retry_at = None   # after a failed run: earliest next attempt


def _cleanup_orphan_attachments(tickets):
    """Deletes attachments nothing points to any more: their ticket is gone,
    or the upload was never saved to a comment (older than the grace period)."""
    by_id = {str(t["id"]): t for t in tickets}
    referenced = set()
    for t in tickets:
        referenced.update(t.get("bilder") or [])
        for c in (t.get("kommentare") or []):
            if isinstance(c, dict):
                referenced.update(c.get("bilder") or [])
    grace = (datetime.now() - timedelta(hours=ORPHAN_ATTACHMENT_HOURS)).isoformat()
    doomed = []
    for att in db.get_attachments_index():
        if att["id"] in referenced:
            continue
        ticket = by_id.get(att["ticket_id"])
        if ticket is None:
            doomed.append(att["id"])
        elif att["zeit"] < grace:
            doomed.append(att["id"])
    db.delete_attachments(doomed)
    return len(doomed)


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


def run_sweep():
    """Moves resolved tickets older than SWEEP_AFTER_DAYS into the long-term
    archive and cleans up orphaned attachments."""
    cutoff = (datetime.now() - timedelta(days=SWEEP_AFTER_DAYS)).isoformat()
    with _data_lock:
        tickets = db.get_tickets()
        keep, move = [], []
        for t in tickets:
            normalize_ticket(t)
            if (t['status'] in ARCHIVE_STATUS and t.get('geloest_am')
                    and t['geloest_am'] < cutoff):
                move.append(t)
            else:
                keep.append(t)
        if move:
            db.copy_to_archive(move)  # copy first - a crash here just retries
            db.save_tickets(keep, delete_attachments_of=[t['id'] for t in move])
        _cleanup_orphan_attachments(keep)
    if move:
        nrs = ", ".join(f"#{t['nr']}" for t in move if isinstance(t.get('nr'), int))
        audit("Langzeitarchiv",
              f"{len(move)} Ticket(s) ausgelagert" + (f" ({nrs})" if nrs else ""),
              actor="System")
    _sweep_records(db.get_onboardings, db.save_onboardings,
                   db.copy_onboardings_to_archive, "Onboarding(s)")
    _sweep_records(db.get_offboardings, db.save_offboardings,
                   db.copy_offboardings_to_archive, "Offboarding(s)")


def _overdue_job(base_url):
    """Thread target of the daily reminder run - never raises."""
    try:
        notify_overdue(base_url)
    except Exception:
        app.logger.exception("Deadline-Erinnerung fehlgeschlagen")


@app.before_request
def _daily_sweep():
    global _last_sweep_date, _sweep_retry_at
    now = datetime.now()
    today = now.date().isoformat()

    def nothing_to_do():
        return _last_sweep_date == today or (_sweep_retry_at and now < _sweep_retry_at)

    if nothing_to_do():
        return None
    with _sweep_lock:
        if nothing_to_do():
            return None
        if db.get_kv("last_sweep") != today:
            try:
                run_sweep()
            except Exception:
                # Not stamped as done: the sweep is tried again after a pause
                # instead of being skipped until tomorrow.
                app.logger.exception("Langzeitarchiv-Sweep fehlgeschlagen")
                audit("Langzeitarchiv", "Sweep fehlgeschlagen, neuer Versuch in "
                      f"{SWEEP_RETRY_MINUTES} Minuten", actor="System")
                _sweep_retry_at = now + timedelta(minutes=SWEEP_RETRY_MINUTES)
                return None
            # Reminders go out in the background: webhook latency must not
            # delay the first request of the day.
            threading.Thread(target=_overdue_job, args=(request.url_root,),
                             daemon=True).start()
            db.set_kv("last_sweep", today)
        _sweep_retry_at = None
        _last_sweep_date = today
    return None


def notify_overdue(base_url=None):
    """Daily job: sends ONE Teams reminder per open ticket whose deadline has
    passed. A ticket is flagged (deadline_notified) only AFTER its reminder
    went through, so a failed delivery is retried on the next run. No-op
    without a webhook URL. Returns the tickets that were newly flagged."""
    if not notify.TEAMS_WEBHOOK_URL:
        return []
    today = datetime.now().date().isoformat()
    if base_url is None:
        base_url = _base_url()
    with _data_lock:
        tickets = db.get_tickets()
    due = [t for t in map(normalize_ticket, tickets)
           if (t.get('status') not in ARCHIVE_STATUS
               and (t.get('deadline') or '')
               and t['deadline'] < today
               and not t.get('deadline_notified'))]
    sent = [t for t in due
            if notify._post_teams(notify.TEAMS_WEBHOOK_URL, _overdue_teams_payload(t, base_url))]
    if sent:
        # Flag by id + deadline: a deadline changed in the meantime keeps its
        # own, still pending reminder.
        delivered = {t['id']: t['deadline'] for t in sent}
        with _data_lock:
            tickets = db.get_tickets()
            for t in tickets:
                if delivered.get(t.get('id')) == t.get('deadline'):
                    t['deadline_notified'] = True
            db.save_tickets(tickets)
        nrs = ", ".join(f"#{t['nr']}" for t in sent if isinstance(t.get('nr'), int))
        audit("Deadline überschritten",
              f"{len(sent)} überfällige(s) Ticket(s)" + (f" ({nrs})" if nrs else ""),
              actor="System")
    return sent


@app.route('/benutzer')
@admin_required
def benutzer():
    """Administration page: backup. Accounts/roles are managed in Entra resp.
    via the ADMIN_USERS/TEAM_USERS app settings, not in the app."""
    return render_template('benutzer.html', current_user=assignee_name())

@app.route('/')
def landing():
    """Start page behind Easy Auth: ticket entry for everyone in the tenant;
    the onboarding tile for Abteilungsleiter/Team/Admin, the dashboard tile only
    for the support team. Team/Admin gehen zur Onboarding-Übersicht, reine
    Abteilungsleiter zum Einreichungsformular."""
    return render_template('landing.html',
                           show_dashboard=user_in_team(),
                           show_onboarding=user_can_onboard(),
                           onboarding_href=(url_for('onboarding_overview')
                                            if user_in_team()
                                            else url_for('onboarding_neu')))

# ---------------------------------------------------------------------------
# Self-service ticket form (every signed-in tenant user; no password)
# ---------------------------------------------------------------------------

@app.route('/gast')
def gast_redirect():
    """Old bookmark URL from the days this was called guest access."""
    return redirect(url_for('mitarbeiter'))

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


def _field_visible(field, answers):
    """A conditional field only applies when its trigger field has the value."""
    cond = field.get("bedingung")
    if not cond:
        return True
    return str(answers.get(cond.get("feld"), "")) == cond.get("wert")


def validate_onboarding_answers(form, answers):
    """Returns an error string or None. Checks required (respecting conditions),
    option membership, dates and length."""
    if not isinstance(answers, dict):
        return "Ungültige Antworten."
    for field in form:
        if not _field_visible(field, answers):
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
        if not _field_visible(field, answers):
            continue
        raw = answers.get(field["id"])
        if field["typ"] == "mehrfachauswahl":
            out[field["id"]] = [str(v) for v in raw] if isinstance(raw, list) else []
        else:
            out[field["id"]] = ("" if raw is None else str(raw).strip())[:MAX_ONBOARDING_FIELD_LEN]
    return out


def add_onboarding(answers):
    form = get_onboarding_form()
    entry = {
        "id": uuid.uuid4().hex,
        "datum": datetime.now().isoformat(),
        "eingereicht_von": reporter_name(),
        "status": ONBOARDING_STATUS[0],
        "geloest_am": None,
        "antworten": _clean_onboarding_answers(form, answers),
    }
    with _data_lock:
        items = db.get_onboardings()
        entry["nr"] = db.next_onboarding_nr()
        items.append(entry)
        db.save_onboardings(items)
    name = f"{entry['antworten'].get('vorname', '')} {entry['antworten'].get('nachname', '')}".strip()
    audit("Onboarding eingereicht", f"#{entry['nr']} {name}".strip(), entry["id"])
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
                           bearbeiter=auth.ASSIGNEES)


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
            f"{datetime.now().strftime('%d.%m.%Y')} durch {actor}")
        changes.append(f"Bearbeiter: {new_bearbeiter}")
        return True
    entry['zuweisung_info'] = ""
    changes.append("Bearbeiter entfernt")
    return False


@app.route('/api/onboarding/<onboarding_id>', methods=['PATCH'])
@team_required
def api_onboarding_update(onboarding_id):
    """Team can change status and assignee of a submission (answers stay
    read-only)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if 'status' in data and data['status'] not in ONBOARDING_STATUS:
        return jsonify({"error": "Ungültiger Status"}), 400
    if ('bearbeiter' in data and data['bearbeiter'] not in auth.ASSIGNEES
            and data['bearbeiter'] != UNASSIGNED):
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400
    with _data_lock:
        items = db.get_onboardings()
        entry = next((o for o in items if str(o['id']) == onboarding_id), None)
        if entry is None:
            return jsonify({"error": "Onboarding nicht gefunden"}), 404
        changes = []
        assigned = False
        if 'status' in data and entry.get('status') != data['status']:
            entry['status'] = data['status']
            changes.append(f"Status: {data['status']}")
            entry['geloest_am'] = (datetime.now().isoformat()
                                   if data['status'] == "Erledigt" else None)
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


def _instantiate_tasks(vorlage):
    """Snapshot the template into per-case tasks (titel/bucket/arbeitsschritte
    stay fixed; erledigt is added, notiz starts from the template and stays
    editable per case)."""
    out = []
    for t in vorlage:
        out.append({
            "bucket": t.get("bucket", ""), "titel": t.get("titel", ""),
            "arbeitsschritte": t.get("arbeitsschritte", ""),
            "erledigt": False, "notiz": t.get("notiz", ""),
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


def _offboarding_text_ok(data):
    """name/austrittsdatum/notiz must be text (or absent/null); any other JSON
    type would crash on .strip()."""
    return all(isinstance(data.get(k), (str, type(None)))
               for k in ("name", "austrittsdatum", "notiz"))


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
                           is_admin=user_is_admin(),
                           bearbeiter=auth.ASSIGNEES)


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
    if not _offboarding_text_ok(data):
        return jsonify({"error": "Name, Austrittsdatum und Notiz müssen Text sein."}), 400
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


@app.route('/api/offboarding/archiv', methods=['GET'])
@team_required
def api_offboarding_archive():
    return jsonify(db.get_archive_offboardings())


@app.route('/api/offboarding/<offboarding_id>', methods=['PATCH'])
@team_required
def api_offboarding_update(offboarding_id):
    """Update case header and/or task details. titel/bucket/arbeitsschritte stay
    fixed (from the snapshot); only erledigt/notiz are taken from the client.
    Status + geloest_am are recomputed server-side."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if ('bearbeiter' in data and data['bearbeiter'] not in auth.ASSIGNEES
            and data['bearbeiter'] != UNASSIGNED):
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400
    if not _offboarding_text_ok(data):
        return jsonify({"error": "Name, Austrittsdatum und Notiz müssen Text sein."}), 400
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
                task['erledigt'] = bool(up.get('erledigt'))
                task['notiz'] = (str(up.get('notiz') or "")).strip()[:MAX_OFFBOARDING_TEXT]
        assigned = False
        if 'bearbeiter' in data:
            assigned = _apply_boarding_assignment(entry, data['bearbeiter'], [])
        new_status = _offboarding_status(entry['tasks'])
        if new_status == "Erledigt" and not entry.get('geloest_am'):
            entry['geloest_am'] = datetime.now().isoformat()
        elif new_status != "Erledigt":
            entry['geloest_am'] = None
        entry['status'] = new_status
        db.save_offboardings(items)
    audit("Offboarding geändert", f"#{entry.get('nr')} {entry['name']}: {entry['status']}",
          offboarding_id)
    if assigned:
        notify.notify_boarding_assigned("Offboarding", entry, entry.get('name', ''),
                                 "/offboarding")
    return jsonify(entry)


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
                return f'Feld "{key}" muss Text sein.'
    return None


def _normalize_offboarding_vorlage(tasks):
    """Coerce a validated template into the canonical task shape."""
    return [{
        "bucket": (t.get("bucket") or "").strip(),
        "titel": t["titel"].strip(),
        "arbeitsschritte": (t.get("arbeitsschritte") or "").strip()[:MAX_OFFBOARDING_TEXT],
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

@app.route('/langzeitarchiv')
@team_required
def langzeitarchiv():
    return render_template('langzeitarchiv.html', is_admin=user_is_admin())


@app.route('/wissen')
@team_required
def wissen():
    """Knowledge base page: search over resolved tickets and their solutions."""
    return render_template('wissen.html', is_admin=user_is_admin())


# ---------------------------------------------------------------------------
# Knowledge base read model. An entry is a resolved ticket that carries a
# solution, from the live DB or the long-term archive. One selection rule
# (is_wissen_entry), one search (wissen_search) - the search page and the
# suggestions in the ticket dialog both go through them.
# ---------------------------------------------------------------------------

WISSEN_MAX_HITS = 50       # entries per search response; the total goes along
WISSEN_SUGGESTIONS = 3     # similar entries shown in the ticket dialog

# Filler words (folded) that say nothing about the topic of a ticket.
_WISSEN_STOPWORDS = frozenset("""
    ab aber alle als also am an auch auf aus bei beim bin bis bitte da damit
    danke dann das dass dem den der des die dies diese dieser doch du durch
    ein eine einem einen einer eines er es euch fuer gruss gruesse guten hab
    habe haben hallo hat hi hier ich ihr im in ist ja kann kein keine leider
    mal man mehr mein meine meinem meinen mfg mich mir mit moin morgen nach
    nicht noch nun nur ob oder schon sehr seit sich sie sind so tag team
    ueber um und uns unser viele vom von vor war was weil wenn wer werden
    wie wieder wir wird zu zum zur
""".split())


def wissen_entries():
    """All knowledge-base entries. Live tickets come first so they win the
    dedup over their archived copy (also when the live one was reopened);
    'archiviert' tells the client which image endpoint to call. The archive
    is read outside the lock so a search never holds up a save - a ticket the
    sweep moves between the two reads shows up in at least one of them."""
    with _data_lock:
        live = db.get_tickets()
    seen, entries = set(), []
    for archived, tickets in ((False, live), (True, db.get_archive_tickets())):
        for t in tickets:
            tid = str(t.get('id'))
            if tid in seen:
                continue
            seen.add(tid)
            if not is_wissen_entry(t):
                continue
            entries.append({
                "id": t.get('id'), "nr": t.get('nr'), "typ": t.get('typ'),
                "fehler": t.get('fehler'), "nutzer": t.get('nutzer'),
                "loesung": t['loesung'].strip(), "datum": t.get('datum'),
                "geloest_am": t.get('geloest_am'),
                "nachricht": t.get('nachricht') or '',
                "bearbeiter": t.get('bearbeiter') or '',
                "mitbearbeiter": t.get('mitbearbeiter') or [],
                "status": t.get('status'),
                "bilder": t.get('bilder') or [],
                "schritte": t.get('schritte') or [],
                "kommentare": t.get('kommentare') or [],
                "archiviert": archived,
            })
    return entries


def _wissen_terms(text, min_len=1):
    """Search words of a text: folded, punctuation at the edges removed, no
    duplicates, filler words dropped. '#57' stays as is and means the ticket
    number. If only filler words remain they count after all, so a search
    for 'nicht' still finds something."""
    terms = []
    for raw in _fold(text).split():
        term = raw if re.fullmatch(r'#\d+', raw) else raw.strip('#.,;:!?()[]{}<>*"\'„“”‚‘’')
        if len(term) >= min_len and term not in terms:
            terms.append(term)
    return [t for t in terms if t not in _WISSEN_STOPWORDS] or terms


def _wissen_score(entry, terms):
    """2 per word found in subject or solution (or naming the ticket number),
    1 per word found anywhere else."""
    nr = str(entry.get('nr'))
    strong = _fold(f"{entry.get('fehler') or ''} {entry['loesung']}")
    weak = _fold(" ".join(
        [entry['nachricht'], str(entry.get('nutzer') or ''), entry['bearbeiter']]
        + [str(m) for m in entry['mitbearbeiter']]
        + [str(x.get('text') or '') for x in entry['schritte'] + entry['kommentare']
           if isinstance(x, dict)]))
    score = 0
    for term in terms:
        if term.startswith('#'):
            score += 2 * (term[1:] == nr)
        elif term in strong or term == nr:
            score += 2
        elif term in weak:
            score += 1
    return score


def wissen_search(entries, query, min_score=1, min_len=1):
    """Entries that match at least one search word, best first; with the same
    score the newer solution wins. An empty query returns all, newest first."""
    # ponytail: substring match over all entries per call. Fine for a few
    # thousand tickets; an index (SQLite FTS5) is the upgrade path.
    newest = sorted(entries, reverse=True,
                    key=lambda e: e.get('geloest_am') or e.get('datum') or '')
    terms = _wissen_terms(query, min_len)
    if not terms:
        return newest
    scored = [(_wissen_score(e, terms), e) for e in newest]
    scored = [p for p in scored if p[0] >= min_score]
    scored.sort(key=lambda p: p[0], reverse=True)  # stable: newest first per score
    return [e for _, e in scored]


@app.route('/api/wissen')
@team_required
def api_wissen():
    """Knowledge base search (see wissen_search). The response carries at most
    WISSEN_MAX_HITS entries, X-Total-Count the number of all matches."""
    hits = wissen_search(wissen_entries(), request.args.get('q') or '')
    resp = jsonify(hits[:WISSEN_MAX_HITS])
    resp.headers['X-Total-Count'] = str(len(hits))
    return resp


@app.route('/api/tickets/<ticket_id>/vorschlaege')
@team_required
def api_ticket_suggestions(ticket_id):
    """Up to WISSEN_SUGGESTIONS knowledge-base entries similar to this ticket,
    found by the words of its subject and message."""
    with _data_lock:
        ticket = next((t for t in db.get_tickets()
                       if str(t['id']) == ticket_id), None)
    if ticket is None:
        return jsonify({"error": "Ticket nicht gefunden"}), 404
    others = [e for e in wissen_entries() if str(e['id']) != ticket_id]
    # ponytail: plain word overlap - a hit needs one word in subject/solution
    # or two elsewhere. Weight words by rarity if the suggestions get noisy.
    hits = wissen_search(others, f"{ticket.get('fehler') or ''} {ticket.get('nachricht') or ''}",
                         min_score=2, min_len=3)
    return jsonify(hits[:WISSEN_SUGGESTIONS])


@app.route('/api/archiv/tickets')
@team_required
def api_archive_tickets():
    """Read-only view of the long-term archive, grouped like /api/tickets."""
    grouped = {}
    for t in db.get_archive_tickets():
        normalize_ticket(t)
        date = t['datum'].split('T')[0]
        grouped.setdefault(date, []).append(t)
    return jsonify(grouped)


# The archive is written by the sweep only. These two are the maintenance
# path for administrators: correct a wrong solution, or remove a ticket that
# must not be kept (e.g. a password noted in it).

@app.route('/api/archiv/tickets/<ticket_id>', methods=['PATCH'])
@admin_required
def api_archive_update(ticket_id):
    """Corrects the solution text of an archived ticket."""
    data = request.get_json(silent=True)
    loesung = data.get('loesung') if isinstance(data, dict) else None
    if not isinstance(loesung, str) or len(loesung.strip()) > MAX_LOESUNG_LEN:
        return jsonify({"error": f"Lösung muss Text sein (max. {MAX_LOESUNG_LEN} Zeichen)."}), 400
    loesung = loesung.strip()
    old = next((t for t in db.get_archive_tickets()
                if str(t.get('id')) == ticket_id), None)
    if old is None:
        return jsonify({"error": "Archiveintrag nicht gefunden"}), 404
    if solution_missing({**old, "loesung": loesung}):
        return jsonify({"error": SOLUTION_REQUIRED}), 400
    ticket = db.update_archive_ticket(ticket_id, {"loesung": loesung})
    audit("Archiveintrag geändert",
          f"{ticket_summary(ticket)}: Lösung aktualisiert", ticket_id)
    return jsonify(ticket)


@app.route('/api/archiv/tickets/<ticket_id>', methods=['DELETE'])
@admin_required
def api_archive_delete(ticket_id):
    """Removes an archived ticket and its images for good."""
    deleted = db.delete_archive_ticket(ticket_id)
    if deleted is None:
        return jsonify({"error": "Archiveintrag nicht gefunden"}), 404
    audit("Archiveintrag gelöscht", ticket_summary(deleted), ticket_id)
    return '', 204


@app.route('/api/archiv/bilder/<att_id>')
@team_required
def api_archive_image(att_id):
    return _image_response(db.get_archive_attachment(att_id))


@app.route('/protokoll')
@team_required
def protokoll():
    return render_template('protokoll.html',
                           current_user=assignee_name(),
                           is_admin=user_is_admin())

@app.route('/api/audit')
@team_required
def get_audit():
    with _audit_lock:  # do not read against a concurrent audit() write
        try:
            log = db.get_audit()
        except Exception:
            app.logger.warning("Protokoll nicht lesbar")
            log = []
    if not isinstance(log, list):
        log = []
    # Newest first, limited to a manageable amount
    return jsonify(list(reversed(log))[:500])

@app.route('/api/backup')
@admin_required
def api_backup():
    """Konsistenter Snapshot der SQLite-DB als Download (nur Admins).
    ?archiv=1 liefert stattdessen das Langzeitarchiv. Der Snapshot wird in
    eine Temp-Datei geschrieben, komplett in den Speicher geladen und die
    Temp-Datei sofort geloescht - die DB ist klein (internes Ticket-Tool),
    so bleibt kein Temp-Muell liegen und send_file braucht keinen
    Aufraeum-Hook."""
    want_archive = request.args.get('archiv') in ('1', 'true')
    fd, tmp_name = tempfile.mkstemp(prefix="tickets-backup.", suffix=".db")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        try:
            if want_archive:
                db.backup_archive_to(tmp)
            else:
                db.backup_sqlite_to(tmp)
        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        payload = io.BytesIO(tmp.read_bytes())
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    name = "langzeitarchiv-backup" if want_archive else "tickets-backup"
    audit("Backup", ("Langzeitarchiv" if want_archive else "Datenbank")
          + "-Backup heruntergeladen")
    return send_file(payload, as_attachment=True,
                     download_name=f"{name}-{stamp}.db",
                     mimetype="application/vnd.sqlite3")

@app.route('/api/config')
@team_required
def get_config():
    return jsonify({
        "typen": TYPES,
        "prioritaeten": PRIORITIES,
        "bearbeiter": auth.ASSIGNEES,
        "status": STATUS,
    })

if __name__ == '__main__':
    if not core.REQUIRE_LOGIN:
        print("Hinweis: Dev-Modus ohne Anmeldung (nur lokal erreichbar)."
              " Im Betrieb läuft die App als WSGI-App (dev:app) hinter Azure"
              " Easy Auth; REQUIRE_LOGIN=true, DATA_DIR und die Rollenlisten"
              " ADMIN_USERS/TEAM_USERS dort als App-Settings.")
    # Local dev only on 127.0.0.1 (Flask dev server). In production Azure App
    # Service serves the WSGI app 'dev:app' via its own gunicorn.
    app.run(debug=False, host='127.0.0.1', port=5000)
