"""Tests fuer den Backup-Snapshot (db.backup_sqlite_to) und /api/backup."""
import json
import sqlite3

import pytest

import db
import dev


def test_backup_sqlite_to_creates_consistent_snapshot(tmp_path):
    with dev.app.test_request_context():
        ticket = dev.add_ticket("Tester", "Backup-Testticket")
    target = tmp_path / "snap.db"

    db.backup_sqlite_to(target)

    con = sqlite3.connect(str(target))
    try:
        rows = con.execute("SELECT data FROM tickets").fetchall()
    finally:
        con.close()
    ids = {json.loads(r[0])["id"] for r in rows}
    assert ticket["id"] in ids


def test_backup_sqlite_to_rejects_non_sqlite(monkeypatch, tmp_path):
    class _FakeUrl:
        @staticmethod
        def get_backend_name():
            return "postgresql"

    class _FakeEngine:
        url = _FakeUrl()

    monkeypatch.setattr(db, "engine", lambda: _FakeEngine())
    with pytest.raises(RuntimeError):
        db.backup_sqlite_to(tmp_path / "snap.db")


def test_api_backup_downloads_sqlite_snapshot(client):
    with dev.app.test_request_context():
        dev.add_ticket("Tester", "API-Backup-Ticket")

    resp = client.get("/api/backup")

    assert resp.status_code == 200
    assert resp.data[:16] == b"SQLite format 3\x00"
    dispo = resp.headers.get("Content-Disposition", "")
    assert "tickets-backup-" in dispo
    assert ".db" in dispo


def test_api_backup_rejects_non_sqlite(client, monkeypatch):
    def _boom(_target):
        raise RuntimeError("Backup-Download gibt es nur bei SQLite-Datenhaltung")

    monkeypatch.setattr(dev.db, "backup_sqlite_to", _boom)

    resp = client.get("/api/backup")

    assert resp.status_code == 400
    assert "SQLite" in resp.get_json()["error"]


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
