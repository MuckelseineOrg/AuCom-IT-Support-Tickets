"""Tests fuer geloest_am, Archiv-Engine und den 90-Tage-Sweep."""
from datetime import datetime, timedelta

import db
import dev


def _make_ticket():
    with dev.app.test_request_context():
        return dev.add_ticket("Tester", "Archiv-Testticket")


def test_geloest_am_set_on_resolve_and_cleared_on_reopen(client):
    t = _make_ticket()
    resp = client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert resp.get_json()["geloest_am"]

    stamp = resp.get_json()["geloest_am"]
    resp = client.patch(f"/api/tickets/{t['id']}",
                        json={"prioritaet": "Hoch"})  # anderes Feld
    assert resp.get_json()["geloest_am"] == stamp  # Stempel bleibt

    resp = client.patch(f"/api/tickets/{t['id']}", json={"status": "Offen"})
    assert resp.get_json()["geloest_am"] is None


def test_backfill_stamps_legacy_archived_tickets():
    t = _make_ticket()
    with dev._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == t["id"])
        me["status"] = "Erledigt"
        me.pop("geloest_am", None)
        db.save_tickets(tickets)

    dev._backfill_geloest_am()

    with dev._data_lock:
        me = next(x for x in db.get_tickets() if x["id"] == t["id"])
    assert me["geloest_am"]


def test_copy_to_archive_is_idempotent_and_takes_attachments():
    t = _make_ticket()
    db.insert_attachment({"id": "arch-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"abc"})

    assert db.copy_to_archive([t]) == 1
    assert db.copy_to_archive([t]) == 1  # zweiter Lauf: keine Duplikate

    archived = db.get_archive_tickets()
    assert sum(1 for x in archived if x["id"] == t["id"]) == 1
    att = db.get_archive_attachment("arch-att")
    assert att["data"] == b"abc"


def test_backup_archive_requires_existing_file(monkeypatch, tmp_path):
    import pytest as _pytest
    monkeypatch.setattr(db, "archive_db_path",
                        lambda: tmp_path / "gibts-nicht.db")
    with _pytest.raises(FileNotFoundError):
        db.backup_archive_to(tmp_path / "ziel.db")
