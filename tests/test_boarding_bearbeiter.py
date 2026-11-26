"""Tests fuer die Bearbeiter-Zuweisung an On-/Offboarding-Vorgaengen:
Validierung gegen die Bearbeiter-Liste, automatische Info-Notiz
(zuweisung_info) und der Benachrichtigungs-Trigger (Teams/E-Mail wie bei
Tickets; der Versand selbst wird nicht ausgeloest)."""
import pytest

import dev
import notify
import auth


@pytest.fixture(autouse=True)
def _reset_onboarding_form():
    dev.db.set_kv("onboarding_form", None)
    yield
    dev.db.set_kv("onboarding_form", None)


def _valid_answers():
    return {
        "vorname": "Max", "nachname": "Muster", "geburtsdatum": "1990-01-01",
        "startdatum": "2026-09-01", "job_titel": "Engineer",
        "abteilung": "Marketing", "vorgesetzter": "Chef",
        "epicor_ref": "mmuster", "teams": "Team A",
        "notebook": ["Normales office Notebook"], "zubehoer": ["Maus"],
        "headset": "Nein", "arbeitsplatz": "Bestehend",
        "m365_lizenz": "Exchange Online (Nur Mailing)",
        "sonstige_infos": "-",
    }


def _new_onboarding(client):
    r = client.post("/api/onboarding", json={"antworten": _valid_answers()})
    assert r.status_code == 201
    return r.get_json()["id"]


def _new_offboarding(client):
    r = client.post("/api/offboarding",
                    json={"name": "Max Muster", "austrittsdatum": "2026-08-01",
                          "notiz": ""})
    assert r.status_code == 201
    return r.get_json()["id"]


# --- Onboarding ---

def test_onboarding_assign_sets_bearbeiter_and_info(client):
    oid = _new_onboarding(client)
    r = client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Moritz"})
    assert r.status_code == 200
    entry = r.get_json()
    assert entry["bearbeiter"] == "Moritz"
    assert "Moritz" in entry["zuweisung_info"]
    assert "Zugewiesen" in entry["zuweisung_info"]


def test_onboarding_assign_unknown_name_400(client):
    oid = _new_onboarding(client)
    r = client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Fremder"})
    assert r.status_code == 400


def test_onboarding_unassign_clears_info(client):
    oid = _new_onboarding(client)
    client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Moritz"})
    r = client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": ""})
    assert r.status_code == 200
    entry = r.get_json()
    assert entry["bearbeiter"] == ""
    assert entry["zuweisung_info"] == ""


def test_onboarding_assign_triggers_notification(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_boarding_assigned",
                        lambda art, entry, person, link: calls.append((art, person)))
    oid = _new_onboarding(client)
    client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Moritz"})
    assert calls == [("Onboarding", "Max Muster")]


def test_onboarding_same_bearbeiter_no_notification(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_boarding_assigned",
                        lambda *a: calls.append(a))
    oid = _new_onboarding(client)
    client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Moritz"})
    calls.clear()
    client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": "Moritz"})
    client.patch(f"/api/onboarding/{oid}", json={"bearbeiter": ""})
    assert calls == []


# --- Offboarding ---

def test_offboarding_assign_sets_bearbeiter_and_info(client):
    oid = _new_offboarding(client)
    r = client.patch(f"/api/offboarding/{oid}", json={"bearbeiter": "Alex"})
    assert r.status_code == 200
    entry = r.get_json()
    assert entry["bearbeiter"] == "Alex"
    assert "Alex" in entry["zuweisung_info"]


def test_offboarding_assign_unknown_name_400(client):
    oid = _new_offboarding(client)
    r = client.patch(f"/api/offboarding/{oid}", json={"bearbeiter": "Fremder"})
    assert r.status_code == 400


def test_offboarding_unassign_clears_info(client):
    oid = _new_offboarding(client)
    client.patch(f"/api/offboarding/{oid}", json={"bearbeiter": "Alex"})
    r = client.patch(f"/api/offboarding/{oid}", json={"bearbeiter": ""})
    assert r.status_code == 200
    entry = r.get_json()
    assert entry["bearbeiter"] == ""
    assert entry["zuweisung_info"] == ""


