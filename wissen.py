"""Long-term archive, knowledge base and finished tasks: read model, keyword
search, suggestions and the maintenance path for archived tickets.
"""
from flask import jsonify, render_template, request
import re

import db
from core import app, _data_lock
from auth import admin_required, audit, team_required, user_is_admin
from tickets import (_fold, _image_response, forget_votes, is_done_task,
                     is_wissen_entry, MAX_LOESUNG_LEN, normalize_ticket,
                     solution_missing, SOLUTION_REQUIRED, ticket_summary,
                     VOTES_KEY)


@app.route('/langzeitarchiv')
@team_required
def langzeitarchiv():
    return render_template('langzeitarchiv.html', is_admin=user_is_admin())


@app.route('/wissen')
@team_required
def wissen():
    """Knowledge base page: search over resolved tickets and their solutions."""
    return render_template('wissen.html', is_admin=user_is_admin(), aufgaben=False)


@app.route('/aufgaben')
@team_required
def aufgaben():
    """Finished tasks: the knowledge base page with the other selection rule."""
    return render_template('wissen.html', is_admin=user_is_admin(), aufgaben=True)


# ---------------------------------------------------------------------------
# Knowledge base read model. An entry is a resolved ticket that carries a
# solution, from the live DB or the long-term archive. One selection rule
# (is_wissen_entry), one search (wissen_search) - the search page and the
# suggestions in the ticket dialog both go through them. Finished tasks
# (is_done_task) use the same read model and search; their solution text is
# optional.
# ---------------------------------------------------------------------------

WISSEN_MAX_HITS = 50       # entries per search response; the total goes along
WISSEN_SUGGESTIONS = 3     # similar entries shown in the ticket dialog

# Votes of the team on the suggestions (VOTES_KEY in tickets.py):
# {entry id: {ticket id: 1 (helpful) | -1 (not helpful)}}.
# ponytail: one JSON blob; deleting a ticket for good prunes its votes
# (forget_votes). Give them their own table if the blob grows.
VOTE_LABELS = {1: "sinnvoll", -1: "nicht sinnvoll", 0: "Bewertung zurückgenommen"}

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


