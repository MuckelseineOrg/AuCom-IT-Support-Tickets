from flask import (Flask, render_template, jsonify, request, session,
                   redirect, url_for)
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
import json
import os
import re
import secrets
import threading
import time
import uuid
from pathlib import Path
from dotenv import load_dotenv

try:
    from version import __version__ as APP_VERSION
except Exception:  # version.py missing -> non-fatal fallback
    APP_VERSION = "0.0.0"

BASE_DIR = Path(__file__).parent
# Load config.ini (if present) - already-set environment variables
# (e.g. forced by server.py) take precedence
load_dotenv(BASE_DIR / "config.ini")

# Data directory: defaults to "data/" next to this file. Switchable via
# DATA_DIR - recommended for server operation, to store the data (and the
# audit log) OUTSIDE a OneDrive/sync folder.
DATA_DIR = Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data"))
DATA_FILE = DATA_DIR / "tickets.json"
USERS_FILE = DATA_DIR / "users.json"
AUDIT_FILE = DATA_DIR / "audit.json"
GUEST_FILE = DATA_DIR / "guest.json"

def env_bool(name, default=False):
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on", "ja")

# Login requirement: active on the server (server.py enforces it), off by
# default during local development - switchable via config.ini / environment variable.
REQUIRE_LOGIN = env_bool("REQUIRE_LOGIN", False)
SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "12"))

app = Flask(__name__)

# SECRET_KEY signs the session cookies. Mandatory in server mode (otherwise
# sessions would be invalid resp. predictable after each restart), in
# dev mode a random throwaway key is sufficient.
_secret = os.environ.get("SECRET_KEY")
if not _secret:
    if REQUIRE_LOGIN:
        raise RuntimeError(
            "SECRET_KEY fehlt. In config.ini setzen, z.B. erzeugen mit:\n"
            "  python -c \"import secrets; print(secrets.token_hex(32))\"")
    _secret = secrets.token_hex(32)

app.config.update(
    SECRET_KEY=_secret,
    SESSION_COOKIE_HTTPONLY=True,        # no access via JavaScript
    SESSION_COOKIE_SAMESITE="Lax",       # blocks cross-site POSTs (CSRF)
    SESSION_COOKIE_SECURE=env_bool("SESSION_COOKIE_SECURE", False),  # only send via HTTPS (set by server.py)
    PERMANENT_SESSION_LIFETIME=timedelta(hours=SESSION_HOURS),
    # Limits upload size (certificate import) - PEM files are tiny.
    MAX_CONTENT_LENGTH=1024 * 1024,
)


@app.context_processor
def _inject_version():
    """Makes the app version available to every template as {{ app_version }}."""
    return {"app_version": APP_VERSION}

# Serializes read+write accesses to the JSON file. The Flask
# dev server serves requests in multiple threads; without a lock two
# concurrent PATCH/POST/DELETE could overwrite each other (lost update).
_data_lock = threading.Lock()

MAX_MESSAGE_LEN = 2000
MAX_USER_LEN = 200

# Limits for the ticket detail fields (v0.1.4): step checklist, comment
# boxes and the communication note. Kept generous but bounded so a client
# cannot bloat the JSON file.
MAX_STEP_LEN = 500
MAX_STEPS = 50
MAX_COMMENT_LEN = 2000
MAX_COMMENTS = 50
MAX_NOTE_LEN = 500
SUBFIELD_ID_MAX = 64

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

# Ticket type
TYPES = ["Fehler", "Aufgabe"]
DEFAULT_TYPE = "Fehler"

def _fold(text):
    """Lowercase + umlaut folding so 'laeuft nicht' matches 'läuft nicht'."""
    text = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    return text

def first_sentence(text, limit=60):
    """First sentence/line of the message as a readable subject."""
    snippet = re.split(r'[.\n?!]', text.strip(), maxsplit=1)[0].strip()
    snippet = re.sub(r'\s+', ' ', snippet)
    if len(snippet) > limit:
        snippet = snippet[:limit].rstrip() + "…"
    return snippet

# Status / buckets
STATUS = ["Offen", "Erledigt", "Nicht lösbar"]
DEFAULT_STATUS = "Offen"
ARCHIVE_STATUS = ["Erledigt", "Nicht lösbar"]  # buckets on the archive page

def bucket_status(bucket):
    """Returns the allowed statuses for a bucket name."""
    if bucket == "archiv":
        return ARCHIVE_STATUS
    if bucket == "alle":
        return STATUS
    return ["Offen"]  # default: only open tickets

# Selection lists for the ticket dropdowns
PRIORITIES = ["Niedrig", "Mittel", "Hoch", "Dringend"]
DEFAULT_PRIORITY = "Mittel"
# Possible assignees - enter your team's names here
ASSIGNEES = ["Alex", "Jonathan", "Moritz", "Tobias"]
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

def normalize_ticket(ticket):
    """Fills in missing fields on legacy tickets (backward compatibility)."""
    ticket.setdefault("prioritaet", DEFAULT_PRIORITY)
    ticket.setdefault("bearbeiter", UNASSIGNED)
    ticket.setdefault("status", DEFAULT_STATUS)
    # Detail fields (v0.1.4) - backward compatible defaults for older tickets
    ticket.setdefault("ruecksprache", {"done": False, "zeit": None, "autor": None, "notiz": ""})
    ticket.setdefault("schritte", [])
    ticket.setdefault("kommentare", [])
    if "typ" not in ticket:
        ticket["typ"] = classify_type(ticket.get("nachricht", ""), ticket.get("keywords", []))
    return ticket

def load_tickets():
    if not DATA_FILE.exists():
        return []
    # Retry on PermissionError: on Windows/OneDrive the file may briefly
    # be held open by another process
    for attempt in range(10):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)
    return []

def atomic_write_json(target, data):
    """Writes JSON atomically: first to a temp file, fsync, then rename via os.replace.
    This keeps the target file intact if there is a crash mid-write.

    os.replace gets a short retry on Windows: if another thread (or the
    OneDrive sync) is reading the target file, the rename fails with
    PermissionError (sharing violation) - a few attempts bridge this short
    read window."""
    target.parent.mkdir(exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(10):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)

def save_tickets(tickets):
    atomic_write_json(DATA_FILE, tickets)

