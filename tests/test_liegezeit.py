"""Tests fuer das Kennzeichen 'bearbeitet': nur unbearbeitete Tickets zeigen
im Dashboard "offen seit X Tagen"."""


def _create(client):
    r = client.post("/api/tickets", json={"user": "Max", "message": "Liegt rum"})
    assert r.status_code == 201
    return r.get_json()


def test_new_ticket_not_edited(client):
    t = _create(client)
    grouped = client.get("/api/tickets").get_json()
    alle = [x for tag in grouped.values() for x in tag]
    assert next(x for x in alle if x["id"] == t["id"])["bearbeitet"] is False


def test_any_change_marks_ticket_edited(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert r.get_json()["bearbeitet"] is True


def test_patch_without_change_keeps_flag(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"nachricht": "Liegt rum"})
    assert r.get_json()["bearbeitet"] is False
