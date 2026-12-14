"""Tests fuer den Backup-Snapshot (db.backup_sqlite_to) und /api/backup."""
import json
import sqlite3

import db
import dev
import tickets
import core


def test_backup_sqlite_to_creates_consistent_snapshot(tmp_path):
    with core.app.test_request_context():
        ticket = tickets.add_ticket("Tester", "Backup-Testticket")
    target = tmp_path / "snap.db"

    db.backup_sqlite_to(target)

    con = sqlite3.connect(str(target))
    try:
        rows = con.execute("SELECT data FROM tickets").fetchall()
    finally:
        con.close()
    ids = {json.loads(r[0])["id"] for r in rows}
    assert ticket["id"] in ids


def test_api_backup_downloads_sqlite_snapshot(client):
    with core.app.test_request_context():
        tickets.add_ticket("Tester", "API-Backup-Ticket")

    resp = client.get("/api/backup")

    assert resp.status_code == 200
    assert resp.data[:16] == b"SQLite format 3\x00"
    dispo = resp.headers.get("Content-Disposition", "")
    assert "tickets-backup-" in dispo
    assert ".db" in dispo


def test_benutzer_page_has_backup_button(client):
    resp = client.get("/benutzer")

    assert resp.status_code == 200
    assert "Backup herunterladen" in resp.get_data(as_text=True)
    assert "Langzeitarchiv sichern" in resp.get_data(as_text=True)


def test_api_backup_archiv_404_without_archive(client, monkeypatch):
    def _missing(_target):
        raise FileNotFoundError("Noch kein Langzeitarchiv vorhanden.")
    monkeypatch.setattr(dev.db, "backup_archive_to", _missing)

    resp = client.get("/api/backup?archiv=1")
    assert resp.status_code == 404


def test_api_backup_archiv_downloads_snapshot(client):
    dev.db.archive_engine()  # legt archive.db an

    resp = client.get("/api/backup?archiv=1")

    assert resp.status_code == 200
    assert resp.data[:16] == b"SQLite format 3\x00"
    assert "langzeitarchiv-backup-" in resp.headers.get("Content-Disposition", "")


def _temp_files_in(tmp_path, monkeypatch):
    """Point the backup's temp file into tmp_path; return a lister."""
    real = dev.tempfile.mkstemp
    monkeypatch.setattr(dev.tempfile, "mkstemp",
                        lambda **kw: real(dir=str(tmp_path), **kw))
    return lambda: sorted(p.name for p in tmp_path.iterdir())


def test_api_backup_streamt_aus_der_tempdatei_und_raeumt_auf(client, tmp_path, monkeypatch):
    listed = _temp_files_in(tmp_path, monkeypatch)

    resp = client.get("/api/backup", buffered=False)
    assert resp.status_code == 200
    assert len(listed()) == 1  # served from the file, not from memory
    body = b"".join(resp.response)
    resp.close()  # also what the server does when the download is aborted

    assert body[:16] == b"SQLite format 3\x00"
    assert listed() == []


def test_api_backup_raeumt_bei_fehler_auf(client, tmp_path, monkeypatch):
    listed = _temp_files_in(tmp_path, monkeypatch)
    def _missing(_target):
        raise FileNotFoundError("Noch kein Langzeitarchiv vorhanden.")
    monkeypatch.setattr(dev.db, "backup_archive_to", _missing)

    assert client.get("/api/backup?archiv=1").status_code == 404
    assert listed() == []


# --- Taegliche Sicherung beider Datenbanken (D7) ---

def _backup_names(prefix):
    import jobs
    return sorted(p.name for p in jobs.backup_dir().glob(prefix + "*.db"))


def test_tagessicherung_schreibt_beide_datenbanken(tmp_path, monkeypatch):
    import jobs
    monkeypatch.setattr(jobs, "backup_dir", lambda: tmp_path)
    with dev.app.test_request_context():
        ticket = dev.tickets.add_ticket("Tester", "Tagessicherung")
    dev.db.copy_to_archive([{"id": "sicherung-archiv", "status": "Erledigt",
                             "fehler": "alt", "loesung": "alt"}])

    jobs.run_backup("2099-01-01")

    for name, table_id in (("app-2099-01-01.db", ticket["id"]),
                           ("archive-2099-01-01.db", "sicherung-archiv")):
        con = sqlite3.connect(str(jobs.backup_dir() / name))
        try:
            ids = {json.loads(r[0])["id"] for r in con.execute("SELECT data FROM tickets")}
        finally:
            con.close()
        assert table_id in ids, name


