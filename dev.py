from flask import (Flask, render_template, jsonify, request,
                   redirect, url_for, send_file)
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename
import base64
import io
import json
import os
import re
import tempfile
import threading
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from dotenv import load_dotenv

import db

try:
    from version import __version__ as APP_VERSION
except Exception:  # version.py missing -> non-fatal fallback
    APP_VERSION = "0.0.0"

BASE_DIR = Path(__file__).parent
# Load config.ini (if present) - already-set environment variables
# (e.g. Azure App Service app settings) take precedence
load_dotenv(BASE_DIR / "config.ini")

# Fail-safe on Azure App Service (WEBSITE_SITE_NAME is set by the platform):
# refuse to start with a missing or mistyped setting instead of silently
# running without role checks or writing data to a non-persistent folder.
ON_APP_SERVICE = bool(os.environ.get("WEBSITE_SITE_NAME"))
if ON_APP_SERVICE and not os.environ.get("DATA_DIR"):
    raise RuntimeError(
        "DATA_DIR fehlt. Auf App Service muss das App-Setting gesetzt sein "
        "(z.B. DATA_DIR=/home/data), sonst liegen die Daten im "
        "Programmverzeichnis und gehen beim naechsten Deploy verloren.")

# Create tables (idempotent).
db.init_db()

def env_bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on", "ja")

# Production mode: trust the Easy Auth identity header and enforce the role
# lists (see "Identity & roles" below). Fail-safe: ON by default when running
# on Azure App Service, OFF for local development. On App Service it cannot
# be switched off at all - a lost OR mistyped app setting must never fall
# back to "everyone is admin" in production.
REQUIRE_LOGIN = env_bool("REQUIRE_LOGIN", ON_APP_SERVICE)
if ON_APP_SERVICE and not REQUIRE_LOGIN:
    raise RuntimeError(
        "REQUIRE_LOGIN ist auf App Service aus oder falsch geschrieben "
        f"(Wert: {os.environ.get('REQUIRE_LOGIN')!r}). Ohne REQUIRE_LOGIN=true "
        "haette jedes angemeldete Konto Adminrechte.")

# Teams notification for new tickets: URL of a Teams workflow ("When a Teams
# webhook request is received"). Empty = feature off. The URL is a secret -
# app setting only, never in the repo.
TEAMS_WEBHOOK_URL = (os.environ.get("TEAMS_WEBHOOK_URL") or "").strip()
EMAIL_WEBHOOK_URL = (os.environ.get("EMAIL_WEBHOOK_URL") or "").strip()  # Power-Automate-Flow
SUPPORT_TEAM_EMAIL = (os.environ.get("SUPPORT_TEAM_EMAIL") or "").strip()  # Team-Verteiler

app = Flask(__name__)

# The app keeps no session of its own (sign-in is Easy Auth's business), so
# there is no SECRET_KEY and no cookie configuration.
app.config.update(
    # Generous enough for a report with up to 5 images of 5 MB each plus
    # multipart overhead; JSON endpoints stay protected by field-level limits.
    MAX_CONTENT_LENGTH=27 * 1024 * 1024,
)

# Behind Azure App Service / a reverse proxy that terminates TLS: trust the
# X-Forwarded-* headers so request.scheme/host/is_secure reflect the original
# client request. Without this the CSRF Origin check (which compares against
# request.host) breaks behind the proxy.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


_CSRF_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


@app.before_request
def _csrf_origin_guard():
    """CSRF check: for state-changing requests an Origin/Referer header
    (browsers always send it on a cross-origin POST) must match the request
    host. Requests without either header (curl, API scripts, very old
    browsers) are allowed - they are not a CSRF vector."""
    if request.method in _CSRF_SAFE_METHODS:
        return None
    source = request.headers.get("Origin") or request.headers.get("Referer")
    if source and urlsplit(source).netloc != request.host:
        return jsonify({"error": "Ungültige Herkunft (CSRF-Schutz)."}), 403
    return None


@app.context_processor
def _inject_version():
    """App version for every template, plus the Easy-Auth logout URL (the app
    has no own login session to end; sign-out happens at the platform).
    None in dev mode - there is no /.auth endpoint locally."""
    return {"app_version": APP_VERSION,
            "auth_logout_url": "/.auth/logout" if REQUIRE_LOGIN else None}

# Serializes read-modify-write cycles on the ticket list. Requests are served
# on multiple threads; without a lock two concurrent PATCH/POST/DELETE could
# overwrite each other (lost update).
_data_lock = threading.Lock()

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

# Severity signals that raise a malfunction to "Hoch" - a curated list,
# deliberately narrower than ERROR_KEYWORDS ("sehr langsam"/"bug" must not
# escalate). The priority level "Dringend" is never auto-assigned; the team
# sets it manually.
SEVERITY_KEYWORDS = [
    "ausfall", "geht nicht mehr", "geht nicht", "kein zugriff", "kein zugang",
    "keine verbindung", "abgestürzt", "stürzt ab", "bluescreen", "bsod",
    "produktion steht", "alle betroffen", "niemand kann", "dringend", "sofort",
    "kritisch", "notfall",
]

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
# Fallback assignee names for local/dev where the role lists are empty; in
# production ASSIGNEES is derived from TEAM_USERS + ADMIN_USERS (see below).
_ASSIGNEE_FALLBACK = ["Alex", "Jonathan", "Moritz", "Tobias"]
UNASSIGNED = ""  # "Nicht zugewiesen"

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

def classify_priority(text, type_value):
    """Rule-based severity: a malfunction ('Fehler') containing a severity
    keyword becomes 'Hoch', everything else stays DEFAULT_PRIORITY. Tasks are
    never auto-escalated. Matched like extract_keywords (folded + word
    boundary). Runs only at creation; manual changes are never overwritten."""
    if type_value != "Fehler":
        return DEFAULT_PRIORITY
    folded = _fold(text)
    if any(re.search(r'\b' + re.escape(_fold(kw)), folded) for kw in SEVERITY_KEYWORDS):
        return "Hoch"
    return DEFAULT_PRIORITY

def normalize_ticket(ticket):
    """Fills in missing fields on legacy tickets (backward compatibility)."""
    ticket.setdefault("nr", None)  # running number (v0.5.1); None on legacy rows
    ticket.setdefault("prioritaet", DEFAULT_PRIORITY)
    ticket.setdefault("bearbeiter", UNASSIGNED)
    ticket.setdefault("status", DEFAULT_STATUS)
    ticket.setdefault("ansprechpartner", "")  # v0.10.0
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
    if "typ" not in ticket:
        ticket["typ"] = classify_type(ticket.get("nachricht", ""), ticket.get("keywords", []))
    return ticket


