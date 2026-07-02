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
