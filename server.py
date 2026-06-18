"""Start the ticket dashboard: plain HTTP + mandatory login.

Runs on Windows and Linux (pure Python WSGI server, cheroot). TLS is no longer
handled here – the app runs behind Azure App Service (or another reverse proxy)
that terminates HTTPS at the edge and forwards plain HTTP.

Setup (once on the server):
  1. pip install -r requirements.txt
  2. Create config.ini (template: config.example.ini), set SECRET_KEY
  3. python manage_users.py add <name>     - create at least one user

Start variants:
  python server.py            Server + admin console in this window
                              (console: status / users / settings / service ...)
  python server.py --service  Server in the background (no window, log to file).
                              This is how the Windows service (win_service.py) starts it.
  python server.py --console  ONLY the admin console (manages the background service,
                              does not start a server itself).

The most convenient way to set up the background service is from the console:
  service install   (registers + starts the Windows service)
"""
import argparse
import sys
import threading
import time

import server_runtime as rt


class InProcessServer:
    """Holds the cheroot server running in the same process (interactive mode)
    and lets the admin console trigger a restart (reload the port)."""

    def __init__(self, app):
        self.app = app
        self.server = None
        self.thread = None

    def start(self):
        self.server = rt.build_server(self.app)
        self.thread = threading.Thread(target=self.server.start, daemon=True)
        self.thread.start()
        rt.write_status_file("interactive")

    def stop(self):
        if self.server is not None:
            try:
                self.server.stop()
            except Exception:
                pass
        rt.clear_status_file()

    def restart(self):
        self.stop()
        time.sleep(0.3)
        # Re-read config.ini so a changed port takes effect.
        # App-internal values (SECRET_KEY, SESSION_HOURS, DATA_DIR) are bound in
        # the app module and only change on a full restart.
        from dotenv import load_dotenv
        load_dotenv(rt.BASE_DIR / "config.ini", override=True)
        rt.force_server_env()  # re-ensure server mode after the config.ini reload
        self.start()


def _abort_on_problems(problems):
    print("Start abgebrochen:\n")
    for p in problems:
        print(f"  - {p}\n")
    sys.exit(1)


def run_service_mode():
    """Background operation without a window: logs to file, write status file."""
    rt.force_server_env()
    rt.redirect_streams_to_log()
    problems = rt.startup_checks()
    if problems:
        for p in problems:
            print(f"Start abgebrochen: {p}")
        sys.exit(1)

    # Build + start inside one try/except: if the app import (dev.py) or the
    # bind fails, log the real cause instead of dying with a bare traceback,
    # and always clear the status file. Mirrors win_service.SvcDoRun.
    server = None
    try:
        app = rt.get_app()
        server = rt.build_server(app)
        rt.write_status_file("service")
        print(f"IT-Support-Tickets gestartet (HTTP-Port {rt.port()}).")
        server.start()
    except KeyboardInterrupt:
        if server is not None:
            server.stop()
    except Exception:
        import traceback
        print("Start fehlgeschlagen:\n" + traceback.format_exc())
        sys.exit(1)
    finally:
        rt.clear_status_file()


def _stop_service_and_wait(port, seconds=20):
    """Triggers the (elevated) stop of the Windows service and waits until the
    port is free again. Returns True if it became free within the time."""
    from admin_console import _run_elevated_steps, _svc_cmd
    print("  Es öffnet sich ein Administrator-Fenster zum Beenden des Dienstes …")
    if not _run_elevated_steps("Dienst beenden", [_svc_cmd("stop")]):
        print("  Der Dienst konnte nicht beendet werden (UAC abgebrochen?).")
        return False
    print("  Warte, bis der Port frei wird ", end="", flush=True)
    for _ in range(seconds * 2):
        if rt.bind_port_available(port):
            print(" frei.")
            return True
        print(".", end="", flush=True)
        time.sleep(0.5)
    print()
    print(f"  Port {port} ist nach {seconds}s noch belegt – Dienst evtl. nicht gestoppt.")
    return False