def _backfill_geloest_am():
    """v0.8.0 migration: tickets that were already archived before geloest_am
    existed get stamped NOW - they expire 90 days after this deploy instead of
    disappearing immediately."""
    with _data_lock:
        tickets = db.get_tickets()
        stamp = datetime.now().isoformat()
        changed = False
        for t in tickets:
            if t.get('status') in ARCHIVE_STATUS and not t.get('geloest_am'):
                t['geloest_am'] = stamp
                changed = True
        if changed:
            db.save_tickets(tickets)


_backfill_geloest_am()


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
    or their comment upload was never saved (older than the grace period)."""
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
        elif att["kommentar_id"] is not None and att["zeit"] < grace:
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

# ---------------------------------------------------------------------------
# Identity & roles (Azure Entra Easy Auth)
# ---------------------------------------------------------------------------
# Easy Auth authenticates every request against the AuCom tenant BEFORE it
# reaches the app and injects the signed-in user's UPN as
# X-MS-CLIENT-PRINCIPAL-NAME (App Service strips client-supplied copies of the
# header at the edge). The app has no login of its own any more; it only maps
# the UPN to roles via the ADMIN_USERS / TEAM_USERS app settings
# (comma/semicolon-separated UPN lists, case-insensitive). Admins implicitly
# belong to the team; everyone else in the tenant may only report tickets.
# The header is trusted ONLY in production mode (REQUIRE_LOGIN) - locally
# there is no Easy Auth in front, so it must not grant anything.

PRINCIPAL_HEADER = "X-MS-CLIENT-PRINCIPAL-NAME"
# Easy Auth also forwards the full ID-token claims here (base64 JSON); we read
# the display name from it and fall back to the UPN.
PRINCIPAL_CLAIMS_HEADER = "X-MS-CLIENT-PRINCIPAL"


def _parse_userlist(value):
    """'a@x.com, B@x.com;c@x.com' -> frozenset of casefolded UPNs."""
    return frozenset(part.strip().casefold()
                     for part in re.split(r"[,;]", value or "")
                     if part.strip())


ADMIN_USERS = _parse_userlist(os.environ.get("ADMIN_USERS"))
TEAM_USERS = _parse_userlist(os.environ.get("TEAM_USERS"))
# Abteilungsleiter: duerfen Onboarding-Formulare einreichen (sonst nur Team/Admin).
DEPARTMENT_HEAD_USERS = _parse_userlist(os.environ.get("DEPARTMENT_HEAD_USERS"))


def _parse_assignee_upns(value):
    """'Name=upn;Name2=upn2' -> {casefolded name: UPN} for Teams @mentions."""
    mapping = {}
    for pair in re.split(r"[;\n]", value or ""):
        name, sep, upn = pair.partition("=")
        name, upn = name.strip(), upn.strip()
        if sep and name and upn:
            mapping[name.casefold()] = upn
    return mapping


# Maps assignee display names to UPNs so the Teams card can @mention them.
ASSIGNEE_UPNS = _parse_assignee_upns(os.environ.get("ASSIGNEE_UPNS"))


def _upn_titlecase(upn):
    """Heuristic full display name from a UPN local part
    ('moritz.fleuter@aucom.com' -> 'Moritz Fleuter'). Non-UPN values
    ('lokal', '') pass through unchanged."""
    if not upn or '@' not in upn:
        return upn or ''
    parts = [p for p in upn.split('@', 1)[0].split('.') if p]
    return ' '.join(p.capitalize() for p in parts) if parts else upn


def _derive_assignees(role_upns, fallback):
    """Assignee display names + a {casefolded name: UPN} map from the role UPN
    set. Names are the heuristic full names of the UPNs, sorted. When the role
    set is empty (local/dev, tests) the fixed fallback list is used and the
    map stays empty."""
    pairs = sorted((_upn_titlecase(u), u) for u in role_upns)
    if not pairs:
        return list(fallback), {}
    names = [name for name, _ in pairs]
    upn_by_name = {name.casefold(): upn for name, upn in pairs}
    return names, upn_by_name


# Assignees: derived from the role lists in production, fixed fallback in dev.
ASSIGNEES, ASSIGNEE_UPN_BY_NAME = _derive_assignees(TEAM_USERS | ADMIN_USERS,
                                                    _ASSIGNEE_FALLBACK)


def principal_name():
    """UPN of the Entra-signed-in user, or None (dev mode / header missing)."""
    if not REQUIRE_LOGIN:
        return None
    return (request.headers.get(PRINCIPAL_HEADER) or "").strip() or None


# Claim types under which Entra exposes the display name in the principal header.
_NAME_CLAIM_TYPES = (
    "name",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
)


def principal_display_name():
    """Full display name of the signed-in user ('Moritz Fleuter'), read from the
    X-MS-CLIENT-PRINCIPAL claims. Falls back to the UPN, then None (dev mode)."""
    if not REQUIRE_LOGIN:
        return None
    raw = request.headers.get(PRINCIPAL_CLAIMS_HEADER)
    if raw:
        try:
            data = json.loads(base64.b64decode(raw))
            claims = {c.get("typ"): c.get("val")
                      for c in (data.get("claims") or []) if isinstance(c, dict)}
            for typ in _NAME_CLAIM_TYPES:
                val = (claims.get(typ) or "").strip()
                if val:
                    return val
        except Exception:
            app.logger.warning("X-MS-CLIENT-PRINCIPAL nicht lesbar")
    return principal_name()


def reporter_name():
    """Name stored as a ticket's 'nutzer' for the self-service form: the
    signed-in identity's display name; 'lokal' in dev mode (no identity)."""
    return principal_display_name() or 'lokal'


def user_is_admin():
    """True if the current user is in ADMIN_USERS. In dev mode
    (REQUIRE_LOGIN off, only reachable locally) full permission applies."""
    if not REQUIRE_LOGIN:
        return True
    name = principal_name()
    return name is not None and name.casefold() in ADMIN_USERS


def user_in_team():
    """Support-team member (TEAM_USERS) or admin - may use the dashboard."""
    if not REQUIRE_LOGIN:
        return True
    name = principal_name()
    return name is not None and (name.casefold() in TEAM_USERS
                                 or name.casefold() in ADMIN_USERS)


