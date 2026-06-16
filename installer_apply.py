"""Non-interactive setup for the Windows installer (Inno Setup).

Invoked by the installer after copying via bootstrap.cmd (which beforehand
creates the virtual environment and installs the dependencies). Performs the
complete initial setup non-interactively - the values come from the
installer's setup wizard via environment variables:

  STK_HTTPS_PORT     HTTPS port (default 8443)
  STK_DATA_DIR       data directory (empty = <app>\\data)
  STK_ADMIN_USER     username of the first administrator (empty = skip)
  STK_ADMIN_PW       password of the first administrator (>= 8 characters)
  STK_CERT_HOSTS     additional hostnames/IPs for the certificate (space-separated)
  STK_FRESH_INSTALL  "1" = fresh install: certificate, users and config.ini
                     (incl. SECRET_KEY) are discarded and recreated. Every
                     installation starts clean; tickets/log are kept.

Steps: config.ini + SECRET_KEY + port + DATA_DIR, TLS certificate, first admin.
With STK_FRESH_INSTALL=1 (set by the installer) the existing state is discarded;
without the variable (e.g. "repeat setup" / bootstrap.cmd directly) the run is a
harmless repair - existing data is preserved.
Exit code 0 = success.
"""
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

# Switch output to UTF-8 (bootstrap.cmd sets chcp 65001) - for umlauts.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

# Reuse the same building blocks as server.py / admin_console.py (DRY). The import
# needs the installed dependencies (python-dotenv, cryptography) - bootstrap.cmd
# creates those beforehand in the venv.
try:
    import server_runtime as rt
    from admin_console import _set_env_value, _env_value
except ImportError as exc:
    sys.exit(f"Abhaengigkeiten fehlen ({exc}). Wurde die venv korrekt angelegt?")

ENV_FILE = BASE_DIR / "config.ini"
ENV_EXAMPLE = BASE_DIR / "config.example.ini"
GENERATE_CERT = BASE_DIR / "generate_cert.py"
MANAGE_USERS = BASE_DIR / "manage_users.py"


def info(msg):
    print(f"  {msg}", flush=True)


def head(msg):
    print()
    print("-" * 62)
    print(f"  {msg}")
    print("-" * 62, flush=True)


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


def fresh_install():
    """True for a fresh install (installer sets STK_FRESH_INSTALL=1).
    Then certificate, users and config.ini (incl. SECRET_KEY) are discarded
    and recreated - tickets/log are preserved. Without the variable
    (direct bootstrap.cmd call = repair) nothing is deleted."""
    return env("STK_FRESH_INSTALL") == "1"


# ---------------------------------------------------------------------------
# Step 1 - Configuration
# ---------------------------------------------------------------------------

def step_config():
    head("1/3  Konfiguration (config.ini)")
    fresh = fresh_install()

    if fresh and ENV_FILE.exists():
        ENV_FILE.unlink()  # fresh install: discard old config.ini
        info("Vorhandene config.ini verworfen (Neuinstallation).")
    if not ENV_FILE.exists():
        if ENV_EXAMPLE.exists():
            shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
            info("config.ini aus der Vorlage angelegt.")
        else:
            ENV_FILE.write_text("", encoding="utf-8")
            info("Leere config.ini angelegt (keine Vorlage gefunden).")
    else:
        info("config.ini bereits vorhanden - bestehende Werte bleiben erhalten.")

    # SECRET_KEY: always regenerate on fresh install, otherwise keep existing.
    cur = _env_value("SECRET_KEY")
    if not fresh and cur and len(cur) >= 32:
        info("SECRET_KEY ist bereits gesetzt (bleibt unveraendert).")
    else:
        _set_env_value("SECRET_KEY", secrets.token_hex(32))
        info("Neuer SECRET_KEY erzeugt und gespeichert.")

    # HTTPS_PORT: only set when the wizard supplies a value - do NOT overwrite
    # an existing value with the default (repair run).
    port = env("STK_HTTPS_PORT")
    if port:
        if port.isdigit() and 1 <= int(port) <= 65535:
            _set_env_value("HTTPS_PORT", port)
            info(f"HTTPS_PORT = {port}")
        else:
            info(f"Ungueltiger Port '{port}' - bestehender Wert bleibt.")
    elif fresh and not _env_value("HTTPS_PORT"):
        _set_env_value("HTTPS_PORT", "8443")
        info("HTTPS_PORT = 8443 (Standard)")
    else:
        info(f"HTTPS_PORT bleibt {_env_value('HTTPS_PORT') or '8443 (Standard)'}.")

    # DATA_DIR: same logic - only set when supplied.
    data_dir = env("STK_DATA_DIR")
    if data_dir:
        try:
            Path(data_dir).mkdir(parents=True, exist_ok=True)
            _set_env_value("DATA_DIR", data_dir)
            info(f"DATA_DIR = {data_dir}  (Verzeichnis bereit).")
        except OSError as exc:
            info(f"Konnte DATA_DIR '{data_dir}' nicht anlegen ({exc}) - Standard bleibt.")

    # reload config.ini so the following steps see DATA_DIR/SECRET_KEY
    # (server_runtime binds the data paths at import time).
    from dotenv import load_dotenv
    load_dotenv(ENV_FILE, override=True)
    rt.DATA_DIR = Path(os.environ.get("DATA_DIR") or rt._default_data_dir())
    rt.USERS_FILE = rt.DATA_DIR / "users.json"
    rt.TICKETS_FILE = rt.DATA_DIR / "tickets.json"
    rt.AUDIT_FILE = rt.DATA_DIR / "audit.json"
    rt.STATUS_FILE = rt.DATA_DIR / "server-status.json"
    rt.LOG_FILE = rt.DATA_DIR / "server.log"


