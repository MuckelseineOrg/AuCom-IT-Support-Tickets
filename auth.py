"""Identity and roles behind Easy Auth, the access decorators and the
action log (which records who did what).
"""
from collections import Counter
from flask import jsonify, redirect, request, url_for
from functools import wraps
import base64
import json
import os
import re
import threading

import db
import core
from core import app, utc_stamp


# Fallback assignee names for local/dev where the role lists are empty; in
# production ASSIGNEES is derived from TEAM_USERS + ADMIN_USERS (see below).
_ASSIGNEE_FALLBACK = ["Alex", "Jonathan", "Moritz", "Tobias"]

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
# Personalabteilung (HR): offboarding cases and the offboarding template.
HR_USERS = _parse_userlist(os.environ.get("HR_USERS"))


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


def assignee_name():
    """The signed-in user under the name the assignee list knows
    ('Moritz Fleuter'). Every page hands this name to its scripts, so the
    ticket pop-up can assign the ticket to the user from any page. Found by
    UPN, so two accounts with the same name each get their own entry."""
    upn = (current_user() or '').casefold()
    for name in ASSIGNEES:
        known = ASSIGNEE_UPN_BY_NAME.get(name.casefold())
        if known and known.casefold() == upn:
            return name
    return _upn_titlecase(current_user() or '')


def _derive_assignees(role_upns, fallback):
    """Assignee display names + a {casefolded name: UPN} map from the role UPN
    set. Names are the heuristic full names of the UPNs, sorted. Two UPNs
    that give the same name ('max.muster@aucom.com', '...@aucom.de') get
    their UPN appended, so every name stands for one account. When the role
    set is empty (local/dev, tests) the fixed fallback list is used and the
    map stays empty."""
    pairs = [(_upn_titlecase(u), u) for u in role_upns]
    taken = Counter(name.casefold() for name, _ in pairs)
    pairs = sorted((f"{name} ({upn})" if taken[name.casefold()] > 1 else name, upn)
                   for name, upn in pairs)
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
    if not core.REQUIRE_LOGIN:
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
    if not core.REQUIRE_LOGIN:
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


def _has_role(*role_lists):
    """True if the signed-in user is in one of the role lists. In dev mode
    (REQUIRE_LOGIN off, only reachable locally) full permission applies."""
    if not core.REQUIRE_LOGIN:
        return True
    name = principal_name()
    return name is not None and any(name.casefold() in users
                                    for users in role_lists)


def user_is_admin():
    return _has_role(ADMIN_USERS)


def user_in_team():
    """Support-team member (TEAM_USERS) or admin - may use the dashboard."""
    return _has_role(TEAM_USERS, ADMIN_USERS)


def user_is_department_head():
    """Abteilungsleiter (DEPARTMENT_HEAD_USERS): darf Onboarding einreichen."""
    return _has_role(DEPARTMENT_HEAD_USERS)


def user_is_hr():
    """Personalabteilung (HR_USERS): offboarding cases and template."""
    return _has_role(HR_USERS)


def user_can_onboard():
    """Onboarding einreichen dürfen Abteilungsleiter, Team und Admin."""
    return user_in_team() or user_is_department_head()


@app.context_processor
def _inject_nav():
    """Roles and name for the left sidebar of the page frame
    (templates/seite.html): it only links pages the user may open."""
    return {"nav": {"team": user_in_team(), "hr": user_is_hr(),
                    "admin": user_is_admin(), "name": assignee_name()}}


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
    return 'lokal' if not core.REQUIRE_LOGIN else None

def _auth_response():
    """None if access is allowed - otherwise the rejecting response. Behind
    Easy Auth every request carries an identity; a missing header means the
    app is NOT behind Easy Auth (misconfiguration) and is rejected fail-closed.
    Tenant users outside the team lists may only report tickets."""
    if not core.REQUIRE_LOGIN:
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

def login_required(view):
    """For what every signed-in tenant user may use without a role (report
    form, own tickets). Pages redirect to the landing page, API calls get a
    401. In dev mode there is no identity and everyone passes."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if core.REQUIRE_LOGIN and principal_name() is None:
            if request.path.startswith('/api/'):
                return jsonify({"error": "Nicht angemeldet"}), 401
            return redirect(url_for('landing'))
        return view(*args, **kwargs)
    return wrapped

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

def hr_or(decorator):
    """Opens a view to the Personalabteilung (HR_USERS) as well: HR passes,
    everyone else goes through the given decorator (team_required or
    admin_required). Roles add up - an account may be in several lists."""
    def decorate(view):
        guarded = decorator(view)
        @wraps(view)
        def wrapped(*args, **kwargs):
            return (view if user_is_hr() else guarded)(*args, **kwargs)
        return wrapped
    return decorate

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
        "zeit": utc_stamp(),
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