def user_is_department_head():
    """Abteilungsleiter (DEPARTMENT_HEAD_USERS): darf Onboarding einreichen.
    Dev-Modus: volle Rechte."""
    if not REQUIRE_LOGIN:
        return True
    name = principal_name()
    return name is not None and name.casefold() in DEPARTMENT_HEAD_USERS


def user_can_onboard():
    """Onboarding einreichen dürfen Abteilungsleiter, Team und Admin."""
    return user_in_team() or user_is_department_head()


def display_name(identity):
    """Short UI name / assignee match: first segment of the UPN's local part,
    capitalized ('moritz.fleuter@aucom.com' -> 'Moritz'). Non-UPN values
    ('lokal') pass through unchanged."""
    if not identity or '@' not in identity:
        return identity or ''
    return identity.split('@', 1)[0].split('.', 1)[0].capitalize()

def current_user():
    """Actor for audit/comments: the Entra UPN behind Easy Auth; in dev mode
    'lokal'."""
    name = principal_name()
    if name:
        return name
    return 'lokal' if not REQUIRE_LOGIN else None

def _auth_response():
    """None if access is allowed - otherwise the rejecting response. Behind
    Easy Auth every request carries an identity; a missing header means the
    app is NOT behind Easy Auth (misconfiguration) and is rejected fail-closed.
    Tenant users outside the team lists may only report tickets."""
    if not REQUIRE_LOGIN:
        return None
    if principal_name() is None:
        if request.path.startswith('/api/'):
            return jsonify({"error": "Nicht angemeldet"}), 401
        return redirect(url_for('landing'))
    if not user_in_team():
        if request.path.startswith('/api/'):
            return jsonify({"error": "Nur für das Support-Team"}), 403
        return redirect(url_for('landing'))
    return None

def team_required(view):
    """Protects dashboard pages and ticket APIs (support team / admins).
    Pages redirect to the landing page, API calls get a 401/403."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        resp = _auth_response()
        return view(*args, **kwargs) if resp is None else resp
    return wrapped

def admin_required(view):
    """Like team_required, additionally requires administrator."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        resp = _auth_response()
        if resp is not None:
            return resp
        if not user_is_admin():
            if request.path.startswith('/api/'):
                return jsonify({"error": "Nur für Administratoren"}), 403
            return redirect(url_for('dashboard'))
        return view(*args, **kwargs)
    return wrapped

# ---------------------------------------------------------------------------
# Action log (audit log)
# ---------------------------------------------------------------------------

AUDIT_MAX_ENTRIES = 5000  # oldest entries drop out
_audit_lock = threading.Lock()

def audit(action, details, ticket_id=None, actor=None):
    """Logs an action with timestamp and user.
    actor overrides the logged-in user - needed when logging outside of a
    web request (e.g. from the admin console), where there is no
    session and thus no current_user()."""
    entry = {
        "zeit": datetime.now().isoformat(),
        "benutzer": actor or current_user() or "unbekannt",
        "aktion": action,
        "details": details,
    }
    if ticket_id is not None:
        entry["ticket_id"] = str(ticket_id)
    # Written AFTER the action: a failure here must not turn an already-performed
    # action into a 500 - so only log, never raise. append_audit appends one row
    # and trims the oldest beyond the cap, atomically.
    try:
        with _audit_lock:
            db.append_audit(entry, AUDIT_MAX_ENTRIES)
    except Exception:
        app.logger.exception("Audit-Eintrag konnte nicht geschrieben werden")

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

# ---------------------------------------------------------------------------
# Teams notification (fire-and-forget; ticket creation never fails on this)
# ---------------------------------------------------------------------------

TEAMS_MESSAGE_MAX = 300


def _assignee_mentions(ticket):
    """Returns (text, entities) for the Teams @mentions of the primary bearbeiter
    and any co-assignees (mitbearbeiter) whose UPN we know. Empty if none resolve."""
    names = []
    primary = (ticket.get('bearbeiter') or '').strip()
    if primary:
        names.append(primary)
    for m in (ticket.get('mitbearbeiter') or []):
        m = (m or '').strip()
        if m and m not in names:
            names.append(m)
    tags, entities = [], []
    for name in names:
        upn = (ASSIGNEE_UPN_BY_NAME.get(name.casefold())
               or ASSIGNEE_UPNS.get(name.casefold()))
        if upn:
            tag = f"<at>{name}</at>"
            tags.append(tag)
            entities.append({"type": "mention", "text": tag,
                             "mentioned": {"id": upn, "name": name}})
    return ", ".join(tags), entities


def _teams_payload(ticket, base_url):
    """Adaptive Card in the Bot-Framework envelope the Teams workflow
    template expects. Plain ticket data only - no secrets."""
    msg = (ticket.get('nachricht') or '')
    if len(msg) > TEAMS_MESSAGE_MAX:
        msg = msg[:TEAMS_MESSAGE_MAX].rstrip() + "…"
    nr = ticket.get('nr')
    facts = [
        {"title": "Art", "value": str(ticket.get('typ') or '')},
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    if ticket.get('ansprechpartner'):
        facts.append({"title": "Ansprechpartner",
                      "value": str(ticket['ansprechpartner'])})
    if ticket.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(ticket['bearbeiter'])})
    if ticket.get('mitbearbeiter'):
        facts.append({"title": "Mitbearbeiter",
                      "value": ", ".join(ticket['mitbearbeiter'])})
    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
             "text": f"Neues Support-Ticket #{nr}" if isinstance(nr, int)
                     else "Neues Support-Ticket"},
            {"type": "FactSet", "facts": facts},
            {"type": "TextBlock", "wrap": True, "text": msg},
        ],
    }
    # @mention primary + co-assignees in Teams where we know the UPN. Without a
    # mapping the names still show as plain facts.
    mention_text, entities = _assignee_mentions(ticket)
    if entities:
        card["body"].insert(1, {"type": "TextBlock", "wrap": True,
                                "text": f"🔔 {mention_text} ist zuständig."})
        card["msteams"] = {"entities": entities}
    if base_url:
        card["actions"] = [{"type": "Action.OpenUrl",
                            "title": "Im Dashboard öffnen",
                            "url": base_url.rstrip('/') + "/dashboard"}]
    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def _post_teams(url, payload):
    """One delivery attempt, 5 s timeout. Failures are logged, never raised.
    Returns True when the request went through."""
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
        return True
    except Exception:
        app.logger.warning("Teams-Benachrichtigung fehlgeschlagen", exc_info=True)
        return False


