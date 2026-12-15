"""Tickets: classification, validation, images, the report form, the
reporter's own view and the ticket API.
"""
from flask import jsonify, redirect, render_template, request
from datetime import datetime
from werkzeug.utils import secure_filename
import re
import uuid

import db
import auth
import notify
from core import app, _data_lock, utc_stamp
from auth import (assignee_name, audit, current_user, display_name,
                  login_required, reporter_name, team_required,
                  _upn_titlecase, user_in_team, user_is_admin)


MAX_MESSAGE_LEN = 2000
MAX_USER_LEN = 200

# Limits for the ticket detail fields (v0.1.4): step checklist, comment
# boxes and the communication note. Kept generous but bounded so a client
# cannot bloat the database.
MAX_STEP_LEN = 500
MAX_STEPS = 50
MAX_COMMENT_LEN = 2000
MAX_COMMENTS = 50
MAX_NOTE_LEN = 500
MAX_LOESUNG_LEN = 2000  # solution text captured when a ticket is resolved
SUBFIELD_ID_MAX = 64

# Image attachments (v0.8.0): allowed formats are checked by magic bytes,
# never by filename or client-supplied MIME. SVG stays out (scriptable).
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGES_PER_COMMENT = 3
MAX_IMAGES_PER_REPORT = 5

# Keywords grouped by type - controls the automatic classification.
# Longer/more specific variants are deduplicated automatically in
# extract_keywords (a generic match contained in a specific one is dropped).
ERROR_KEYWORDS = [
    "problem", "läuft nicht", "funktioniert nicht", "geht nicht mehr",
    "geht nicht", "startet nicht", "öffnet nicht", "lädt nicht",
    "reagiert nicht", "lässt sich nicht", "bleibt hängen", "friert ein",
    "eingefroren", "stürzt ab", "abgestürzt", "fehlermeldung", "fehler",
    "bluescreen", "bsod", "kein zugriff", "kein zugang", "keine verbindung",
    "verbindung verloren", "offline", "sehr langsam", "extrem langsam",
    "viel zu langsam", "bug", "crash", "hängt", "kaputt", "defekt",
]
# Requests / asking for help (specific variants first)
TASK_KEYWORDS = [
    "kannst du für mich", "kannst du mir helfen", "kannst du mir",
    "kannst du vorbeikommen", "kannst du das übernehmen", "kannst du",
    "könntest du", "würdest du", "kümmerst du dich", "übernimmst du",
    "erledigst du das", "erledigst du", "machst du das", "machst du",
    "hilfst du", "brauche hilfe", "brauche unterstützung", "bitte um hilfe",
    "bitte", "benötige", "brauche", "einrichten", "einrichtung", "installier",
    "konfigurier", "aufsetzen", "bestellen", "bestellung", "beantragen",
    "anlegen", "freischalten", "freischaltung", "berechtigung",
    "passwort zurücksetzen", "zurücksetzen", "zugriff einrichten",
    "neuer mitarbeiter", "neue mitarbeiterin", "umziehen",
]
KEYWORDS = ERROR_KEYWORDS + TASK_KEYWORDS

# ---------------------------------------------------------------------------
# Priority signals, read by classify_priority. What the reporter says about
# the urgency counts for errors and tasks alike; symptoms of a malfunction
# (SEVERITY_KEYWORDS) only raise errors. Entries match as whole words or
# phrases, with German endings ("dringend" also finds "dringendes").
# ---------------------------------------------------------------------------

# "Not urgent" in so many words -> "Niedrig". Negated urgency ("nicht eilig",
# "keine Dringlichkeit") is not listed here, see _NEGATED_URGENCY.
LOW_PRIORITY_KEYWORDS = [
    "unwichtig", "unkritisch", "nebensächlich", "kleinigkeit",
    "schönheitsfehler", "kosmetisch",
    "bei gelegenheit", "bei nächster gelegenheit", "bei zeit",
    "wenn ihr zeit habt", "wenn ihr mal zeit habt", "wenn du zeit hast",
    "wenn du mal zeit hast", "wenn jemand zeit hat", "wenn zeit ist",
    "wenn mal zeit ist", "sobald zeit ist", "wenn es passt",
    "wenn es mal passt", "wenns passt",
    "das hat zeit", "es hat zeit", "hat noch zeit", "hat zeit bis",
    "zeit lassen", "lass dir zeit", "lasst euch zeit", "kann warten",
    "eilt nicht", "eilt überhaupt nicht", "eilt gar nicht",
    "eilt wirklich nicht", "eilt aber nicht",
    "dringend ist es nicht", "dringend ist das nicht", "eilig ist es nicht",
    "eilig ist das nicht", "eilig habe ich es nicht", "eilig hab ich es nicht",
    "irgendwann mal", "halb so wild", "kein muss", "nice to have",
    "nur zur info", "stört nicht weiter", "stört mich nicht",
    "niedrige priorität", "niedrige prio", "geringe priorität", "geringe prio",
    "niedrige dringlichkeit", "geringe dringlichkeit", "dringlichkeit niedrig",
    "dringlichkeit gering", "low prio", "low priority",
    "nächste woche reicht", "reicht nächste woche", "reicht auch nächste woche",
]

# Negated urgency: negation + up to two intensifiers + urgency word, e.g.
# "nicht eilig", "nicht ganz so dringend", "keine große Eile", "nichts
# Dringendes", "ohne Zeitdruck".
_NEGATIONS = ["nicht", "nichts", "nix", "kein", "keine", "keinen", "keiner",
              "keinerlei", "ohne", "kaum", "weniger"]
_INTENSIFIERS = ["so", "ganz", "gar", "wirklich", "unbedingt", "besonders",
                 "sonderlich", "sehr", "allzu", "zu", "mehr", "akut", "super",
                 "extrem", "hohe", "hohen", "große", "großen", "großer",
                 "besondere", "besonderen", "echte", "echter"]
_NEGATABLE = ["dringend", "dringlich", "dringlichkeit", "eilig", "eile",
              "wichtig", "kritisch", "zeitkritisch", "notfall", "zeitdruck",
              "hektik", "stress", "priorität", "prio", "sofort", "schlimm",
              "tragisch"]

# A clear emergency -> "Dringend".
EMERGENCY_KEYWORDS = [
    "notfall", "produktion steht", "produktionsstillstand",
    "produktionsausfall", "fertigung steht", "alle betroffen",
    "alle sind betroffen", "niemand kann", "keiner kann", "nichts geht mehr",
    "geht nichts mehr", "gar nichts geht",
    "totalausfall", "totaler ausfall", "komplettausfall", "kompletter ausfall",
    "komplett ausgefallen",
    "bitte sofort", "sofort hilfe", "brauche sofort", "benötige sofort",
    "sofortige hilfe", "sofortige unterstützung",
    "sehr dringend", "extrem dringend", "äußerst dringend", "super dringend",
    "höchste priorität", "höchste prio", "höchste dringlichkeit", "top prio",
    "es brennt", "sicherheitsvorfall", "gehackt", "ransomware", "datenverlust",
]

# The reporter calls it urgent -> "Hoch".
URGENCY_KEYWORDS = [
    "dringend", "dringendst", "dringlich", "hohe dringlichkeit",
    "dringlichkeit hoch", "dringlichkeit: hoch", "eilig", "eilt", "in eile",
    "zeitkritisch", "zeitdruck", "kritisch",
    "sehr wichtig", "extrem wichtig", "äußerst wichtig", "enorm wichtig",
    "wirklich wichtig", "hohe priorität", "hohe prio", "priorität hoch",
    "priorität: hoch", "prio hoch",
    "asap", "schnellstmöglich", "schnellstens", "so schnell wie möglich",
    "möglichst schnell", "möglichst bald", "baldmöglichst", "umgehend",
    "unverzüglich", "zeitnah", "kurzfristig", "heute noch", "noch heute",
    "bis morgen", "deadline", "frist läuft", "kunde wartet", "kunden warten",
    "kann nicht arbeiten", "können nicht arbeiten",
    "kann nicht weiterarbeiten", "nicht arbeitsfähig", "arbeitsunfähig",
    "virus", "trojaner", "phishing",
]

