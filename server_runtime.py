"""Shared building blocks for server operation, status and diagnostics.

Used from three places so the logic exists only ONCE:
  - server.py        : interactive start (server + admin console in the foreground)
  - win_service.py  : real Windows service (pywin32) in the background
  - admin_console.py: management console (status, users, settings, service)

This holds: configuration from config.ini, server setup (cheroot + TLS),
status/log file, certificate and network info, and the startup checks.
"""
import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dotenv import load_dotenv

from io_utils import atomic_write_json

BASE_DIR = Path(__file__).parent
# load config.ini – already-set environment variables keep precedence (override=False),
# so that server.py/win_service.py can force the server mode.
load_dotenv(BASE_DIR / "config.ini")

# Name/display name of the Windows service (see win_service.py)
SERVICE_NAME = "SupportTickets"
SERVICE_DISPLAY = "IT-Support-Tickets Dashboard"

# Application version (single source of truth: version.py). Exposed here so the
# admin console / service can show it without importing the Flask app.
try:
    from version import __version__ as APP_VERSION
except Exception:  # version.py missing -> non-fatal fallback
    APP_VERSION = "0.0.0"

# Data directory (like dev.py): tickets, users, audit log – and additionally
# the server's status and log file. Set on import; changing DATA_DIR requires
# a restart.
def _default_data_dir():
    """Default data directory when DATA_DIR is not set.
    On Windows use ProgramData – the installation directory
    (e.g. C:\\Program Files (x86)\\...) is read-only for normal users,
    and a BASE_DIR\\data there fails with PermissionError."""
    if os.name == "nt":
        base = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        return Path(base) / "IT-Support-Tickets"
    return BASE_DIR / "data"


def resolve_data_dir():
    """The single source of truth for the data directory: DATA_DIR from the
    environment, else the platform default. Read fresh so a config.ini reload
    (server.py restart / installer) is honoured. dev.py and manage_users.py
    import this instead of recomputing the default themselves."""
    return Path(os.environ.get("DATA_DIR") or _default_data_dir())


def rebind_paths():
    """(Re)derive DATA_DIR and all data-file paths from the current environment.
    Call after a config.ini reload changed DATA_DIR at runtime (e.g. the
    installer's non-interactive setup) instead of re-assigning each path by hand."""
    global DATA_DIR, USERS_FILE, TICKETS_FILE, AUDIT_FILE, STATUS_FILE, LOG_FILE
    DATA_DIR = resolve_data_dir()
    USERS_FILE = DATA_DIR / "users.json"
    TICKETS_FILE = DATA_DIR / "tickets.json"
    AUDIT_FILE = DATA_DIR / "audit.json"
    STATUS_FILE = DATA_DIR / "server-status.json"
    LOG_FILE = DATA_DIR / "server.log"
    return DATA_DIR


# Bound on import; rebind_paths() refreshes them after a config.ini reload.
DATA_DIR = USERS_FILE = TICKETS_FILE = AUDIT_FILE = STATUS_FILE = LOG_FILE = None
rebind_paths()

DEFAULT_CERT = BASE_DIR / "certs" / "cert.pem"
DEFAULT_KEY = BASE_DIR / "certs" / "key.pem"


# ---------------------------------------------------------------------------
# Configuration (read live from the environment – mirrors the current config.ini)
# ---------------------------------------------------------------------------

def https_port():
    return int(os.environ.get("HTTPS_PORT", "8443"))


def http_port():
    """Optional HTTP port for redirecting to HTTPS (None = off)."""
    val = os.environ.get("HTTP_PORT")
    return int(val) if val else None


def cert_file():
    return Path(os.environ.get("SSL_CERT") or DEFAULT_CERT)


def key_file():
    return Path(os.environ.get("SSL_KEY") or DEFAULT_KEY)


def session_hours():
    return int(os.environ.get("SESSION_HOURS", "12"))


def force_server_env():
    """Force server mode – must happen BEFORE importing app.
    Set both hard (not setdefault), otherwise a config.ini entry
    SESSION_COOKIE_SECURE=false could disable the Secure flag in HTTPS operation."""
    os.environ["REQUIRE_LOGIN"] = "true"
    os.environ["SESSION_COOKIE_SECURE"] = "true"


