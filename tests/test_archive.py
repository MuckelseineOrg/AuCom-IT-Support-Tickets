"""Tests fuer geloest_am, Archiv-Engine und den 90-Tage-Sweep."""
from datetime import datetime, timedelta

import db
import dev


def _make_ticket():
    with dev.app.test_request_context():
        return dev.add_ticket("Tester", "Archiv-Testticket")


def test_geloest_am_set_on_resolve_and_cleared_on_reopen(client):
    t = _make_ticket()
    resp = client.patch(f"/api/tickets/{t['id']}",
                        json={"status": "Erledigt", "loesung": "erledigt"})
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


def _resolve_days_ago(client, ticket, days):
    client.patch(f"/api/tickets/{ticket['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    old = (datetime.now() - timedelta(days=days)).isoformat()
    with dev._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == ticket["id"])
        me["geloest_am"] = old
        db.save_tickets(tickets)


def test_sweep_moves_only_old_resolved_tickets(client):
    old_t = _make_ticket()
    _resolve_days_ago(client, old_t, 91)
    fresh_t = _make_ticket()
    client.patch(f"/api/tickets/{fresh_t['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    open_t = _make_ticket()

    dev.run_sweep()

    with dev._data_lock:
        live_ids = {t["id"] for t in db.get_tickets()}
    assert old_t["id"] not in live_ids
    assert fresh_t["id"] in live_ids
    assert open_t["id"] in live_ids
    assert any(t["id"] == old_t["id"] for t in db.get_archive_tickets())


def test_sweep_takes_attachments_along(client):
    t = _make_ticket()
    db.insert_attachment({"id": "sweep-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"xyz"})
    _resolve_days_ago(client, t, 91)

    dev.run_sweep()

    assert db.get_attachment("sweep-att") is None  # aus Live-DB entfernt
    assert db.get_archive_attachment("sweep-att")["data"] == b"xyz"


def test_sweep_removes_orphan_attachments(client):
    t = _make_ticket()
    old = (datetime.now() - timedelta(hours=48)).isoformat()
    db.insert_attachment({"id": "orphan", "ticket_id": t["id"],
                          "kommentar_id": "nie-gespeichert", "filename": "o.png",
                          "mime": "image/png", "size": 3, "zeit": old,
                          "data": b"o"})
    db.insert_attachment({"id": "frisch", "ticket_id": t["id"],
                          "kommentar_id": "offen", "filename": "f.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"f"})

    dev.run_sweep()

    assert db.get_attachment("orphan") is None      # alt + unreferenziert
    assert db.get_attachment("frisch") is not None  # Karenzzeit


def test_daily_sweep_runs_once_per_day(client, monkeypatch):
    calls = []
    monkeypatch.setattr(dev, "run_sweep", lambda: calls.append(1))
    monkeypatch.setattr(dev, "_last_sweep_date", None)
    db.set_kv("last_sweep", "2000-01-01")

    client.get("/")
    client.get("/")

    assert len(calls) == 1
    assert db.get_kv("last_sweep") == datetime.now().date().isoformat()


def test_archiv_bucket_zeigt_nur_nicht_loesbar(client):
    erledigt = _make_ticket()
    client.patch(f"/api/tickets/{erledigt['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    unloesbar = _make_ticket()
    client.patch(f"/api/tickets/{unloesbar['id']}", json={"status": "Nicht lösbar"})

    grouped = client.get("/api/tickets?bucket=archiv").get_json()
    ids = {t["id"] for lst in grouped.values() for t in lst}
    assert unloesbar["id"] in ids
    assert erledigt["id"] not in ids


def test_langzeitarchiv_requires_team(client, monkeypatch):
    monkeypatch.setattr(dev, "REQUIRE_LOGIN", True)
    monkeypatch.setattr(dev, "ADMIN_USERS", frozenset())
    monkeypatch.setattr(dev, "TEAM_USERS", frozenset({"team@aucom.com"}))
    hdr = {"X-MS-CLIENT-PRINCIPAL-NAME": "fremd@aucom.com"}
    assert client.get("/api/archiv/tickets", headers=hdr).status_code == 403
    ok = {"X-MS-CLIENT-PRINCIPAL-NAME": "team@aucom.com"}
    assert client.get("/api/archiv/tickets", headers=ok).status_code == 200


def test_archive_api_and_image(client):
    t = _make_ticket()
    db.insert_attachment({"id": "la-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "l.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"la"})
    _resolve_days_ago(client, t, 91)
    dev.run_sweep()

    grouped = client.get("/api/archiv/tickets").get_json()
    all_ids = [x["id"] for lst in grouped.values() for x in lst]
    assert t["id"] in all_ids

    img = client.get("/api/archiv/bilder/la-att")
    assert img.status_code == 200
    assert img.data == b"la"

    page = client.get("/langzeitarchiv")
    assert page.status_code == 200
    assert "Langzeitarchiv" in page.get_data(as_text=True)
