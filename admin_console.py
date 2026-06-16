"""Admin console for the ticket dashboard.

An interactive command line that lets you monitor and manage the server
(running in the background) without interrupting it:

  status              Server status: IP/port, certificate, counters, service state
  users               list users
  user add|password|admin|remove ...    user management (takes effect immediately)
  settings            show settings from config.ini
  set KEY VALUE       change a setting (applies after restart)
  gensecret           generate a new SECRET_KEY
  cert [renew ...]    show / re-create certificate
  log [N]             last N lines of the server log
  service ...         Windows service: status/install/remove/start/stop/restart
  start|stop|restart  control the service (short form), or restart the in-process server
  help [command]      help
  exit                leave the console

Usage:
  python admin_console.py        console for the running background service
  (also used internally by server.py when the server runs in this window)

User changes are picked up by the running server immediately (it reads
users.json fresh on every request as soon as the file changes).
Settings from config.ini (port, certificate, SECRET_KEY, DATA_DIR ...) are read by
the server only at startup -- they take effect only after a service restart.
"""
import cmd
import ctypes
import getpass
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from dotenv import dotenv_values

import server_runtime as rt

ENV_FILE = rt.BASE_DIR / "config.ini"
WIN_SERVICE = rt.BASE_DIR / "win_service.py"
GENERATE_CERT = rt.BASE_DIR / "generate_cert.py"

# Settings that may be changed via "set". They all take effect only after a
# restart (the server reads them at startup), hence "neustart": True.
SETTINGS = {
    "HTTPS_PORT":   "HTTPS-Port des Servers",
    "HTTP_PORT":    "HTTP-Port für Umleitung auf HTTPS (leer = aus)",
    "SESSION_HOURS": "Gültigkeitsdauer einer Anmeldung (Stunden)",
    "DATA_DIR":     "Datenverzeichnis (Tickets, Benutzer, Protokoll, Log)",
    "SSL_CERT":     "Pfad zur Zertifikatsdatei",
    "SSL_KEY":      "Pfad zur privaten Schlüsseldatei",
    "SSL_CHAIN":    "Pfad zur CA-Zwischenkette (optional)",
    "SECRET_KEY":   "Signaturschlüssel der Login-Sessions",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _read_password(prompt):
    """Prompt for a password; on piped input (script/test) read one line."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _count_json_list(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return len(data) if isinstance(data, list) else 0
    except (OSError, ValueError):
        return 0


def _env_value(key):
    """Configured value from the config.ini file (None if not set)."""
    if not ENV_FILE.exists():
        return None
    return dotenv_values(ENV_FILE).get(key)


def _set_env_value(key, value):
    """Writes KEY=value to config.ini: replaces an active line, otherwise
    reactivates a commented-out template, otherwise appends at the end. Comments
    and the order of the remaining lines are preserved."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    new_secret = f"{key}={value}"
    aktiv_idx = kommentar_idx = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(f"{key}=") and aktiv_idx is None:
            aktiv_idx = i
        elif s.startswith(f"#") and s.lstrip("#").strip().startswith(f"{key}=") \
                and kommentar_idx is None:
            kommentar_idx = i
    if aktiv_idx is not None:
        lines[aktiv_idx] = new_secret
    elif kommentar_idx is not None:
        lines[kommentar_idx] = new_secret
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(new_secret)
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_elevated_steps(title, steps):
    """Runs a sequence of commands in an ELEVATED cmd window
    (UAC prompt). Writes a small .bat into the temp folder for this.
    Returns True if the window could be started."""
    bat = Path(tempfile.gettempdir()) / "supporttickets_dienst.bat"
    lines = ["@echo off", "chcp 65001>nul", f"title {title}",
              f"echo === {title} ===", "echo."]
    for s in steps:
        lines.append(f'echo ^> {s}')
        lines.append(s)
        lines.append("echo.")
    lines += ["echo.", "echo Fertig. Fenster kann geschlossen werden.",
               "pause"]
    bat.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "cmd.exe", f'/c "{bat}"', str(rt.BASE_DIR), 1)
    except Exception as exc:
        print(f"  Konnte das Administrator-Fenster nicht öffnen: {exc}")
        return False
    if rc <= 32:
        print("  UAC-Abfrage abgebrochen oder fehlgeschlagen.")
        return False
    print("  Ein Administrator-Fenster wurde geöffnet – dort den Verlauf prüfen.")
    return True