def test_offboarding_assign_triggers_notification(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_boarding_assigned",
                        lambda art, entry, person, link: calls.append((art, person)))
    oid = _new_offboarding(client)
    client.patch(f"/api/offboarding/{oid}", json={"bearbeiter": "Alex"})
    assert calls == [("Offboarding", "Max Muster")]


def test_offboarding_task_update_no_notification(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_boarding_assigned",
                        lambda *a: calls.append(a))
    oid = _new_offboarding(client)
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == oid)
    tasks = [{"erledigt": False, "notiz": ""} for _ in entry["tasks"]]
    client.patch(f"/api/offboarding/{oid}", json={"tasks": tasks})
    assert calls == []


# --- Benachrichtigungs-Payload ---

def test_notify_payload_email(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "")
    monkeypatch.setattr(notify, "EMAIL_WEBHOOK_URL", "http://example.test/hook")
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    monkeypatch.setattr(notify, "SUPPORT_TEAM_EMAIL", "")

    class _T:
        def __init__(self, target=None, args=(), daemon=None):
            self._target, self._args = target, args
        def start(self):
            sent.append(self._args)

    monkeypatch.setattr(notify.threading, "Thread", _T)
    entry = {"nr": 3, "bearbeiter": "Moritz", "status": "Neu",
             "eingereicht_von": "Chef"}
    notify.notify_boarding_assigned("Onboarding", entry, "Max Muster", "/onboarding")
    assert len(sent) == 1
    url, payload = sent[0]
    assert url == "http://example.test/hook"
    assert payload["empfaenger"] == ["moritz@aucom.com"]
    assert payload["anlass"] == "zuweisung"
    assert "#3" in payload["betreff"] and "Max Muster" in payload["betreff"]


def test_notify_noop_without_bearbeiter(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "http://example.test/t")
    monkeypatch.setattr(notify, "EMAIL_WEBHOOK_URL", "http://example.test/m")
    monkeypatch.setattr(notify.threading, "Thread",
                        lambda *a, **k: sent.append(a))
    notify.notify_boarding_assigned("Onboarding", {"nr": 1}, "Max", "/onboarding")
    assert sent == []


# --- Neues On-/Offboarding: Karte in den IT-Kanal, ganzes Team getaggt ---

def test_neues_onboarding_und_offboarding_melden_sich_im_teams_kanal(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_boarding_new",
                        lambda art, entry, person, link: calls.append((art, person, link)))
    _new_onboarding(client)
    _new_offboarding(client)
    assert calls == [("Onboarding", "Max Muster", "/onboarding"),
                     ("Offboarding", "Max Muster", "/offboarding")]


def test_neues_onboarding_karte_taggt_das_ganze_it_team(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "http://example.test/t")
    monkeypatch.setattr(auth, "ASSIGNEES", ["Alex Beispiel", "Moritz Fleuter"])
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME",
                        {"alex beispiel": "alex.beispiel@aucom.com",
                         "moritz fleuter": "moritz.fleuter@aucom.com"})
    monkeypatch.setattr(notify, "_send", lambda url, payload: sent.append((url, payload)))
    notify.notify_boarding_new("Onboarding", {"nr": 4, "eingereicht_von": "Chef"},
                               "Max Muster", "/onboarding")
    assert len(sent) == 1
    url, payload = sent[0]
    card = payload["attachments"][0]["content"]
    assert url == "http://example.test/t"
    assert card["body"][0]["text"] == "Neues Onboarding #4"
    assert [e["mentioned"]["id"] for e in card["msteams"]["entities"]] == [
        "alex.beispiel@aucom.com", "moritz.fleuter@aucom.com"]


def test_neues_onboarding_ohne_webhook_sendet_nichts(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "")
    monkeypatch.setattr(notify, "_send", lambda *a: sent.append(a))
    notify.notify_boarding_new("Offboarding", {"nr": 1}, "Max", "/offboarding")
    assert sent == []
