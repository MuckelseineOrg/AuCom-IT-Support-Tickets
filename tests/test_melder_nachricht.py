"""Tests for the direct message to the reporter (second Teams workflow,
TEAMS_DM_WEBHOOK_URL): card, recipient and the triggers in the PATCH
endpoint. Nothing is sent; `_send` is replaced."""
import notify
import auth
import core


def _create(client, **kw):
    body = {"user": "Max", "message": "Nachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def _capture(monkeypatch, url="http://example.test/dm"):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_DM_WEBHOOK_URL", url)
    monkeypatch.setattr(notify, "_send", lambda url, payload: sent.append((url, payload)))
    return sent


def _card(payload):
    return payload["attachments"][0]["content"]


TICKET = {"nr": 7, "fehler": "Drucker", "nutzer": "Eva Beispiel",
          "nutzer_upn": "eva.beispiel@aucom.com", "status": "In Arbeit",
          "bearbeiter": "Moritz", "mitbearbeiter": []}


# --- Card and recipient ---

def test_antwort_geht_als_karte_an_das_konto_des_melders(monkeypatch):
    sent = _capture(monkeypatch)
    with core.app.test_request_context(base_url="http://support.test"):
        notify.notify_reporter(TICKET, "antwort")
    assert len(sent) == 1
    url, payload = sent[0]
    assert url == "http://example.test/dm"
    assert payload["empfaenger"] == "eva.beispiel@aucom.com"
    assert _card(payload)["body"][0]["text"] == "IT-Support: Antwort zu Ihrem Ticket #7"


def test_karte_schickt_den_melder_ins_ticketsystem(monkeypatch):
    sent = _capture(monkeypatch)
    with core.app.test_request_context(base_url="http://support.test"):
        for anlass in ("antwort", "melder_zuweisung", "melder_erledigt"):
            notify.notify_reporter(TICKET, anlass)
    assert len(sent) == 3
    for _, payload in sent:
        card = _card(payload)
        text = card["body"][-1]["text"]
        assert "Meine Tickets" in text and "nicht in diesem Chat" in text
        assert card["actions"] == [{"type": "Action.OpenUrl",
                                    "title": "Meine Tickets öffnen",
                                    "url": "http://support.test/mytickets"}]


def test_karte_erwaehnt_den_bearbeiter_nicht(monkeypatch):
    # A mention would ping the assignee in the reporter's chat with the bot.
    sent = _capture(monkeypatch)
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    notify.notify_reporter(TICKET, "antwort")
    assert "msteams" not in _card(sent[0][1])


def test_zuweisung_nennt_den_bearbeiter(monkeypatch):
    sent = _capture(monkeypatch)
    notify.notify_reporter(TICKET, "melder_zuweisung")
    card = _card(sent[0][1])
    assert card["body"][0]["text"] == "IT-Support: Ihr Ticket #7 wird bearbeitet"
    assert {"title": "Bearbeiter", "value": "Moritz"} in card["body"][1]["facts"]


def test_erledigt_nennt_die_loesung(monkeypatch):
    sent = _capture(monkeypatch)
    notify.notify_reporter(dict(TICKET, status="Erledigt",
                                loesung="Treiber neu installiert"), "melder_erledigt")
    card = _card(sent[0][1])
    assert card["body"][0]["text"] == "IT-Support: Ihr Ticket #7 ist erledigt"
    assert {"title": "Lösung", "value": "Treiber neu installiert"} in card["body"][1]["facts"]


def test_loesung_steht_nur_in_der_erledigt_karte(monkeypatch):
    # A draft solution of a ticket in progress is not for the reporter; a
    # finished task may have none.
    sent = _capture(monkeypatch)
    notify.notify_reporter(dict(TICKET, loesung="Entwurf"), "melder_zuweisung")
    notify.notify_reporter(dict(TICKET, loesung=""), "melder_erledigt")
    for _, payload in sent:
        assert "Lösung" not in [f["title"] for f in _card(payload)["body"][1]["facts"]]


def test_ohne_konto_des_melders_keine_nachricht(monkeypatch):
    sent = _capture(monkeypatch)
    notify.notify_reporter({"nr": 7, "fehler": "Drucker", "nutzer": "Max"}, "antwort")
    assert sent == []


def test_ohne_webhook_keine_nachricht(monkeypatch):
    sent = _capture(monkeypatch, url="")
    notify.notify_reporter(TICKET, "antwort")
    assert sent == []


# --- Triggers in the PATCH endpoint ---

def _calls(monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_reporter", lambda ticket, anlass: calls.append(anlass))
    return calls


def test_neuer_bearbeiter_meldet_sich_beim_melder(client, monkeypatch):
    calls = _calls(monkeypatch)
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    assert calls == ["melder_zuweisung"]


def test_erledigt_meldet_sich_beim_melder(client, monkeypatch):
    calls = _calls(monkeypatch)
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "fertig"})
    assert calls == ["melder_erledigt"]


def test_mitbearbeiter_benachrichtigt_den_melder_nicht(client, monkeypatch):
    calls = _calls(monkeypatch)
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Alex"]})
    assert calls == []


def test_andere_aenderung_benachrichtigt_niemanden(client, monkeypatch):
    calls = _calls(monkeypatch)
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert calls == []