def _change_port():
    """Asks for a new free HTTP port and writes it into config.ini.
    Returns True if the port was successfully changed."""
    raw = input("  Neuer Port (1024–65535, leer = abbrechen): ").strip()
    if not raw:
        return False
    if not raw.isdigit() or not (1024 <= int(raw) <= 65535):
        print("  Keine gültige Portnummer (1024–65535).")
        return False
    new_port = int(raw)
    if not rt.bind_port_available(new_port):
        print(f"  Port {new_port} ist ebenfalls belegt – bitte einen anderen wählen.")
        return False
    try:
        from admin_console import _set_env_value
        _set_env_value("PORT", str(new_port))
    except OSError as exc:
        print(f"  config.ini konnte nicht geschrieben werden ({exc}).")
        print("  Liegt die Installation unter einem geschützten Pfad "
              "(z.B. Program Files)? Dann dieses Fenster als Administrator")
        print(f"  neu starten oder in der Konsole 'set PORT {new_port}' ausführen.")
        return False
    # Re-read config.ini so port() returns the new value immediately.
    from dotenv import load_dotenv
    load_dotenv(rt.BASE_DIR / "config.ini", override=True)
    rt.force_server_env()  # re-ensure server mode after the reload
    print(f"  PORT = {new_port} in config.ini gespeichert.")
    return True


def _ensure_port_free():
    """Ensures the port can be bound. If it is occupied, shows the
    blocking process/service and offers to stop it or to choose a different
    port. Returns True if the start can continue."""
    while not rt.bind_port_available(rt.port()):
        port = rt.port()
        owner = rt.port_owner(port)
        print()
        print(f"  Port {port} ist bereits belegt – dort läuft schon ein Server.")
        if owner and owner.get("service"):
            print(f"  Belegt vom Windows-Dienst '{owner['service']}' "
                  f"({owner.get('name') or 'pythonservice'}, PID {owner['pid']}).")
        elif owner:
            print(f"  Belegt von: {owner.get('name') or 'unbekannt'} "
                  f"(PID {owner['pid']}).")
        else:
            print("  Der belegende Prozess konnte nicht ermittelt werden.")
        print()
        print("  Optionen:")
        if owner and owner.get("service"):
            print("    [d] Den Windows-Dienst beenden und hier im Fenster starten")
        print("    [p] Einen anderen Port wählen (wird in config.ini gespeichert)")
        print("    [a] Abbrechen")
        choice = input("  Auswahl: ").strip().lower()
        if choice == "d" and owner and owner.get("service"):
            if not _stop_service_and_wait(port):
                print("  Der Dienst wurde nicht beendet – Start abgebrochen.")
                return False
        elif choice == "p":
            if not _change_port():
                print("  Port nicht geändert – Start abgebrochen.")
                return False
        else:
            print("  Start abgebrochen.")
            return False
    return True


def run_interactive():
    """Start the server in a background thread and show the admin console in
    the foreground (the window becomes the management interface)."""
    rt.force_server_env()
    rt.configure_file_logging()  # server logs to file, console stays clean
    problems = rt.startup_checks()
    if problems:
        _abort_on_problems(problems)

    if not _ensure_port_free():
        return  # user cancelled - no second server on an occupied port

    app = rt.get_app()
    controller = InProcessServer(app)
    controller.start()
    # Lets the web admin area trigger a restart after a settings change
    # (so e.g. a changed port gets applied).
    rt.set_reload_callback(controller.restart)

    print("IT-Support-Tickets – Server-Modus (Login-Pflicht aktiv)")
    print(f"  Dashboard:   http://localhost:{rt.port()}")
    print(f"  Im Netzwerk: http://<servername>:{rt.port()}")
    print("  (Öffentliches HTTPS wird von Azure App Service bereitgestellt.)")
    print(f"  Server-Log:  {rt.LOG_FILE}")
    print("  Verwaltung über die Konsole unten – 'help' zeigt alle Befehle.")

    from admin_console import AdminConsole
    console = AdminConsole(controller=controller)
    try:
        console.cmdloop()
    except KeyboardInterrupt:
        print()
    finally:
        controller.stop()
        print("Server beendet.")


def run_console_only():
    """Only the admin console - manages a separately running service."""
    from admin_console import AdminConsole
    AdminConsole(controller=None).cmdloop()


def main():
    parser = argparse.ArgumentParser(
        description="Start/Verwaltung des Ticket-Dashboards")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--service", action="store_true",
                        help="Hintergrundbetrieb ohne Konsole (für den Windows-Dienst)")
    group.add_argument("--console", action="store_true",
                        help="nur die Admin-Konsole (kein Server-Start)")
    args = parser.parse_args()

    if args.service:
        run_service_mode()
    elif args.console:
        run_console_only()
    else:
        run_interactive()


if __name__ == "__main__":
    main()
