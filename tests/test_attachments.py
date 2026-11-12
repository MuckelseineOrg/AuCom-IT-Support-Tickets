"""Tests fuer die attachments-Tabelle (Bild-Anhaenge)."""
from datetime import datetime

import db
import dev  # noqa: F401


def _att(att_id="a1", ticket_id="t1", kommentar_id=None):
    return {"id": att_id, "ticket_id": ticket_id, "kommentar_id": kommentar_id,
            "filename": "shot.png", "mime": "image/png", "size": 3,
            "zeit": datetime.now().isoformat(), "data": b"\x89PN"}


def test_insert_and_get_attachment():
    db.insert_attachment(_att("att-get"))
    att = db.get_attachment("att-get")
    assert att["mime"] == "image/png"
    assert att["data"] == b"\x89PN"
    assert db.get_attachment("gibts-nicht") is None


def test_meta_and_count_and_delete():
    db.insert_attachment(_att("m1", ticket_id="tm", kommentar_id="c1"))
    db.insert_attachment(_att("m2", ticket_id="tm", kommentar_id="c1"))
    db.insert_attachment(_att("m3", ticket_id="tm", kommentar_id=None))
    meta = db.get_attachments_meta("tm")
    assert {m["id"] for m in meta} == {"m1", "m2", "m3"}
    assert all("data" not in m for m in meta)
    assert db.count_attachments("tm", "c1") == 2
    assert db.count_attachments("tm", None) == 1
    db.delete_attachments(["m1"])
    assert db.count_attachments("tm", "c1") == 1
    db.delete_attachments_by_comment("tm", {"c1"})
    assert db.count_attachments("tm", "c1") == 0
    db.delete_attachments_for_tickets(["tm"])
    assert db.get_attachments_meta("tm") == []


def test_attachments_index():
    db.insert_attachment(_att("idx1", ticket_id="tidx"))
    idx = db.get_attachments_index()
    entry = next(e for e in idx if e["id"] == "idx1")
    assert entry["ticket_id"] == "tidx"
    assert "data" not in entry


def test_ticket_und_bilder_entstehen_gemeinsam_oder_gar_nicht():
    """Scheitert das Speichern eines Bildes, darf kein Ticket mit toten
    Bildverweisen zurueckbleiben (D2)."""
    import pytest
    before = len(db.get_tickets())
    kaputt = {"filename": "x.png", "mime": "image/png", "size": 1, "data": None}
    with dev.app.test_request_context():
        with pytest.raises(Exception):
            dev.add_ticket("Tester", "Atomar-Test", images=[kaputt])
    assert len(db.get_tickets()) == before