# ---------------------------------------------------------------------------
# Login / users
# ---------------------------------------------------------------------------

MIN_PASSWORD_LEN = 8
USERNAME_MAX_LEN = 64
USERS_BROKEN_MSG = ("Die Benutzerdatei ist beschädigt oder nicht lesbar. Aus "
                    "Sicherheitsgründen ist die Anmeldung/Einrichtung gesperrt. "
                    "Bitte die Datei users.json wiederherstellen (z.B. aus einer "
                    "Sicherung) oder per manage_users.py einen Benutzer anlegen.")

_users_cache = {"mtime": None, "data": {}}
_users_cache_lock = threading.Lock()
# Serializes read-modify-write cycles on users.json (create/update/delete)
_users_lock = threading.Lock()

def load_users():
    """User accounts (name -> {password_hash, is_admin, session_epoch, ...}).
    mtime cache: the file is only re-read when it has changed
    (relieves the login check, which runs on every request)."""
    try:
        mtime = USERS_FILE.stat().st_mtime
    except OSError:
        return {}
    with _users_cache_lock:
        if _users_cache["mtime"] != mtime:
            try:
                with open(USERS_FILE, 'r', encoding='utf-8') as f:
                    _users_cache["data"] = json.load(f)
                _users_cache["mtime"] = mtime
            except (OSError, json.JSONDecodeError):
                # File currently being edited - use last known state
                return _users_cache["data"]
        return _users_cache["data"]

def _read_users_raw():
    """Reads users.json fresh from disk (bypassing the cache). Used in the
    write paths so that the shared cache object is never mutated."""
    if not USERS_FILE.exists():
        return {}
    for attempt in range(10):
        try:
            with open(USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)
        except json.JSONDecodeError:
            return {}
    return {}

def users_state():
    """State of the users file - fail-closed basis for the setup gate:
      'none'    : file missing or empty       -> initial setup allowed
      'present' : at least one user           -> normal login
      'error'   : file present, but not readable/parsable (corrupted)
                  -> do NOT offer setup (otherwise someone could create a new
                     admin while real accounts are corrupted)
    Returns (state, users dict); for 'error'/'none' the dict is empty."""
    if not USERS_FILE.exists():
        return 'none', {}
    for attempt in range(10):
        try:
            with open(USERS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return 'error', {}
            return ('present' if data else 'none'), data
        except PermissionError:
            if attempt == 9:
                return 'error', {}
            time.sleep(0.05)
        except (json.JSONDecodeError, OSError):
            return 'error', {}
    return 'error', {}

def save_users(users):
    atomic_write_json(USERS_FILE, users)
    # Discard the cache so changes are immediately visible (mtime resolution
    # is coarse depending on the file system - do not rely on it)
    with _users_cache_lock:
        _users_cache["mtime"] = None

def find_user(users, username):
    """Looks up a user case-insensitively (the login is not
    case-sensitive). Returns (stored_name, data)
    or (None, None). The stored name keeps its original casing."""
    if not username:
        return None, None
    wanted = username.casefold()
    for name, u in users.items():
        if name.casefold() == wanted:
            return name, u
    return None, None

def validate_new_user(username, password, existing=None):
    """Checks name + password; returns an error message or None (= ok)."""
    if not username:
        return "Benutzername fehlt."
    if len(username) > USERNAME_MAX_LEN:
        return f"Benutzername zu lang (max. {USERNAME_MAX_LEN} Zeichen)."
    if any(ord(c) < 32 for c in username):
        return "Benutzername enthält ungültige Zeichen."
    # Uniqueness case-insensitive: "moritz" and "Moritz" would be the same login
    if existing is not None and find_user(existing, username)[0] is not None:
        return f"Benutzer „{username}“ existiert bereits."
    if len(password) < MIN_PASSWORD_LEN:
        return f"Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben."
    return None

def user_is_admin():
    """True if the current user is an administrator. In dev mode
    (REQUIRE_LOGIN off, only reachable locally) full permission applies."""
    if not REQUIRE_LOGIN:
        return True
    username = session.get('user')
    if not username:
        return False
    return bool(load_users().get(username, {}).get('is_admin'))

# Dummy hash: for an unknown username still check a hash,
# so the response time does not reveal whether the name exists
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))

# Protection against password guessing: after too many failed attempts the
# combination of source IP and username is temporarily blocked
LOGIN_MAX_FAILS = 5
LOGIN_LOCKOUT_SECONDS = 300
LOGIN_FAILS_MAX_KEYS = 10000  # upper bound against memory exhaustion
_login_lock = threading.Lock()
# "ip|user" -> {"count": int, "until": float, "seen": float(monotonic)}
_login_fails = {}

def _fail_key(username):
    # casefold: case should not be able to bypass the block
    return f"{request.remote_addr}|{(username or '').casefold()}"

def _prune_login_fails(now):
    """Removes stale entries (caller already holds _login_lock).
    Prevents unbounded growth from changing IPs/usernames -
    entries with only 1-4 failed attempts also expire after the lockout time."""
    stale = [k for k, e in _login_fails.items()
                if now - e.get("seen", 0) > LOGIN_LOCKOUT_SECONDS]
    for k in stale:
        del _login_fails[k]
    # Emergency brake: on overflow remove the oldest entries
    if len(_login_fails) > LOGIN_FAILS_MAX_KEYS:
        for k in sorted(_login_fails, key=lambda k: _login_fails[k].get("seen", 0)
                        )[:len(_login_fails) - LOGIN_FAILS_MAX_KEYS]:
            del _login_fails[k]

def _blocked_seconds(key):
    """Remaining lockout time in seconds (0 = not blocked)."""
    with _login_lock:
        entry = _login_fails.get(key)
        if not entry or entry["count"] < LOGIN_MAX_FAILS:
            return 0
        remaining = entry["until"] - time.monotonic()
        if remaining <= 0:
            del _login_fails[key]  # lockout expired
            return 0
        return int(remaining) + 1

def _register_fail(key):
    now = time.monotonic()
    with _login_lock:
        _prune_login_fails(now)
        entry = _login_fails.setdefault(key, {"count": 0, "until": 0.0, "seen": now})
        entry["count"] += 1
        entry["seen"] = now
        if entry["count"] >= LOGIN_MAX_FAILS:
            entry["until"] = now + LOGIN_LOCKOUT_SECONDS

