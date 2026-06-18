"""Non-interactive setup for the Windows installer (Inno Setup).

Invoked by the installer after copying via bootstrap.cmd (which beforehand
creates the virtual environment and installs the dependencies). Performs the
complete initial setup non-interactively - the values come from the
installer's setup wizard via environment variables:

  STK_PORT           HTTP port (default 8000; Azure App Service injects PORT)
  STK_DATA_DIR       data directory (empty = <app>\\data)
  STK_ADMIN_USER     username of the first administrator (empty = skip)
  STK_ADMIN_PW       password of the first administrator (>= 8 characters)
  STK_FRESH_INSTALL  "1" = fresh install: users and config.ini (incl.
                     SECRET_KEY) are discarded and recreated. Every
                     installation starts clean; tickets/log are kept.

Steps: config.ini + SECRET_KEY + port + DATA_DIR, first admin. TLS is no longer
handled here - HTTPS is terminated by Azure App Service.
With STK_FRESH_INSTALL=1 (set by the installer) the existing state is discarded;
without the variable (e.g. "repeat setup" / bootstrap.cmd directly) the run is a
harmless repair - existing data is preserved.
Exit code 0 = success.
"""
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
    from io_utils import read_json
except ImportError as exc:
    sys.exit(f"Abhaengigkeiten fehlen ({exc}). Wurde die venv korrekt angelegt?")

ENV_FILE = BASE_DIR / "config.ini"
ENV_EXAMPLE = BASE_DIR / "config.example.ini"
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
    Then users and config.ini (incl. SECRET_KEY) are discarded and recreated -
    tickets/log are preserved. Without the variable (direct bootstrap.cmd call =
    repair) nothing is deleted."""
    return env("STK_FRESH_INSTALL") == "1"


# ---------------------------------------------------------------------------
# Step 1 - Configuration
# ---------------------------------------------------------------------------

def step_config():
    head("1/2  Konfiguration (config.ini)")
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

    # PORT: only set when the wizard supplies a value - do NOT overwrite
    # an existing value with the default (repair run).
    port = env("STK_PORT")
    if port:
        if port.isdigit() and 1 <= int(port) <= 65535:
            _set_env_value("PORT", port)
            info(f"PORT = {port}")
        else:
            info(f"Ungueltiger Port '{port}' - bestehender Wert bleibt.")
    elif fresh and not _env_value("PORT"):
        _set_env_value("PORT", "8000")
        info("PORT = 8000 (Standard)")
    else:
        info(f"PORT bleibt {_env_value('PORT') or '8000 (Standard)'}.")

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
    rt.rebind_paths()  # re-derive DATA_DIR + all data-file paths from the env


# ---------------------------------------------------------------------------
# Step 2 - First administrator
# ---------------------------------------------------------------------------

def step_admin():
    head("2/2  Erster Administrator")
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

    users = read_json(rt.USERS_FILE, default={})
    if not isinstance(users, dict):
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

    port = rt.port()
    host = socket.gethostname()
    print()
    info("Erreichbar nach dem Start (lokal/HTTP; oeffentliches HTTPS via Azure):")
    info(f"  http://localhost:{port}")
    info(f"  http://{host}:{port}")
    for ip in rt.local_ip_addresses():
        info(f"  http://{ip}:{port}")
    print(flush=True)


if __name__ == "__main__":
    main()