def get_app():
    """Imports the Flask app – only call AFTER force_server_env()."""
    from dev import app
    return app


# ---------------------------------------------------------------------------
# Startup checks (understandable error messages instead of cryptic crashes)
# ---------------------------------------------------------------------------

def startup_checks():
    """Returns a list of problems (empty = everything ready)."""
    problems = []
    if not os.environ.get("SECRET_KEY"):
        problems.append(
            "SECRET_KEY fehlt. In config.ini eintragen – erzeugen mit:\n"
            "      python -c \"import secrets; print(secrets.token_hex(32))\"")
    if not (cert_file().exists() and key_file().exists()):
        problems.append(
            f"TLS-Zertifikat fehlt ({cert_file()}).\n"
            "      Erzeugen mit: python generate_cert.py <servername-oder-ip>\n"
            "      oder im Web-Adminbereich → „Zertifikat“ importieren.")
    else:
        # Present? Then check whether cert+key are readable, matching and not
        # expired – otherwise cheroot would crash cryptically on bind.
        try:
            import cert_manager
            error = cert_manager.check_active_loadable()
        except Exception as exc:  # cert_manager/cryptography import problems
            error = f"Zertifikat konnte nicht geprüft werden: {exc}"
        if error:
            problems.append(
                f"TLS-Zertifikat unbrauchbar: {error}\n"
                "      Neues Zertifikat importieren/erzeugen "
                "(Web-Adminbereich → „Zertifikat“ oder generate_cert.py).")
    try:
        users = json.loads(USERS_FILE.read_text(encoding="utf-8")) \
            if USERS_FILE.exists() else {}
    except (OSError, ValueError):
        users = {}
    if not users:
        problems.append(
            "Keine Benutzer angelegt.\n"
            "      Anlegen mit: python manage_users.py add <name>")
    return problems


# ---------------------------------------------------------------------------
# Build the server (cheroot WSGI + TLS) and the HTTP->HTTPS redirect
# ---------------------------------------------------------------------------

def build_https_server(app):
    """Creates the TLS WSGI server. server.start() blocks until server.stop()."""
    from cheroot import wsgi
    from cheroot.ssl.builtin import BuiltinSSLAdapter

    server = wsgi.Server(("0.0.0.0", https_port()), app)
    server.ssl_adapter = BuiltinSSLAdapter(
        str(cert_file()), str(key_file()))
    return server


def start_http_redirect(hp, sp):
    """Small HTTP server (daemon thread) that only redirects to HTTPS."""
    from cheroot import wsgi

    def redirect_app(environ, start_response):
        host = (environ.get("HTTP_HOST", "") or
                environ.get("SERVER_NAME", "")).split(":")[0]
        target = f"https://{host}:{sp}{environ.get('PATH_INFO', '/')}"
        query = environ.get("QUERY_STRING")
        if query:  # keep deep links intact across the 301
            target += "?" + query
        start_response("301 Moved Permanently",
                       [("Location", target), ("Content-Length", "0")])
        return [b""]

    server = wsgi.Server(("0.0.0.0", int(hp)), redirect_app)
    threading.Thread(target=server.start, daemon=True).start()
    return server


# ---------------------------------------------------------------------------
# Network and certificate info (for the status display)
# ---------------------------------------------------------------------------