def _clear_fails(key):
    with _login_lock:
        _login_fails.pop(key, None)

def current_user():
    """Logged-in user; guest access = 'Gast'; in dev mode without login 'lokal'."""
    if session.get('user'):
        return session.get('user')
    if session.get('guest'):
        return 'Gast'
    return 'lokal' if not REQUIRE_LOGIN else None

def session_user_valid():
    """Checks whether the current session is still valid: the user still exists
    AND the session epoch matches. This way deletion/password change
    (manage_users.py) invalidate existing sessions immediately."""
    username = session.get('user')
    if not username:
        return False
    user = load_users().get(username)
    if user is None:
        return False  # user was deleted
    return session.get('epoch') == user.get('session_epoch', 0)

def _auth_response():
    """None if access is allowed - otherwise the rejecting response
    (401/redirect). Shared basis for login_required and admin_required."""
    if not REQUIRE_LOGIN:
        return None
    if 'user' in session and session_user_valid():
        return None
    session.clear()  # remove invalid/expired session
    if request.path.startswith('/api/'):
        return jsonify({"error": "Nicht angemeldet"}), 401
    return redirect(url_for('login', next=request.full_path.rstrip('?')))

def login_required(view):
    """Protects pages and API endpoints. Pages redirect to the login page,
    API calls get a 401 (the frontend then redirects itself)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        resp = _auth_response()
        return view(*args, **kwargs) if resp is None else resp
    return wrapped

def admin_required(view):
    """Like login_required, additionally requires administrator."""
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

def safe_next(target):
    """After login allows only relative targets within the app
    (prevents open redirect to foreign sites)."""
    if (target and target.startswith('/') and not target.startswith('//')
            and '\\' not in target and ':' not in target):
        return target
    return url_for('dashboard')

# ---------------------------------------------------------------------------
# Guest access (a single shared password managed by the admin)
# ---------------------------------------------------------------------------
# A single, shared guest access ("Guestuser AuCom"): guests only enter the
# password distributed by the admin and may exclusively CREATE tickets
# (no listing/editing/deleting, no dashboard). The guest password lives -
# separate from the real user accounts - in guest.json. On set/change
# the epoch is incremented; this invalidates existing guest sessions
# immediately (analogous to session_epoch for real users).

GUEST_TITLE = "Guestuser AuCom"
_guest_lock = threading.Lock()

def load_guest():
    """Reads guest.json (or {} if missing/unreadable/corrupted)."""
    if not GUEST_FILE.exists():
        return {}
    for attempt in range(10):
        try:
            with open(GUEST_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except PermissionError:
            if attempt == 9:
                return {}
            time.sleep(0.05)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}

def guest_configured():
    """True if a guest password is set."""
    return bool(load_guest().get('password_hash'))

def guest_epoch():
    return load_guest().get('epoch', 0)

def set_guest_password(password):
    """Sets/changes the guest password and increments the epoch (ends old sessions)."""
    with _guest_lock:
        data = load_guest()
        data['password_hash'] = generate_password_hash(password)
        data['epoch'] = data.get('epoch', 0) + 1
        data['updated'] = datetime.now().isoformat()
        data['title'] = GUEST_TITLE
        atomic_write_json(GUEST_FILE, data)
    return data

def clear_guest_password():
    """Disables guest access (removes the hash, increments the epoch)."""
    with _guest_lock:
        data = load_guest()
        data.pop('password_hash', None)
        data['epoch'] = data.get('epoch', 0) + 1
        data['updated'] = datetime.now().isoformat()
        atomic_write_json(GUEST_FILE, data)

def guest_session_valid():
    """Valid guest session: flag set, guest access active AND epoch matching."""
    if not session.get('guest'):
        return False
    if not guest_configured():
        return False
    return session.get('guest_epoch') == guest_epoch()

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
    # The log is written AFTER the actual action. An error
    # here (full disk, OneDrive/Windows lock) must not answer the already
    # performed action with a 500 - so only log, do not raise.
    try:
        with _audit_lock:
            log = []
            if AUDIT_FILE.exists():
                try:
                    with open(AUDIT_FILE, 'r', encoding='utf-8') as f:
                        log = json.load(f)
                except (json.JSONDecodeError, OSError):
                    log = []
            log.append(entry)
            if len(log) > AUDIT_MAX_ENTRIES:
                log = log[-AUDIT_MAX_ENTRIES:]
            atomic_write_json(AUDIT_FILE, log)
    except OSError:
        app.logger.exception("Audit-Eintrag konnte nicht geschrieben werden")

def ticket_summary(ticket):
    """Short description of a ticket for the log."""
    return f"„{ticket.get('fehler', '?')}“ von {ticket.get('nutzer', '?')}"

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

def add_ticket(user, message, error=None, ticket_type=None, source="manual", assignee=UNASSIGNED):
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
        "typ": type_value,
        "fehler": subject,
        "nachricht": message,
        "keywords": keywords,
        "prioritaet": DEFAULT_PRIORITY,
        "bearbeiter": assignee if assignee in ASSIGNEES else UNASSIGNED,
        "status": DEFAULT_STATUS,
        "ruecksprache": {"done": False, "zeit": None, "autor": None, "notiz": ""},
        "schritte": [],
        "kommentare": [],
        "source": source
    }
    with _data_lock:
        tickets = load_tickets()
        tickets.append(ticket)
        save_tickets(tickets)
    audit("Ticket erstellt", ticket_summary(ticket), ticket["id"])
    return ticket

# ---------------------------------------------------------------------------
# Ticket detail fields (v0.1.4): communication flag, step checklist, comments.
# The frontend sends the FULL value of each field; the server reconciles it
# against the stored ticket and assigns timestamps authoritatively (clients
# have no trustworthy clock). Rows without text are dropped. IDs supplied by
# the client are kept (so timestamps on unchanged rows survive the round-trip);
# missing/invalid IDs get a fresh server id.
# ---------------------------------------------------------------------------

def _now_iso():
    return datetime.now().isoformat()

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
            ) or _now_iso()
        else:
            step["erledigt_zeit"] = None
        result.append(step)
    return result

def reconcile_comments(old_comments, incoming):
    """zeit = time of last change (set on create and whenever the text
    changes); autor is captured on creation and kept. Empty comments dropped."""
    prev_by_id = {c.get("id"): c for c in old_comments if isinstance(c, dict)}
    actor = current_user() or "unbekannt"
    result = []
    for item in incoming:
        if not isinstance(item, dict):
            continue
        text = (item.get("text") or "").strip()
        if not text:
            continue
        cid = _clean_subfield_id(item.get("id"))
        prev = prev_by_id.get(cid)
        text = text[:MAX_COMMENT_LEN]
        comment = {"id": cid, "text": text}
        if prev and prev.get("text") == text and prev.get("zeit"):
            comment["zeit"] = prev["zeit"]            # unchanged -> keep stamp
        else:
            comment["zeit"] = _now_iso()              # new or edited -> update
        comment["autor"] = (prev.get("autor") if prev else None) or actor
        result.append(comment)
    return result

def reconcile_ruecksprache(old, incoming):
    """Communication flag with auto timestamp + small note. zeit/autor are set
    when the flag goes True and preserved while it stays True; cleared on False."""
    old = old if isinstance(old, dict) else {}
    done = bool(incoming.get("done"))
    notiz = (incoming.get("notiz") or "").strip()[:MAX_NOTE_LEN]
    result = {"done": done, "notiz": notiz}
    if done:
        result["zeit"] = old.get("zeit") or _now_iso()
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
    if 'ruecksprache' in data:
        rs = data['ruecksprache']
        if not isinstance(rs, dict):
            return "Feld 'ruecksprache' muss ein Objekt sein."
        if not isinstance(rs.get("notiz", ""), str) or len(rs.get("notiz", "").strip()) > MAX_NOTE_LEN:
            return f"Notiz zu lang (max. {MAX_NOTE_LEN} Zeichen)."
    return None

@app.route('/login', methods=['GET', 'POST'])
def login():
    if not REQUIRE_LOGIN or 'user' in session:
        return redirect(url_for('dashboard'))
    state, _ = users_state()
    if state == 'none':
        return redirect(url_for('setup'))  # no users yet -> initial setup
    if state == 'error':
        # File corrupted: do NOT redirect to setup (otherwise admin takeover possible)
        return render_template('login.html', error=USERS_BROKEN_MSG, next=''), 503

    error = None
    next_target = request.values.get('next', '')

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''
        key = _fail_key(username)

        blocked = _blocked_seconds(key)
        if blocked:
            error = (f"Zu viele Fehlversuche. Bitte in "
                     f"{blocked} Sekunden erneut versuchen.")
        else:
            # Login is not case-sensitive; determine the stored name
            stored_name, user = find_user(load_users(), username)
            # Check a hash even for an unknown name (same response time)
            pw_hash = user["password_hash"] if user else _DUMMY_HASH
            if user and check_password_hash(pw_hash, password):
                _clear_fails(key)
                session.clear()
                session['user'] = stored_name  # store canonical casing
                session['epoch'] = user.get('session_epoch', 0)
                session.permanent = True
                audit("Anmeldung", f"Anmeldung von {request.remote_addr}")
                return redirect(safe_next(next_target))
            _register_fail(key)
            audit("Anmeldung fehlgeschlagen",
                  f"Benutzer „{username}“ von {request.remote_addr}")
            time.sleep(0.5)  # slows down automated brute-forcing
            error = "Benutzername oder Passwort falsch."

    return render_template('login.html', error=error, next=next_target)

@app.route('/logout')
def logout():
    if session.get('user'):
        audit("Abmeldung", f"Abmeldung von {request.remote_addr}")
    session.clear()
    return redirect(url_for('login') if REQUIRE_LOGIN else url_for('dashboard'))

@app.route('/setup', methods=['GET', 'POST'])
def setup():
    """Initial setup: creates the FIRST administrator. Only reachable
    as long as there is no user yet - locked afterwards. With a corrupted
    users file the setup is NOT offered (fail closed)."""
    state, _ = users_state()
    if state == 'present':
        return redirect(url_for('login') if REQUIRE_LOGIN else url_for('dashboard'))
    if state == 'error':
        return render_template('setup.html', error=USERS_BROKEN_MSG, locked=True), 503

    error = None
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''
        error = validate_new_user(username, password, existing={})
        if not error and password != password2:
            error = "Passwörter stimmen nicht überein."
        if not error:
            with _users_lock:
                # Re-check under lock with fail-closed state: only create if
                # truly no users exist AND the file is not corrupted
                state2, _ = users_state()
                if state2 == 'present':
                    return redirect(url_for('login'))
                if state2 == 'error':
                    return render_template('setup.html', error=USERS_BROKEN_MSG, locked=True), 503
                save_users({username: {
                    "password_hash": generate_password_hash(password),
                    "is_admin": True,
                    "created": datetime.now().isoformat(),
                    "session_epoch": 0,
                }})
            audit("Ersteinrichtung",
                  f"Erster Administrator „{username}“ angelegt von {request.remote_addr}")
            # log in directly
            session.clear()
            session['user'] = username
            session['epoch'] = 0
            session.permanent = True
            return redirect(url_for('benutzer'))

    return render_template('setup.html', error=error)

@app.route('/benutzer')
@login_required
def benutzer():
    """User management. Reachable for all logged-in users (change own password);
    managing other accounts is reserved for admins (shown/hidden via is_admin
    in the template, additionally secured server-side)."""
    return render_template('benutzer.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/api/users')
@admin_required
def api_list_users():
    users = load_users()
    out = [{
        "username": name,
        "is_admin": bool(u.get("is_admin")),
        "created": (u.get("created") or "").split("T")[0],
    } for name, u in sorted(users.items(), key=lambda kv: kv[0].lower())]
    return jsonify({"users": out, "current_user": session.get('user')})

@app.route('/api/users', methods=['POST'])
@admin_required
def api_create_user():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    is_admin = bool(data.get('is_admin'))

    with _users_lock:
        users = _read_users_raw()
        err = validate_new_user(username, password, existing=users)
        if err:
            return jsonify({"error": err}), 400
        users[username] = {
            "password_hash": generate_password_hash(password),
            "is_admin": is_admin,
            "created": datetime.now().isoformat(),
            "session_epoch": 0,
        }
        save_users(users)
    audit("Benutzer angelegt", f"„{username}“" + (" (Administrator)" if is_admin else ""))
    return jsonify({"ok": True, "username": username}), 201

@app.route('/api/users/<name>', methods=['PATCH'])
@admin_required
def api_update_user(name):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    if 'password' not in data and 'is_admin' not in data:
        return jsonify({"error": "Keine gültigen Felder (password oder is_admin)"}), 400

    actions = []
    with _users_lock:
        users = _read_users_raw()
        user = users.get(name)
        if user is None:
            return jsonify({"error": "Benutzer nicht gefunden"}), 404

        if 'password' in data:
            pw = data['password'] or ''
            if len(pw) < MIN_PASSWORD_LEN:
                return jsonify({"error": f"Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben."}), 400
            user['password_hash'] = generate_password_hash(pw)
            # Increment epoch -> existing sessions of this user invalid
            user['session_epoch'] = user.get('session_epoch', 0) + 1
            actions.append("Passwort zurückgesetzt")

        if 'is_admin' in data:
            new_admin = bool(data['is_admin'])
            if not new_admin and user.get('is_admin'):
                admins = [n for n, u in users.items() if u.get('is_admin')]
                if len(admins) <= 1:
                    return jsonify({"error": "Der letzte Administrator kann nicht herabgestuft werden."}), 400
            user['is_admin'] = new_admin
            actions.append("zum Administrator gemacht" if new_admin else "Administrator-Rechte entzogen")

        save_users(users)
        new_epoch = user.get('session_epoch', 0)

    # If an admin reset their OWN password, keep their own session active
    if name == session.get('user') and 'password' in data:
        session['epoch'] = new_epoch

    if actions:
        audit("Benutzer geändert", f"„{name}“: {', '.join(actions)}")
    return jsonify({"ok": True})

@app.route('/api/users/<name>', methods=['DELETE'])
@admin_required
def api_delete_user(name):
    with _users_lock:
        users = _read_users_raw()
        if name not in users:
            return jsonify({"error": "Benutzer nicht gefunden"}), 404
        if name == session.get('user'):
            return jsonify({"error": "Sie können sich nicht selbst löschen."}), 400
        if users[name].get('is_admin'):
            admins = [n for n, u in users.items() if u.get('is_admin')]
            if len(admins) <= 1:
                return jsonify({"error": "Der letzte Administrator kann nicht gelöscht werden."}), 400
        del users[name]
        save_users(users)
    audit("Benutzer gelöscht", f"„{name}“")  # Session des Benutzers wird ungültig
    return '', 204

@app.route('/api/users/self/password', methods=['POST'])
@login_required
def api_self_password():
    """Change own password (requires the current password)."""
    username = session.get('user')
    if not username:
        return jsonify({"error": "Nur für angemeldete Benutzer"}), 400  # dev mode
    data = request.get_json(silent=True) or {}
    current = data.get('current_password') or ''
    new_pw = data.get('new_password') or ''

    with _users_lock:
        users = _read_users_raw()
        user = users.get(username)
        if user is None:
            return jsonify({"error": "Benutzer nicht gefunden"}), 404
        if not check_password_hash(user.get('password_hash', _DUMMY_HASH), current):
            return jsonify({"error": "Aktuelles Passwort ist falsch."}), 400
        if len(new_pw) < MIN_PASSWORD_LEN:
            return jsonify({"error": f"Neues Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben."}), 400
        user['password_hash'] = generate_password_hash(new_pw)
        user['session_epoch'] = user.get('session_epoch', 0) + 1
        save_users(users)
        new_epoch = user['session_epoch']
    # keep own session active, log out others (e.g. on another device)
    session['epoch'] = new_epoch
    audit("Eigenes Passwort geändert", f"„{username}“")
    return jsonify({"ok": True})

# ---------------------------------------------------------------------------
# Manage guest access (admins only) - set/change/remove password
# ---------------------------------------------------------------------------

@app.route('/api/guest')
@admin_required
def api_guest_status():
    g = load_guest()
    return jsonify({
        "configured": bool(g.get('password_hash')),
        "title": g.get('title') or GUEST_TITLE,
        "updated": (g.get('updated') or '').split('T')[0],
    })

@app.route('/api/guest/password', methods=['POST'])
@admin_required
def api_guest_set_password():
    data = request.get_json(silent=True) or {}
    pw = data.get('password') or ''
    if len(pw) < MIN_PASSWORD_LEN:
        return jsonify({"error": f"Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben."}), 400
    set_guest_password(pw)
    audit("Gastpasswort gesetzt",
          "Gastzugang aktiviert/aktualisiert; bestehende Gast-Sitzungen beendet")
    return jsonify({"ok": True})

@app.route('/api/guest', methods=['DELETE'])
@admin_required
def api_guest_disable():
    clear_guest_password()
    audit("Gastzugang deaktiviert",
          "Gastpasswort entfernt; bestehende Gast-Sitzungen beendet")
    return jsonify({"ok": True})

@app.route('/')
def landing():
    """Public start page: choice between 'create ticket' (guest) and login."""
    return render_template('landing.html',
                           require_login=REQUIRE_LOGIN,
                           guest_enabled=guest_configured())

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', page='main',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

# ---------------------------------------------------------------------------
# Guest flow: password prompt and simplified ticket form
# ---------------------------------------------------------------------------

@app.route('/gast', methods=['GET', 'POST'])
def gast():
    """Guest access: first the password prompt, then the simplified ticket form.
    Protects the password check with the same block as the normal login."""
    if request.method == 'GET':
        if guest_session_valid():
            return render_template('gast_ticket.html', title=GUEST_TITLE,
                                   bearbeiter=ASSIGNEES)
        return render_template('gast_login.html',
                               configured=guest_configured(), error=None)

    # POST: check guest password
    if not guest_configured():
        return render_template('gast_login.html', configured=False, error=None)
    password = request.form.get('password') or ''
    key = f"{request.remote_addr}|__guest__"
    blocked = _blocked_seconds(key)
    if blocked:
        return render_template('gast_login.html', configured=True,
                               error=f"Zu viele Fehlversuche. Bitte in "
                                     f"{blocked} Sekunden erneut versuchen.")
    if check_password_hash(load_guest().get('password_hash', _DUMMY_HASH), password):
        _clear_fails(key)
        session.clear()
        session['guest'] = True
        session['guest_epoch'] = guest_epoch()
        session.permanent = True
        audit("Gast-Anmeldung", f"Gastzugang von {request.remote_addr}")
        return redirect(url_for('gast'))
    _register_fail(key)
    time.sleep(0.5)  # slows down automated brute-forcing
    return render_template('gast_login.html', configured=True,
                           error="Passwort falsch.")

@app.route('/gast/logout')
def gast_logout():
    session.pop('guest', None)
    session.pop('guest_epoch', None)
    return redirect(url_for('landing'))

@app.route('/api/gast/tickets', methods=['POST'])
def api_gast_create_ticket():
    """Public creation of a ticket via guest access - ONLY creation.
    Allowed for valid guest sessions, normally logged-in users or in dev mode."""
    if not (guest_session_valid()
            or ('user' in session and session_user_valid())
            or not REQUIRE_LOGIN):
        return jsonify({"error": "Nicht angemeldet"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    user = (data.get('user') or '').strip()
    message = (data.get('message') or '').strip()
    error = (data.get('fehler') or '').strip()
    assignee = (data.get('bearbeiter') or '').strip()
    if not user or not message:
        return jsonify({"error": "Felder 'user' und 'message' sind erforderlich"}), 400
    if (len(user) > MAX_USER_LEN or len(message) > MAX_MESSAGE_LEN
            or len(error) > MAX_USER_LEN):
        return jsonify({"error": "Eingabe zu lang"}), 400
    if assignee and assignee not in ASSIGNEES:
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400
    # Type is detected automatically - guests do not choose a type.
    ticket = add_ticket(user, message, error=error or None, source="gast",
                        assignee=assignee)
    return jsonify({"ok": True, "id": ticket["id"]}), 201

@app.route('/archiv')
@login_required
def archiv():
    return render_template('dashboard.html', page='archiv',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/protokoll')
@login_required
def protokoll():
    return render_template('protokoll.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/api/audit')
@login_required
def get_audit():
    log = []
    with _audit_lock:  # do not read against a concurrent audit() write
        if AUDIT_FILE.exists():
            try:
                with open(AUDIT_FILE, 'r', encoding='utf-8') as f:
                    log = json.load(f)
            except (json.JSONDecodeError, OSError):
                log = []
    # Newest first, limited to a manageable amount
    return jsonify(list(reversed(log))[:500])

@app.route('/api/config')
@login_required
def get_config():
    return jsonify({
        "typen": TYPES,
        "prioritaeten": PRIORITIES,
        "bearbeiter": ASSIGNEES,
        "status": STATUS,
    })

# ---------------------------------------------------------------------------
# Certificate management (admins only)
# ---------------------------------------------------------------------------
# Main path: import of a certificate issued by a CA / the UniFi OS Console.
# Fallback: generate self-signed. The actual logic lives
# in cert_manager (lazily imported so the dev start without 'cryptography'
# keeps working as long as no certificate page is accessed).

@app.route('/zertifikat')
@admin_required
def zertifikat():
    return render_template('zertifikat.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

def _cert_actor():
    return current_user() or 'unbekannt'

def _jsonify_cert_info(info):
    """Prepare datetime fields of a cert-info dict for JSON."""
    out = dict(info)
    for k in ('not_before', 'not_after'):
        v = out.get(k)
        if hasattr(v, 'isoformat'):
            out[k] = v.isoformat()
    return out

def _read_pem_field(name):
    """Reads a PEM field: prefers file upload (<name>_file), otherwise textarea."""
    f = request.files.get(name + '_file')
    if f and f.filename:
        return f.read()
    text = (request.form.get(name) or '').strip()
    return text.encode('utf-8') if text else b''

@app.route('/api/zertifikat/status')
@admin_required
def api_cert_status():
    import cert_manager
    info = _jsonify_cert_info(cert_manager.active_cert_info())
    mode, restart = None, 'manual'
    try:
        import server_runtime as rt
        status = rt.read_status_file()
        mode = (status or {}).get('mode')
        restart = rt.restart_capability()
    except Exception:
        app.logger.exception("Server-Status für Zertifikatsseite nicht lesbar")
    return jsonify({
        "cert": info,
        "org": cert_manager.load_org_config(),
        "registry": cert_manager.registry(),
        "mode": mode,
        "restart_capability": restart,
        "ssl_cert_path": str(cert_manager.cert_path()),
        "ssl_key_path": str(cert_manager.key_path()),
        "onedrive_warning": cert_manager.is_onedrive_path(cert_manager.key_path()),
    })

@app.route('/api/zertifikat/org', methods=['GET', 'POST'])
@admin_required
def api_cert_org():
    import cert_manager
    if request.method == 'GET':
        return jsonify(cert_manager.load_org_config())
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    try:
        clean = cert_manager.save_org_config(data)
    except cert_manager.CertValidationError as exc:
        return jsonify({"error": exc.message}), 400
    audit("Org-Identität (Zertifikat) geändert",
          f"O={clean.get('organization')}, OU={clean.get('organizational_unit')}, "
          f"C={clean.get('country')}, ST={clean.get('state')}, L={clean.get('locality')}")
    return jsonify({"ok": True, "org": clean})

@app.route('/api/zertifikat/validate', methods=['POST'])
@admin_required
def api_cert_validate():
    """Dry run: only check, do not write (preview in the form)."""
    import cert_manager
    try:
        res = cert_manager.validate_import(
            _read_pem_field('cert'), _read_pem_field('key'),
            request.form.get('passphrase') or None)
    except cert_manager.CertValidationError as exc:
        return jsonify({"ok": False, "errors": [exc.message], "warnings": []})
    return jsonify({"ok": res["ok"], "errors": res["errors"],
                    "warnings": res["warnings"],
                    "info": _jsonify_cert_info(res["info"])})

@app.route('/api/zertifikat/import', methods=['POST'])
@admin_required
def api_cert_import():
    import cert_manager
    try:
        info = cert_manager.import_certificate(
            _read_pem_field('cert'), _read_pem_field('key'),
            request.form.get('passphrase') or None,
            actor=_cert_actor())
    except cert_manager.CertValidationError as exc:
        return jsonify({"error": exc.message}), 400
    except OSError as exc:
        app.logger.exception("Zertifikat-Import fehlgeschlagen")
        return jsonify({"error": f"Schreiben fehlgeschlagen: {exc}"}), 500
    valid_until = info.get('not_after')
    valid_until = valid_until.strftime('%d.%m.%Y') if hasattr(valid_until, 'strftime') else valid_until
    audit("Zertifikat importiert",
          f"{info.get('kind')}: {info.get('subject')} (gültig bis {valid_until})")
    return jsonify({"ok": True, "info": _jsonify_cert_info(info),
                    "permission_warning": info.get("permission_warning")})

@app.route('/api/zertifikat/selfsigned', methods=['POST'])
@admin_required
def api_cert_selfsigned():
    import cert_manager
    data = request.get_json(silent=True) or {}
    names = data.get('names') or []
    if isinstance(names, str):
        names = names.split()
    try:
        days = int(data.get('days') or 825)
    except (TypeError, ValueError):
        days = 825
    try:
        info = cert_manager.create_self_signed_and_import(
            names, days, actor=_cert_actor())
    except cert_manager.CertValidationError as exc:
        return jsonify({"error": exc.message}), 400
    except OSError as exc:
        app.logger.exception("Selbstsigniertes Zertifikat fehlgeschlagen")
        return jsonify({"error": f"Schreiben fehlgeschlagen: {exc}"}), 500
    audit("Selbstsigniertes Zertifikat erzeugt",
          f"{info.get('subject')} (SANs: {', '.join(info.get('sans', []))})")
    return jsonify({"ok": True, "info": _jsonify_cert_info(info),
                    "permission_warning": info.get("permission_warning")})

@app.route('/api/zertifikat/restart', methods=['POST'])
@admin_required
def api_cert_restart():
    import server_runtime as rt
    result = rt.request_restart()
    audit("Server-Neustart angefordert", f"Modus: {result.get('mode')}")
    return jsonify(result), (200 if result.get("ok") else 409)

# ---------------------------------------------------------------------------
# Settings hub (admins only): status overview, server/network config, restart
# ---------------------------------------------------------------------------

@app.route('/einstellungen')
@admin_required
def einstellungen():
    return render_template('einstellungen.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/einstellungen/status')
@admin_required
def einstellungen_status():
    return render_template('status.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/einstellungen/server')
@admin_required
def einstellungen_server():
    return render_template('server_einstellungen.html',
                           current_user=session.get('user'),
                           is_admin=user_is_admin())

@app.route('/api/server/status')
@admin_required
def api_server_status():
    """Console-like status snapshot for the status page."""
    import socket
    import server_runtime as rt
    st = rt.read_status_file()
    port = (st or {}).get('https_port', rt.https_port())
    host = (st or {}).get('host') or socket.gethostname()
    http_p = (st or {}).get('http_port', rt.http_port())
    ips = rt.local_ip_addresses()
    urls = [f"https://localhost:{port}"]
    urls += [f"https://{ip}:{port}" for ip in ips]
    if host:
        urls.append(f"https://{host}:{port}")

    ci = rt.cert_info()
    if 'fehler' in ci:
        cert = {"fehler": ci['fehler']}
    else:
        cert = {
            "subject": ci['subject'],
            "gueltig_fuer": ci['gueltig_fuer'],
            "gueltig_bis": ci['gueltig_bis'].strftime('%d.%m.%Y'),
            "tage_uebrig": ci['tage_uebrig'],
        }

    try:
        users = load_users()
    except Exception:
        users = {}
    admin_count = sum(1 for u in users.values()
                      if isinstance(u, dict) and u.get('is_admin'))
    try:
        with _data_lock:
            all_tickets = load_tickets()
        open_states = bucket_status('offen')
        tickets_open = sum(1 for t in all_tickets
                           if normalize_ticket(t).get('status') in open_states)
        tickets_total = len(all_tickets)
    except Exception:
        tickets_open = tickets_total = None
    audit_count = None
    try:
        with _audit_lock:
            if AUDIT_FILE.exists():
                audit_count = len(json.loads(AUDIT_FILE.read_text(encoding='utf-8')))
    except Exception:
        audit_count = None

    svc = rt.service_status()
    return jsonify({
        "version": APP_VERSION,
        "running": rt.https_is_up(port),
        "mode": (st or {}).get('mode'),
        "pid": (st or {}).get('pid'),
        "started": (st or {}).get('started'),
        "host": host,
        "https_port": port,
        "http_port": http_p,
        "ips": ips,
        "urls": urls,
        "service": {"installed": svc.get('installed'), "state": svc.get('state')},
        "cert": cert,
        "data_dir": str(rt.DATA_DIR),
        "users": len(users),
        "admins": admin_count,
        "tickets_open": tickets_open,
        "tickets_total": tickets_total,
        "audit": audit_count,
        "session_hours": rt.session_hours(),
        "restart_capability": rt.restart_capability(),
    })

# Keys editable from the web (SECRET_KEY has its own regenerate action).
_WEB_SETTINGS = ("HTTPS_PORT", "HTTP_PORT", "SESSION_HOURS",
                 "DATA_DIR", "SSL_CERT", "SSL_KEY")

@app.route('/api/server/config')
@admin_required
def api_server_config_get():
    import server_runtime as rt
    from admin_console import _env_value
    secret = _env_value("SECRET_KEY")
    settings = {k: (_env_value(k) or "") for k in _WEB_SETTINGS}
    effective = {
        "HTTPS_PORT": str(rt.https_port()),
        "HTTP_PORT": str(rt.http_port()) if rt.http_port() else "(aus)",
        "SESSION_HOURS": str(rt.session_hours()),
        "DATA_DIR": str(rt.DATA_DIR),
        "SSL_CERT": str(rt.cert_file()),
        "SSL_KEY": str(rt.key_file()),
    }
    cfg = rt.BASE_DIR / "config.ini"
    writable = os.access(cfg, os.W_OK) if cfg.exists() \
        else os.access(rt.BASE_DIR, os.W_OK)
    return jsonify({
        "settings": settings,
        "effective": effective,
        "secret_set": bool(secret),
        "secret_len": len(secret) if secret else 0,
        "config_file": str(cfg),
        "config_writable": writable,
        "restart_capability": rt.restart_capability(),
    })

@app.route('/api/server/config', methods=['POST'])
@admin_required
def api_server_config_set():
    from admin_console import validate_setting, _set_env_value
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400
    changes = {}
    for key in _WEB_SETTINGS:
        if key not in data:
            continue
        value = (data.get(key) or "").strip()
        err = validate_setting(key, value)
        if err:
            return jsonify({"error": f"{key}: {err}"}), 400
        changes[key] = value
    if not changes:
        return jsonify({"error": "Keine Änderungen übergeben."}), 400
    try:
        for key, value in changes.items():
            _set_env_value(key, value)
    except OSError as exc:
        app.logger.exception("config.ini schreiben fehlgeschlagen")
        return jsonify({"error": f"config.ini nicht schreibbar: {exc}"}), 500
    audit("Server-Einstellungen geändert",
          ", ".join(f"{k}={v or '(leer)'}" for k, v in changes.items()))
    return jsonify({"ok": True, "changed": list(changes),
                    "hint": "Gilt nach einem Neustart."})

@app.route('/api/server/secret', methods=['POST'])
@admin_required
def api_server_secret():
    import secrets
    from admin_console import _set_env_value
    try:
        _set_env_value("SECRET_KEY", secrets.token_hex(32))
    except OSError as exc:
        app.logger.exception("SECRET_KEY schreiben fehlgeschlagen")
        return jsonify({"error": f"config.ini nicht schreibbar: {exc}"}), 500
    audit("SECRET_KEY neu erzeugt",
          "Alle Benutzer werden nach dem Neustart abgemeldet.")
    return jsonify({"ok": True,
                    "hint": "Gilt nach Neustart und meldet alle Benutzer ab."})

@app.route('/api/server/restart', methods=['POST'])
@admin_required
def api_server_restart():
    import server_runtime as rt
    result = rt.request_restart()
    audit("Server-Neustart angefordert", f"Modus: {result.get('mode')}")
    return jsonify(result), (200 if result.get("ok") else 409)

@app.route('/api/tickets')
@login_required
def get_tickets():
    allowed = bucket_status(request.args.get('bucket', 'offen'))
    with _data_lock:  # do not read against a concurrent save_tickets() operation
        tickets = load_tickets()

    grouped = {}
    for ticket in tickets:
        normalize_ticket(ticket)
        if ticket['status'] not in allowed:
            continue
        date = ticket['datum'].split('T')[0]
        if date not in grouped:
            grouped[date] = []
        grouped[date].append(ticket)

    return jsonify(grouped)

@app.route('/api/tickets/summary')
@login_required
def get_summary():
    allowed = bucket_status(request.args.get('bucket', 'offen'))
    with _data_lock:  # do not read against a concurrent save_tickets() operation
        tickets = [t for t in load_tickets() if normalize_ticket(t)['status'] in allowed]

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
        summary['by_date'][date] = summary['by_date'].get(date, 0) + 1

    return jsonify(summary)

@app.route('/api/tickets', methods=['POST'])
@login_required
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Ungültiger JSON-Body"}), 400

    user = (data.get('user') or '').strip()
    message = (data.get('message') or '').strip()
    error = (data.get('fehler') or '').strip()
    ticket_type = (data.get('typ') or '').strip()
    assignee = (data.get('bearbeiter') or '').strip()

    if not user or not message:
        return jsonify({"error": "Felder 'user' und 'message' sind erforderlich"}), 400
    if (len(user) > MAX_USER_LEN or len(message) > MAX_MESSAGE_LEN
            or len(error) > MAX_USER_LEN):
        return jsonify({"error": "Eingabe zu lang"}), 400
    if ticket_type and ticket_type not in TYPES:
        return jsonify({"error": "Ungültige Art"}), 400
    if assignee and assignee not in ASSIGNEES:
        return jsonify({"error": "Unbekannter Bearbeiter"}), 400

    ticket = add_ticket(user, message, error=error or None, ticket_type=ticket_type or None,
                        assignee=assignee)
    return jsonify(ticket), 201

@app.route('/api/tickets/<ticket_id>', methods=['PATCH'])
@login_required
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

    detail_err = validate_detail_fields(data)
    if detail_err:
        return jsonify({"error": detail_err}), 400

    with _data_lock:
        tickets = load_tickets()
        ticket = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if ticket is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404

        normalize_ticket(ticket)
        changes = []
        for field in ('typ', 'status', 'prioritaet', 'bearbeiter'):
            if field in data and ticket.get(field) != data[field]:
                old = ticket.get(field) or "–"
                new = data[field] or "–"
                changes.append(f"{field}: {old} → {new}")
                ticket[field] = data[field]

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
            new_comments = reconcile_comments(ticket.get('kommentare') or [], data['kommentare'])
            if new_comments != (ticket.get('kommentare') or []):
                ticket['kommentare'] = new_comments
                changes.append(f"Kommentare aktualisiert ({len(new_comments)})")

        save_tickets(tickets)

    if changes:
        audit("Ticket geändert",
              f"{ticket_summary(ticket)}: {', '.join(changes)}", ticket_id)
    return jsonify(ticket)

@app.route('/api/tickets/<ticket_id>', methods=['DELETE'])
@login_required
def delete_ticket(ticket_id):
    with _data_lock:
        tickets = load_tickets()
        deleted = next((t for t in tickets if str(t['id']) == ticket_id), None)
        if deleted is None:
            return jsonify({"error": "Ticket nicht gefunden"}), 404
        tickets.remove(deleted)
        save_tickets(tickets)
    audit("Ticket gelöscht", ticket_summary(deleted), ticket_id)
    return '', 204

if __name__ == '__main__':
    if not REQUIRE_LOGIN:
        print("Hinweis: Dev-Modus ohne Login (nur lokal erreichbar)."
              " Für den Server-Betrieb: python server.py")
    # Deliberately only on 127.0.0.1 - the dev server is not reachable from the network
    app.run(debug=False, host='127.0.0.1', port=5000)