def _svc_cmd(*args):
    """cmd command line for win_service.py with correctly quoted paths."""
    return f'"{sys.executable}" "{WIN_SERVICE}" ' + " ".join(args)


# ---------------------------------------------------------------------------
# The console
# ---------------------------------------------------------------------------

class AdminConsole(cmd.Cmd):
    prompt = "tickets> "

    def __init__(self, controller=None):
        """controller: optional in-process server (interactive server.py mode).
        If it is None, the console manages the Windows service."""
        super().__init__()
        self.controller = controller
        self.actor = f"Konsole ({getpass.getuser()})"
        self._app_mod = None

    # -- import the App (for user management) only when needed --------------
    def _app(self):
        if self._app_mod is None:
            if "dev" not in sys.modules:
                # the console serves no requests -> turn off login requirement so
                # the import succeeds even without a SECRET_KEY.
                os.environ["REQUIRE_LOGIN"] = "false"
            import dev
            self._app_mod = dev
        return self._app_mod

    # -- cmd base behavior ---------------------------------------------------
    @property
    def intro(self):
        st = rt.read_status_file()
        running = st and rt.https_is_up(st.get("https_port", rt.https_port()))
        if running:
            state = (f"Server läuft ({st.get('mode', '?')}) auf Port "
                       f"{st.get('https_port')} – PID {st.get('pid')}")
        elif self.controller:
            state = "Server startet in diesem Fenster …"
        else:
            svc = rt.service_status()
            state = f"Kein laufender Server erkannt (Dienst: {svc['state']})."
        return ("\nIT-Support-Tickets – Admin-Konsole\n"
                f"  {state}\n"
                "  'help' zeigt alle Befehle, 'status' den Überblick.\n")

    def emptyline(self):
        pass  # an empty input does NOT repeat the last command

    def default(self, line):
        print(f"Unbekannter Befehl: {line.split()[0]!r}. 'help' zeigt alle Befehle.")

    def do_exit(self, arg):
        """exit / quit – Konsole verlassen.
        Im interaktiven server.py-Modus wird dabei auch der Server beendet
        (der Windows-Dienst läuft davon unabhängig weiter)."""
        if self.controller:
            print("Server in diesem Fenster wird beendet …")
        return True

    do_quit = do_exit

    def do_EOF(self, arg):
        print()
        return self.do_exit(arg)

    # -- status --------------------------------------------------------------
    def do_status(self, arg):
        """status – Überblick: Erreichbarkeit, IP/Port, Zertifikat, Zähler, Dienst."""
        st = rt.read_status_file()
        svc = rt.service_status()
        port = (st or {}).get("https_port", rt.https_port())
        running = rt.https_is_up(port)

        print(f"\nIT-Support-Tickets – Version {rt.APP_VERSION}")
        print("\n— Server —")
        if running and st:
            since = self._fmt_duration(st.get("started"))
            print(f"  Status:        LÄUFT  ({st.get('mode', '?')}, PID {st.get('pid')})")
            print(f"  Gestartet:     {self._fmt_time(st.get('started'))}{since}")
        elif running:
            print(f"  Status:        LÄUFT (Port {port} offen, keine Statusdatei)")
        else:
            print("  Status:        gestoppt (kein Server auf dem HTTPS-Port erreichbar)")

        import socket
        host = (st or {}).get("host") or socket.gethostname()
        print(f"  Rechnername:   {host}")
        print(f"  HTTPS-Port:    {port}")
        hp = (st or {}).get("http_port", rt.http_port())
        print(f"  HTTP-Umleitung: {hp if hp else '(aus)'}")
        addresses = rt.local_ip_addresses()
        print(f"  Erreichbar:    https://localhost:{port}")
        for ip in addresses:
            print(f"                 https://{ip}:{port}")
        if host:
            print(f"                 https://{host}:{port}")

        print("\n— Windows-Dienst —")
        state_txt = svc["state"]
        installed_txt = {True: "installiert", False: "nicht installiert",
                None: "unbekannt"}[svc["installed"]]
        print(f"  Dienst:        {installed_txt} ({state_txt})")

        print("\n— Zertifikat —")
        ci = rt.cert_info()
        if "fehler" in ci:
            print(f"  {ci['fehler']}")
        else:
            print(f"  Aussteller:    {ci['subject']}")
            print(f"  Gültig für:    {', '.join(ci['gueltig_fuer']) or '(keine SANs)'}")
            print(f"  Gültig bis:    {ci['gueltig_bis'].strftime('%Y-%m-%d')} "
                  f"({ci['tage_uebrig']} Tage)")
            if ci["tage_uebrig"] < 0:
                print("  ACHTUNG:       Zertifikat ist ABGELAUFEN – 'cert renew' ausführen.")
            elif ci["tage_uebrig"] < 30:
                print("  Hinweis:       läuft bald ab – bald 'cert renew' einplanen.")

        print("\n— Daten —")
        users = self._safe_users()
        admins = [n for n, u in users.items() if u.get("is_admin")]
        open_count = self._open_tickets()
        print(f"  Datenordner:   {rt.DATA_DIR}")
        print(f"  Benutzer:      {len(users)} ({len(admins)} Admin)")
        print(f"  Tickets:       {open_count} offen / {_count_json_list(rt.TICKETS_FILE)} gesamt")
        print(f"  Protokoll:     {_count_json_list(rt.AUDIT_FILE)} Einträge")
        print(f"  Session-Dauer: {rt.session_hours()} h")
        if not os.environ.get("SECRET_KEY") and not _env_value("SECRET_KEY"):
            print("  ACHTUNG:       SECRET_KEY fehlt – 'gensecret' ausführen.")
        print()

    # -- Users ---------------------------------------------------------------
    def do_users(self, arg):
        """users – alle Benutzer auflisten (Kurzform von 'user list')."""
        self._user_list()

    def do_user(self, arg):
        """user <unterbefehl> – Benutzerverwaltung:
          user list                     alle Benutzer anzeigen
          user add <name> [--admin]     Benutzer anlegen (fragt Passwort ab)
          user password <name>          Passwort ändern (beendet bestehende Sessions)
          user admin <name> [--revoke]  Admin-Rechte geben/entziehen
          user remove <name>            Benutzer löschen
        Änderungen werden vom laufenden Server sofort übernommen."""
        parts = arg.split()
        if not parts:
            print("Unterbefehl fehlt. 'help user' zeigt die Möglichkeiten.")
            return
        sub, rest = parts[0], parts[1:]
        if sub == "list":
            self._user_list()
        elif sub == "add":
            flags = [t for t in rest if t.startswith("--")]
            names = [t for t in rest if not t.startswith("--")]
            if not names:
                print("Name fehlt:  user add <name> [--admin]"); return
            self._user_add(" ".join(names).strip(), make_admin="--admin" in flags)
        elif sub == "password":
            if not rest:
                print("Name fehlt:  user password <name>"); return
            self._user_password(" ".join(rest).strip())
        elif sub == "admin":
            flags = [t for t in rest if t.startswith("--")]
            names = [t for t in rest if not t.startswith("--")]
            if not names:
                print("Name fehlt:  user admin <name> [--revoke]"); return
            self._user_admin(" ".join(names).strip(), revoke="--revoke" in flags)
        elif sub == "remove":
            if not rest:
                print("Name fehlt:  user remove <name>"); return
            self._user_remove(" ".join(rest).strip())
        else:
            print(f"Unbekannter Unterbefehl {sub!r}. 'help user' hilft.")

    def _user_list(self):
        users = self._safe_users()
        if not users:
            print("Keine Benutzer angelegt. Anlegen mit:  user add <name>")
            return
        print(f"{len(users)} Benutzer:")
        for name, info in sorted(users.items(), key=lambda kv: kv[0].casefold()):
            created = (info.get("created") or "").split("T")[0]
            role = "Administrator" if info.get("is_admin") else "Benutzer"
            extra = f", angelegt {created}" if created else ""
            print(f"  - {name} [{role}{extra}]")

    def _user_add(self, name, make_admin=False):
        app = self._app()
        users = app._read_users_raw()
        if app.find_user(users, name)[0] is not None:
            print(f"Benutzer „{name}“ existiert bereits (Login ist nicht "
                  f"groß-/kleinschreibungssensitiv).")
            return
        pw = self._new_password()
        if pw is None:
            return
        error = app.validate_new_user(name, pw, users)
        if error:
            print(f"Abbruch: {error}")
            return
        is_admin = make_admin or len(users) == 0  # the first user becomes admin
        users[name] = {
            "password_hash": app.generate_password_hash(pw),
            "is_admin": is_admin,
            "created": datetime.now().isoformat(),
            "session_epoch": 0,
        }
        app.save_users(users)
        app.audit("Benutzer angelegt",
                  f"„{name}“{' (Administrator)' if is_admin else ''} über Konsole",
                  actor=self.actor)
        role = " (Administrator)" if is_admin else ""
        print(f"Benutzer „{name}“{role} angelegt. ({len(users)} Benutzer gesamt)")

    def _user_password(self, name):
        app = self._app()
        users = app._read_users_raw()
        stored, _ = app.find_user(users, name)
        if stored is None:
            print("Abbruch: Benutzer nicht gefunden.")
            return
        pw = self._new_password()
        if pw is None:
            return
        users[stored]["password_hash"] = app.generate_password_hash(pw)
        users[stored]["password_changed"] = datetime.now().isoformat()
        users[stored]["session_epoch"] = users[stored].get("session_epoch", 0) + 1
        app.save_users(users)
        app.audit("Passwort geändert", f"„{stored}“ über Konsole", actor=self.actor)
        print(f"Passwort für „{stored}“ geändert. Bestehende Anmeldungen wurden beendet.")

    def _user_admin(self, name, revoke=False):
        app = self._app()
        users = app._read_users_raw()
        stored, _ = app.find_user(users, name)
        if stored is None:
            print("Abbruch: Benutzer nicht gefunden.")
            return
        admins = [n for n, u in users.items() if u.get("is_admin")]
        if revoke:
            if users[stored].get("is_admin") and len(admins) <= 1:
                print("Abbruch: Der letzte Administrator kann nicht herabgestuft werden.")
                return
            users[stored]["is_admin"] = False
            message = f"„{stored}“ ist kein Administrator mehr."
        else:
            users[stored]["is_admin"] = True
            message = f"„{stored}“ ist jetzt Administrator."
        app.save_users(users)
        app.audit("Admin-Rechte geändert", message, actor=self.actor)
        print(message)

    def _user_remove(self, name):
        app = self._app()
        users = app._read_users_raw()
        stored, _ = app.find_user(users, name)
        if stored is None:
            print("Abbruch: Benutzer nicht gefunden.")
            return
        admins = [n for n, u in users.items() if u.get("is_admin")]
        if users[stored].get("is_admin") and len(admins) <= 1:
            print("Abbruch: Der letzte Administrator kann nicht gelöscht werden. "
                  "Erst einen anderen Admin anlegen.")
            return
        if sys.stdin.isatty():
            confirm = input(f"Benutzer „{stored}“ wirklich löschen? [j/N] ").strip().lower()
            if confirm not in ("j", "ja", "y", "yes"):
                print("Abgebrochen.")
                return
        del users[stored]
        app.save_users(users)
        app.audit("Benutzer gelöscht", f"„{stored}“ über Konsole", actor=self.actor)
        print(f"Benutzer „{stored}“ gelöscht. ({len(users)} verbleiben) "
              "Eine bestehende Anmeldung endet beim nächsten Aufruf.")

    def _new_password(self):
        app = self._app()
        pw = _read_password("Neues Passwort: ")
        if len(pw) < app.MIN_PASSWORD_LEN:
            print(f"Abbruch: Passwort muss mindestens {app.MIN_PASSWORD_LEN} Zeichen haben.")
            return None
        if sys.stdin.isatty():
            if pw != _read_password("Passwort wiederholen: "):
                print("Abbruch: Passwörter stimmen nicht überein.")
                return None
        return pw

    # -- Settings ------------------------------------------------------------
    def do_settings(self, arg):
        """settings – konfigurierte Einstellungen aus der config.ini anzeigen.
        Diese gelten erst nach einem Neustart (siehe 'restart')."""
        vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
        print("\nEinstellungen (config.ini – gelten nach Neustart):")
        display = {
            "HTTPS_PORT": vals.get("HTTPS_PORT") or "8443 (Standard)",
            "HTTP_PORT": vals.get("HTTP_PORT") or "(aus)",
            "SESSION_HOURS": vals.get("SESSION_HOURS") or "12 (Standard)",
            "DATA_DIR": vals.get("DATA_DIR") or f"{rt.BASE_DIR / 'data'} (Standard)",
            "SSL_CERT": vals.get("SSL_CERT") or f"{rt.DEFAULT_CERT} (Standard)",
            "SSL_KEY": vals.get("SSL_KEY") or f"{rt.DEFAULT_KEY} (Standard)",
        }
        for k, v in display.items():
            print(f"  {k:<14} {v}")
        sk = vals.get("SECRET_KEY")
        if sk:
            print(f"  {'SECRET_KEY':<14} gesetzt (verborgen, Länge {len(sk)})")
        else:
            print(f"  {'SECRET_KEY':<14} FEHLT – 'gensecret' ausführen")
        print("\n  Ändern mit:  set KEY WERT      (z.B. set HTTPS_PORT 9443)")
        print("  Danach:      restart            (Dienst bzw. App neu starten)\n")

    def do_set(self, arg):
        """set KEY WERT – eine Einstellung in der config.ini ändern.
        Erlaubte Schlüssel: HTTPS_PORT, HTTP_PORT, SESSION_HOURS, DATA_DIR,
        SSL_CERT, SSL_KEY, SECRET_KEY. Gilt nach einem Neustart."""
        parts = arg.split(maxsplit=1)
        if not parts:
            print("Verwendung: set KEY WERT")
            return
        key = parts[0].upper()
        value = parts[1].strip() if len(parts) > 1 else ""
        if key not in SETTINGS:
            print(f"Unbekannter Schlüssel {key!r}. Erlaubt: {', '.join(SETTINGS)}")
            return
        error = self._validate_setting(key, value)
        if error:
            print(f"Abbruch: {error}")
            return
        _set_env_value(key, value)
        print(f"{key} = {value or '(leer)'}  in config.ini gespeichert.")
        print("Gilt nach Neustart:  'restart'  (bzw. 'service restart').")
        if key == "SECRET_KEY":
            print("Hinweis: Ein neuer SECRET_KEY meldet alle Benutzer ab.")

    def _validate_setting(self, key, value):
        if key in ("HTTPS_PORT",):
            if not value.isdigit() or not (1 <= int(value) <= 65535):
                return "Port muss zwischen 1 und 65535 liegen."
        elif key == "HTTP_PORT":
            if value and (not value.isdigit() or not (1 <= int(value) <= 65535)):
                return "Port muss leer (=aus) oder zwischen 1 und 65535 sein."
        elif key == "SESSION_HOURS":
            if not value.isdigit() or int(value) < 1:
                return "Stundenzahl muss eine positive ganze Zahl sein."
        elif key in ("SSL_CERT", "SSL_KEY", "SSL_CHAIN"):
            if value and not Path(value).exists():
                return f"Datei nicht gefunden: {value}"
        elif key == "SECRET_KEY":
            if len(value) < 32:
                return "SECRET_KEY sollte mindestens 32 Zeichen haben."
        return None

    def do_gensecret(self, arg):
        """gensecret – neuen zufälligen SECRET_KEY erzeugen und (auf Wunsch) setzen."""
        import secrets
        new_secret = secrets.token_hex(32)
        print(f"Neuer SECRET_KEY: {new_secret}")
        if _env_value("SECRET_KEY") and sys.stdin.isatty():
            answer = input("Es ist bereits ein SECRET_KEY gesetzt. Ersetzen? "
                            "(meldet alle ab) [j/N] ").strip().lower()
            if answer not in ("j", "ja", "y", "yes"):
                print("Nicht geändert. (Wert oben kannst du manuell setzen.)")
                return
        _set_env_value("SECRET_KEY", new_secret)
        print("In config.ini gespeichert. Gilt nach Neustart ('restart').")

    # -- Certificate ---------------------------------------------------------
    def do_cert(self, arg):
        """cert            – Zertifikat-Infos anzeigen.
        cert renew [namen/IPs ...] – selbstsigniertes Zertifikat neu erstellen.
        Hauptweg ist der Import im Web-Adminbereich → „Zertifikat“. Ein neues
        Zertifikat gilt erst nach einem Neustart."""
        parts = arg.split()
        if parts and parts[0] == "renew":
            self._cert_renew(parts[1:])
            return
        ci = rt.cert_info()
        if "fehler" in ci:
            print(ci["fehler"])
            return
        print(f"  Datei:       {ci['datei']}")
        print(f"  Aussteller:  {ci['subject']}")
        print(f"  Gültig für:  {', '.join(ci['gueltig_fuer']) or '(keine SANs)'}")
        print(f"  Gültig ab:   {ci['gueltig_ab'].strftime('%Y-%m-%d')}")
        print(f"  Gültig bis:  {ci['gueltig_bis'].strftime('%Y-%m-%d')} "
              f"({ci['tage_uebrig']} Tage übrig)")
        try:
            import cert_manager
            cert = cert_manager.load_cert(Path(ci['datei']).read_bytes())
            kind = "selbstsigniert (Browser-Warnung)" \
                if cert_manager.is_self_signed(cert) else "CA-signiert"
            print(f"  Typ:         {kind}")
            if cert_manager.chain_path().exists():
                print(f"  CA-Kette:    {cert_manager.chain_path()}")
            if cert_manager.is_onedrive_path(cert_manager.key_path()):
                print("  ACHTUNG: Der private Schlüssel liegt in OneDrive (Cloud-Sync). "
                      "SSL_KEY/SSL_CERT besser auf einen lokalen Pfad setzen.")
        except Exception:
            pass
        print("  Importieren/erneuern: Web-Adminbereich → „Zertifikat“.")

    def _cert_renew(self, names):
        if not GENERATE_CERT.exists():
            print(f"generate_cert.py nicht gefunden ({GENERATE_CERT}).")
            return
        cmd_args = [sys.executable, str(GENERATE_CERT)] + names
        print(f"Starte: {' '.join(cmd_args)}")
        try:
            subprocess.run(cmd_args, cwd=str(rt.BASE_DIR))
        except OSError as exc:
            print(f"Fehler beim Aufruf: {exc}")
            return
        print("Fertig. Neues Zertifikat gilt nach Neustart ('restart').")

    # -- Log -----------------------------------------------------------------
    def do_log(self, arg):
        """log [N] – die letzten N Zeilen des Server-Logs (Standard: 40)."""
        try:
            n = int(arg) if arg.strip() else 40
        except ValueError:
            print("Verwendung: log [Zeilenzahl]")
            return
        lines = rt.tail_log(n)
        if not lines:
            print(f"Keine Logdatei vorhanden ({rt.LOG_FILE}).")
            return
        print(f"--- {rt.LOG_FILE} (letzte {len(lines)} Zeilen) ---")
        for z in lines:
            print(z)

    # -- Windows service -----------------------------------------------------
    def do_service(self, arg):
        """service <unterbefehl> – Windows-Dienst steuern:
          service status     Zustand abfragen
          service install    Dienst registrieren (Autostart) und starten
          service remove     Dienst anhalten und entfernen
          service start      Dienst starten
          service stop       Dienst anhalten
          service restart    Dienst neu starten (lädt geänderte Einstellungen)
        install/remove/start/stop/restart öffnen eine UAC-Abfrage (Adminrechte)."""
        sub = (arg.split() or ["status"])[0]
        if sub == "status":
            svc = rt.service_status()
            installed_txt = {True: "installiert", False: "nicht installiert",
                    None: "unbekannt"}[svc["installed"]]
            print(f"Windows-Dienst '{rt.SERVICE_NAME}': {installed_txt} ({svc['state']})")
            return
        if sub == "install":
            self._warn_paths()
            _run_elevated_steps(
                "Dienst installieren",
                [_svc_cmd("--startup", "auto", "install"), _svc_cmd("start")])
        elif sub == "remove":
            _run_elevated_steps(
                "Dienst entfernen",
                [_svc_cmd("stop"), _svc_cmd("remove")])
        elif sub in ("start", "stop", "restart"):
            _run_elevated_steps(f"Dienst {sub}", [_svc_cmd(sub)])
        else:
            print(f"Unbekannter Unterbefehl {sub!r}. 'help service' hilft.")

    def _warn_paths(self):
        """Warn about typical pitfalls before the service installation."""
        warnings = []
        if rt.is_store_python():
            warnings.append(
                "Dieser Python stammt aus dem Microsoft Store und kann KEINEN "
                "Windows-Dienst installieren – pythonservice.exe lässt sich nicht "
                "in den gesperrten WindowsApps-Ordner schreiben (Zugriff "
                "verweigert). Ein Python von https://python.org installieren, die "
                "venv damit neu anlegen und den Dienst von dort einrichten.")
        if "OneDrive" in str(rt.BASE_DIR):
            warnings.append(
                f"Das Programm liegt unter OneDrive ({rt.BASE_DIR}). Der Dienst "
                "läuft als 'Lokales System' und kann OneDrive-Ordner "
                "(Dateien-bei-Bedarf) oft NICHT lesen – der Dienst würde dann "
                "nicht starten. Kopiere das Programm an einen lokalen Pfad, z.B. "
                "C:\\support-tickets, und installiere den Dienst von dort.")
        if not _env_value("DATA_DIR"):
            warnings.append(
                "DATA_DIR ist nicht gesetzt – die Daten lägen unter "
                f"{rt.BASE_DIR / 'data'}. Setze DATA_DIR auf einen festen, "
                "lokalen Pfad (z.B. C:\\ProgramData\\support-tickets\\data).")
        elif "OneDrive" in str(rt.DATA_DIR):
            warnings.append(
                "DATA_DIR liegt in einem OneDrive-Ordner. Der Sync-Client kann "
                "die JSON-Dateien zeitweise sperren – für den Dienstbetrieb auf "
                "ein lokales Verzeichnis setzen.")
        cf = rt.cert_file()
        if "OneDrive" in str(cf) or str(cf).lower().startswith(str(Path.home()).lower()):
            warnings.append(
                f"Das Zertifikat liegt unter {cf}. 'Lokales System' sieht "
                "Benutzerprofile evtl. nicht – in config.ini absolute, maschinenweite "
                "Pfade (SSL_CERT/SSL_KEY) setzen.")
        for w in warnings:
            print(f"  Hinweis: {w}")
        if warnings:
            print()

    # -- short forms start/stop/restart -------------------------------------
    def do_start(self, arg):
        """start – Dienst starten (bzw. Hinweis im interaktiven Modus)."""
        if self.controller:
            print("Der Server läuft bereits in diesem Fenster. "
                  "Mit 'restart' neu starten, mit 'exit' beenden.")
        else:
            self.do_service("start")

    def do_stop(self, arg):
        """stop – Dienst anhalten (bzw. Hinweis im interaktiven Modus)."""
        if self.controller:
            print("Mit 'exit' wird der Server in diesem Fenster beendet.")
        else:
            self.do_service("stop")

    def do_restart(self, arg):
        """restart – Neustart, damit geänderte Einstellungen greifen.
        Im interaktiven Modus wird der In-Process-Server neu gebaut (Port/Zertifikat).
        SECRET_KEY/SESSION_HOURS/DATA_DIR erfordern dort ein echtes Beenden+Neustart."""
        if self.controller:
            try:
                self.controller.restart()
                print("Server neu gestartet (Port/Zertifikat aus config.ini neu geladen).")
                print("Hinweis: SECRET_KEY, SESSION_HOURS und DATA_DIR greifen erst "
                      "nach komplettem Neustart (exit + erneut starten).")
            except Exception as exc:
                print(f"Neustart fehlgeschlagen: {exc}")
        else:
            self.do_service("restart")

    # -- internal display helpers -------------------------------------------
    def _safe_users(self):
        try:
            return self._app()._read_users_raw()
        except Exception:
            # if the app import fails (e.g. broken config.ini), read directly
            try:
                data = json.loads(rt.USERS_FILE.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                return {}

    def _open_tickets(self):
        try:
            data = json.loads(rt.TICKETS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        if not isinstance(data, list):
            return 0
        return sum(1 for t in data if (t.get("status") or "Offen") == "Offen")

    @staticmethod
    def _fmt_time(iso):
        if not iso:
            return "?"
        try:
            return datetime.fromisoformat(iso).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            return iso

    @staticmethod
    def _fmt_duration(iso):
        if not iso:
            return ""
        try:
            delta = datetime.now() - datetime.fromisoformat(iso)
        except ValueError:
            return ""
        hours, rest = divmod(int(delta.total_seconds()), 3600)
        minutes = rest // 60
        return f"  (läuft seit {hours} h {minutes} min)"


def main():
    AdminConsole().cmdloop()


if __name__ == "__main__":
    main()
