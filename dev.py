from flask import (jsonify, redirect, render_template, request, send_file,
                   url_for)
from datetime import datetime
import io
import os
import re
import tempfile
from pathlib import Path

import db
import core
import auth
import notify
import tickets
import jobs
import boarding
from core import app, _data_lock
from auth import (admin_required, assignee_name, audit, _audit_lock,
                  team_required, user_can_onboard, user_in_team, user_is_admin)
from tickets import (_fold, _image_response, is_wissen_entry, MAX_LOESUNG_LEN,
                     normalize_ticket, PRIORITIES, solution_missing,
                     SOLUTION_REQUIRED, STATUS, ticket_summary, TYPES)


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