# Symptoms that raise a malfunction to "Hoch" - a curated list, deliberately
# narrower than ERROR_KEYWORDS ("sehr langsam"/"bug" must not escalate).
SEVERITY_KEYWORDS = [
    "ausfall", "ausfälle", "ausgefallen", "serverausfall", "netzwerkausfall",
    "systemausfall", "stromausfall", "internetausfall",
    "geht nicht mehr", "geht nicht", "geht gar nicht", "geht nichts",
    "funktioniert nicht mehr", "funktioniert gar nicht", "startet nicht mehr",
    "fährt nicht hoch", "fährt nicht mehr hoch", "bootet nicht",
    "lässt sich nicht starten", "lässt sich nicht einschalten",
    "kein zugriff", "keinen zugriff", "kein zugang", "keinen zugang",
    "keine verbindung", "kein internet", "kein netzwerk", "kein netz",
    "abgestürzt", "stürzt ab", "bluescreen", "bsod", "schwarzer bildschirm",
    "bildschirm bleibt schwarz", "konto gesperrt", "account gesperrt",
    "ausgesperrt", "kann mich nicht anmelden", "anmeldung nicht möglich",
    "login nicht möglich", "daten weg", "dateien weg", "sofort",
]

# How much the reporter is held up - asked in the self-service form. The
# answer sets the priority the ticket starts with (an emergency found in the
# text still wins); the team changes it in the dashboard when they look at
# the ticket. "Nein" is preselected in the form and says little, so there
# the text classification decides (None).
IMPAIRMENT_PRIORITY = {
    "Nein": None,
    "Das Problem behindert mich": "Hoch",
    "Die Arbeit steht still": "Dringend",
}
IMPAIRMENTS = list(IMPAIRMENT_PRIORITY)

# Ticket type
TYPES = ["Fehler", "Aufgabe"]
DEFAULT_TYPE = "Fehler"

def _fold(text):
    """Lowercase + umlaut folding so 'laeuft nicht' matches 'läuft nicht'."""
    text = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return text

# A line that only greets ("Hallo zusammen,", "Guten Morgen", "Liebes IT-Team,")
_GREETING_LINE_RE = re.compile(
    r'(hallo|hi|hey|moin|servus|guten (morgen|tag|abend)|liebe[rs]?|sehr geehrte[rs]?)'
    r'( [\w.-]+){0,3}\s*[,!.]?', re.IGNORECASE)


# "[Bild 2]" in a message stands for the second file of the ticket's "bilder"
# (report form, the file sits at this point of the text). The pages render
# it as a thumbnail (messageWithImages in common.js).
IMAGE_MARK_RE = re.compile(r'\[Bild \d+\]')