def notify_teams(ticket):
    """Sends the new-ticket card in a background thread. No-op without URL."""
    url = TEAMS_WEBHOOK_URL
    if not url:
        return
    try:
        base_url = request.url_root
    except RuntimeError:  # called outside a request (tests, console)
        base_url = None
    payload = _teams_payload(ticket, base_url)
    threading.Thread(target=_post_teams, args=(url, payload),
                     daemon=True).start()


def _comment_teams_payload(ticket, text, base_url):
    """Adaptive Card: a reporter added an external comment to their ticket."""
    if len(text) > TEAMS_MESSAGE_MAX:
        text = text[:TEAMS_MESSAGE_MAX].rstrip() + "…"
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
             "text": f"💬 Neue Melder-Rückmeldung zu #{nr}" if isinstance(nr, int)
                     else "💬 Neue Melder-Rückmeldung"},
            {"type": "FactSet", "facts": facts},
            {"type": "TextBlock", "wrap": True, "text": text},
        ],
    }
    mention_text, entities = _assignee_mentions(ticket)
    if entities:
        card["body"].insert(1, {"type": "TextBlock", "wrap": True,
                                "text": f"🔔 {mention_text}, bitte antworten."})
        card["msteams"] = {"entities": entities}
    if base_url:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Im Dashboard öffnen",
                            "url": base_url.rstrip('/') + "/dashboard"}]
    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def notify_teams_comment(ticket, text):
    """Sends the reporter-comment card in a background thread. No-op without URL."""
    url = TEAMS_WEBHOOK_URL
    if not url:
        return
    try:
        base_url = request.url_root
    except RuntimeError:
        base_url = None
    payload = _comment_teams_payload(ticket, text, base_url)
    threading.Thread(target=_post_teams, args=(url, payload), daemon=True).start()


def _overdue_teams_payload(ticket, base_url):
    """Adaptive Card fuer eine ueberfaellige Deadline (Erinnerung)."""
    nr = ticket.get('nr')
    facts = [
        {"title": "Betreff", "value": str(ticket.get('fehler') or '')},
        {"title": "Fällig am", "value": str(ticket.get('deadline') or '')},
        {"title": "Melder", "value": str(ticket.get('nutzer') or '')},
    ]
    if ticket.get('bearbeiter'):
        facts.append({"title": "Bearbeiter", "value": str(ticket['bearbeiter'])})
    if ticket.get('mitbearbeiter'):
        facts.append({"title": "Mitbearbeiter",
                      "value": ", ".join(ticket['mitbearbeiter'])})
    card = {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
             "text": f"⏰ Überfällig: Ticket #{nr}" if isinstance(nr, int)
                     else "⏰ Überfälliges Ticket"},
            {"type": "FactSet", "facts": facts},
        ],
    }
    mention_text, entities = _assignee_mentions(ticket)
    if entities:
        card["body"].insert(1, {"type": "TextBlock", "wrap": True,
                                "text": f"🔔 {mention_text}, bitte kümmern."})
        card["msteams"] = {"entities": entities}
    if base_url:
        card["actions"] = [{"type": "Action.OpenUrl",
                            "title": "Im Dashboard öffnen",
                            "url": base_url.rstrip('/') + "/dashboard"}]
    return {"type": "message",
            "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                             "content": card}]}


def notify_overdue(base_url=None):
    """Daily job: sends ONE Teams reminder per open ticket whose deadline has
    passed. A ticket is flagged (deadline_notified) only AFTER its reminder
    went through, so a failed delivery is retried on the next run. No-op
    without a webhook URL. Returns the tickets that were newly flagged."""
    if not TEAMS_WEBHOOK_URL:
        return []
    today = datetime.now().date().isoformat()
    if base_url is None:
        try:
            base_url = request.url_root
        except RuntimeError:  # called outside a request (tests)
            base_url = None
    with _data_lock:
        tickets = db.get_tickets()
    due = [t for t in map(normalize_ticket, tickets)
           if (t.get('status') not in ARCHIVE_STATUS
               and (t.get('deadline') or '')
               and t['deadline'] < today
               and not t.get('deadline_notified'))]
    sent = [t for t in due
            if _post_teams(TEAMS_WEBHOOK_URL, _overdue_teams_payload(t, base_url))]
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


# ---------------------------------------------------------------------------
# E-Mail notification (fire-and-forget via Power-Automate webhook). Sending is
# configured in the flow; the app only POSTs recipients + ticket data.
# ---------------------------------------------------------------------------

def _email_recipients(ticket):
    """Empfaenger einer Ticket-Mail: zugewiesene Bearbeiter (Primaer +
    Mitbearbeiter, per UPN) plus optionaler Team-Verteiler."""
    names = []
    primary = (ticket.get('bearbeiter') or '').strip()
    if primary:
        names.append(primary)
    for m in (ticket.get('mitbearbeiter') or []):
        m = (m or '').strip()
        if m and m not in names:
            names.append(m)
    emails = []
    for name in names:
        upn = (ASSIGNEE_UPN_BY_NAME.get(name.casefold())
               or ASSIGNEE_UPNS.get(name.casefold()))
        if upn and upn not in emails:
            emails.append(upn)
    if SUPPORT_TEAM_EMAIL and SUPPORT_TEAM_EMAIL not in emails:
        emails.append(SUPPORT_TEAM_EMAIL)
    return emails


def _email_payload(ticket, anlass, empfaenger, base_url):
    nr = ticket.get('nr')
    titel = {"zuweisung": "Ticket zugewiesen",
             "erledigt": "Ticket erledigt",
             "melder_kommentar": "Neue Rückmeldung vom Melder",
             "antwort": "Neue Antwort der IT"}.get(anlass, "Ticket-Update")
    page = "/meine" if anlass == "antwort" else "/dashboard"
    nr_str = f" #{nr}" if isinstance(nr, int) else ""
    return {
        "empfaenger": empfaenger,
        "betreff": f"[Support{nr_str}] {titel}: {ticket.get('fehler', '')}",
        "anlass": anlass,
        "ticket": {
            "nr": nr,
            "betreff": ticket.get('fehler', ''),
            "melder": ticket.get('nutzer', ''),
            "status": ticket.get('status', ''),
            "bearbeiter": ticket.get('bearbeiter', ''),
            "mitbearbeiter": ticket.get('mitbearbeiter', []),
            "link": (base_url.rstrip('/') + page) if base_url else "",
        },
    }


def notify_email(ticket, anlass):
    """Fire-and-forget E-Mail ueber den Power-Automate-Webhook (EMAIL_WEBHOOK_URL).
    No-op ohne URL oder ohne Empfaenger. anlass: 'zuweisung' | 'erledigt' |
    'melder_kommentar' go to the assignees; 'antwort' goes to the reporter's
    account (tickets without a stored UPN get no mail)."""
    if not EMAIL_WEBHOOK_URL:
        return
    if anlass == "antwort":
        empfaenger = [ticket['nutzer_upn']] if ticket.get('nutzer_upn') else []
    else:
        empfaenger = _email_recipients(ticket)
    if not empfaenger:
        return
    try:
        base_url = request.url_root
    except RuntimeError:  # called outside a request
        base_url = None
    payload = _email_payload(ticket, anlass, empfaenger, base_url)
    threading.Thread(target=_post_teams, args=(EMAIL_WEBHOOK_URL, payload),
                     daemon=True).start()


def notify_boarding_assigned(art, entry, person, link_path):
    """Teams-Karte + E-Mail bei Zuweisung eines On-/Offboarding-Vorgangs
    (fire-and-forget wie bei Tickets). art: 'Onboarding' | 'Offboarding';
    person ist der Name der betroffenen Person. No-op ohne Bearbeiter/URLs."""
    bearbeiter = (entry.get('bearbeiter') or '').strip()
    if not bearbeiter:
        return
    nr = entry.get('nr')
    try:
        base_url = request.url_root
    except RuntimeError:  # called outside a request (tests, console)
        base_url = None
    link = (base_url.rstrip('/') + link_path) if base_url else ""
    if TEAMS_WEBHOOK_URL:
        card = {
            "type": "AdaptiveCard",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.4",
            "body": [
                {"type": "TextBlock", "weight": "Bolder", "size": "Medium",
                 "text": f"{art} #{nr} zugewiesen" if isinstance(nr, int)
                         else f"{art} zugewiesen"},
                {"type": "FactSet", "facts": [
                    {"title": "Person", "value": person},
                    {"title": "Bearbeiter", "value": bearbeiter},
                ]},
            ],
        }
        mention_text, entities = _assignee_mentions({'bearbeiter': bearbeiter})
        if entities:
            card["body"].insert(1, {"type": "TextBlock", "wrap": True,
                                    "text": f"🔔 {mention_text} ist zuständig."})
            card["msteams"] = {"entities": entities}
        if link:
            card["actions"] = [{"type": "Action.OpenUrl", "title": "Öffnen",
                                "url": link}]
        payload = {"type": "message",
                   "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive",
                                    "content": card}]}
        threading.Thread(target=_post_teams, args=(TEAMS_WEBHOOK_URL, payload),
                         daemon=True).start()
    if EMAIL_WEBHOOK_URL:
        empfaenger = _email_recipients({'bearbeiter': bearbeiter,
                                        'mitbearbeiter': []})
        if empfaenger:
            nr_str = f" #{nr}" if isinstance(nr, int) else ""
            payload = {
                "empfaenger": empfaenger,
                "betreff": f"[{art}{nr_str}] Zugewiesen: {person}",
                "anlass": "zuweisung",
                # Same shape as the ticket mails so the Power-Automate flow
                # parses it unchanged.
                "ticket": {
                    "nr": nr,
                    "betreff": f"{art}: {person}",
                    "melder": entry.get('eingereicht_von')
                              or entry.get('erstellt_von') or '',
                    "status": entry.get('status', ''),
                    "bearbeiter": bearbeiter,
                    "mitbearbeiter": [],
                    "link": link,
                },
            }
            threading.Thread(target=_post_teams,
                             args=(EMAIL_WEBHOOK_URL, payload),
                             daemon=True).start()