def wissen_entries(select=is_wissen_entry):
    """All entries picked by `select` (knowledge base by default, is_done_task
    for the finished tasks). Live tickets come first so they win the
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
            if not select(t):
                continue
            entries.append({
                "id": t.get('id'), "nr": t.get('nr'), "typ": t.get('typ'),
                "fehler": t.get('fehler'), "nutzer": t.get('nutzer'),
                "ansprechpartner": t.get('ansprechpartner') or '',
                "loesung": (t.get('loesung') or '').strip(), "datum": t.get('datum'),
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
        [entry['nachricht'], str(entry.get('nutzer') or ''),
         entry['ansprechpartner'], entry['bearbeiter']]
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


def wissen_search(entries, query, min_score=1, min_len=1, bonus=None):
    """Entries that match at least one search word, best first; with the same
    score the newer solution wins. An empty query returns all, newest first.
    `bonus` maps entry ids to extra points (votes on suggestions). It counts
    only for entries whose words reach min_score; a negative bonus can push
    such an entry below min_score again."""
    # ponytail: substring match over all entries per call. Fine for a few
    # thousand tickets; an index (SQLite FTS5) is the upgrade path.
    newest = sorted(entries, reverse=True,
                    key=lambda e: e.get('geloest_am') or e.get('datum') or '')
    terms = _wissen_terms(query, min_len)
    if not terms:
        return newest
    bonus = bonus or {}
    scored = [(_wissen_score(e, terms), e) for e in newest]
    scored = [(s + bonus.get(str(e['id']), 0), e) for s, e in scored if s >= min_score]
    scored = [p for p in scored if p[0] >= min_score]
    scored.sort(key=lambda p: p[0], reverse=True)  # stable: newest first per score
    return [e for _, e in scored]


def _search_response(entries):
    """Search over `entries` with the request's q (see wissen_search). The
    response carries at most WISSEN_MAX_HITS entries, X-Total-Count the
    number of all matches."""
    hits = wissen_search(entries, request.args.get('q') or '')
    resp = jsonify(hits[:WISSEN_MAX_HITS])
    resp.headers['X-Total-Count'] = str(len(hits))
    return resp


@app.route('/api/wissen')
@team_required
def api_wissen():
    """Knowledge base search: resolved errors with their solution."""
    return _search_response(wissen_entries())


@app.route('/api/aufgaben')
@team_required
def api_aufgaben():
    """Finished tasks, searched like the knowledge base."""
    return _search_response(wissen_entries(is_done_task))


@app.route('/api/tickets/<ticket_id>/vorschlaege')
@team_required
def api_ticket_suggestions(ticket_id):
    """Up to WISSEN_SUGGESTIONS knowledge-base entries similar to this ticket,
    found by the words of its subject and message. Tasks get none: the
    knowledge base holds solved errors only. The team's votes steer the
    list: an entry rated unhelpful for this ticket is left out, one rated
    helpful comes first, and the sum of all votes on an entry counts for
    every ticket ('bewertung' is this ticket's own vote)."""
    with _data_lock:
        ticket = next((t for t in db.get_tickets()
                       if str(t['id']) == ticket_id), None)
    if ticket is None:
        return jsonify({"error": "Ticket nicht gefunden"}), 404
    if ticket.get('typ') == "Aufgabe":
        return jsonify([])
    votes = db.get_kv(VOTES_KEY) or {}
    own = {eid: by[ticket_id] for eid, by in votes.items() if ticket_id in by}
    others = [e for e in wissen_entries()
              if str(e['id']) != ticket_id and own.get(str(e['id'])) != -1]
    # ponytail: plain word overlap - a hit needs one word in subject/solution
    # or two elsewhere. Weight words by rarity if the suggestions get noisy.
    # A vote weighs like half a word in the subject and adds up without a
    # limit; cap the sum if much-praised entries crowd out better matches.
    hits = wissen_search(others, f"{ticket.get('fehler') or ''} {ticket.get('nachricht') or ''}",
                         min_score=2, min_len=3,
                         bonus={eid: sum(by.values()) for eid, by in votes.items()})
    hits.sort(key=lambda e: own.get(str(e['id'])) != 1)  # stable: helpful first
    return jsonify([dict(e, bewertung=own.get(str(e['id']), 0))
                    for e in hits[:WISSEN_SUGGESTIONS]])


@app.route('/api/tickets/<ticket_id>/vorschlaege/<entry_id>', methods=['PUT'])
@team_required
def api_rate_suggestion(ticket_id, entry_id):
    """The team's vote on a suggestion for this ticket: 1 helpful, -1 not
    helpful, 0 takes the vote back. One vote per ticket and entry, the last
    one wins. api_ticket_suggestions describes the effect."""
    data = request.get_json(silent=True)
    value = data.get('bewertung') if isinstance(data, dict) else None
    if type(value) is not int or value not in VOTE_LABELS:
        return jsonify({"error": "Bewertung muss 1, -1 oder 0 sein."}), 400
    with _data_lock:
        ticket = next((t for t in db.get_tickets()
                       if str(t['id']) == ticket_id), None)
    entry = None if entry_id == ticket_id else next(
        (e for e in wissen_entries() if str(e['id']) == entry_id), None)
    if ticket is None or entry is None:
        return jsonify({"error": "Ticket oder Vorschlag nicht gefunden"}), 404
    with _data_lock:
        votes = db.get_kv(VOTES_KEY) or {}
        by_ticket = votes.setdefault(entry_id, {})
        by_ticket.pop(ticket_id, None)
        if value:
            by_ticket[ticket_id] = value
        db.set_kv(VOTES_KEY, votes)
    audit("Vorschlag bewertet",
          f"{ticket_summary(ticket)}: {ticket_summary(entry)} {VOTE_LABELS[value]}",
          ticket_id)
    return jsonify({"bewertung": value})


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
    with _data_lock:
        deleted = db.delete_archive_ticket(ticket_id)
        if deleted is not None and not any(
                str(t.get('id')) == ticket_id for t in db.get_tickets()):
            forget_votes(ticket_id)
    if deleted is None:
        return jsonify({"error": "Archiveintrag nicht gefunden"}), 404
    audit("Archiveintrag gelöscht", ticket_summary(deleted), ticket_id)
    return '', 204


@app.route('/api/archiv/bilder/<att_id>')
@team_required
def api_archive_image(att_id):
    return _image_response(db.get_archive_attachment(att_id))
