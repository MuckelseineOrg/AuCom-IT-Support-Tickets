"""Tests fuer 'geaendert_am': das Dashboard zaehlt "offen/unveraendert seit
X Tagen" ab der letzten Aenderung durch das Team."""


def _create(client):
    r = client.post("/api/tickets", json={"user": "Max", "message": "Liegt rum"})
    assert r.status_code == 201
    return r.get_json()


def test_new_ticket_has_no_change_stamp(client):
    t = _create(client)
    grouped = client.get("/api/tickets").get_json()
    alle = [x for tag in grouped.values() for x in tag]
    assert next(x for x in alle if x["id"] == t["id"])["geaendert_am"] is None


def test_each_change_updates_stamp(client):
    t = _create(client)
    first = client.patch(f"/api/tickets/{t['id']}",
                         json={"prioritaet": "Hoch"}).get_json()["geaendert_am"]
    assert first
    second = client.patch(f"/api/tickets/{t['id']}",
                          json={"prioritaet": "Niedrig"}).get_json()["geaendert_am"]
    assert second >= first


def test_patch_without_change_keeps_stamp(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"nachricht": "Liegt rum"})
    assert r.get_json()["geaendert_am"] is None


def test_resaving_unchanged_details_keeps_stamp(client):
    t = _create(client)
    body = client.patch(f"/api/tickets/{t['id']}", json={
        "deadline": "2030-01-01",
        "loesung": "Neu gestartet",
        "ruecksprache": {"done": True, "notiz": "Telefon"},
        "schritte": [{"id": "s1", "text": "Pruefen", "done": True}],
        "kommentare": [{"id": "k1", "text": "Hallo", "bilder": [], "extern": False}],
    }).get_json()
    stamp = body["geaendert_am"]
    assert stamp

    # Dialog without edits saved again with its full state: no change
    again = client.patch(f"/api/tickets/{t['id']}", json={
        "fehler": body["fehler"], "nachricht": body["nachricht"],
        "deadline": body["deadline"], "loesung": body["loesung"],
        "mitbearbeiter": body["mitbearbeiter"],
        "ruecksprache": {"done": True, "notiz": "Telefon"},
        "schritte": [{"id": "s1", "text": "Pruefen", "done": True}],
        "kommentare": [{"id": "k1", "text": "Hallo", "bilder": [], "extern": False}],
    }).get_json()
    assert again["geaendert_am"] == stamp