def add_ticket(user, message, error=None, ticket_type=None, source="manual",
               assignee=UNASSIGNED, images=None, ansprechpartner="",
               reporter_upn=None):
    keywords = extract_keywords(message)
    # Type: manual entry takes precedence, otherwise classify automatically
    type_value = ticket_type if ticket_type in TYPES else classify_type(message, keywords)
    # Subject: manual entry takes precedence, otherwise the first sentence of
    # the message (readable) with a type-specific fallback for empty messages
    if error:
        subject = error
    else:
        subject = first_sentence(message) or (
            "Allgemeine Aufgabe" if type_value == "Aufgabe" else "Unbekannter Fehler")
    ticket = {
        "id": uuid.uuid4().hex,
        "datum": datetime.now().isoformat(),
        "nutzer": user,
        # Account of the reporter (self-service only): ownership in "Meine
        # Tickets" is decided by this, not by the display name.
        "nutzer_upn": (reporter_upn or "").casefold() or None,
        "ansprechpartner": ansprechpartner,
        "typ": type_value,
        "fehler": subject,
        "nachricht": message,
        "keywords": keywords,
        "prioritaet": classify_priority(message, type_value),
        "bearbeiter": assignee if assignee in ASSIGNEES else UNASSIGNED,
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
                        "zeit": datetime.now().isoformat()})
            attachments.append(att)
            ticket["bilder"].append(att["id"])
        tickets.append(ticket)
        db.save_tickets(tickets, insert_attachments=attachments)
    suffix = f" ({len(attachments)} Bild(er))" if attachments else ""
    audit("Ticket erstellt", ticket_summary(ticket) + suffix, ticket["id"])
    notify_teams(ticket)
    return ticket


def _parse_ticket_input(data, *, allow_typ):
    """Shared validation for the two ticket-creation endpoints (manual + self-
    service). Returns (fields, None) on success or (None, (response, status)) on
    error, so the length limits / assignee check / error strings live in one
    place."""
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Ungültiger JSON-Body"}), 400)
    user = (data.get('user') or '').strip()
    message = (data.get('message') or '').strip()
    error = (data.get('fehler') or '').strip()
    assignee = (data.get('bearbeiter') or '').strip()
    ansprechpartner = (data.get('ansprechpartner') or '').strip()
    if not user or not message:
        return None, (jsonify({"error": "Felder 'user' und 'message' sind erforderlich"}), 400)
    if (len(user) > MAX_USER_LEN or len(message) > MAX_MESSAGE_LEN
            or len(error) > MAX_USER_LEN or len(ansprechpartner) > MAX_USER_LEN):
        return None, (jsonify({"error": "Eingabe zu lang"}), 400)
    if assignee and assignee not in ASSIGNEES:
        return None, (jsonify({"error": "Unbekannter Bearbeiter"}), 400)
    fields = {"user": user, "message": message, "error": error,
              "assignee": assignee, "ansprechpartner": ansprechpartner}
    if allow_typ:
        ticket_type = (data.get('typ') or '').strip()
        if ticket_type and ticket_type not in TYPES:
            return None, (jsonify({"error": "Ungültige Art"}), 400)
        fields["ticket_type"] = ticket_type
    return fields, None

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
            ) or datetime.now().isoformat()
        else:
            step["erledigt_zeit"] = None
        result.append(step)
    return result

