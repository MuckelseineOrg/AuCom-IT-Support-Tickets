"""Start and shared ground: configuration checks, the Flask app, the
CSRF guard and the lock that serializes changes to the data.
"""
from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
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

# Where no viewer is involved (daily job, backup names, notes) the calendar
# day is the German one. Fixed in code, independent of the server's TZ.
BERLIN = ZoneInfo("Europe/Berlin")


def utc_stamp():
    """Timestamp for storage: UTC with offset ('...+00:00'). The browser turns
    it into the viewer's local time."""
    return datetime.now(timezone.utc).isoformat()


def berlin_now():
    return datetime.now(BERLIN)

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