def first_sentence(text, limit=60):
    """First line of the message as a readable subject, cut to `limit`
    characters. Cutting at the first punctuation mark turned 'z.B. beim
    Start ...' into 'z'. A line that only greets is skipped if more follows."""
    lines = [re.sub(r'\s+', ' ', line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    content = [line for line in lines if not _GREETING_LINE_RE.fullmatch(line)]
    snippet = (content or lines or [''])[0]
    if len(snippet) > limit:
        snippet = snippet[:limit].rstrip() + "…"
    return snippet

# Status / buckets. "In Arbeit" and "Wartet" (v0.9.0) still count as open:
# they never set geloest_am and are untouched by the archive sweep.
STATUS = ["Offen", "In Arbeit", "Wartet", "Erledigt", "Nicht lösbar"]
DEFAULT_STATUS = "Offen"
OPEN_STATUS = ["Offen", "In Arbeit", "Wartet"]
ARCHIVE_STATUS = ["Erledigt", "Nicht lösbar"]  # "resolved": sweep + delete guard
ARCHIVE_PAGE_STATUS = ["Nicht lösbar"]  # the /archiv view; Erledigt lives in /wissen

def bucket_status(bucket):
    """Returns the allowed statuses for a bucket name."""
    if bucket == "archiv":
        return ARCHIVE_PAGE_STATUS
    if bucket == "alle":
        return STATUS
    return OPEN_STATUS  # default: only open tickets

# Selection lists for the ticket dropdowns
PRIORITIES = ["Niedrig", "Mittel", "Hoch", "Dringend"]
DEFAULT_PRIORITY = "Mittel"
UNASSIGNED = ""  # "Nicht zugewiesen"

def claim_conflict(entry, data):
    """A claim ('nur_wenn_frei': take it only while nobody has it) that came
    second: returns the 409 response, else None. Without the flag a
    bearbeiter change is a deliberate reassignment and always applies."""
    current = entry.get('bearbeiter') or ''
    if data.get('nur_wenn_frei') and current and current != data.get('bearbeiter'):
        return jsonify({"error": f"Bereits übernommen von {current}."}), 409
    return None

def classify_type(text, keywords):
    """Determines the type by scoring error vs. task signals. A question mark
    counts as a request hint. The higher score wins; on a tie a malfunction
    stays a malfunction (DEFAULT_TYPE) unless the message is a question."""
    err = sum(kw in ERROR_KEYWORDS for kw in keywords)
    task = sum(kw in TASK_KEYWORDS for kw in keywords)
    if "?" in text:
        task += 1
    if task > err:
        return "Aufgabe"
    if err > task:
        return "Fehler"
    return "Aufgabe" if "?" in text else DEFAULT_TYPE

_ENDING = r'(?:e[rsnm]?|n)?\b'  # dringend -> dringende(r/s/n/m), eile -> eilen


def _alternatives(words):
    return '|'.join(sorted({re.escape(_fold(w)) for w in words}, key=len, reverse=True))


def _signal_pattern(keywords):
    """One regex for a keyword list, for the folded text."""
    return re.compile(r'\b(?:' + _alternatives(keywords) + ')' + _ENDING)


_LOW_PRIORITY = _signal_pattern(LOW_PRIORITY_KEYWORDS)
_EMERGENCY = _signal_pattern(EMERGENCY_KEYWORDS)
_URGENCY = _signal_pattern(URGENCY_KEYWORDS)
_SEVERITY = _signal_pattern(SEVERITY_KEYWORDS)
# A "nicht" that belongs to a symptom ("geht nicht dringend Hilfe") negates
# nothing: no match right after the verbs of the ERROR_KEYWORDS ending in it.
_NEGATED_URGENCY = re.compile(
    ''.join(f"(?<!{re.escape(_fold(kw)[:-len('nicht')])})"
            for kw in ERROR_KEYWORDS if kw.endswith(" nicht"))
    + r'\b(?:' + _alternatives(_NEGATIONS) + ') '
    + '(?:(?:' + _alternatives(_INTENSIFIERS) + ') ){0,2}'
    + '(?:' + _alternatives(_NEGATABLE) + ')' + _ENDING)


def classify_priority(text, type_value):
    """Rule-based priority at creation; manual changes are never overwritten.
    What the reporter says about the urgency wins, for errors and tasks:
    'not urgent' -> 'Niedrig', an emergency -> 'Dringend', urgent -> 'Hoch'.
    Without such a statement a malfunction ('Fehler') with a severity symptom
    becomes 'Hoch', everything else stays DEFAULT_PRIORITY."""
    # ponytail: keyword rules, no grammar. A negation after the urgency word
    # is only seen in the listed phrases ("dringend ist es nicht"), not in
    # free form ("nicht so, dass es dringend wäre"). A language model is the
    # upgrade path if the lists stop being enough.
    # Line breaks stay: "geht nicht\nDringend!" is no negation.
    folded = re.sub(r'[ \t]+', ' ', _fold(text))
    rest, negated = _NEGATED_URGENCY.subn(' | ', folded)
    rest, low = _LOW_PRIORITY.subn(' | ', rest)
    explicit = ("Dringend" if _EMERGENCY.search(rest)
                else "Hoch" if _URGENCY.search(rest) else None)
    if negated or low:
        # "Sehr dringend ... das andere ist nicht eilig": the team decides.
        return DEFAULT_PRIORITY if explicit else "Niedrig"
    if explicit:
        return explicit
    if type_value == "Fehler" and _SEVERITY.search(rest):
        return "Hoch"
    return DEFAULT_PRIORITY

def normalize_ticket(ticket):
    """Fills in missing fields on legacy tickets (backward compatibility)."""
    ticket.setdefault("nr", None)  # running number (v0.5.1); None on legacy rows
    ticket.setdefault("prioritaet", DEFAULT_PRIORITY)
    ticket.setdefault("bearbeiter", UNASSIGNED)
    ticket.setdefault("status", DEFAULT_STATUS)
    ticket.setdefault("ansprechpartner", "")  # v0.10.0
    ticket.setdefault("geraet", "")                 # v1.6.0, Angabe des Melders
    ticket.setdefault("einschraenkung", "")         # v1.6.0, Angabe des Melders
    ticket.setdefault("loesung", "")  # v1.0.0
    # Detail fields (v0.1.4) - backward compatible defaults for older tickets
    ticket.setdefault("ruecksprache", {"done": False, "zeit": None, "autor": None, "notiz": ""})
    ticket.setdefault("schritte", [])
    ticket.setdefault("kommentare", [])
    for _c in ticket["kommentare"]:
        if isinstance(_c, dict):
            _c.setdefault("extern", False)   # v1.4.1: intern/extern
    ticket.setdefault("bilder", [])
    ticket.setdefault("geloest_am", None)
    ticket.setdefault("deadline", "")              # v1.2.0 (Faelligkeitsdatum, nur Team)
    ticket.setdefault("deadline_notified", False)  # Dedup fuer die Ueberfaellig-Erinnerung
    ticket.setdefault("mitbearbeiter", [])         # zusaetzliche Bearbeiter (Primaer: bearbeiter)
    ticket.setdefault("geaendert_am", None)        # last team edit; age hint counts from here
    if "typ" not in ticket:
        ticket["typ"] = classify_type(ticket.get("nachricht", ""), ticket.get("keywords", []))
    return ticket

def ticket_summary(ticket):
    """Short description of a ticket for the log."""
    nr = ticket.get("nr")
    prefix = f"#{nr} " if isinstance(nr, int) else ""
    return f"{prefix}„{ticket.get('fehler', '?')}“ von {ticket.get('nutzer', '?')}"

def extract_keywords(text):
    folded = _fold(text)
    # Leading word boundary: avoids matches mid-word ("bug" in "Debugger"),
    # but allows German compounds ("fehler" -> "Fehlermeldung").
    # Folded on both sides so umlaut typos ("laeuft") still match.
    found = [kw for kw in KEYWORDS
             if re.search(r'\b' + re.escape(_fold(kw)), folded)]
    # Remove generic matches that are contained in a more specific match
    # (e.g. drop "kannst du" if "kannst du für mich" also matches)
    result = [kw for kw in found
              if not any(kw != other and kw in other for other in found)]
    return result


def add_ticket(user, message, error=None, ticket_type=None, source="manual",
               assignee=UNASSIGNED, images=None, ansprechpartner="",
               reporter_upn=None, geraet="", einschraenkung="", creator=None):
    # Image marks ("[Bild 1]") place screenshots in the text; they are no
    # words for subject, keywords and classification.
    text = IMAGE_MARK_RE.sub(" ", message)
    keywords = extract_keywords(text)
    # Type: manual entry takes precedence, otherwise classify automatically
    type_value = ticket_type if ticket_type in TYPES else classify_type(text, keywords)
    # Subject: manual entry takes precedence, otherwise the first sentence of
    # the message (readable) with a type-specific fallback for empty messages
    if error:
        subject = error
    else:
        subject = first_sentence(text) or (
            "Allgemeine Aufgabe" if type_value == "Aufgabe" else "Unbekannter Fehler")
    # The reporter's answer decides how urgent the ticket starts out. Only a
    # clear emergency in the text ("Dringend") overrides it.
    auto_priority = classify_priority(f"{subject}\n{text}", type_value)
    priority = (auto_priority if auto_priority == "Dringend"
                else IMPAIRMENT_PRIORITY.get(einschraenkung) or auto_priority)
    ticket = {
        "id": uuid.uuid4().hex,
        "datum": utc_stamp(),
        "nutzer": user,
        # Account of the reporter (self-service only): ownership in "Meine
        # Tickets" is decided by this, not by the display name.
        "nutzer_upn": (reporter_upn or "").casefold() or None,
        # Account of the team member who created the ticket in the dashboard.
        "ersteller": creator,
        "ansprechpartner": ansprechpartner,
        # What the reporter said about the device and how much the problem
        # holds them up. Information only - the team sets "prioritaet".
        "geraet": geraet,
        "einschraenkung": einschraenkung,
        "typ": type_value,
        "fehler": subject,
        "nachricht": message,
        "keywords": keywords,
        "prioritaet": priority,
        "bearbeiter": assignee if assignee in auth.ASSIGNEES else UNASSIGNED,
        "status": DEFAULT_STATUS,
        "loesung": "",
        "ruecksprache": {"done": False, "zeit": None, "autor": None, "notiz": ""},
        "schritte": [],
        "kommentare": [],
        "bilder": [],
        "source": source
    }
    attachments = []
    with _data_lock:
        tickets = db.get_tickets()
        ticket["nr"] = db.next_ticket_nr()  # running number, allocated under lock
        for img in (images or []):
            att = dict(img)
            att.update({"id": uuid.uuid4().hex, "ticket_id": ticket["id"],
                        "kommentar_id": None,
                        "zeit": utc_stamp()})
            attachments.append(att)
            ticket["bilder"].append(att["id"])
        tickets.append(ticket)
        db.save_tickets(tickets, insert_attachments=attachments)
    suffix = f" ({len(attachments)} Anhang/Anhänge)" if attachments else ""
    audit("Ticket erstellt", ticket_summary(ticket) + suffix, ticket["id"])
    notify.notify_teams(ticket)
    return ticket


def _parse_ticket_input(data):
    """Shared validation for the two ticket-creation endpoints (manual + self-
    service). Returns (fields, None) on success or (None, (response, status)) on
    error, so the length limits / assignee check / error strings live in one
    place."""
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Ungültiger JSON-Body"}), 400)
    if any(not isinstance(data.get(k), (str, type(None))) for k in (
            'user', 'message', 'fehler', 'bearbeiter', 'ansprechpartner',
            'geraet', 'einschraenkung', 'typ')):
        return None, (jsonify({"error": "Die Felder müssen Text sein."}), 400)
    user = (data.get('user') or '').strip()
    message = (data.get('message') or '').strip()
    error = (data.get('fehler') or '').strip()
    assignee = (data.get('bearbeiter') or '').strip()
    ansprechpartner = (data.get('ansprechpartner') or '').strip()
    geraet = (data.get('geraet') or '').strip()
    einschraenkung = (data.get('einschraenkung') or '').strip()
    if not user or not message:
        return None, (jsonify({"error": "Felder 'user' und 'message' sind erforderlich"}), 400)
    if (len(user) > MAX_USER_LEN or len(message) > MAX_MESSAGE_LEN
            or len(error) > MAX_USER_LEN or len(ansprechpartner) > MAX_USER_LEN
            or len(geraet) > MAX_USER_LEN):
        return None, (jsonify({"error": "Eingabe zu lang"}), 400)
    if assignee and assignee not in auth.ASSIGNEES:
        return None, (jsonify({"error": "Unbekannter Bearbeiter"}), 400)
    if einschraenkung and einschraenkung not in IMPAIRMENTS:
        return None, (jsonify({"error": "Ungültige Angabe zur Einschränkung"}), 400)
    ticket_type = (data.get('typ') or '').strip()
    if ticket_type and ticket_type not in TYPES:
        return None, (jsonify({"error": "Ungültige Art"}), 400)
    return {"user": user, "message": message, "error": error,
            "assignee": assignee, "ansprechpartner": ansprechpartner,
            "geraet": geraet, "einschraenkung": einschraenkung,
            "ticket_type": ticket_type}, None

# ---------------------------------------------------------------------------
# Ticket detail fields (v0.1.4): communication flag, step checklist, comments.
# The frontend sends the FULL value of each field; the server reconciles it
# against the stored ticket and assigns timestamps authoritatively (clients
# have no trustworthy clock). Rows without text are dropped. IDs supplied by
# the client are kept (so timestamps on unchanged rows survive the round-trip);
# missing/invalid IDs get a fresh server id.
# ---------------------------------------------------------------------------

_SAFE_ID_RE = re.compile(r'\A[A-Za-z0-9_-]{1,%d}\Z' % SUBFIELD_ID_MAX)

def _clean_subfield_id(value):
    """Accepts only opaque, safe ids (alphanumeric / _ / -). Anything else -
    e.g. an id carrying characters that could break out of a JS string in an
    inline event handler - is replaced by a fresh server id. Client UUIDs and
    uuid4().hex both match; this closes a stored-XSS vector at the data layer."""
    if isinstance(value, str) and _SAFE_ID_RE.match(value):
        return value
    return uuid.uuid4().hex

def reconcile_steps(old_steps, incoming):
    """erledigt_zeit is set when a step becomes done and preserved while it
    stays done; cleared when unchecked. Steps without text are dropped."""
    prev_by_id = {s.get("id"): s for s in old_steps if isinstance(s, dict)}
    result = []
    for item in incoming:
        if not isinstance(item, dict):
            continue
        text = (item.get("text") or "").strip()
        if not text:
            continue
        sid = _clean_subfield_id(item.get("id"))
        prev = prev_by_id.get(sid)
        done = bool(item.get("done"))
        step = {"id": sid, "text": text[:MAX_STEP_LEN], "done": done}
        if done:
            step["erledigt_zeit"] = (
                prev.get("erledigt_zeit") if prev and prev.get("done") else None
            ) or utc_stamp()
        else:
            step["erledigt_zeit"] = None
        result.append(step)
    return result

def reconcile_comments(old_comments, incoming, attachment_comment):
    """Append-only (v1.4.1): existing comments are immutable (text, images,
    timestamp, author, extern kept from storage) and cannot be removed; only
    unknown ids are appended. New comments capture author + extern flag.
    Comments without text AND images are dropped only when new.
    attachment_comment maps each attachment id of the ticket to the comment
    box it was uploaded for: a new comment keeps only its own images, so an
    image of an internal comment never shows up in an external one."""
    actor = current_user() or "unbekannt"
    result = []
    seen = set()
    # 1) keep every stored comment verbatim, in stored order
    for prev in old_comments:
        if isinstance(prev, dict) and prev.get("id"):
            kept = dict(prev)
            kept.setdefault("extern", False)
            result.append(kept)
            seen.add(prev["id"])
    # 2) append genuinely new comments from the incoming array
    for item in incoming:
        if not isinstance(item, dict):
            continue
        cid = _clean_subfield_id(item.get("id"))
        if cid in seen:
            continue  # existing -> immutable, ignore incoming changes
        text = (item.get("text") or "").strip()[:MAX_COMMENT_LEN]
        bilder = [b for b in (item.get("bilder") or [])
                  if isinstance(b, str) and b in attachment_comment
                  and attachment_comment[b] == cid]
        if not text and not bilder:
            continue
        result.append({"id": cid, "text": text, "bilder": bilder,
                       "zeit": utc_stamp(), "autor": actor,
                       "extern": bool(item.get("extern"))})
        seen.add(cid)
    return result

def reconcile_ruecksprache(old, incoming):
    """Communication flag with auto timestamp + small note. zeit/autor are set
    when the flag goes True and preserved while it stays True; cleared on False."""
    old = old if isinstance(old, dict) else {}
    done = bool(incoming.get("done"))
    notiz = (incoming.get("notiz") or "").strip()[:MAX_NOTE_LEN]
    result = {"done": done, "notiz": notiz}
    if done:
        result["zeit"] = old.get("zeit") or utc_stamp()
        result["autor"] = old.get("autor") or current_user() or "unbekannt"
    else:
        result["zeit"] = None
        result["autor"] = None
    return result

def validate_detail_fields(data):
    """Pre-lock structural validation for the v0.1.4 detail fields.
    Returns an error message or None."""
    if 'schritte' in data:
        steps = data['schritte']
        if not isinstance(steps, list):
            return "Feld 'schritte' muss eine Liste sein."
        if len(steps) > MAX_STEPS:
            return f"Zu viele Schritte (max. {MAX_STEPS})."
        for s in steps:
            if not isinstance(s, dict) or not isinstance(s.get("text", ""), str):
                return "Ungültiger Schritt."
            if len(s.get("text", "").strip()) > MAX_STEP_LEN:
                return f"Schritt zu lang (max. {MAX_STEP_LEN} Zeichen)."
    if 'kommentare' in data:
        comments = data['kommentare']
        if not isinstance(comments, list):
            return "Feld 'kommentare' muss eine Liste sein."
        if len(comments) > MAX_COMMENTS:
            return f"Zu viele Kommentare (max. {MAX_COMMENTS})."
        for c in comments:
            if not isinstance(c, dict) or not isinstance(c.get("text", ""), str):
                return "Ungültiger Kommentar."
            if len(c.get("text", "").strip()) > MAX_COMMENT_LEN:
                return f"Kommentar zu lang (max. {MAX_COMMENT_LEN} Zeichen)."
            bilder = c.get("bilder", [])
            if not isinstance(bilder, list) or len(bilder) > MAX_IMAGES_PER_COMMENT:
                return f"Zu viele Bilder je Kommentar (max. {MAX_IMAGES_PER_COMMENT})."
            if any(not isinstance(b, str) for b in bilder):
                return "Ungültige Bild-Referenz."
    if 'ruecksprache' in data:
        rs = data['ruecksprache']
        if not isinstance(rs, dict):
            return "Feld 'ruecksprache' muss ein Objekt sein."
        if not isinstance(rs.get("notiz", ""), str) or len(rs.get("notiz", "").strip()) > MAX_NOTE_LEN:
            return f"Notiz zu lang (max. {MAX_NOTE_LEN} Zeichen)."
    if 'loesung' in data:
        if not isinstance(data['loesung'], str):
            return "Feld 'loesung' muss Text sein."
        if len(data['loesung'].strip()) > MAX_LOESUNG_LEN:
            return f"Lösung zu lang (max. {MAX_LOESUNG_LEN} Zeichen)."
    return None

def _sniff_image(data):
    """MIME type by magic bytes for the allowed image formats, else None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _read_image_upload(file_storage, allow_pdf=False):
    """Validates one uploaded image (or PDF if allow_pdf - report form only).
    Returns (att, None) with att containing filename/mime/size/data, or
    (None, error_message)."""
    data = file_storage.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        return None, f"Datei zu groß (max. {MAX_IMAGE_BYTES // (1024 * 1024)} MB)."
    mime = _sniff_image(data)
    if mime is None and allow_pdf and data[:5] == b"%PDF-":
        mime = "application/pdf"
    if mime is None:
        if allow_pdf:
            return None, "Nur Bilder (PNG, JPEG, WebP, GIF) und PDF sind erlaubt."
        return None, "Nur Bilder (PNG, JPEG, WebP, GIF) sind erlaubt."
    filename = secure_filename(file_storage.filename or "") or "bild"
    return {"filename": filename[:200], "mime": mime,
            "size": len(data), "data": data}, None

@app.route('/dashboard')
@team_required
def dashboard():
    return render_template('dashboard.html', page='main',
                           current_user=assignee_name(),
                           is_admin=user_is_admin())


# ---------------------------------------------------------------------------
# Self-service ticket form (every signed-in tenant user; no password)
# ---------------------------------------------------------------------------

@app.route('/mitarbeiter')
@login_required
def mitarbeiter():
    """Self-service ticket form for every signed-in tenant user - Easy Auth has
    already authenticated them, so there is no password. The reporter name is
    fixed to the identity."""
    return render_template('mitarbeiter_ticket.html', melder=reporter_name(),
                           einschraenkungen=IMPAIRMENTS)

@app.route('/api/mitarbeiter/tickets', methods=['POST'])
@login_required
def api_mitarbeiter_create_ticket():
    """Self-service ticket creation - creation only, open to every signed-in
    tenant user. The reporter name ('nutzer') is set authoritatively from the
    identity; a client-supplied 'user' is ignored. Accepts JSON or multipart/
    form-data with up to MAX_IMAGES_PER_REPORT screenshots."""
    images = []
    if request.content_type and request.content_type.startswith('multipart/'):
        payload = request.form.to_dict()
        files = [f for f in request.files.getlist('bilder') if f and f.filename]
        if len(files) > MAX_IMAGES_PER_REPORT:
            return jsonify({"error": f"Zu viele Anhänge "
                                     f"(max. {MAX_IMAGES_PER_REPORT})."}), 400
        for f in files:
            img, img_err = _read_image_upload(f, allow_pdf=True)
            if img_err:
                return jsonify({"error": img_err}), 400
            images.append(img)
    else:
        payload = request.get_json(silent=True)

    # Reporter name comes from the identity, not the client (authoritative).
    # Reporters do not assign anyone - that is up to the team in the dashboard.
    if isinstance(payload, dict):
        payload['user'] = reporter_name()
        payload.pop('bearbeiter', None)

    # The form's "Anfrage" is sent as type "Aufgabe"; without a type it is
    # detected automatically.
    fields, err = _parse_ticket_input(payload)
    if err:
        return err
    ticket = add_ticket(fields["user"], fields["message"],
                        error=fields["error"] or None, source="mitarbeiter",
                        ticket_type=fields["ticket_type"] or None,
                        images=images,
                        ansprechpartner=fields["ansprechpartner"],
                        reporter_upn=current_user(),
                        geraet=fields["geraet"],
                        einschraenkung=fields["einschraenkung"])
    return jsonify({"ok": True, "id": ticket["id"], "nr": ticket["nr"]}), 201


@app.route('/archiv')
@team_required
def archiv():
    return render_template('dashboard.html', page='archiv',
                           current_user=assignee_name(),
                           is_admin=user_is_admin())


def is_done_task(ticket):
    """A finished task: resolved ('Erledigt') and of type 'Aufgabe'. Tasks
    need no solution text and have their own view (/aufgaben), apart from
    the knowledge base."""
    return ticket.get('status') == "Erledigt" and ticket.get('typ') == "Aufgabe"


def is_wissen_entry(ticket):
    """The selection rule: a resolved error ('Erledigt', not a task) carrying
    a solution."""
    return (ticket.get('status') == "Erledigt" and not is_done_task(ticket)
            and bool((ticket.get('loesung') or '').strip()))


def solution_missing(ticket):
    """The obligation behind the selection rule: a resolved error without a
    solution. Checked wherever status, type or solution of a ticket change."""
    return (ticket.get('status') == "Erledigt"
            and not is_done_task(ticket) and not is_wissen_entry(ticket))


SOLUTION_REQUIRED = "Für den Status Erledigt ist bei Fehlern ein Lösungstext erforderlich."


def _image_response(att):
    """Serves a stored image inline, or 404 if there is none. nosniff: the
    stored MIME type comes from our own magic-byte check at upload."""
    if att is None:
        return jsonify({"error": "Bild nicht gefunden"}), 404
    resp = app.response_class(att["data"], mimetype=att["mime"])
    resp.headers["Content-Disposition"] = f'inline; filename="{att["filename"]}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp

# ---------------------------------------------------------------------------
# Reporter self-service (v1.4.1): a signed-in user sees their own tickets as a
# projection (only reporter-visible fields, only external/own comments) and can
# add external comments. No team_required - matched by account (_reporter_owns).
# ---------------------------------------------------------------------------

def _reporter_owns(ticket):
    """True if the ticket was reported by the currently signed-in user.
    Matched by account ('nutzer_upn', stored at self-service creation) -
    display names are neither unique nor stable. Tickets without a stored UPN
    (entered by the team, or reported before v1.5.0) belong to nobody here."""
    upn = ticket.get('nutzer_upn')
    return bool(upn) and upn == (current_user() or '').casefold()


# Fields a reporter may see. Everything else (prio, deadline, ruecksprache,
# schritte, keywords, source, geloest_am, ...) stays internal.
_REPORTER_FIELDS = ("id", "nr", "fehler", "nachricht", "status", "loesung",
                    "bearbeiter", "mitbearbeiter", "datum", "bilder")


# Reactions on comments. Stored per comment as {key: [accounts]}; the pages
# know the emoji that belongs to each key (REACTIONS in common.js).
REACTIONS = ("daumen_hoch", "daumen_runter", "lachen", "weinen", "herz")


def _project_reactions(comment, me):
    """Reactions of one comment as the pages render them: {key: {anzahl,
    mine, namen}} for every key somebody chose. Accounts become display names."""
    return {key: {"anzahl": len(users), "mine": me in users,
                  "namen": [display_name(u) for u in users]}
            for key, users in (comment.get('reaktionen') or {}).items() if users}


def _with_reaction_view(ticket):
    """Swaps the stored reactions of every comment for the rendered form.
    For responses to the dashboard only, never before saving."""
    me = current_user() or "unbekannt"
    for c in ticket.get('kommentare') or []:
        if isinstance(c, dict):
            c['reaktionen'] = _project_reactions(c, me)
    return ticket


def _react(ticket_id, comment_id, may_react):
    """Sets, replaces or takes back the reaction of the signed-in account on
    one comment: one reaction per account and comment, the same one again
    removes it. may_react(ticket, comment) decides whether this account may
    see the comment at all; otherwise it does not exist for them (404).
    Nobody is notified. A team reaction on the reporter's latest comment ends
    'Melder wartet auf Antwort' (see _reporter_waiting)."""
    data = request.get_json(silent=True)
    key = data.get('reaktion') if isinstance(data, dict) else None
    if key not in REACTIONS:
        return jsonify({"error": "Unbekannte Reaktion."}), 400
    me = current_user() or "unbekannt"
    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        comment = next((c for c in (ticket.get('kommentare') or [])
                        if isinstance(c, dict) and c.get('id') == comment_id),
                       None) if ticket else None
        if comment is None or not may_react(ticket, comment):
            return jsonify({"error": "Kommentar nicht gefunden"}), 404
        reactions = comment.get('reaktionen') or {}
        had = me in reactions.get(key, [])
        reactions = {k: [u for u in users if u != me] for k, users in reactions.items()}
        if not had:
            reactions.setdefault(key, []).append(me)
        comment['reaktionen'] = {k: users for k, users in reactions.items() if users}
        db.save_tickets(tickets)
    return jsonify(_project_reactions(comment, me))


@app.route('/api/tickets/<ticket_id>/kommentare/<comment_id>/reaktion', methods=['POST'])
@team_required
def api_react(ticket_id, comment_id):
    """Team: reaction on any comment of a ticket."""
    return _react(ticket_id, comment_id, lambda ticket, comment: True)


@app.route('/api/meine/tickets/<ticket_id>/kommentare/<comment_id>/reaktion',
           methods=['POST'])
@login_required
def api_meine_react(ticket_id, comment_id):
    """Reporter: reaction on a comment they see on their own ticket."""
    me = current_user()
    return _react(ticket_id, comment_id,
                  lambda ticket, comment: _reporter_owns(ticket) and _reporter_sees(comment, me))


def _reporter_sees(comment, me):
    """External comments reach the reporter. An internal one never leaves the
    team: it shows here only for its own author, and only while that account
    is in the team (a team member who reported the ticket themselves)."""
    return bool(comment.get('extern')) or (comment.get('autor') == me and user_in_team())


def _project_ticket_for_reporter(ticket):
    """Server-side projection: only reporter-visible fields and comments
    (_reporter_sees), comment authors rendered as display names."""
    me = current_user()
    out = {k: ticket.get(k) for k in _REPORTER_FIELDS}
    if ticket.get('status') != "Erledigt":
        out["loesung"] = ""  # drafts and internal notes stay internal
    komm = []
    for c in (ticket.get('kommentare') or []):
        if not isinstance(c, dict):
            continue
        if _reporter_sees(c, me):
            komm.append({"id": c.get('id'), "text": c.get('text') or '',
                         "bilder": c.get('bilder') or [],
                         "zeit": c.get('zeit'),
                         "autor": display_name(c.get('autor') or ''),
                         "extern": bool(c.get('extern')),
                         "mine": c.get('autor') == me,
                         "reaktionen": _project_reactions(c, me)})
    out["kommentare"] = komm
    return out


@app.route('/mytickets')
@login_required
def meine_tickets():
    return render_template('meine_tickets.html')


@app.route('/meine')
def meine_tickets_alt():
    # Old URL (bookmarks, Teams cards already sent).
    return redirect('/mytickets', code=301)


@app.route('/api/meine/tickets')
@login_required
def api_meine_tickets():
    """Reporter self-service: the signed-in user's own tickets as a projection."""
    with _data_lock:
        tickets = db.get_tickets()
    mine = []
    for t in tickets:
        normalize_ticket(t)
        if _reporter_owns(t):
            mine.append(_project_ticket_for_reporter(t))
    mine.sort(key=lambda h: h.get('datum') or '', reverse=True)
    return jsonify(mine)


@app.route('/api/meine/tickets/<ticket_id>/kommentar', methods=['POST'])
@login_required
def api_meine_add_comment(ticket_id):
    """Reporter appends one external comment to their own ticket: text and/or
    up to MAX_IMAGES_PER_COMMENT screenshots. Accepts JSON (text only) or
    multipart/form-data with the files in 'bilder'.
    A comment on a resolved ticket ('Erledigt') reopens it: otherwise it is
    gone from the dashboard and nobody sees that the reporter is waiting.
    The solution text stays as a draft for the team."""
    images = []
    if request.content_type and request.content_type.startswith('multipart/'):
        data = request.form
        files = [f for f in request.files.getlist('bilder') if f and f.filename]
        if len(files) > MAX_IMAGES_PER_COMMENT:
            return jsonify({"error": "Zu viele Bilder je Kommentar "
                                     f"(max. {MAX_IMAGES_PER_COMMENT})."}), 400
        for f in files:
            img, img_err = _read_image_upload(f)
            if img_err:
                return jsonify({"error": img_err}), 400
            images.append(img)
    else:
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get('text'), (str, type(None))):
            return jsonify({"error": "Ungültiger Kommentar."}), 400
    text = (data.get('text') or '').strip()
    if not text and not images:
        return jsonify({"error": "Kommentar darf nicht leer sein."}), 400
    if len(text) > MAX_COMMENT_LEN:
        return jsonify({"error": f"Kommentar zu lang (max. {MAX_COMMENT_LEN})."}), 400
    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None or not _reporter_owns(ticket):
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        normalize_ticket(ticket)
        if len(ticket['kommentare']) >= MAX_COMMENTS:
            return jsonify({"error": f"Zu viele Kommentare (max. {MAX_COMMENTS})."}), 400
        comment_id = uuid.uuid4().hex
        now = utc_stamp()
        attachments = [dict(img, id=uuid.uuid4().hex, ticket_id=ticket['id'],
                            kommentar_id=comment_id, zeit=now) for img in images]
        ticket['kommentare'].append({
            "id": comment_id, "text": text,
            "bilder": [att["id"] for att in attachments], "zeit": now,
            "autor": current_user() or "unbekannt", "extern": True,
            "melder": True})
        reopened = ticket['status'] == "Erledigt"
        if reopened:
            ticket['status'] = DEFAULT_STATUS
            ticket['geloest_am'] = None
        db.save_tickets(tickets, insert_attachments=attachments)
    audit("Melder-Kommentar",
          ticket_summary(ticket) + (f" ({len(attachments)} Bild(er))" if attachments else "")
          + (": wieder geöffnet" if reopened else ""), ticket['id'])
    notify.notify_teams_comment(ticket, text, len(attachments))
    return jsonify({"ok": True}), 201


def _last_reporter_comment(ticket):
    """The latest reporter-visible comment if the reporter wrote it, else None."""
    visible = [c for c in (ticket.get('kommentare') or [])
               if isinstance(c, dict) and c.get('extern')]
    return visible[-1] if visible and visible[-1].get('melder') else None


def _reporter_waiting(ticket):
    """True while the latest reporter-visible comment was written by the
    reporter and the team has neither answered it visibly, reacted to it nor
    acknowledged it on the dashboard (wartet_quittiert = its comment id)."""
    last = _last_reporter_comment(ticket)
    if last is None or ticket.get('wartet_quittiert') == last.get('id'):
        return False
    return not any(u != last.get('autor')
                   for users in (last.get('reaktionen') or {}).values() for u in users)


@app.route('/api/tickets/<ticket_id>/quittieren', methods=['POST'])
@team_required
def api_acknowledge_reporter(ticket_id):
    """Team: ends 'Melder wartet auf Antwort' without an answer, until the
    reporter writes again."""
    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        waiting = _reporter_waiting(ticket)
        if waiting:
            ticket['wartet_quittiert'] = _last_reporter_comment(ticket)['id']
            db.save_tickets(tickets)
    if waiting:
        audit("Rückmeldung quittiert", ticket_summary(ticket), ticket['id'])
    return jsonify({"ok": True})


def bucket_tickets(bucket):
    """The normalized tickets of a bucket. 'aufgaben' (finished tasks) also
    takes them from the long-term archive, marked 'archiviert'; a live ticket
    wins over its archived copy."""
    with _data_lock:  # do not read against a concurrent save_tickets() operation
        tickets = [normalize_ticket(t) for t in db.get_tickets()]
    if bucket == "aufgaben":
        live = {str(t['id']) for t in tickets}
        tickets += [dict(normalize_ticket(t), archiviert=True)
                    for t in db.get_archive_tickets() if str(t.get('id')) not in live]
        return [t for t in tickets if is_done_task(t)]
    allowed = bucket_status(bucket)
    return [t for t in tickets if t['status'] in allowed]


@app.route('/api/tickets')
@team_required
def get_tickets():
    grouped = {}
    for ticket in bucket_tickets(request.args.get('bucket', 'offen')):
        ticket['melder_wartet'] = _reporter_waiting(ticket)
        _with_reaction_view(ticket)
        date = ticket['datum'].split('T')[0]
        if date not in grouped:
            grouped[date] = []
        grouped[date].append(ticket)

    return jsonify(grouped)

@app.route('/api/tickets/summary')
@team_required
def get_summary():
    tickets = bucket_tickets(request.args.get('bucket', 'offen'))

    summary = {
        "total": len(tickets),
        "by_typ": {t: 0 for t in TYPES},
        "by_prioritaet": {p: 0 for p in PRIORITIES},
        "by_status": {},
        "by_error": {},
        "by_user": {},
        "by_bearbeiter": {},
    }

    for ticket in tickets:
        ticket_type = ticket['typ']
        prioritaet = ticket['prioritaet']
        status = ticket['status']
        error = ticket['fehler']
        user = ticket['nutzer']
        assignee = ticket['bearbeiter']

        summary['by_typ'][ticket_type] = summary['by_typ'].get(ticket_type, 0) + 1
        summary['by_prioritaet'][prioritaet] = summary['by_prioritaet'].get(prioritaet, 0) + 1
        summary['by_status'][status] = summary['by_status'].get(status, 0) + 1
        summary['by_error'][error] = summary['by_error'].get(error, 0) + 1
        summary['by_user'][user] = summary['by_user'].get(user, 0) + 1
        summary['by_bearbeiter'][assignee] = summary['by_bearbeiter'].get(assignee, 0) + 1
        for co in (ticket.get('mitbearbeiter') or []):
            if co != assignee:  # older tickets may still list the primary twice
                summary['by_bearbeiter'][co] = summary['by_bearbeiter'].get(co, 0) + 1

    return jsonify(summary)

@app.route('/api/tickets', methods=['POST'])
@team_required
def create_ticket():
    # 'nutzer' is the team member who creates the ticket, not a typed name.
    # Whoever the ticket is about goes into 'ansprechpartner'.
    payload = request.get_json(silent=True)
    if isinstance(payload, dict):
        payload['user'] = reporter_name()
    fields, err = _parse_ticket_input(payload)
    if err:
        return err
    ticket = add_ticket(fields["user"], fields["message"],
                        error=fields["error"] or None,
                        ticket_type=fields["ticket_type"] or None,
                        assignee=fields["assignee"],
                        ansprechpartner=fields["ansprechpartner"],
                        creator=current_user())
    return jsonify(ticket), 201


def migrate_team_reporters():
    """One-off fix for tickets the team created before 'ersteller' existed:
    their 'nutzer' held the name typed into the form. That name moves to 'ansprechpartner',
    the creator from the audit log becomes 'nutzer'. 'ersteller' marks a
    ticket as done, so a second run changes nothing."""
    creators = {e.get("ticket_id"): e.get("benutzer") for e in db.get_audit()
                if e.get("aktion") == "Ticket erstellt"}
    with _data_lock:
        tickets = db.get_tickets()
        fixed = 0
        for ticket in tickets:
            upn = creators.get(ticket.get("id"))
            if (ticket.get("source") != "manual" or ticket.get("ersteller")
                    or not upn or upn == "unbekannt"):
                continue
            typed = [ticket.get("nutzer"), ticket.get("ansprechpartner")]
            ticket["ansprechpartner"] = ", ".join(t for t in typed if t)
            ticket["nutzer"] = auth._upn_titlecase(upn)
            ticket["ersteller"] = upn
            fixed += 1
        if fixed:
            db.save_tickets(tickets)
    if fixed:
        audit("Ersteller nachgetragen", f"{fixed} vom Team angelegte Tickets",
              actor="System")

_ISO_DATE_RE = re.compile(r'\A\d{4}-\d{2}-\d{2}\Z')


def _valid_date(value):
    """True if value is a valid ISO date (YYYY-MM-DD). Two-digit month and
    day are required: the daily jobs compare and parse the stored text."""
    if not _ISO_DATE_RE.match(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


@app.route('/api/tickets/<ticket_id>', methods=['PATCH'])
@team_required
def update_ticket(ticket_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400

    # Validate inputs first (without lock) before we lock the file.
    if 'typ' in data and data['typ'] not in TYPES:
        return jsonify({"error": "Ungültige Art"}), 400
    if 'status' in data and data['status'] not in STATUS:
        return jsonify({"error": "Ungültiger Status"}), 400
    if 'prioritaet' in data and data['prioritaet'] not in PRIORITIES:
        return jsonify({"error": "Ungültige Priorität"}), 400
    if ('bearbeiter' in data
            and data['bearbeiter'] not in auth.ASSIGNEES
            and data['bearbeiter'] != UNASSIGNED):
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400

    # Betreff/Nachricht nachtraeglich editierbar: gleiche Grenzen wie bei der
    # Erstellung. Betreff (fehler) optional, Nachricht darf nicht leer sein.
    if 'fehler' in data:
        if not isinstance(data['fehler'], str):
            return jsonify({"error": "Betreff muss Text sein."}), 400
        if not data['fehler'].strip():
            return jsonify({"error": "Betreff darf nicht leer sein."}), 400
        if len(data['fehler'].strip()) > MAX_USER_LEN:
            return jsonify({"error": "Betreff zu lang."}), 400
    if 'nachricht' in data:
        if not isinstance(data['nachricht'], str):
            return jsonify({"error": "Nachricht muss Text sein."}), 400
        if not data['nachricht'].strip():
            return jsonify({"error": "Nachricht darf nicht leer sein."}), 400
        if len(data['nachricht'].strip()) > MAX_MESSAGE_LEN:
            return jsonify({"error": "Nachricht zu lang."}), 400
    if 'deadline' in data:
        if not isinstance(data['deadline'], str):
            return jsonify({"error": "Deadline muss Text sein."}), 400
        dl = data['deadline'].strip()
        if dl and not _valid_date(dl):
            return jsonify({"error": "Deadline muss ein gültiges Datum sein (JJJJ-MM-TT)."}), 400
    if 'mitbearbeiter' in data:
        mb = data['mitbearbeiter']
        if not isinstance(mb, list) or any(not isinstance(x, str) for x in mb):
            return jsonify({"error": "Mitbearbeiter muss eine Liste von Namen sein."}), 400
        for x in mb:
            if x.strip() and x.strip() not in auth.ASSIGNEES:
                return jsonify({"error": "Unbekannter Mitbearbeiter."}), 400

    detail_err = validate_detail_fields(data)
    if detail_err:
        return jsonify({"error": detail_err}), 400

    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        conflict = claim_conflict(ticket, data)
        if conflict:
            return conflict

        normalize_ticket(ticket)
        changes = []
        replied = False  # a new reporter-visible comment was added
        old_status = ticket.get('status')
        old_bearbeiter = ticket.get('bearbeiter') or ''
        for field in ('typ', 'status', 'prioritaet', 'bearbeiter'):
            if field in data and ticket.get(field) != data[field]:
                old = ticket.get(field) or "–"
                new = data[field] or "–"
                changes.append(f"{field}: {old} → {new}")
                ticket[field] = data[field]

        # Switching to "In Arbeit" claims the ticket for the acting supporter
        # unless someone is already assigned (an explicit bearbeiter in the
        # same request was applied above and wins). Only names from the
        # assignee list qualify - the dev-mode actor "lokal" or an unlisted
        # team member never auto-assigns.
        if (ticket['status'] == "In Arbeit" and old_status != "In Arbeit"
                and not ticket.get('bearbeiter')):
            actor = _upn_titlecase(current_user() or '')
            if actor in auth.ASSIGNEES:
                ticket['bearbeiter'] = actor
                changes.append(f"bearbeiter: – → {actor} (automatisch)")

        # geloest_am: server-side stamp for the 90-day archive sweep. Set when
        # the ticket enters an archive status, cleared when it is reopened.
        if 'status' in data:
            if data['status'] in ARCHIVE_STATUS:
                if not ticket.get('geloest_am'):
                    ticket['geloest_am'] = utc_stamp()
            else:
                ticket['geloest_am'] = None
                # Reopened "Nicht lösbar": back in the dashboard under today.
                if old_status == "Nicht lösbar":
                    ticket['datum'] = utc_stamp()

        # Detail fields (v0.1.4): reconcile full value, timestamps server-side
        if 'ruecksprache' in data:
            new_rs = reconcile_ruecksprache(ticket.get('ruecksprache'), data['ruecksprache'])
            if new_rs != ticket.get('ruecksprache'):
                was_done = bool((ticket.get('ruecksprache') or {}).get('done'))
                ticket['ruecksprache'] = new_rs
                if new_rs['done'] != was_done:
                    changes.append("Rücksprache " + ("markiert" if new_rs['done'] else "zurückgesetzt"))
                else:
                    changes.append("Rücksprache-Notiz aktualisiert")
        if 'schritte' in data:
            new_steps = reconcile_steps(ticket.get('schritte') or [], data['schritte'])
            if new_steps != (ticket.get('schritte') or []):
                done_n = sum(1 for s in new_steps if s.get('done'))
                ticket['schritte'] = new_steps
                changes.append(f"Schritte aktualisiert ({done_n}/{len(new_steps)} erledigt)")
        if 'kommentare' in data:
            att_comment = {a["id"]: a["kommentar_id"]
                           for a in db.get_attachments_meta(ticket_id)}
            old_comments = ticket.get('kommentare') or []
            new_comments = reconcile_comments(old_comments, data['kommentare'],
                                              att_comment)
            # The limit holds for the merged list: stored comments the
            # request did not send still count.
            if len(new_comments) > MAX_COMMENTS:
                return jsonify({"error": f"Zu viele Kommentare (max. {MAX_COMMENTS})."}), 400
            if new_comments != old_comments:
                old_ids = {c.get("id") for c in old_comments
                           if isinstance(c, dict)}
                ticket['kommentare'] = new_comments
                replied = any(c["extern"] for c in new_comments
                              if c["id"] not in old_ids)
                changes.append(f"Kommentare aktualisiert ({len(new_comments)})")

        if 'loesung' in data:
            new_loesung = (data['loesung'] or '').strip()[:MAX_LOESUNG_LEN]
            if new_loesung != (ticket.get('loesung') or ''):
                ticket['loesung'] = new_loesung
                changes.append("Lösung aktualisiert")

        if 'fehler' in data:
            new_fehler = data['fehler'].strip()
            if new_fehler != (ticket.get('fehler') or ''):
                ticket['fehler'] = new_fehler
                changes.append("Betreff geändert")
        if 'nachricht' in data:
            new_nachricht = data['nachricht'].strip()
            if new_nachricht != (ticket.get('nachricht') or ''):
                ticket['nachricht'] = new_nachricht
                changes.append("Nachricht geändert")
        if 'deadline' in data:
            new_deadline = data['deadline'].strip()
            if new_deadline != (ticket.get('deadline') or ''):
                ticket['deadline'] = new_deadline
                ticket['deadline_notified'] = False  # neue Deadline -> ggf. erneut erinnern
                changes.append("Deadline gesetzt" if new_deadline else "Deadline entfernt")
        if 'mitbearbeiter' in data:
            primary = ticket.get('bearbeiter') or ''
            cleaned = []
            for name in data['mitbearbeiter']:
                name = name.strip()
                if name and name in auth.ASSIGNEES and name != primary and name not in cleaned:
                    cleaned.append(name)
            if cleaned != (ticket.get('mitbearbeiter') or []):
                ticket['mitbearbeiter'] = cleaned
                changes.append("Mitbearbeiter aktualisiert")
        # A co-worker who becomes the primary assignee (also by the automatic
        # claim on "In Arbeit") leaves the co-worker list.
        primary = ticket.get('bearbeiter') or ''
        if primary and primary in (ticket.get('mitbearbeiter') or []):
            ticket['mitbearbeiter'] = [m for m in ticket['mitbearbeiter'] if m != primary]
            changes.append("Mitbearbeiter aktualisiert")

        # Knowledge base (v1.0.0): a resolved error carries a solution text.
        # Checked against the RESULTING state whenever the request touches
        # status, type or loesung - so the solution of a resolved ticket cannot
        # be blanked afterwards (e.g. by a stale dialog sending loesung=""),
        # and a finished task without one cannot be turned into an error, while
        # unrelated edits of legacy resolved tickets without one stay possible.
        if (('status' in data or 'typ' in data or 'loesung' in data)
                and solution_missing(ticket)):
            return jsonify({"error": SOLUTION_REQUIRED}), 400

        # What the reporter gets a direct message for (sent after saving,
        # outside the lock): a new primary assignee or the switch to "Erledigt".
        primary_assigned = bool(ticket.get('bearbeiter')) and ticket['bearbeiter'] != old_bearbeiter
        resolved = (old_status != "Erledigt" and ticket.get('status') == "Erledigt")

        if changes:
            ticket['geaendert_am'] = utc_stamp()

        db.save_tickets(tickets)

    if changes:
        audit("Ticket geändert",
              f"{ticket_summary(ticket)}: {', '.join(changes)}", ticket_id)
    if resolved:
        notify.notify_reporter(ticket, "melder_erledigt")
    if primary_assigned:
        notify.notify_reporter(ticket, "melder_zuweisung")
    if replied:
        notify.notify_reporter(ticket, "antwort")
    return jsonify(_with_reaction_view(ticket))

@app.route('/api/tickets/<ticket_id>/bilder', methods=['POST'])
@team_required
def api_upload_ticket_image(ticket_id):
    """Uploads one image for a ticket, optionally bound to a comment box
    (kommentar_id = client-side comment id). The comment references the
    returned id in its 'bilder' list on the next save."""
    file_storage = request.files.get('bild')
    if file_storage is None:
        return jsonify({"error": "Kein Bild übermittelt."}), 400
    kommentar_id = (request.form.get('kommentar_id') or '').strip() or None
    if kommentar_id is not None and not _SAFE_ID_RE.match(kommentar_id):
        return jsonify({"error": "Ungültige Kommentar-Referenz."}), 400

    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
    if ticket is None:
        return jsonify({"error": "Ticket nicht gefunden"}), 404

    att, err = _read_image_upload(file_storage)
    if err:
        return jsonify({"error": err}), 400
    limit = MAX_IMAGES_PER_COMMENT if kommentar_id else MAX_IMAGES_PER_REPORT
    if db.count_attachments(ticket_id, kommentar_id) >= limit:
        return jsonify({"error": f"Zu viele Bilder (max. {limit})."}), 400

    att.update({"id": uuid.uuid4().hex, "ticket_id": str(ticket_id),
                "kommentar_id": kommentar_id,
                "zeit": utc_stamp()})
    db.insert_attachment(att)
    audit("Bild hochgeladen",
          f"{ticket_summary(ticket)}: {att['filename']} ({att['size']} Bytes)",
          ticket_id)
    return jsonify({"id": att["id"], "filename": att["filename"]}), 201


@app.route('/api/tickets/<ticket_id>/bilder/<att_id>', methods=['DELETE'])
@team_required
def api_delete_draft_image(ticket_id, att_id):
    """Deletes an image taken out of a comment draft before sending, so it
    no longer counts towards the limit of its comment box. Images of the
    report or of a sent comment stay (comments are append-only)."""
    with _data_lock:
        ticket = next((t for t in db.get_tickets() if str(t['id']) == ticket_id), None)
        att = next((a for a in db.get_attachments_meta(ticket_id) if a["id"] == att_id), None)
        if ticket is None or att is None or att["kommentar_id"] is None:
            return jsonify({"error": "Bild nicht gefunden"}), 404
        sent = [c for c in (ticket.get('kommentare') or []) if isinstance(c, dict)]
        if att_id in (ticket.get('bilder') or []) or any(
                att_id in (c.get('bilder') or []) for c in sent):
            return jsonify({"error": "Das Bild gehört zu einem gesendeten Kommentar."}), 409
        db.delete_attachments([att_id])
    audit("Bild entfernt", f"{ticket_summary(ticket)}: {att['filename']}", ticket_id)
    return jsonify({"ok": True})


@app.route('/api/bilder/<att_id>')
@team_required
def api_get_image(att_id):
    """Serves an attachment inline. Team only - reporters can upload but not
    browse attachments (no probing of foreign ids)."""
    return _image_response(db.get_attachment(att_id))


def _reporter_visible_att_ids():
    """All attachment ids the signed-in reporter may fetch: ticket-level
    screenshots plus images on the comments they see (_reporter_sees) of
    their own tickets."""
    me = current_user()
    ids = set()
    with _data_lock:
        tickets = db.get_tickets()
    for t in tickets:
        if not _reporter_owns(t):
            continue
        ids.update(t.get('bilder') or [])
        for c in (t.get('kommentare') or []):
            if isinstance(c, dict) and _reporter_sees(c, me):
                ids.update(c.get('bilder') or [])
    return ids


@app.route('/api/meine/bilder/<att_id>')
@login_required
def api_meine_image(att_id):
    """Reporter-scoped image: served only if the id is among the reporter's
    visible references (own ticket screenshots / external+own comment images)."""
    if att_id not in _reporter_visible_att_ids():
        return jsonify({"error": "Bild nicht gefunden"}), 404
    return _image_response(db.get_attachment(att_id))


# Votes of the team on knowledge-base suggestions (see wissen.py), kept in
# the kv table: {entry id: {ticket id: 1 | -1}}.
VOTES_KEY = "vorschlag_bewertungen"


def forget_votes(ticket_id):
    """Drop the votes on `ticket_id` as an entry and the votes cast from it.
    Only for a ticket that is gone from both live data and archive; the
    caller holds _data_lock (the lock every vote write takes)."""
    votes = db.get_kv(VOTES_KEY) or {}
    changed = votes.pop(ticket_id, None) is not None
    for by_ticket in votes.values():
        changed |= by_ticket.pop(ticket_id, None) is not None
    if changed:
        db.set_kv(VOTES_KEY, votes)


@app.route('/api/tickets/<ticket_id>', methods=['DELETE'])
@team_required
def delete_ticket(ticket_id):
    with _data_lock:
        tickets = db.get_tickets()
        deleted = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if deleted is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        # Only archived tickets (Erledigt/Nicht lösbar) may be deleted. Guards
        # open tickets even against direct API calls - the UI only hides the
        # button in the archive view. See CHANGELOG 0.1.3 "Sicherheit".
        if deleted.get('status') not in ARCHIVE_STATUS:
            return jsonify({"error": "Nur archivierte Tickets können gelöscht "
                                     "werden (Erledigt/Nicht lösbar)."}), 409
        tickets.remove(deleted)
        db.save_tickets(tickets, delete_attachments_of=[deleted['id']])
        if not any(str(t.get('id')) == ticket_id for t in db.get_archive_tickets()):
            forget_votes(ticket_id)
    audit("Ticket gelöscht", ticket_summary(deleted), ticket_id)
    return '', 204