def local_ip_addresses():
    """IPv4 addresses on which the server is reachable in the network."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    # Determine the outgoing address (sends no packets, only a routing choice)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    ips.discard("127.0.0.1")
    return sorted(ips)


def cert_info(path=None):
    """Reads subject, SANs and validity from the certificate. Delegates the
    x509 field extraction (SANs + validity, incl. the not_valid_*_utc fallback)
    to cert_manager so that crypto parsing lives in exactly one place.
    Returns a dict or {'fehler': ...} on problems."""
    path = Path(path) if path else cert_file()
    if not path.exists():
        return {"fehler": f"Zertifikat nicht gefunden: {path}"}
    try:
        import cert_manager
        cert = cert_manager.load_cert(path.read_bytes())
    except Exception as exc:  # not readable / cryptography import problems
        return {"fehler": f"Zertifikat nicht lesbar: {exc}"}
    val = cert_manager.cert_validity(cert)
    return {
        "subject": cert.subject.rfc4514_string(),
        "gueltig_fuer": cert_manager.cert_sans(cert),
        "gueltig_ab": val["not_before"],
        "gueltig_bis": val["not_after"],
        "tage_uebrig": val["days_left"],
        "datei": str(path),
    }


# ---------------------------------------------------------------------------
# Status file (written by the running server, read by the console)
# ---------------------------------------------------------------------------

def write_status_file(mode):
    """Writes server-status.json with PID, ports, host and start time."""
    info = {
        "pid": os.getpid(),
        "mode": mode,                       # 'service' or 'interactive'
        "host": socket.gethostname(),
        "https_port": https_port(),
        "http_port": http_port(),
        "cert": str(cert_file()),
        "data_dir": str(DATA_DIR),
        "started": datetime.now().isoformat(),
    }
    # Reuse the shared atomic writer (temp + fsync + os.replace with the Windows
    # retry) instead of a second hand-rolled copy of that pattern.
    atomic_write_json(STATUS_FILE, info)


def read_status_file():
    """Content of the status file or None if none is running / unreadable."""
    try:
        return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def clear_status_file():
    try:
        STATUS_FILE.unlink()
    except OSError:
        pass


def port_is_open(port, host="127.0.0.1", timeout=0.5):
    """True if someone is listening on host:port (simple TCP check)."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def bind_port_available(port, host="0.0.0.0"):
    """True if host:port is currently bindable (no other server occupies it).
    Checks via a short-lived bind – exactly what cheroot does on server start, and
    thus detects the conflict BEFOREHAND instead of via a WinError 10048 in the thread.
    Deliberately WITHOUT SO_REUSEADDR, so a foreign listener stands out as a conflict."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, int(port)))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _service_pid():
    """PID of the Windows service (or None), via 'sc queryex'."""
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(
            ["sc", "queryex", SERVICE_NAME],
            capture_output=True, text=True, timeout=10)
    except (FileNotFoundError, subprocess.SubprocessError):
        return None
    for line in (out.stdout or "").splitlines():
        if "PID" in line.upper() and ":" in line:
            digits = "".join(ch for ch in line.split(":", 1)[1] if ch.isdigit())
            if digits:
                pid = int(digits)
                return pid or None  # PID 0 = service is not running
    return None


def port_owner(port):
    """Determines which process is listening on 'port' (Windows only).
    Returns a dict {'pid', 'name', 'service'} or None if unknown.
    'service' is the service name if the listener is our own service."""
    if os.name != "nt":
        return None
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-NetTCPConnection -LocalPort {0} -State Listen "
             "-ErrorAction SilentlyContinue | "
             "Select-Object -First 1).OwningProcess".format(int(port))],
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    pid_str = (out.stdout or "").strip()
    if not pid_str.isdigit():
        return None
    pid = int(pid_str)
    name = None
    try:
        p = subprocess.run(
            ["tasklist", "/FI", "PID eq {0}".format(pid), "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10)
        line = (p.stdout or "").strip()
        if line.startswith('"'):
            name = line.split('","', 1)[0].strip('"')
    except (OSError, subprocess.SubprocessError):
        pass
    service = SERVICE_NAME if pid == _service_pid() else None
    return {"pid": pid, "name": name, "service": service}


def https_is_up(port, host="127.0.0.1", timeout=0.8):
    """Liveness check of the HTTPS server via a full TLS handshake.
    The certificate is NOT verified here (self-signed) – it is only about
    whether our server responds. A clean handshake avoids the
    'TLS handshake' warnings that a bare TCP connect produces in the log."""
    import ssl
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host):
                return True
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Logging (file) – for service and interactive operation
# ---------------------------------------------------------------------------

_logging_configured = False


def _logging_warning(msg):
    """Emit a warning without relying on a real stderr
    (in service operation sys.stderr can be None or already redirected)."""
    stream = sys.__stderr__ or sys.stderr
    try:
        if stream is not None:
            print(msg, file=stream)
    except (OSError, ValueError):
        pass


def _log_file_candidates():
    """Prefers the log file in DATA_DIR; falls back to a user-owned directory
    when write permissions are missing. This typically happens when the
    Windows service created the file as SYSTEM and an interactively started
    server (normal user) only has read access to it."""
    candidates = [LOG_FILE]
    if os.name == "nt":
        local_dir = os.environ.get("LOCALAPPDATA")
        if local_dir:
            candidates.append(Path(local_dir) / "IT-Support-Tickets" / "server.log")
    return candidates


def configure_file_logging():
    """Attaches a rotating file handler to the root logging.
    Leaves stdout/stderr untouched (important in interactive console operation).

    If opening the log file fails (e.g. because the service created it as SYSTEM
    and the interactive user only has read access), that must NOT prevent the
    server start: it falls back to a user-writable log file, otherwise it only
    warns and continues without a file log."""
    global _logging_configured, LOG_FILE
    if _logging_configured:
        return
    handler = None
    for target in _log_file_candidates():
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                target, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
            LOG_FILE = target  # remember the log file actually used (for 'protokoll')
            break
        except OSError as exc:
            _logging_warning(f"[Warnung] Logdatei {target} nicht beschreibbar ({exc}).")
    if handler is None:
        _logging_warning(
            "[Warnung] Keine Logdatei beschreibbar – der Server läuft weiter, "
            "protokolliert aber nicht in eine Datei. Läuft evtl. schon der "
            "Dienst 'SupportTickets'? Dann diese Konsole mit '--console' starten.")
        _logging_configured = True
        return
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    logging.getLogger("cheroot").setLevel(logging.INFO)
    _logging_configured = True


class _StreamToLogger:
    """Redirects sys.stdout/sys.stderr line by line into the logging – so that in
    the service (no real terminal) print()/tracebacks also land in the log file.

    Re-entrancy guarded: if a log write fails, logging's own error handling
    (Handler.handleError) writes the traceback to sys.stderr – which is THIS
    object. Without the guard that call would route back into logging, fail
    again, and recurse until RecursionError. While a log call is in progress the
    guard sends further writes straight to the real stderr instead."""

    _reentry = threading.local()

    def __init__(self, level):
        self.level = level
        self._buf = ""

    def write(self, msg):
        if getattr(self._reentry, "active", False):
            real = sys.__stderr__
            if real is not None:
                try:
                    real.write(msg)
                except (OSError, ValueError):
                    pass
            return
        self._reentry.active = True
        try:
            self._buf += msg
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                if line.strip():
                    logging.getLogger("server").log(self.level, line)
        finally:
            self._reentry.active = False

    def flush(self):
        if getattr(self._reentry, "active", False):
            return
        self._reentry.active = True
        try:
            if self._buf.strip():
                logging.getLogger("server").log(self.level, self._buf)
            self._buf = ""
        finally:
            self._reentry.active = False


def redirect_streams_to_log():
    """Redirect stdout/stderr into the log file (only in background/service operation)."""
    configure_file_logging()
    # A failing log write must NOT make logging print to stderr (now a
    # _StreamToLogger) – that would feed the error back into logging.
    logging.raiseExceptions = False
    sys.stdout = _StreamToLogger(logging.INFO)
    sys.stderr = _StreamToLogger(logging.ERROR)


def tail_log(n=40):
    """Last n lines of the log file (list). Empty if no log file exists."""
    if not LOG_FILE.exists():
        return []
    try:
        lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return lines[-n:]


# ---------------------------------------------------------------------------
# Windows service: interpreter suitability and status query via sc.exe
# ---------------------------------------------------------------------------

def is_store_python():
    """True if the running interpreter comes from the Microsoft Store.

    Such Pythons live under ...\\WindowsApps\\ or ...\\Packages\\
    PythonSoftwareFoundation.Python... – an area protected by TrustedInstaller
    that even administrators may not write to. pywin32 cannot place the required
    pythonservice.exe there; the service installation fails with
    'MoveFileEx: Zugriff verweigert'. A venv from a Store Python inherits this,
    because sys.base_prefix still points there."""
    markers = ("windowsapps", "packages\\pythonsoftwarefoundation.python")
    paths = (sys.base_prefix, sys.prefix, sys.executable)
    return any(m in str(p).lower() for p in paths for m in markers)


def is_admin():
    """True if the current process runs with Windows administrator rights.
    Shared by the admin console and the Windows-service installer (one copy)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def service_status():
    """State of the Windows service:
      {'installed': True/False/None, 'state': 'RUNNING'|'STOPPED'|...}"""
    try:
        out = subprocess.run(
            ["sc", "query", SERVICE_NAME],
            capture_output=True, text=True, timeout=10)
    except (FileNotFoundError, subprocess.SubprocessError):
        return {"installed": None, "state": "sc.exe nicht verfügbar"}

    text = (out.stdout or "") + (out.stderr or "")
    if "1060" in text:  # ERROR 1060: service does not exist
        return {"installed": False, "state": "nicht installiert"}
    for state in ("RUNNING", "STOPPED", "START_PENDING",
                    "STOP_PENDING", "PAUSED"):
        if state in text:
            return {"installed": True, "state": state}
    return {"installed": True, "state": "unbekannt"}


