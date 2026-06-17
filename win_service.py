"""Real Windows service for the ticket dashboard (pywin32).

The service starts the HTTPS server (cheroot) in the background – without a window,
independent of any logged-on session. It is conveniently managed through the
admin console (admin_console.py), which invokes these commands for you and
triggers the UAC prompt when needed.

Manually (administrator command prompt) works too:
  python win_service.py --startup auto install   register service (autostart)
  python win_service.py start                     start service
  python win_service.py stop                      stop service
  python win_service.py restart                   restart (reload settings)
  python win_service.py remove                    remove service

Prerequisite: pip install pywin32   (see requirements.txt)
The service runs by default as the "Local System" account. If the certificate
or DATA_DIR is in a user profile, set absolute paths in config.ini or switch the
service to a suitable account via services.msc.
"""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

# Add own directory to the search path – the service is started by the SCM with
# an undefined working directory.
HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import servicemanager
    import win32event
    import win32service
    import win32serviceutil
except ImportError:
    sys.exit(
        "pywin32 ist nicht installiert. Der Windows-Dienst benötigt es:\n"
        "  pip install pywin32\n"
        "(Danach ggf. einmalig: python <pywin32>/Scripts/pywin32_postinstall.py -install)")

import server_runtime as rt


class TicketService(win32serviceutil.ServiceFramework):
    _svc_name_ = rt.SERVICE_NAME
    _svc_display_name_ = rt.SERVICE_DISPLAY
    _svc_description_ = ("Stellt das IT-Support-Tickets-Dashboard per HTTPS "
                         "bereit (cheroot, Login-Pflicht).")

    def __init__(self, args):
        super().__init__(args)
        self.server = None
        # Event that SvcStop sets in case the server was not up yet
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)

    def SvcStop(self):
        """Called by the SCM (net stop / services.msc). Stops the server,
        which makes server.start() in SvcDoRun return."""
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        if self.server is not None:
            try:
                self.server.stop()
            except Exception:
                pass
        win32event.SetEvent(self.stop_event)

    def SvcDoRun(self):
        os.chdir(str(rt.BASE_DIR))
        rt.force_server_env()
        rt.redirect_streams_to_log()  # print()/Tracebacks -> server.log

        problems = rt.startup_checks()
        if problems:
            message = "Start abgebrochen:\n" + "\n".join(f"  - {p}" for p in problems)
            servicemanager.LogErrorMsg(message)
            print(message)
            self.ReportServiceStatus(win32service.SERVICE_STOPPED,
                                     win32ExitCode=1)
            return

        # Build and start inside try/except: if e.g. the app import (dev.py)
        # or the TLS bind fails, the service would otherwise just die with the
        # meaningless SCM error 1053. This way the real cause lands readably in
        # server.log and in the event log - instead of "The service did not
        # respond in a timely fashion".
        try:
            app = rt.get_app()
            self.server = rt.build_https_server(app)

            hp = rt.http_port()
            if hp:
                rt.start_http_redirect(hp, rt.https_port())

            rt.write_status_file("service")
            # Use gethostname() directly (the value write_status_file stored) -
            # re-reading the status file could return None on a transient read
            # failure and None['host'] would crash a server that just started.
            message = (f"{rt.SERVICE_DISPLAY} gestartet – "
                       f"https://{socket.gethostname()}:{rt.https_port()}")
            servicemanager.LogInfoMsg(message)
            print(message)

            self.server.start()  # blocks until SvcStop() -> server.stop()
        except Exception:
            import traceback
            trace = traceback.format_exc()
            servicemanager.LogErrorMsg(
                f"{rt.SERVICE_DISPLAY}: Start fehlgeschlagen.\n{trace}")
            print(f"Start fehlgeschlagen:\n{trace}")
            self.ReportServiceStatus(win32service.SERVICE_STOPPED,
                                     win32ExitCode=1)
            return
        finally:
            rt.clear_status_file()
            servicemanager.LogInfoMsg(f"{rt.SERVICE_DISPLAY} beendet.")
            print(f"{rt.SERVICE_DISPLAY} beendet.")


def ensure_runtime_dlls():
    """Places the Python runtime DLLs next to pythonservice.exe (venv root).

    pythonservice.exe is NOT a venv launcher: it does not read pyvenv.cfg and
    therefore does not find python3XX.dll via the venv mechanism. If the base
    Python is in the user profile (e.g. Python Install Manager under %LocalAppData%),
    the DLL is neither next to the exe nor in System32 nor in the PATH of
    'Local System' – the service dies at startup before Python loads
    (SCM error 1053, empty server.log). Remedy: copy the DLLs once next to
    pythonservice.exe. Idempotent; overwrites nothing."""
    import shutil
    ver = f"{sys.version_info.major}{sys.version_info.minor}"
    venv_root = Path(sys.executable).resolve().parent.parent  # ...\venv
    sys32 = Path(sys.prefix) / "Lib" / "site-packages" / "pywin32_system32"
    sources = [Path(sys.base_prefix) / f"python{ver}.dll",
               Path(sys.base_prefix) / "python3.dll",
               sys32 / f"pywintypes{ver}.dll",
               sys32 / f"pythoncom{ver}.dll"]
    for source in sources:
        target = venv_root / source.name
        if source.exists() and not target.exists():
            try:
                shutil.copy2(source, target)
                print(f"Laufzeit-DLL fuer den Dienst bereitgestellt: {target}")
            except OSError as exc:
                print(f"Konnte {source.name} nicht kopieren: {exc}")


