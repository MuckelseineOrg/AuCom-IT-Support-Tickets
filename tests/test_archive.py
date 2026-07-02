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