# ---------------------------------------------------------------------------
# Trigger a restart (so a newly imported certificate becomes active)
# ---------------------------------------------------------------------------
# cheroot loads the certificate only on server start (BuiltinSSLAdapter). A
# hot swap at runtime is not supported/race-prone – therefore a clean restart
# is triggered instead. In interactive mode server.py registers
# InProcessServer.restart as the callback for this.

_reload_callback = None


def set_reload_callback(fn):
    """Registers the restart function of the interactive server (server.py)."""
    global _reload_callback
    _reload_callback = fn


def restart_capability():
    """Available restart mechanism: 'interactive' | 'service' | 'manual'."""
    if _reload_callback is not None:
        return "interactive"
    svc = service_status()
    if svc.get("installed") and svc.get("state") == "RUNNING":
        return "service"
    return "manual"


def _restart_service_detached():
    """Detached process that restarts the service after a short delay.
    Detached, because 'sc stop' terminates its own (service) process."""
    if os.name != "nt":
        return False
    cmd = ("ping 127.0.0.1 -n 3 >NUL & "
           f"sc stop {SERVICE_NAME} >NUL & "
           "ping 127.0.0.1 -n 5 >NUL & "
           f"sc start {SERVICE_NAME} >NUL")
    try:
        subprocess.Popen(
            ["cmd", "/c", cmd], creationflags=0x00000008,  # DETACHED_PROCESS
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, close_fds=True)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def request_restart():
    """Triggers a server restart if possible. Returns a dict.
    The caller (web route) should send the HTTP response BEFORE the restart
    takes effect (in the interactive/service case this happens delayed in the background)."""
    cap = restart_capability()
    if cap == "interactive":
        def _do():
            time.sleep(0.6)
            try:
                _reload_callback()
            except Exception:
                logging.getLogger("server").exception("Neustart fehlgeschlagen")
        threading.Thread(target=_do, daemon=True).start()
        return {"ok": True, "mode": "interactive",
                "message": "Server startet neu – Seite in einigen Sekunden neu laden."}
    if cap == "service":
        if _restart_service_detached():
            return {"ok": True, "mode": "service",
                    "message": "Dienst wird neu gestartet – Seite in ~10 Sekunden neu laden."}
        return {"ok": False, "mode": "service",
                "message": "Automatischer Neustart fehlgeschlagen. Bitte in der "
                           "Konsole 'service restart' ausführen."}
    return {"ok": False, "mode": "manual",
            "message": "Das Zertifikat ist gespeichert. Bitte den Server neu "
                       "starten (Konsole: 'restart' bzw. 'service restart')."}
