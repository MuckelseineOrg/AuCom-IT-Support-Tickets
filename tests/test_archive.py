"""Tests fuer geloest_am, Archiv-Engine und den 90-Tage-Sweep."""
from datetime import datetime, timedelta

import db
import jobs
import tickets as tickets_mod
import core


def _make_ticket():
    with core.app.test_request_context():
        return tickets_mod.add_ticket("Tester", "Archiv-Testticket")


def test_geloest_am_set_on_resolve_and_cleared_on_reopen(client):
    t = _make_ticket()
    resp = client.patch(f"/api/tickets/{t['id']}",
                        json={"status": "Erledigt", "loesung": "erledigt"})
    assert resp.get_json()["geloest_am"]

    stamp = resp.get_json()["geloest_am"]
    resp = client.patch(f"/api/tickets/{t['id']}",
                        json={"prioritaet": "Hoch"})  # anderes Feld
    assert resp.get_json()["geloest_am"] == stamp  # Stempel bleibt

    resp = client.patch(f"/api/tickets/{t['id']}", json={"status": "Offen"})
    assert resp.get_json()["geloest_am"] is None


def test_copy_to_archive_is_idempotent_and_takes_attachments():
    t = _make_ticket()
    db.insert_attachment({"id": "arch-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"abc"})

    assert db.copy_to_archive([t]) == 1
    assert db.copy_to_archive([t]) == 1  # zweiter Lauf: keine Duplikate

    archived = db.get_archive_tickets()
    assert sum(1 for x in archived if x["id"] == t["id"]) == 1
    att = db.get_archive_attachment("arch-att")
    assert att["data"] == b"abc"


def test_backup_archive_requires_existing_file(monkeypatch, tmp_path):
    import pytest as _pytest
    monkeypatch.setattr(db, "archive_db_path",
                        lambda: tmp_path / "gibts-nicht.db")
    with _pytest.raises(FileNotFoundError):
        db.backup_archive_to(tmp_path / "ziel.db")


def _resolve_days_ago(client, ticket, days):
    client.patch(f"/api/tickets/{ticket['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    old = (datetime.now() - timedelta(days=days)).isoformat()
    with core._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == ticket["id"])
        me["geloest_am"] = old
        db.save_tickets(tickets)


def test_sweep_moves_only_old_resolved_tickets(client):
    old_t = _make_ticket()
    _resolve_days_ago(client, old_t, 91)
    fresh_t = _make_ticket()
    client.patch(f"/api/tickets/{fresh_t['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    open_t = _make_ticket()

    jobs.run_sweep()

    with core._data_lock:
        live_ids = {t["id"] for t in db.get_tickets()}
    assert old_t["id"] not in live_ids
    assert fresh_t["id"] in live_ids
    assert open_t["id"] in live_ids
    assert any(t["id"] == old_t["id"] for t in db.get_archive_tickets())


def test_sweep_takes_attachments_along(client):
    t = _make_ticket()
    db.insert_attachment({"id": "sweep-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"xyz"})
    _resolve_days_ago(client, t, 91)

    jobs.run_sweep()

    assert db.get_attachment("sweep-att") is None  # aus Live-DB entfernt
    assert db.get_archive_attachment("sweep-att")["data"] == b"xyz"


def test_sweep_removes_orphan_attachments(client):
    t = _make_ticket()
    old = (datetime.now() - timedelta(hours=48)).isoformat()
    db.insert_attachment({"id": "orphan", "ticket_id": t["id"],
                          "kommentar_id": "nie-gespeichert", "filename": "o.png",
                          "mime": "image/png", "size": 3, "zeit": old,
                          "data": b"o"})
    db.insert_attachment({"id": "frisch", "ticket_id": t["id"],
                          "kommentar_id": "offen", "filename": "f.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"f"})

    jobs.run_sweep()

    assert db.get_attachment("orphan") is None      # alt + unreferenziert
    assert db.get_attachment("frisch") is not None  # Karenzzeit


def test_sweep_removes_old_uploads_without_comment(client):
    """Ein Upload ohne Kommentar-Bezug, auf den nichts verweist, blieb frueher
    fuer immer liegen."""
    t = _make_ticket()
    old = (datetime.now() - timedelta(hours=48)).isoformat()
    db.insert_attachment({"id": "lose", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "l.png",
                          "mime": "image/png", "size": 3, "zeit": old,
                          "data": b"l"})
    db.insert_attachment({"id": "meldung", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "m.png",
                          "mime": "image/png", "size": 3, "zeit": old,
                          "data": b"m"})
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == t["id"])["bilder"] = ["meldung"]
        db.save_tickets(tickets)

    jobs.run_sweep()

    assert db.get_attachment("lose") is None         # nichts verweist darauf
    assert db.get_attachment("meldung") is not None  # Screenshot der Meldung


def test_daily_sweep_runs_once_per_day(client, monkeypatch):
    calls = []
    monkeypatch.setattr(jobs, "run_sweep", lambda: calls.append(1))
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    db.set_kv("last_sweep", "2000-01-01")

    client.get("/")
    client.get("/")

    assert len(calls) == 1
    assert db.get_kv("last_sweep") == core.berlin_now().date().isoformat()


def test_archiv_bucket_zeigt_nur_nicht_loesbar(client):
    erledigt = _make_ticket()
    client.patch(f"/api/tickets/{erledigt['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    unloesbar = _make_ticket()
    client.patch(f"/api/tickets/{unloesbar['id']}", json={"status": "Nicht lösbar"})

    grouped = client.get("/api/tickets?bucket=archiv").get_json()
    ids = {t["id"] for lst in grouped.values() for t in lst}
    assert unloesbar["id"] in ids
    assert erledigt["id"] not in ids


def test_langzeitarchiv_requires_team(client, prod_mode):
    prod_mode(team=["team@aucom.com"])
    hdr = {"X-MS-CLIENT-PRINCIPAL-NAME": "fremd@aucom.com"}
    assert client.get("/api/archiv/tickets", headers=hdr).status_code == 403
    ok = {"X-MS-CLIENT-PRINCIPAL-NAME": "team@aucom.com"}
    assert client.get("/api/archiv/tickets", headers=ok).status_code == 200


def test_archive_api_and_image(client):
    t = _make_ticket()
    db.insert_attachment({"id": "la-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "l.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"la"})
    _resolve_days_ago(client, t, 91)
    jobs.run_sweep()

    grouped = client.get("/api/archiv/tickets").get_json()
    all_ids = [x["id"] for lst in grouped.values() for x in lst]
    assert t["id"] in all_ids

    img = client.get("/api/archiv/bilder/la-att")
    assert img.status_code == 200
    assert img.data == b"la"

    page = client.get("/langzeitarchiv")
    assert page.status_code == 200
    assert "Langzeitarchiv" in page.get_data(as_text=True)


# --- Sweep-Robustheit (W5, D6) ---

def _aged_solved(client, loesung):
    """Erledigtes Ticket, dessen Loesungsdatum jenseits der Sweep-Frist liegt."""
    t = _make_ticket()
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": loesung})
    alt = (datetime.now() - timedelta(days=jobs.SWEEP_AFTER_DAYS + 1)).isoformat()
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == t["id"])["geloest_am"] = alt
        db.save_tickets(tickets)
    return t


def test_copy_to_archive_ersetzt_die_vorhandene_fassung():
    """Nach einem abgebrochenen Sweep liegt eine alte Kopie im Archiv. Der
    naechste Lauf muss sie durch die aktuelle Live-Fassung ersetzen."""
    t = _make_ticket()
    db.copy_to_archive([{**t, "loesung": "v1 falsch"}])
    db.copy_to_archive([{**t, "loesung": "v2 korrigiert"}])
    rows = [x for x in db.get_archive_tickets() if x["id"] == t["id"]]
    assert [r["loesung"] for r in rows] == ["v2 korrigiert"]


def test_sweep_fehler_laesst_ticket_und_bilder_live(client, monkeypatch):
    t = _aged_solved(client, "sweepfehler")
    db.insert_attachment({"id": "sf-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 1,
                          "zeit": datetime.now().isoformat(), "data": b"x"})

    def kaputt(*args, **kwargs):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(db, "save_tickets", kaputt)
    try:
        jobs.run_sweep()
    except RuntimeError:
        pass
    monkeypatch.undo()

    assert any(x["id"] == t["id"] for x in db.get_tickets())
    assert db.get_attachment("sf-att") is not None


def test_daily_sweep_fehler_wird_protokolliert_und_wiederholt(client, monkeypatch):
    calls = []

    def kaputt():
        calls.append(1)
        raise RuntimeError("database is locked")
    monkeypatch.setattr(jobs, "run_sweep", kaputt)
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)
    monkeypatch.setattr(jobs, "_jobs_thread", None)  # Thread früherer Tests
    db.set_kv("last_sweep", "2000-01-01")

    assert client.get("/").status_code == 200        # Request scheitert nicht
    assert db.get_kv("last_sweep") == "2000-01-01"   # nicht als erledigt markiert
    assert any(e["aktion"] == "Langzeitarchiv" and "fehlgeschlagen" in e["details"]
               for e in db.get_audit())

    client.get("/")                                  # Pause statt Dauerfeuer
    assert len(calls) == 1
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)  # Pause vorbei
    client.get("/")
    assert len(calls) == 2


def test_erinnerung_laeuft_im_hintergrund(client, monkeypatch):
    """Der erste Request des Tages wartet nicht auf die Webhooks."""
    import threading
    done, seen = threading.Event(), {}

    def fake(base_url=None):
        seen["thread"] = threading.current_thread()
        seen["base_url"] = base_url
        done.set()
        return []
    monkeypatch.setattr(jobs, "notify_overdue", fake)
    monkeypatch.setattr(jobs, "run_sweep", lambda: None)
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)
    db.set_kv("last_sweep", "2000-01-01")

    client.get("/")

    assert done.wait(2)
    assert seen["thread"] is not threading.main_thread()
    assert seen["base_url"]


def test_boarding_archivkopie_wird_ersetzt():
    """R04: Nach einem Abbruch zwischen Kopieren und Löschen liegt eine alte
    Fassung im Archiv. Der nächste Lauf muss die aktuelle Live-Fassung
    sichern, bevor die Live-Zeile verschwindet."""
    for copy, get in ((db.copy_onboardings_to_archive, db.get_archive_onboardings),
                      (db.copy_offboardings_to_archive, db.get_archive_offboardings)):
        rec = {"id": f"r04-{copy.__name__}", "status": "Erledigt", "notiz": "v1"}
        copy([rec])
        copy([{**rec, "notiz": "v2 nach dem Abbruch geändert"}])
        rows = [x for x in get() if x["id"] == rec["id"]]
        assert [r["notiz"] for r in rows] == ["v2 nach dem Abbruch geändert"]


def _run_jobs_via_request(client):
    client.get("/")
    if jobs._jobs_thread is not None:
        jobs._jobs_thread.join(5)


def test_tagesjobs_nach_neustart_am_selben_tag_nachholen(client, monkeypatch):
    """R07: Der Sweep ist heute gelaufen, die Hintergrundjobs wurden durch
    einen Neustart abgebrochen. Der nächste Request holt sie nach."""
    calls = []
    monkeypatch.setattr(jobs, "notify_overdue", lambda base_url: calls.append("deadline"))
    monkeypatch.setattr(jobs, "notify_offboarding_last_day",
                        lambda base_url: calls.append("offboarding"))
    monkeypatch.setattr(jobs, "run_backup", lambda day: calls.append("backup"))
    monkeypatch.setattr(jobs, "run_sweep", lambda: calls.append("sweep"))
    monkeypatch.setattr(jobs, "_jobs_thread", None)  # Thread früherer Tests
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)
    today = core.berlin_now().date().isoformat()
    db.set_kv("last_sweep", today)
    db.set_kv("daily_jobs", {"date": today, "done": ["deadline"]})

    _run_jobs_via_request(client)
    assert calls == ["offboarding", "backup"]         # Sweep und Erledigtes nicht noch mal
    _run_jobs_via_request(client)
    assert calls == ["offboarding", "backup"]         # danach ist der Tag erledigt
    assert jobs._last_sweep_date == today


def test_fehlgeschlagene_sicherung_wird_am_selben_tag_wiederholt(client, monkeypatch):
    """R07: Schlägt die Sicherung fehl, läuft sie nach der Pause erneut. Die
    bereits gelaufenen Erinnerungen werden dabei ausgelassen."""
    calls, backups = [], []
    monkeypatch.setattr(jobs, "notify_overdue", lambda base_url: calls.append("deadline"))
    monkeypatch.setattr(jobs, "notify_offboarding_last_day",
                        lambda base_url: calls.append("offboarding"))

    def backup(day):
        backups.append(day)
        if len(backups) == 1:
            raise OSError("Platte voll")
    monkeypatch.setattr(jobs, "run_backup", backup)
    monkeypatch.setattr(jobs, "run_sweep", lambda: None)
    monkeypatch.setattr(jobs, "_jobs_thread", None)  # Thread früherer Tests
    monkeypatch.setattr(jobs, "_last_sweep_date", None)
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)
    db.set_kv("last_sweep", "2000-01-01")

    _run_jobs_via_request(client)
    assert len(backups) == 1 and jobs._sweep_retry_at is not None
    _run_jobs_via_request(client)                      # Pause läuft noch
    assert len(backups) == 1
    monkeypatch.setattr(jobs, "_sweep_retry_at", None)  # Pause vorbei
    _run_jobs_via_request(client)
    assert len(backups) == 2
    assert calls == ["deadline", "offboarding"]       # Erinnerungen nur einmal