def test_tagessicherung_behaelt_nur_die_neuesten(tmp_path, monkeypatch):
    import jobs
    monkeypatch.setattr(jobs, "BACKUP_KEEP_DAYS", 3)
    monkeypatch.setattr(jobs, "backup_dir", lambda: tmp_path)
    for day in range(1, 6):
        for prefix in ("app-", "archive-"):
            (jobs.backup_dir() / f"{prefix}2000-01-0{day}.db").write_bytes(b"alt")
    fremd = jobs.backup_dir() / "notizen.txt"
    fremd.write_text("bleibt")

    jobs.run_backup("2000-01-06")

    assert _backup_names("app-") == [
        "app-2000-01-04.db", "app-2000-01-05.db", "app-2000-01-06.db"]
    assert _backup_names("archive-") == [
        "archive-2000-01-04.db", "archive-2000-01-05.db", "archive-2000-01-06.db"]
    assert fremd.exists()                      # nur eigene Sicherungen werden entfernt


def test_tagesjob_sichert_und_protokolliert_einen_fehlschlag(client, monkeypatch):
    import auth
    import jobs
    calls = []
    monkeypatch.setattr(jobs, "run_backup", lambda day: calls.append(day))
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)
    jobs._run_daily_jobs(None, "2000-01-01", ["backup"])
    assert len(calls) == 1 and len(calls[0]) == 10          # JJJJ-MM-TT

    def kaputt(day):
        raise OSError("Platte voll")
    monkeypatch.setattr(jobs, "run_backup", kaputt)
    jobs._run_daily_jobs(None, "2000-01-01", ["backup"])    # wirft nicht
    newest = client.get("/api/audit", query_string={"aktion": "Sicherung"}).get_json()[0]
    assert "fehlgeschlagen" in newest["details"] and newest["benutzer"] == "System"
    assert auth.AUDIT_MAX_ENTRIES  # Protokoll bleibt begrenzt


def test_wiederherstellung_aus_der_tagessicherung(tmp_path):
    """Probe der Anleitung in DEPLOY-AZURE.md: App stoppen, Sicherung an die
    Stelle von app.db und archive.db legen, App starten. Laeuft in einem
    eigenen Prozess mit eigenem DATA_DIR."""
    import os
    import subprocess
    import sys
    script = r'''
import os, shutil
import dev, db, jobs, tickets
with dev.app.test_request_context():
    t = tickets.add_ticket("Max", "Probe der Wiederherstellung")
db.copy_to_archive([{"id": "probe-archiv", "status": "Erledigt", "fehler": "a", "loesung": "b"}])
jobs.run_backup("2026-11-12")
with dev.app.test_request_context():
    tickets.add_ticket("Max", "nach der Sicherung angelegt")
db.engine().dispose(); db.archive_engine().dispose()         # "App stoppen"
data = jobs.backup_dir().parent
shutil.copyfile(jobs.backup_dir() / "app-2026-11-12.db", data / "app.db")
shutil.copyfile(jobs.backup_dir() / "archive-2026-11-12.db", data / "archive.db")
live = db.get_tickets()                                      # "App starten"
assert [x["id"] for x in live] == [t["id"]], live
assert [x["id"] for x in db.get_archive_tickets()] == ["probe-archiv"]
print("WIEDERHERGESTELLT")
'''
    env = {k: v for k, v in os.environ.items()
           if k not in ("WEBSITE_SITE_NAME", "REQUIRE_LOGIN")}
    env["DATA_DIR"] = str(tmp_path)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    res = subprocess.run([sys.executable, "-c", script], cwd=root, env=env,
                         capture_output=True, text=True)
    assert "WIEDERHERGESTELLT" in res.stdout, res.stderr[-2000:]

def test_backup_archive_to_ohne_archiv_meldet_fehlend(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(db, "archive_db_path", lambda: tmp_path / "fehlt.db")
    with pytest.raises(FileNotFoundError):
        db.backup_archive_to(tmp_path / "snap.db")
    assert not (tmp_path / "fehlt.db").exists()  # no empty archive created
