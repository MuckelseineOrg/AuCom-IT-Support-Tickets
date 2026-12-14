"""Tests fuer das optionale Deadline-Feld (Faelligkeitsdatum, nur Team):
Setzen/Validieren via PATCH und die einmalige Teams-Erinnerung ueber den
Tagesjob (Dedup via deadline_notified)."""
import jobs
import notify


def _create(client, **kw):
    body = {"user": "Max", "message": "Nachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def _set_deadline(client, tid, value):
    return client.patch(f"/api/tickets/{tid}", json={"deadline": value})


def _fake_teams(monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(notify, "_post_teams",
                        lambda url, payload: sent.append(payload) or True)
    return sent


def test_patch_sets_deadline(client):
    t = _create(client)
    r = _set_deadline(client, t["id"], "2099-01-01")
    assert r.status_code == 200
    assert r.get_json()["deadline"] == "2099-01-01"


def test_patch_invalid_deadline_rejected(client):
    t = _create(client)
    assert _set_deadline(client, t["id"], "2099-13-40").status_code == 400
    assert _set_deadline(client, t["id"], "morgen").status_code == 400


def test_patch_empty_deadline_clears(client):
    t = _create(client)
    _set_deadline(client, t["id"], "2099-01-01")
    r = _set_deadline(client, t["id"], "")
    assert r.status_code == 200
    assert r.get_json()["deadline"] == ""


def test_overdue_notifies_once(client, monkeypatch):
    t = _create(client)  # vor dem Teams-Mock: Erstellungs-Karte soll nicht zaehlen
    sent = _fake_teams(monkeypatch)
    _set_deadline(client, t["id"], "2000-01-01")  # in der Vergangenheit
    due = jobs.notify_overdue()
    assert len(due) == 1
    assert len(sent) == 1
    # zweiter Lauf: kein erneuter Versand (Dedup)
    assert jobs.notify_overdue() == []
    assert len(sent) == 1


def test_future_deadline_not_notified(client, monkeypatch):
    t = _create(client)  # vor dem Teams-Mock: Erstellungs-Karte soll nicht zaehlen
    sent = _fake_teams(monkeypatch)
    _set_deadline(client, t["id"], "2099-01-01")
    assert jobs.notify_overdue() == []
    assert sent == []


def test_resolved_ticket_not_notified(client, monkeypatch):
    t = _create(client)  # vor dem Teams-Mock: Erstellungs-Karte soll nicht zaehlen
    sent = _fake_teams(monkeypatch)
    _set_deadline(client, t["id"], "2000-01-01")
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "fertig"})
    assert jobs.notify_overdue() == []
    assert sent == []


def test_changing_deadline_reenables_notification(client, monkeypatch):
    t = _create(client)  # vor dem Teams-Mock: Erstellungs-Karte soll nicht zaehlen
    sent = _fake_teams(monkeypatch)
    _set_deadline(client, t["id"], "2000-01-01")
    jobs.notify_overdue()
    assert len(sent) == 1
    _set_deadline(client, t["id"], "2000-02-02")  # neue (andere) Deadline
    jobs.notify_overdue()
    assert len(sent) == 2


def test_fehlgeschlagene_erinnerung_wird_wiederholt(client, monkeypatch):
    """Markiert wird erst nach erfolgreichem Versand (D6)."""
    t = _create(client)
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(notify, "_post_teams", lambda url, payload: False)
    _set_deadline(client, t["id"], "2000-01-01")
    assert jobs.notify_overdue() == []          # Versand gescheitert

    sent = _fake_teams(monkeypatch)            # Versand klappt wieder
    assert any(d["id"] == t["id"] for d in jobs.notify_overdue())
    assert sent


# --- Einheitliche Datumsangaben (R17) ---

import core
import db


def test_datum_ohne_fuehrende_nullen_wird_abgelehnt(client):
    t = _create(client)
    assert _set_deadline(client, t["id"], "2026-9-1").status_code == 400
    r = client.post("/api/offboarding", json={"name": "X", "austrittsdatum": "2026-12-31",
                                              "letzter_arbeitstag": "2026-12-1"})
    assert r.status_code == 400


def test_altes_datum_ohne_nullen_wird_trotzdem_erinnert(client, monkeypatch):
    t = _create(client)
    with core._data_lock:
        items = db.get_tickets()
        next(x for x in items if x["id"] == t["id"])["deadline"] = "2026-9-1"
        db.save_tickets(items)
    _fake_teams(monkeypatch)
    from datetime import datetime
    # Als Text ist "2026-9-1" nicht kleiner als "2026-12-14".
    monkeypatch.setattr(jobs, "berlin_now", lambda: datetime(2026, 12, 14, 9, 0, tzinfo=core.BERLIN))
    assert any(x["id"] == t["id"] for x in jobs.notify_overdue())


def test_kaputter_letzter_arbeitstag_stoppt_andere_erinnerungen_nicht(client, monkeypatch):
    from datetime import timedelta
    kaputt = client.post("/api/offboarding", json={"name": "Kaputt", "austrittsdatum": "2099-01-01"}).get_json()["id"]
    gut = client.post("/api/offboarding", json={"name": "Gut", "austrittsdatum": "2099-01-01"}).get_json()["id"]
    morgen = (core.berlin_now().date() + timedelta(days=1)).isoformat()
    with core._data_lock:
        items = db.get_offboardings()
        for o in items:
            if o["id"] == kaputt:
                o["letzter_arbeitstag"] = "irgendwann"
            if o["id"] == gut:
                o["letzter_arbeitstag"] = morgen
        db.save_offboardings(items)
    _fake_teams(monkeypatch)
    assert [o["id"] for o in jobs.notify_offboarding_last_day() if o["id"] in (kaputt, gut)] == [gut]