def _sc(*args, timeout=30):
    """Call sc.exe; returns the exit code (-1 on invocation error).
    sc.exe is always present and needs NO working venv Python -
    therefore used as a robust path for stop/delete."""
    try:
        return subprocess.run(
            ["sc"] + list(args), capture_output=True, text=True,
            timeout=timeout).returncode
    except (OSError, subprocess.SubprocessError):
        return -1


def _stop_and_remove_existing():
    """Cleanly stop and remove an existing service of the same name.

    This way 'install' never fails on a stale registration (ERROR 1073 'service
    already exists') and no service with a dead path (deleted venv) is left
    behind that can no longer be started. Idempotent: does nothing if
    none is installed. Errors are deliberately ignored."""
    if rt.service_status().get("installed") is not True:
        return
    print("Vorhandener Dienst gefunden - wird zuerst angehalten und entfernt.")
    _sc("stop", rt.SERVICE_NAME)
    time.sleep(2)  # wait for orderly shutdown
    for _ in range(20):  # delete, with retry (SCM releases with a delay)
        if _sc("delete", rt.SERVICE_NAME) == 0:
            break
        if rt.service_status().get("installed") is not True:
            break
        time.sleep(0.5)
    for _ in range(20):  # wait until it has fully disappeared
        if rt.service_status().get("installed") is not True:
            break
        time.sleep(0.5)


def _configure_recovery():
    """Set autostart (delayed) and automatic restart (best effort).

    delayed-auto avoids boot races (network/disk not ready yet); the
    failure actions let Windows restart the service itself after a crash
    (5s / 15s / 60s). If that fails, the service is installed
    anyway - therefore only 'best effort'."""
    _sc("config", rt.SERVICE_NAME, "start=", "delayed-auto")
    _sc("failure", rt.SERVICE_NAME, "reset=", "86400",
        "actions=", "restart/5000/restart/15000/restart/60000")


def main():
    if len(sys.argv) == 1:
        # Started directly by the Service Control Manager
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(TicketService)
        servicemanager.StartServiceCtrlDispatcher()
        return

    commands = set(sys.argv[1:])

    # install / start / stop / restart / remove / update ...
    # Store Python cannot register a service: pythonservice.exe could not be
    # written into the locked WindowsApps folder. Abort here with a clear
    # message, instead of letting pywin32 run into an "access denied"
    # traceback. (ASCII-only: fresh admin cmd without UTF-8.)
    if rt.is_store_python() and (commands & {"install", "update"}):
        sys.exit(
            "FEHLER: Dieser Python stammt aus dem Microsoft Store und kann\n"
            "keinen Windows-Dienst registrieren. pythonservice.exe muesste nach\n"
            f"  {sys.base_prefix}\n"
            "geschrieben werden, doch dieser Bereich ist gesperrt (Zugriff\n"
            "verweigert). Loesung: ein regulaeres Python von https://python.org\n"
            "installieren (beim Installer 'Add python to PATH' anhaken), die venv\n"
            "damit neu anlegen und den Dienst von dort installieren.")

    # Early, clear admin check: all service changes need elevated
    # rights. Without this check only a cryptic pywin32 traceback
    # ("access denied") would appear - the most common source of confusion.
    privileged = {"install", "update", "remove", "start", "stop", "restart"}
    if (commands & privileged) and not rt.is_admin():
        sys.exit(
            "FEHLER: Fuer diesen Befehl sind Administratorrechte noetig.\n"
            "Er aendert den Windows-Dienst und muss aus einer Eingabeaufforderung\n"
            "'Als Administrator' laufen. Am bequemsten ueber konsole.bat ->\n"
            "'service install' / 'service remove' (oeffnet automatisch die UAC-Abfrage).")

    # Before install/update/start make sure pythonservice.exe finds the
    # Python runtime (otherwise service start error 1053).
    if commands & {"install", "update", "start"}:
        ensure_runtime_dlls()

    # Self-healing: before 'install' remove a possibly existing (even broken)
    # stale registration - makes install repeatable at will.
    if "install" in commands:
        _stop_and_remove_existing()

    rc = win32serviceutil.HandleCommandLine(TicketService)

    # After a successful install, configure autostart + restart.
    if "install" in commands and rt.service_status().get("installed") is True:
        _configure_recovery()

    return rc


if __name__ == "__main__":
    main()