def reconcile_comments(old_comments, incoming, valid_attachment_ids):
    """Append-only (v1.4.1): existing comments are immutable (text, images,
    timestamp, author, extern kept from storage) and cannot be removed; only
    unknown ids are appended. New comments capture author + extern flag.
    Comments without text AND images are dropped only when new."""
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
                  if isinstance(b, str) and b in valid_attachment_ids]
        if not text and not bilder:
            continue
        result.append({"id": cid, "text": text, "bilder": bilder,
                       "zeit": datetime.now().isoformat(), "autor": actor,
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
        result["zeit"] = old.get("zeit") or datetime.now().isoformat()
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


def _read_image_upload(file_storage):
    """Validates one uploaded image. Returns (att, None) with att containing
    filename/mime/size/data, or (None, error_message)."""
    data = file_storage.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        return None, f"Bild zu groß (max. {MAX_IMAGE_BYTES // (1024 * 1024)} MB)."
    mime = _sniff_image(data)
    if mime is None:
        return None, "Nur Bilder (PNG, JPEG, WebP, GIF) sind erlaubt."
    filename = secure_filename(file_storage.filename or "") or "bild"
    return {"filename": filename[:200], "mime": mime,
            "size": len(data), "data": data}, None


@app.route('/benutzer')
@admin_required
def benutzer():
    """Administration page: backup. Accounts/roles are managed in Entra resp.
    via the ADMIN_USERS/TEAM_USERS app settings, not in the app."""
    return render_template('benutzer.html',
                           current_user=display_name(current_user()))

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

@app.route('/dashboard')
@team_required
def dashboard():
    return render_template('dashboard.html', page='main',
                           current_user=_upn_titlecase(current_user() or ''),
                           is_admin=user_is_admin())

# ---------------------------------------------------------------------------
# Self-service ticket form (every signed-in tenant user; no password)
# ---------------------------------------------------------------------------

@app.route('/gast')
def gast_redirect():
    """Old bookmark URL from the days this was called guest access."""
    return redirect(url_for('mitarbeiter'))


@app.route('/mitarbeiter')
def mitarbeiter():
    """Self-service ticket form for every signed-in tenant user - Easy Auth has
    already authenticated them, so there is no password. The reporter name is
    fixed to the identity."""
    if REQUIRE_LOGIN and principal_name() is None:
        return redirect(url_for('landing'))
    return render_template('mitarbeiter_ticket.html', melder=reporter_name())

@app.route('/api/mitarbeiter/tickets', methods=['POST'])
def api_mitarbeiter_create_ticket():
    """Self-service ticket creation - creation only, open to every signed-in
    tenant user. The reporter name ('nutzer') is set authoritatively from the
    identity; a client-supplied 'user' is ignored. Accepts JSON or multipart/
    form-data with up to MAX_IMAGES_PER_REPORT screenshots."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401

    images = []
    if request.content_type and request.content_type.startswith('multipart/'):
        payload = request.form.to_dict()
        files = [f for f in request.files.getlist('bilder') if f and f.filename]
        if len(files) > MAX_IMAGES_PER_REPORT:
            return jsonify({"error": f"Zu viele Bilder "
                                     f"(max. {MAX_IMAGES_PER_REPORT})."}), 400
        for f in files:
            img, img_err = _read_image_upload(f)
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

    # Type is detected automatically - reporters do not choose a type (allow_typ=False).
    fields, err = _parse_ticket_input(payload, allow_typ=False)
    if err:
        return err
    ticket = add_ticket(fields["user"], fields["message"],
                        error=fields["error"] or None, source="mitarbeiter",
                        images=images,
                        ansprechpartner=fields["ansprechpartner"],
                        reporter_upn=principal_name())
    return jsonify({"ok": True, "id": ticket["id"], "nr": ticket["nr"]}), 201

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
    if REQUIRE_LOGIN and (principal_name() is None or not user_can_onboard()):
        return redirect(url_for('landing'))
    return render_template('onboarding_neu.html', form=get_onboarding_form())


@app.route('/api/onboarding', methods=['POST'])
def api_onboarding_create():
    """Create an onboarding submission (Abteilungsleiter, Team, Admin)."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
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
                           bearbeiter=ASSIGNEES)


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
    if ('bearbeiter' in data and data['bearbeiter'] not in ASSIGNEES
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
        notify_boarding_assigned("Onboarding", entry, name, "/onboarding")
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
                           bearbeiter=ASSIGNEES)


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
    if ('bearbeiter' in data and data['bearbeiter'] not in ASSIGNEES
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
        notify_boarding_assigned("Offboarding", entry, entry.get('name', ''),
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


@app.route('/archiv')
@team_required
def archiv():
    return render_template('dashboard.html', page='archiv',
                           current_user=_upn_titlecase(current_user() or ''),
                           is_admin=user_is_admin())

@app.route('/langzeitarchiv')
@team_required
def langzeitarchiv():
    return render_template('langzeitarchiv.html',
                           current_user=display_name(current_user()),
                           is_admin=user_is_admin())


@app.route('/wissen')
@team_required
def wissen():
    """Knowledge base page: search over resolved tickets and their solutions."""
    return render_template('wissen.html',
                           current_user=display_name(current_user()),
                           is_admin=user_is_admin())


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


def is_wissen_entry(ticket):
    """The selection rule: resolved ('Erledigt') and carrying a solution."""
    return (ticket.get('status') == "Erledigt"
            and bool((ticket.get('loesung') or '').strip()))


def solution_missing(ticket):
    """The obligation behind the selection rule: a resolved ticket without a
    solution. Checked wherever status or solution of a ticket change."""
    return ticket.get('status') == "Erledigt" and not is_wissen_entry(ticket)


SOLUTION_REQUIRED = "Für den Status Erledigt ist ein Lösungstext erforderlich."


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
    att = db.get_archive_attachment(att_id)
    if att is None:
        return jsonify({"error": "Bild nicht gefunden"}), 404
    resp = app.response_class(att["data"], mimetype=att["mime"])
    resp.headers["Content-Disposition"] = f'inline; filename="{att["filename"]}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@app.route('/protokoll')
@team_required
def protokoll():
    return render_template('protokoll.html',
                           current_user=display_name(current_user()),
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
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 400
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
        "bearbeiter": ASSIGNEES,
        "status": STATUS,
    })

# ---------------------------------------------------------------------------
# Reporter self-service (v1.4.1): a signed-in user sees their own tickets as a
# projection (only reporter-visible fields, only external/own comments) and can
# add external comments. No team_required - matched by account (_reporter_owns).
# ---------------------------------------------------------------------------

def _reporter_owns(ticket):
    """True if the ticket was reported by the currently signed-in user.
    Matched by account ('nutzer_upn', stored at self-service creation) -
    display names are neither unique nor stable. Tickets without a stored UPN
    (older ones, or entered by the team on someone's behalf) fall back to the
    display name stored as 'nutzer'."""
    upn = ticket.get('nutzer_upn')
    if upn:
        return upn == (principal_name() or '').casefold()
    return (ticket.get('nutzer') or '') == reporter_name()


# Fields a reporter may see. Everything else (prio, deadline, ruecksprache,
# schritte, keywords, source, geloest_am, ...) stays internal.
_REPORTER_FIELDS = ("id", "nr", "fehler", "nachricht", "status", "loesung",
                    "bearbeiter", "mitbearbeiter", "datum", "bilder")


def _project_ticket_for_reporter(ticket):
    """Server-side projection: only reporter-visible fields, only external or
    own comments, comment authors rendered as display names."""
    me = current_user()
    out = {k: ticket.get(k) for k in _REPORTER_FIELDS}
    if ticket.get('status') != "Erledigt":
        out["loesung"] = ""  # drafts and internal notes stay internal
    komm = []
    for c in (ticket.get('kommentare') or []):
        if not isinstance(c, dict):
            continue
        if c.get('extern') or c.get('autor') == me:
            komm.append({"id": c.get('id'), "text": c.get('text') or '',
                         "bilder": c.get('bilder') or [],
                         "zeit": c.get('zeit'),
                         "autor": display_name(c.get('autor') or ''),
                         "extern": bool(c.get('extern')),
                         "mine": c.get('autor') == me})
    out["kommentare"] = komm
    return out


@app.route('/meine')
def meine_tickets():
    if REQUIRE_LOGIN and principal_name() is None:
        return redirect(url_for('landing'))
    return render_template('meine_tickets.html')


@app.route('/api/meine/tickets')
def api_meine_tickets():
    """Reporter self-service: the signed-in user's own tickets as a projection."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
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
def api_meine_add_comment(ticket_id):
    """Reporter appends one external comment to their own ticket (text only)."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    if not text:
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
        ticket['kommentare'].append({
            "id": uuid.uuid4().hex, "text": text, "bilder": [],
            "zeit": datetime.now().isoformat(),
            "autor": current_user() or "unbekannt", "extern": True,
            "melder": True})
        db.save_tickets(tickets)
    audit("Melder-Kommentar", ticket_summary(ticket), ticket['id'])
    notify_teams_comment(ticket, text)
    notify_email(ticket, "melder_kommentar")
    return jsonify({"ok": True}), 201


def _reporter_waiting(ticket):
    """True while the latest reporter-visible comment was written by the
    reporter - nobody has answered yet. Derived, never stored."""
    visible = [c for c in (ticket.get('kommentare') or [])
               if isinstance(c, dict) and c.get('extern')]
    return bool(visible) and bool(visible[-1].get('melder'))


@app.route('/api/tickets')
@team_required
def get_tickets():
    allowed = bucket_status(request.args.get('bucket', 'offen'))
    with _data_lock:  # do not read against a concurrent save_tickets() operation
        tickets = db.get_tickets()

    grouped = {}
    for ticket in tickets:
        normalize_ticket(ticket)
        if ticket['status'] not in allowed:
            continue
        ticket['melder_wartet'] = _reporter_waiting(ticket)
        date = ticket['datum'].split('T')[0]
        if date not in grouped:
            grouped[date] = []
        grouped[date].append(ticket)

    return jsonify(grouped)

@app.route('/api/tickets/summary')
@team_required
def get_summary():
    allowed = bucket_status(request.args.get('bucket', 'offen'))
    with _data_lock:  # do not read against a concurrent save_tickets() operation
        tickets = [t for t in db.get_tickets() if normalize_ticket(t)['status'] in allowed]

    summary = {
        "total": len(tickets),
        "by_typ": {t: 0 for t in TYPES},
        "by_prioritaet": {p: 0 for p in PRIORITIES},
        "by_status": {},
        "by_error": {},
        "by_user": {},
        "by_bearbeiter": {},
        "by_date": {}
    }

    for ticket in tickets:
        ticket_type = ticket['typ']
        prioritaet = ticket['prioritaet']
        status = ticket['status']
        error = ticket['fehler']
        user = ticket['nutzer']
        assignee = ticket['bearbeiter']
        date = ticket['datum'].split('T')[0]

        summary['by_typ'][ticket_type] = summary['by_typ'].get(ticket_type, 0) + 1
        summary['by_prioritaet'][prioritaet] = summary['by_prioritaet'].get(prioritaet, 0) + 1
        summary['by_status'][status] = summary['by_status'].get(status, 0) + 1
        summary['by_error'][error] = summary['by_error'].get(error, 0) + 1
        summary['by_user'][user] = summary['by_user'].get(user, 0) + 1
        summary['by_bearbeiter'][assignee] = summary['by_bearbeiter'].get(assignee, 0) + 1
        for co in (ticket.get('mitbearbeiter') or []):
            summary['by_bearbeiter'][co] = summary['by_bearbeiter'].get(co, 0) + 1
        summary['by_date'][date] = summary['by_date'].get(date, 0) + 1

    return jsonify(summary)

@app.route('/api/tickets', methods=['POST'])
@team_required
def create_ticket():
    fields, err = _parse_ticket_input(request.get_json(silent=True), allow_typ=True)
    if err:
        return err
    ticket = add_ticket(fields["user"], fields["message"],
                        error=fields["error"] or None,
                        ticket_type=fields["ticket_type"] or None,
                        assignee=fields["assignee"],
                        ansprechpartner=fields["ansprechpartner"])
    return jsonify(ticket), 201

def _valid_date(value):
    """True if value is a valid ISO date (YYYY-MM-DD)."""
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
            and data['bearbeiter'] not in ASSIGNEES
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
            if x.strip() and x.strip() not in ASSIGNEES:
                return jsonify({"error": "Unbekannter Mitbearbeiter."}), 400

    detail_err = validate_detail_fields(data)
    if detail_err:
        return jsonify({"error": detail_err}), 400

    with _data_lock:
        tickets = db.get_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404

        normalize_ticket(ticket)
        changes = []
        replied = False  # a new reporter-visible comment was added
        old_status = ticket.get('status')
        old_bearbeiter = ticket.get('bearbeiter') or ''
        old_mit = list(ticket.get('mitbearbeiter') or [])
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
            if actor in ASSIGNEES:
                ticket['bearbeiter'] = actor
                changes.append(f"bearbeiter: – → {actor} (automatisch)")

        # geloest_am: server-side stamp for the 90-day archive sweep. Set when
        # the ticket enters an archive status, cleared when it is reopened.
        if 'status' in data:
            if data['status'] in ARCHIVE_STATUS:
                if not ticket.get('geloest_am'):
                    ticket['geloest_am'] = datetime.now().isoformat()
            else:
                ticket['geloest_am'] = None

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
            valid_ids = {a["id"] for a in db.get_attachments_meta(ticket_id)}
            old_comments = ticket.get('kommentare') or []
            new_comments = reconcile_comments(old_comments, data['kommentare'],
                                              valid_ids)
            if new_comments != old_comments:
                old_ids = {c.get("id") for c in old_comments
                           if isinstance(c, dict)}
                removed_comment_ids = old_ids - {c["id"] for c in new_comments}
                old_refs = {b for c in old_comments if isinstance(c, dict)
                            for b in (c.get("bilder") or [])}
                dropped_refs = old_refs - {b for c in new_comments
                                           for b in c["bilder"]}
                ticket['kommentare'] = new_comments
                replied = any(c["extern"] for c in new_comments
                              if c["id"] not in old_ids)
                changes.append(f"Kommentare aktualisiert ({len(new_comments)})")
                # Cascade: a deleted comment takes its images along, a removed
                # image reference deletes the stored blob.
                db.delete_attachments_by_comment(str(ticket['id']),
                                                 removed_comment_ids)
                db.delete_attachments(dropped_refs)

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
                if name and name in ASSIGNEES and name != primary and name not in cleaned:
                    cleaned.append(name)
            if cleaned != (ticket.get('mitbearbeiter') or []):
                ticket['mitbearbeiter'] = cleaned
                changes.append("Mitbearbeiter aktualisiert")

        # Knowledge base (v1.0.0): a resolved ticket carries a solution text.
        # Checked against the RESULTING state whenever the request touches
        # status or loesung - so the solution of a resolved ticket cannot be
        # blanked afterwards (e.g. by a stale dialog sending loesung=""), while
        # unrelated edits of legacy resolved tickets without one stay possible.
        if ('status' in data or 'loesung' in data) and solution_missing(ticket):
            return jsonify({"error": SOLUTION_REQUIRED}), 400

        # E-Mail-Ausloeser bestimmen (Versand erst nach dem Speichern, ausserhalb
        # des Locks): neue Zuweisung (Primaer geaendert oder Mitbearbeiter dazu)
        # bzw. Wechsel auf "Erledigt".
        assigned = ((bool(ticket.get('bearbeiter')) and ticket['bearbeiter'] != old_bearbeiter)
                    or bool(set(ticket.get('mitbearbeiter') or []) - set(old_mit)))
        resolved = (old_status != "Erledigt" and ticket.get('status') == "Erledigt")

        db.save_tickets(tickets)

    if changes:
        audit("Ticket geändert",
              f"{ticket_summary(ticket)}: {', '.join(changes)}", ticket_id)
    if resolved:
        notify_email(ticket, "erledigt")
    if assigned:
        notify_email(ticket, "zuweisung")
    if replied:
        notify_email(ticket, "antwort")
    return jsonify(ticket)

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
                "zeit": datetime.now().isoformat()})
    db.insert_attachment(att)
    audit("Bild hochgeladen",
          f"{ticket_summary(ticket)}: {att['filename']} ({att['size']} Bytes)",
          ticket_id)
    return jsonify({"id": att["id"], "filename": att["filename"]}), 201


