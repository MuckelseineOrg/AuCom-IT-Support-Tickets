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

def test_zuweisung_sendet_nur_die_karte_in_den_kanal(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "http://example.test/t")
    monkeypatch.setattr(notify, "TEAMS_DM_WEBHOOK_URL", "http://example.test/dm")
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@aucom.com"})
    monkeypatch.setattr(notify, "_send", lambda url, payload: sent.append((url, payload)))
    entry = {"nr": 3, "bearbeiter": "Moritz", "status": "Neu",
             "eingereicht_von": "Chef"}
    notify.notify_boarding_assigned("Onboarding", entry, "Max Muster", "/onboarding")
    assert len(sent) == 1
    url, payload = sent[0]
    assert url == "http://example.test/t"
    assert payload["attachments"][0]["content"]["body"][0]["text"] == "Onboarding #3 zugewiesen"


def test_notify_noop_without_bearbeiter(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "http://example.test/t")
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


# --- Gleichzeitige Übernahme (R08) ---

@pytest.mark.parametrize("kind", ["tickets", "onboarding", "offboarding"])
def test_nur_die_erste_uebernahme_gelingt(client, monkeypatch, kind):
    monkeypatch.setattr(notify, "notify_reporter", lambda *a, **k: None)
    monkeypatch.setattr(notify, "notify_boarding_assigned", lambda *a, **k: None)
    if kind == "tickets":
        vid = client.post("/api/tickets", json={"message": "R08"}).get_json()["id"]
    elif kind == "onboarding":
        vid = _new_onboarding(client)
    else:
        vid = _new_offboarding(client)
    erster, zweiter = auth.ASSIGNEES[0], auth.ASSIGNEES[1]
    r1 = client.patch(f"/api/{kind}/{vid}", json={"bearbeiter": erster, "nur_wenn_frei": True})
    r2 = client.patch(f"/api/{kind}/{vid}", json={"bearbeiter": zweiter, "nur_wenn_frei": True})
    assert r1.status_code == 200
    assert r2.status_code == 409
    assert erster in r2.get_json()["error"]
    # Dieselbe Person darf ihren Klick wiederholen, eine gezielte
    # Umverteilung ohne den Schalter geht weiterhin.
    assert client.patch(f"/api/{kind}/{vid}",
                        json={"bearbeiter": erster, "nur_wenn_frei": True}).status_code == 200
    r3 = client.patch(f"/api/{kind}/{vid}", json={"bearbeiter": zweiter})
    assert r3.status_code == 200 and r3.get_json()["bearbeiter"] == zweiter


# --- Kurzliste fuer das Pop-up (R25/R26) ---

def test_kurzliste_enthaelt_nur_die_anzeigefelder(client):
    t = client.post("/api/tickets", json={"message": "x" * 500, "fehler": "Drucker"}).get_json()
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "k1", "text": "geheim intern", "bilder": [], "extern": False}]})
    oid = _new_onboarding(client)
    fid = _new_offboarding(client)
    data = client.get("/api/vorgaenge/kurz").get_json()
    ticket = next(x for x in data["ticket"] if x["id"] == t["id"])
    assert set(ticket) == {"id", "datum", "bearbeiter", "typ", "fehler", "nutzer", "nachricht"}
    assert len(ticket["nachricht"]) == 300
    ob = next(x for x in data["onboarding"] if x["id"] == oid)
    assert ob["vorname"] == "Max" and ob["status"] == "Neu" and "antworten" not in ob
    off = next(x for x in data["offboarding"] if x["id"] == fid)
    assert off["name"] == "Max Muster" and "tasks" not in off


def test_kurzliste_nur_fuer_das_team(client, prod_mode):
    prod_mode(team=["team@aucom.com"])
    assert client.get("/api/vorgaenge/kurz",
                      headers={"X-MS-CLIENT-PRINCIPAL-NAME": "fremd@aucom.com"}).status_code == 403
