"""Tests fuer mehrere Bearbeiter je Ticket: Primaer 'bearbeiter' bleibt, neue
Liste 'mitbearbeiter'. Nur bekannte Assignees, kein Duplikat, Primaer nicht
doppelt; Summary/Teams-@Mention beziehen die Mitbearbeiter mit ein."""
import dev
import notify
import auth


def _create(client, **kw):
    body = {"user": "Max", "message": "Nachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def test_default_mitbearbeiter_empty(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert r.get_json().get("mitbearbeiter") == []


def test_set_mitbearbeiter(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"mitbearbeiter": ["Alex", "Tobias"]})
    assert r.status_code == 200
    assert r.get_json()["mitbearbeiter"] == ["Alex", "Tobias"]


def test_unknown_mitbearbeiter_rejected(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Niemand"]})
    assert r.status_code == 400


def test_mitbearbeiter_must_be_list(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": "Alex"})
    assert r.status_code == 400


def test_primary_excluded_and_deduped(client):
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"mitbearbeiter": ["Moritz", "Alex", "Alex"]})
    assert r.status_code == 200
    assert r.get_json()["mitbearbeiter"] == ["Alex"]


def test_summary_counts_mitbearbeiter(client):
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}",
                 json={"bearbeiter": "Moritz", "mitbearbeiter": ["Alex"]})
    summary = client.get("/api/tickets/summary?bucket=offen").get_json()
    by = summary.get("by_bearbeiter", {})
    assert by.get("Moritz", 0) >= 1
    assert by.get("Alex", 0) >= 1


def test_teams_payload_mentions_mitbearbeiter(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME",
                        {"moritz": "moritz@x", "alex": "alex@x"})
    ticket = {"nr": 1, "bearbeiter": "Moritz", "mitbearbeiter": ["Alex"],
              "nachricht": "Test", "fehler": "B", "nutzer": "U", "typ": "Fehler"}
    payload = notify._teams_payload(ticket, None)
    entities = payload["attachments"][0]["content"].get("msteams", {}).get("entities", [])
    names = {e["mentioned"]["name"] for e in entities}
    assert names == {"Moritz", "Alex"}
