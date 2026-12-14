"""Tests fuer das Protokoll: Die Filter laufen auf dem Server ueber alle
gespeicherten Eintraege (D10). Vorher sah die Seite nur die neuesten 500."""
import json

from sqlalchemy import insert

import auth
import db


def _fill(n=505):
    """n Eintraege in einer Transaktion (auth.audit einzeln waere langsam)."""
    rows = [{"data": json.dumps({"zeit": "2026-01-01T00:00:00", "benutzer": "lokal",
                                 "aktion": "Protokolltest Fueller",
                                 "details": f"Fueller {i}"})} for i in range(n)]
    with db.engine().begin() as conn:
        conn.execute(insert(db.audit_t), rows)


def test_alter_eintrag_ist_ueber_den_filter_erreichbar(client):
    auth.audit("Protokolltest Alt", "uralteintrag quarzuhr")
    _fill()
    neueste = client.get("/api/audit")
    assert len(neueste.get_json()) == 500
    assert int(neueste.headers["X-Total-Count"]) > 500
    assert all("quarzuhr" not in (e.get("details") or "") for e in neueste.get_json())

    r = client.get("/api/audit", query_string={"q": "QUARZUHR"})
    assert [e["details"] for e in r.get_json()] == ["uralteintrag quarzuhr"]
    assert r.headers["X-Total-Count"] == "1"


def test_filter_nach_aktion_und_benutzer(client):
    auth.audit("Protokolltest Aktion", "erste", actor="Protokolltest Person")
    auth.audit("Protokolltest Aktion", "zweite")
    auth.audit("Protokolltest Andere", "dritte", actor="Protokolltest Person")
    nach_aktion = client.get("/api/audit", query_string={"aktion": "Protokolltest Aktion"}).get_json()
    assert [e["details"] for e in nach_aktion] == ["zweite", "erste"]   # neueste zuerst
    beides = client.get("/api/audit", query_string={
        "aktion": "Protokolltest Aktion", "benutzer": "Protokolltest Person"}).get_json()
    assert [e["details"] for e in beides] == ["erste"]


def test_auswahlwerte_kommen_aus_allen_eintraegen(client):
    auth.audit("Protokolltest Selten", "ganz alt", actor="Protokolltest Frueher")
    _fill()
    werte = client.get("/api/audit", query_string={"werte": "1"}).get_json()
    assert "Protokolltest Selten" in werte["aktionen"]
    assert "Protokolltest Frueher" in werte["benutzer"]
    assert werte["aktionen"] == sorted(werte["aktionen"])


def test_lesefehler_ist_kein_leeres_protokoll(client, monkeypatch):
    """B04: Ein Datenbankfehler ergibt 500, damit die Seite „konnte nicht
    geladen werden“ zeigt statt „Keine Einträge“."""
    import db

    def kaputt():
        raise RuntimeError("database is locked")
    monkeypatch.setattr(db, "get_audit", kaputt)
    r = client.get("/api/audit")
    assert r.status_code == 500 and r.get_json()["error"]
    assert client.get("/api/audit?werte=1").status_code == 500
