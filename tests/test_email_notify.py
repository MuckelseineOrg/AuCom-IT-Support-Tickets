"""Tests fuer die E-Mail-Benachrichtigung (Power-Automate-Webhook): Empfaenger
(zugewiesene Bearbeiter + Team-Verteiler) und die Ausloeser (Zuweisung, Erledigt).
Der Versand selbst (Thread/HTTP) wird nicht ausgeloest; getestet werden Empfaenger-
und Payload-Aufbau sowie die Trigger-Logik im PATCH-Endpoint."""
import dev


def _create(client, **kw):
    body = {"user": "Max", "message": "Nachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def test_recipients_assignees_and_team(monkeypatch):
    monkeypatch.setattr(dev, "ASSIGNEE_UPN_BY_NAME",
                        {"moritz": "moritz@aucom.com", "alex": "alex@aucom.com"})
    monkeypatch.setattr(dev, "SUPPORT_TEAM_EMAIL", "support@aucom.com")
    ticket = {"bearbeiter": "Moritz", "mitbearbeiter": ["Alex"]}
    assert dev._email_recipients(ticket) == [
        "moritz@aucom.com", "alex@aucom.com", "support@aucom.com"]


def test_recipients_without_team(monkeypatch):
    monkeypatch.setattr(dev, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    monkeypatch.setattr(dev, "SUPPORT_TEAM_EMAIL", "")
    ticket = {"bearbeiter": "Moritz", "mitbearbeiter": []}
    assert dev._email_recipients(ticket) == ["moritz@aucom.com"]


def test_payload_has_subject_and_anlass():
    ticket = {"nr": 7, "fehler": "Drucker", "nutzer": "U", "status": "In Arbeit",
              "bearbeiter": "Moritz", "mitbearbeiter": []}
    p = dev._email_payload(ticket, "zuweisung", ["a@x"], None)
    assert p["empfaenger"] == ["a@x"]
    assert p["anlass"] == "zuweisung"
    assert "#7" in p["betreff"]
    assert p["ticket"]["nr"] == 7


def test_assignment_triggers_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(dev, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    assert "zuweisung" in calls


def test_resolve_triggers_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(dev, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "fertig"})
    assert "erledigt" in calls


def test_mitbearbeiter_add_triggers_assignment_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(dev, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Alex"]})
    assert "zuweisung" in calls


def test_unrelated_change_no_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(dev, "notify_email", lambda ticket, anlass: calls.append(anlass))
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert calls == []
