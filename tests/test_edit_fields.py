"""Tests fuer nachtraeglich editierbaren Betreff (fehler) und Nachricht
(nachricht) ueber PATCH /api/tickets/<id>. Constraints spiegeln die
Erstellung: Betreff optional (<= MAX_USER_LEN), Nachricht Pflicht
(nicht leer, <= MAX_MESSAGE_LEN)."""
import dev
import tickets


def _create(client, **kw):
    body = {"user": "Max", "message": "Alte Nachricht", "fehler": "Alter Betreff"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def test_patch_updates_fehler_and_nachricht(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"fehler": "Neuer Betreff", "nachricht": "Neue Beschreibung"})
    assert r.status_code == 200, r.get_data(as_text=True)
    body = r.get_json()
    assert body["fehler"] == "Neuer Betreff"
    assert body["nachricht"] == "Neue Beschreibung"


def test_patch_empty_nachricht_rejected(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"nachricht": "   "})
    assert r.status_code == 400


def test_patch_nachricht_too_long_rejected(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"nachricht": "x" * (tickets.MAX_MESSAGE_LEN + 1)})
    assert r.status_code == 400


def test_patch_fehler_too_long_rejected(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"fehler": "x" * (tickets.MAX_USER_LEN + 1)})
    assert r.status_code == 400


def test_patch_empty_fehler_rejected(client):
    """Der Betreff ist der Titel des Wissenseintrags (W10)."""
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"fehler": ""})
    assert r.status_code == 400


def test_patch_fehler_is_trimmed(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"fehler": "  Getrimmt  "})
    assert r.status_code == 200
    assert r.get_json()["fehler"] == "Getrimmt"


def test_edit_is_audited(client):
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}",
                 json={"fehler": "Korrigiert", "nachricht": "Text korrigiert"})
    audit = client.get("/api/audit").get_json()
    entries = audit if isinstance(audit, list) else audit.get("eintraege", audit.get("entries", []))
    assert any("Betreff" in str(e) or "Nachricht" in str(e) for e in entries)
