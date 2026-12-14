"""Zeitzonen: neue Zeitstempel tragen UTC mit Zone, Altbestand ohne Zone wird
einmalig als UTC gekennzeichnet, feste Kalendertage gelten in deutscher Zeit."""
import json
from datetime import date, datetime, timezone

from sqlalchemy import insert

import core
import db
import jobs
import notify


def _create(client):
    r = client.post("/api/tickets", json={"user": "Max", "message": "Nachricht"})
    assert r.status_code == 201
    return r.get_json()


def _clock(monkeypatch, *utc):
    """Stellt die Uhr von core auf einen festen Zeitpunkt (Angabe in UTC)."""
    class Fixed(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(*utc, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(core, "datetime", Fixed)


def test_neue_zeitstempel_enden_auf_utc(client):
    t = _create(client)
    assert t["datum"].endswith("+00:00")
    done = client.patch(f"/api/tickets/{t['id']}",
                        json={"status": "Erledigt", "loesung": "fertig"}).get_json()
    assert done["geloest_am"].endswith("+00:00")
    assert done["geaendert_am"].endswith("+00:00")
    assert db.get_audit()[-1]["zeit"].endswith("+00:00")


def test_altbestand_ohne_zone_wird_utc():
    alt = {"id": "tz-alt", "nr": 1, "datum": "2026-01-01T10:00:00.123456",
           "geloest_am": "2026-01-02T08:00:00", "geaendert_am": None,
           "nachricht": "2026-01-01T10:00:00",            # Freitext bleibt
           "deadline": "2026-02-01",                       # reines Datum bleibt
           "kommentare": [{"id": "c", "text": "x", "zeit": "2026-01-01T11:00:00"}],
           "schritte": [{"id": "s", "erledigt_zeit": "2026-01-01T12:00:00"}],
           "ruecksprache": {"done": True, "zeit": "2026-01-01T13:00:00"}}
    neu = {"id": "tz-neu", "nr": 2, "datum": "2026-06-01T10:00:00+00:00"}
    db.save_tickets(db.get_tickets() + [alt, neu])
    db.copy_to_archive([dict(alt, id="tz-archiv")])
    with db.engine().begin() as conn:
        conn.execute(insert(db.audit_t), {"data": json.dumps(
            {"zeit": "2026-01-01T09:00:00", "aktion": "tz-test"})})

    assert db.migrate_naive_stamps() >= 3

    t = next(x for x in db.get_tickets() if x["id"] == "tz-alt")
    assert t["datum"] == "2026-01-01T10:00:00.123456+00:00"
    assert t["geloest_am"] == "2026-01-02T08:00:00+00:00"
    assert t["kommentare"][0]["zeit"] == "2026-01-01T11:00:00+00:00"
    assert t["schritte"][0]["erledigt_zeit"] == "2026-01-01T12:00:00+00:00"
    assert t["ruecksprache"]["zeit"] == "2026-01-01T13:00:00+00:00"
    assert t["nachricht"] == "2026-01-01T10:00:00"
    assert t["deadline"] == "2026-02-01"
    assert t["geaendert_am"] is None
    assert next(x for x in db.get_tickets()
                if x["id"] == "tz-neu")["datum"] == "2026-06-01T10:00:00+00:00"
    assert next(x for x in db.get_archive_tickets()
                if x["id"] == "tz-archiv")["datum"].endswith("+00:00")
    assert next(e for e in db.get_audit()
                if e.get("aktion") == "tz-test")["zeit"] == "2026-01-01T09:00:00+00:00"

    assert db.migrate_naive_stamps() == 0  # zweiter Lauf ändert nichts

    db.save_tickets([x for x in db.get_tickets()
                     if x["id"] not in ("tz-alt", "tz-neu")])
    db.delete_archive_ticket("tz-archiv")


def test_migration_legt_kein_archiv_an(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "archive_db_path", lambda: tmp_path / "gibts-nicht.db")
    db.migrate_naive_stamps()
    assert not (tmp_path / "gibts-nicht.db").exists()


def test_berliner_tag_kurz_nach_mitternacht(monkeypatch):
    _clock(monkeypatch, 2026, 6, 30, 22, 30)   # 00:30 Uhr in Berlin (Sommerzeit)
    assert core.utc_stamp() == "2026-06-30T22:30:00+00:00"
    assert core.berlin_now().date() == date(2026, 7, 1)
    _clock(monkeypatch, 2026, 12, 31, 23, 30)  # 00:30 Uhr in Berlin (Winterzeit)
    assert core.berlin_now().date() == date(2027, 1, 1)


def test_ueberfaellig_ab_mitternacht_deutscher_zeit(client, monkeypatch):
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"deadline": "2026-06-30"})
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(notify, "_post_teams",
                        lambda url, payload: sent.append(payload) or True)

    _clock(monkeypatch, 2026, 6, 30, 21, 30)   # 23:30 Uhr in Berlin, noch der 30.
    assert not [d for d in jobs.notify_overdue() if d["id"] == t["id"]]
    _clock(monkeypatch, 2026, 6, 30, 22, 30)   # 00:30 Uhr in Berlin, in UTC noch der 30.
    assert [d for d in jobs.notify_overdue() if d["id"] == t["id"]]


def test_tagesjob_stempelt_den_berliner_tag(client, monkeypatch):
    monkeypatch.setattr(jobs, "run_sweep", lambda: None)
    monkeypatch.setattr(jobs, "_run_daily_jobs", lambda *args: None)
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    db.set_kv("last_sweep", "2000-01-01")
    _clock(monkeypatch, 2026, 6, 30, 22, 30)
    client.get("/")
    assert db.get_kv("last_sweep") == "2026-07-01"
    # back to the real day, so no later test triggers the real job
    today = datetime.now(core.BERLIN).date().isoformat()
    db.set_kv("last_sweep", today)
    db.set_kv("daily_jobs", {"date": today, "done": list(jobs.DAILY_JOBS)})
