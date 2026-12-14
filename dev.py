"""Entry point of the app (WSGI: dev:app). The work is done in the modules
imported below. What stays here is the start page, the administration page,
the action log, the backup download and the configuration endpoint.
"""
from flask import (jsonify, redirect, render_template, request, send_file,
                   url_for)
from werkzeug.wsgi import ClosingIterator
import os
import tempfile
from pathlib import Path

import db
import core
import auth
# The modules below are imported for their routes and request hooks. Keep the
# order: core registers the CSRF guard before jobs adds the daily job.
import notify  # noqa: F401
import tickets
import jobs  # noqa: F401
import boarding
import wissen  # noqa: F401
from core import app
from tickets import _fold
from auth import (admin_required, assignee_name, audit, _audit_lock,
                  team_required, user_in_team, user_is_admin,
                  user_is_department_head, user_is_hr)

tickets.migrate_team_reporters()
_with_tasks = boarding.migrate_onboarding_tasks()
if _with_tasks:
    audit("Onboarding-Checkliste nachgetragen",
          f"{_with_tasks} Onboardings bekommen Aufgaben aus der Vorlage",
          actor="System")
_stamped = db.migrate_naive_stamps()
if _stamped:
    audit("Zeitstempel umgestellt",
          f"{_stamped} Einträge von Serverzeit auf UTC mit Zone",
          actor="System")


@app.context_processor
def _inject_limits():
    """Input limits for every template. The forms take maxlength and the
    image checks from here, so changing a constant is enough."""
    return {"limits": {
        "betreff": tickets.MAX_USER_LEN,
        "nachricht": tickets.MAX_MESSAGE_LEN,
        "loesung": tickets.MAX_LOESUNG_LEN,
        "schritt": tickets.MAX_STEP_LEN,
        "kommentar": tickets.MAX_COMMENT_LEN,
        "notiz": tickets.MAX_NOTE_LEN,
        "bild_mb": tickets.MAX_IMAGE_BYTES // (1024 * 1024),
        "bilder_kommentar": tickets.MAX_IMAGES_PER_COMMENT,
        "bilder_meldung": tickets.MAX_IMAGES_PER_REPORT,
        "onboarding_feld": boarding.MAX_ONBOARDING_FIELD_LEN,
        "offboarding_name": boarding.MAX_OFFBOARDING_NAME,
        "offboarding_text": boarding.MAX_OFFBOARDING_TEXT,
    }}


@app.route('/benutzer')
@admin_required
def benutzer():
    """Administration page: backup. Accounts/roles are managed in Entra resp.
    via the ADMIN_USERS/TEAM_USERS app settings, not in the app."""
    return render_template('benutzer.html', current_user=assignee_name())

@app.route('/')
def landing():
    """Start page behind Easy Auth: ticket entry for everyone in the tenant;
    the onboarding tile for Abteilungsleiter/Admin, the offboarding tile for
    Personalabteilung/Team/Admin, the dashboard tile only for the support
    team. The tiles are shortcuts, not permissions: the team still reaches
    onboarding through the dashboard. Team/Admin gehen zur
    Onboarding-Übersicht, reine Abteilungsleiter zum Einreichungsformular."""
    return render_template('landing.html',
                           show_dashboard=user_in_team(),
                           show_onboarding=(user_is_admin()
                                            or user_is_department_head()),
                           show_offboarding=user_is_hr() or user_in_team(),
                           onboarding_href=(url_for('onboarding_overview')
                                            if user_in_team()
                                            else url_for('onboarding_neu')))

@app.route('/gast')
def gast_redirect():
    """Old bookmark URL from the days this was called guest access."""
    return redirect(url_for('mitarbeiter'))


@app.route('/protokoll')
@team_required
def protokoll():
    return render_template('protokoll.html',
                           current_user=assignee_name(),
                           is_admin=user_is_admin())

AUDIT_PAGE = 500  # entries per response


@app.route('/api/audit')
@team_required
def get_audit():
    """Action log, newest first. The filters run over ALL stored entries, so
    an old entry stays reachable: 'benutzer' and 'aktion' match exactly, 'q'
    is a folded substring of the details. The response carries at most
    AUDIT_PAGE entries, X-Total-Count the number of matches. With 'werte=1'
    it returns the users and actions that occur, for the filter dropdowns."""
    with _audit_lock:  # do not read against a concurrent audit() write
        try:
            log = db.get_audit()
        except Exception:
            # An error, not an empty list: the page must not show a failed
            # read as "no entries".
            app.logger.exception("Protokoll nicht lesbar")
            return jsonify({"error": "Protokoll konnte nicht gelesen werden."}), 500
    if not isinstance(log, list):
        log = []
    if request.args.get('werte'):
        return jsonify({
            "benutzer": sorted({str(e.get('benutzer') or '') for e in log} - {''}),
            "aktionen": sorted({str(e.get('aktion') or '') for e in log} - {''}),
        })
    benutzer = request.args.get('benutzer') or ''
    aktion = request.args.get('aktion') or ''
    q = _fold((request.args.get('q') or '').strip())
    hits = [e for e in reversed(log)
            if (not benutzer or e.get('benutzer') == benutzer)
            and (not aktion or e.get('aktion') == aktion)
            and (not q or q in _fold(str(e.get('details') or '')))]
    resp = jsonify(hits[:AUDIT_PAGE])
    resp.headers['X-Total-Count'] = str(len(hits))
    return resp

@app.route('/api/backup')
@admin_required
def api_backup():
    """Konsistenter Snapshot der SQLite-DB als Download (nur Admins).
    ?archiv=1 liefert stattdessen das Langzeitarchiv. Der Snapshot wird in
    eine Temp-Datei geschrieben und von dort gestreamt; die Datei wird
    geloescht, sobald die Antwort geschlossen wird - auch wenn der Download
    abbricht."""
    want_archive = request.args.get('archiv') in ('1', 'true')
    fd, tmp_name = tempfile.mkstemp(prefix="tickets-backup.", suffix=".db")
    os.close(fd)
    tmp = Path(tmp_name)

    def _cleanup():
        try:
            tmp.unlink()
        except OSError:
            pass

    try:
        if want_archive:
            db.backup_archive_to(tmp)
        else:
            db.backup_sqlite_to(tmp)
        payload = tmp.open("rb")
    except FileNotFoundError as exc:
        _cleanup()
        return jsonify({"error": str(exc)}), 404
    except BaseException:
        _cleanup()
        raise
    stamp = core.berlin_now().strftime("%Y%m%d-%H%M")
    name = "langzeitarchiv-backup" if want_archive else "tickets-backup"
    audit("Backup", ("Langzeitarchiv" if want_archive else "Datenbank")
          + "-Backup heruntergeladen")
    resp = send_file(payload, as_attachment=True,
                     download_name=f"{name}-{stamp}.db",
                     mimetype="application/vnd.sqlite3")
    # send_file streams with direct_passthrough, which skips call_on_close.
    # ClosingIterator closes the file first (Windows cannot delete an open
    # file), then removes it.
    resp.response = ClosingIterator(resp.response, _cleanup)
    return resp

@app.route('/api/config')
@team_required
def get_config():
    return jsonify({
        "typen": tickets.TYPES,
        "prioritaeten": tickets.PRIORITIES,
        "bearbeiter": auth.ASSIGNEES,
        "status": tickets.STATUS,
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
