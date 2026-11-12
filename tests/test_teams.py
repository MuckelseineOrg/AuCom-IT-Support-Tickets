"""Tests fuer die Teams-Benachrichtigung bei neuen Tickets."""
import threading

import dev
import notify
import auth


def test_payload_contains_ticket_facts_and_truncates():
    ticket = {"nr": 42, "typ": "Fehler", "fehler": "Drucker offline",
              "nutzer": "Max", "bearbeiter": "Moritz",
              "nachricht": "x" * 500}
    payload = notify._teams_payload(ticket, "http://localhost/")

    card = payload["attachments"][0]["content"]
    text = str(card)
    assert "#42" in text
    assert "Drucker offline" in text
    assert "Max" in text
    assert "x" * 301 not in text  # gekuerzt auf ~300
    assert card["actions"][0]["url"] == "http://localhost/dashboard"


def test_payload_without_base_url_has_no_action():
    card = notify._teams_payload({"nr": 1, "nachricht": "kurz"}, None)
    assert "actions" not in card["attachments"][0]["content"]


def test_payload_shows_ansprechpartner_only_when_set():
    with_contact = notify._teams_payload(
        {"nr": 1, "nachricht": "x", "ansprechpartner": "Anna, -123"}, None)
    assert "Ansprechpartner" in str(with_contact)
    assert "Anna, -123" in str(with_contact)

    without = notify._teams_payload({"nr": 2, "nachricht": "x"}, None)
    assert "Ansprechpartner" not in str(without)


def test_parse_assignee_upns_parses_pairs():
    m = auth._parse_assignee_upns("Alex=a@x.com; Moritz = moritz@x.com;bad;=nope")
    assert m == {"alex": "a@x.com", "moritz": "moritz@x.com"}


def test_payload_mentions_mapped_assignee(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPNS", {"moritz": "moritz.fleuter@aucom.com"})
    card = notify._teams_payload(
        {"nr": 7, "nachricht": "x", "bearbeiter": "Moritz"},
        None)["attachments"][0]["content"]
    entity = card["msteams"]["entities"][0]
    assert entity["mentioned"]["id"] == "moritz.fleuter@aucom.com"
    assert entity["text"] == "<at>Moritz</at>"
    assert "<at>Moritz</at>" in str(card)


def test_payload_no_mention_without_mapping(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPNS", {})
    card = notify._teams_payload(
        {"nr": 8, "nachricht": "x", "bearbeiter": "Moritz"},
        None)["attachments"][0]["content"]
    assert "msteams" not in card


def test_payload_no_mention_without_assignee(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPNS", {"moritz": "m@aucom.com"})
    card = notify._teams_payload(
        {"nr": 9, "nachricht": "x"}, None)["attachments"][0]["content"]
    assert "msteams" not in card


def test_no_send_without_configured_url(client, monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "")
    monkeypatch.setattr(notify, "_post_teams", lambda u, p: sent.append(p))

    client.post("/api/tickets", json={"user": "Max", "message": "Testfall"})

    assert sent == []


def test_new_ticket_triggers_teams_post(client, monkeypatch):
    done = threading.Event()
    sent = []

    def fake_post(url, payload):
        sent.append((url, payload))
        done.set()

    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://flow.example/hook")
    monkeypatch.setattr(notify, "_post_teams", fake_post)

    resp = client.post("/api/tickets",
                       json={"user": "Max", "message": "Teams-Testticket"})
    assert resp.status_code == 201
    assert done.wait(timeout=3)
    url, payload = sent[0]
    assert url == "https://flow.example/hook"
    assert payload["type"] == "message"


def test_post_teams_swallows_errors(monkeypatch):
    import urllib.request

    def boom(*a, **kw):
        raise OSError("kein Netz")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    # darf nicht werfen, meldet aber den Fehlschlag
    assert notify._post_teams("https://flow.example/hook", {"type": "message"}) is False