@app.route('/api/bilder/<att_id>')
@team_required
def api_get_image(att_id):
    """Serves an attachment inline. Team only - reporters can upload but not
    browse attachments (no probing of foreign ids)."""
    att = db.get_attachment(att_id)
    if att is None:
        return jsonify({"error": "Bild nicht gefunden"}), 404
    resp = app.response_class(att["data"], mimetype=att["mime"])
    resp.headers["Content-Disposition"] = f'inline; filename="{att["filename"]}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


def _reporter_visible_att_ids():
    """All attachment ids the signed-in reporter may fetch: ticket-level
    screenshots plus images on external/own comments of their own tickets."""
    me = current_user()
    ids = set()
    with _data_lock:
        tickets = db.get_tickets()
    for t in tickets:
        if not _reporter_owns(t):
            continue
        ids.update(t.get('bilder') or [])
        for c in (t.get('kommentare') or []):
            if isinstance(c, dict) and (c.get('extern') or c.get('autor') == me):
                ids.update(c.get('bilder') or [])
    return ids


@app.route('/api/meine/bilder/<att_id>')
def api_meine_image(att_id):
    """Reporter-scoped image: served only if the id is among the reporter's
    visible references (own ticket screenshots / external+own comment images)."""
    if REQUIRE_LOGIN and principal_name() is None:
        return jsonify({"error": "Nicht angemeldet"}), 401
    if att_id not in _reporter_visible_att_ids():
        return jsonify({"error": "Bild nicht gefunden"}), 404
    att = db.get_attachment(att_id)
    if att is None:
        return jsonify({"error": "Bild nicht gefunden"}), 404
    resp = app.response_class(att["data"], mimetype=att["mime"])
    resp.headers["Content-Disposition"] = f'inline; filename="{att["filename"]}"'
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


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
    audit("Ticket gelöscht", ticket_summary(deleted), ticket_id)
    return '', 204

if __name__ == '__main__':
    if not REQUIRE_LOGIN:
        print("Hinweis: Dev-Modus ohne Anmeldung (nur lokal erreichbar)."
              " Im Betrieb läuft die App als WSGI-App (dev:app) hinter Azure"
              " Easy Auth; REQUIRE_LOGIN=true, DATA_DIR und die Rollenlisten"
              " ADMIN_USERS/TEAM_USERS dort als App-Settings.")
    # Local dev only on 127.0.0.1 (Flask dev server). In production Azure App
    # Service serves the WSGI app 'dev:app' via its own gunicorn.
    app.run(debug=False, host='127.0.0.1', port=5000)