# ---------------------------------------------------------------------------
# Step 2 - TLS certificate
# ---------------------------------------------------------------------------

def step_cert():
    head("2/3  TLS-Zertifikat (HTTPS)")
    cf, kf = rt.cert_file(), rt.key_file()
    if fresh_install():
        # fresh install: discard the existing certificate incl. key/chain and the
        # certificate registry (org identity/history), then recreate.
        discarded = False
        for p in (cf, kf, rt.DEFAULT_CHAIN, rt.DATA_DIR / "cert_config.json"):
            try:
                if p and Path(p).exists():
                    Path(p).unlink()
                    discarded = True
            except OSError:
                pass
        if discarded:
            info("Vorhandenes Zertifikat verworfen (Neuinstallation).")
    elif cf.exists() and kf.exists():
        info("Es ist bereits ein Zertifikat vorhanden - wird beibehalten.")
        return

    hosts = env("STK_CERT_HOSTS")
    names = hosts.split() if hosts else [socket.gethostname()] + rt.local_ip_addresses()
    info(f"Erzeuge selbstsigniertes Zertifikat fuer: {', '.join(names) or 'localhost'}")
    args = [sys.executable, str(GENERATE_CERT)] + names
    try:
        # empty stdin: generate_cert.py only prompts when files already exist -
        # they are absent here (fresh install), so no prompt.
        rc = subprocess.run(args, cwd=str(BASE_DIR), stdin=subprocess.DEVNULL).returncode
    except OSError as exc:
        info(f"Fehler beim Aufruf von generate_cert.py: {exc}")
        return
    if rc != 0:
        info("generate_cert.py meldete einen Fehler (siehe oben).")


# ---------------------------------------------------------------------------
# Step 3 - First administrator
# ---------------------------------------------------------------------------

def step_admin():
    head("3/3  Erster Administrator")
    if fresh_install():
        # fresh install: reset users so the first admin is created freshly
        # (or the web setup takes over on first access).
        try:
            if rt.USERS_FILE.exists():
                rt.USERS_FILE.unlink()
                info("Vorhandene Benutzer verworfen (Neuinstallation).")
        except OSError as exc:
            info(f"Konnte Benutzer nicht zuruecksetzen ({exc}).")

    name = env("STK_ADMIN_USER")
    pw = os.environ.get("STK_ADMIN_PW") or ""

    if not name:
        info("Kein Admin-Benutzer angegeben - uebersprungen.")
        info("Den ersten Benutzer spaeter im Browser (Einrichtungsseite) anlegen.")
        return

    try:
        users = json.loads(rt.USERS_FILE.read_text(encoding="utf-8")) \
            if rt.USERS_FILE.exists() else {}
    except (OSError, ValueError):
        users = {}
    if users:
        info(f"Es sind bereits {len(users)} Benutzer vorhanden - Anlage uebersprungen.")
        return

    if len(pw) < 8:
        info("Passwort fehlt oder kuerzer als 8 Zeichen - Admin-Anlage uebersprungen.")
        return

    info(f"Lege Administrator '{name}' an ...")
    try:
        # manage_users.py reads the password from stdin on piped input (intended
        # exactly for scripts). Fresh process -> reads the just-written
        # config.ini and creates the account in the configured DATA_DIR.
        rc = subprocess.run(
            [sys.executable, str(MANAGE_USERS), "add", name, "--admin"],
            cwd=str(BASE_DIR), input=pw + "\n", text=True, encoding="utf-8").returncode
    except OSError as exc:
        info(f"Fehler beim Aufruf von manage_users.py: {exc}")
        return
    if rc != 0:
        info("manage_users.py meldete einen Fehler (siehe oben).")


# ---------------------------------------------------------------------------
# Flow
# ---------------------------------------------------------------------------

def main():
    print()
    print("=" * 62)
    print("  IT-Support-Tickets - automatische Einrichtung")
    print("=" * 62, flush=True)

    step_config()
    step_cert()
    step_admin()

    head("Pruefung der Startbereitschaft")
    problems = rt.startup_checks()
    if problems:
        info("Es fehlt noch etwas fuer den Server-Start:")
        for p in problems:
            for line in p.splitlines():
                info(line.strip())
    else:
        info("Alles bereit - der Server kann gestartet werden.")

    port = rt.https_port()
    host = socket.gethostname()
    print()
    info("Erreichbar nach dem Start:")
    info(f"  https://localhost:{port}")
    info(f"  https://{host}:{port}")
    for ip in rt.local_ip_addresses():
        info(f"  https://{ip}:{port}")
    print(flush=True)


if __name__ == "__main__":
    main()
