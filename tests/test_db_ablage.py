"""Tests fuer die Ablage in db.py: zeilenweises Speichern (D1), Nummernvergabe
ohne Doppelte (D5), kein DATABASE_URL mehr (D4)."""
import threading

from sqlalchemy import event

import db
import dev
import core


def _create(client, message):
    r = client.post("/api/tickets", json={"user": "Max", "message": message})
    assert r.status_code == 201
    return r.get_json()


class _Statements:
    """Sammelt die SQL-Anweisungen, die waehrend des Blocks laufen."""

    def __enter__(self):
        self.sql = []
        event.listen(db.engine(), "before_cursor_execute", self._on)
        return self

    def __exit__(self, *exc):
        event.remove(db.engine(), "before_cursor_execute", self._on)

    def _on(self, conn, cursor, statement, parameters, context, executemany):
        self.sql.append(statement.strip().upper())

    def writes(self, table):
        return [s.split()[0] for s in self.sql
                if s.startswith((f"UPDATE {table}", f"INSERT INTO {table}",
                                 f"DELETE FROM {table}"))]


# --- zeilenweises Speichern (D1) ---

def test_patch_schreibt_genau_eine_zeile(client):
    for i in range(3):
        _create(client, f"Ablagetest Nachbar {i}")
    t = _create(client, "Ablagetest Ziel")
    with _Statements() as seen:
        r = client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert r.status_code == 200
    assert seen.writes("TICKETS") == ["UPDATE"]


def test_neues_ticket_schreibt_genau_eine_zeile(client):
    with _Statements() as seen:
        _create(client, "Ablagetest neu")
    assert seen.writes("TICKETS") == ["INSERT"]


def test_speichern_ohne_aenderung_schreibt_nichts():
    with core._data_lock:
        tickets = db.get_tickets()
        with _Statements() as seen:
            db.save_tickets(tickets)
    assert seen.writes("TICKETS") == []


def test_reihenfolge_bleibt_nach_einer_aenderung(client):
    first = _create(client, "Ablagetest Reihenfolge A")
    _create(client, "Ablagetest Reihenfolge B")
    before = [t["id"] for t in db.get_tickets()]
    client.patch(f"/api/tickets/{first['id']}", json={"prioritaet": "Dringend"})
    assert [t["id"] for t in db.get_tickets()] == before


def test_fehlende_zeile_wird_geloescht_die_anderen_bleiben(client):
    weg = _create(client, "Ablagetest weg")
    bleibt = _create(client, "Ablagetest bleibt")
    with core._data_lock:
        tickets = [t for t in db.get_tickets() if t["id"] != weg["id"]]
        with _Statements() as seen:
            db.save_tickets(tickets)
    assert seen.writes("TICKETS") == ["DELETE"]
    ids = {t["id"] for t in db.get_tickets()}
    assert weg["id"] not in ids and bleibt["id"] in ids


def test_onboarding_und_offboarding_speichern_ebenfalls_zeilenweise():
    for load, save, table in ((db.get_onboardings, db.save_onboardings, "ONBOARDING"),
                              (db.get_offboardings, db.save_offboardings, "OFFBOARDING")):
        before = load()
        try:
            save(before + [{"ablagetest": 1}, {"ablagetest": 2}])
            items = load()
            items[-1]["ablagetest"] = 3
            with _Statements() as seen:
                save(items)
            assert seen.writes(table) == ["UPDATE"], table
            assert load()[-1]["ablagetest"] == 3
        finally:
            save(before)  # die Tabellen teilen sich alle Tests
        assert load() == before


# --- Nummernvergabe (D5) ---

def test_nummern_sind_auch_ohne_app_lock_eindeutig():
    got, errors = [], []

    def work():
        try:
            for _ in range(40):
                got.append(db.next_ticket_nr())
        except Exception as exc:  # pragma: no cover - zeigt sich im Assert
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert errors == []
    assert len(got) == 320 and len(set(got)) == 320


def test_jede_art_zaehlt_fuer_sich_hoch():
    for nxt in (db.next_ticket_nr, db.next_onboarding_nr, db.next_offboarding_nr):
        a, b = nxt(), nxt()
        assert b == a + 1


# --- nur noch SQLite (D4) ---

def test_database_url_wird_nicht_mehr_ausgewertet(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nirgendwo/x")
    assert db._database_url().startswith("sqlite:///")
