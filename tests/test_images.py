"""Tests fuer Bild-Upload/-Abruf (Team-Weg) inkl. Magic-Bytes und Limits."""
import base64
import io

import db
import tickets
import core

# 1x1 transparentes PNG (gueltige Magic Bytes + Struktur)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
    "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def _make_ticket():
    with core.app.test_request_context():
        return tickets.add_ticket("Tester", "Bild-Testticket")


def _upload(client, ticket_id, data=PNG, name="shot.png", kommentar_id=None):
    form = {"bild": (io.BytesIO(data), name)}
    if kommentar_id:
        form["kommentar_id"] = kommentar_id
    return client.post(f"/api/tickets/{ticket_id}/bilder", data=form,
                       content_type="multipart/form-data")


def test_upload_and_fetch_roundtrip(client):
    t = _make_ticket()
    resp = _upload(client, t["id"])
    assert resp.status_code == 201
    att_id = resp.get_json()["id"]

    img = client.get(f"/api/bilder/{att_id}")
    assert img.status_code == 200
    assert img.data == PNG
    assert img.mimetype == "image/png"
    assert img.headers["X-Content-Type-Options"] == "nosniff"


def test_fetch_unknown_image_404(client):
    assert client.get("/api/bilder/gibtsnicht").status_code == 404


def test_upload_to_unknown_ticket_404(client):
    assert _upload(client, "gibtsnicht").status_code == 404


def test_upload_rejects_non_image(client):
    t = _make_ticket()
    resp = _upload(client, t["id"], data=b"MZ\x90\x00 keine grafik",
                   name="virus.png")
    assert resp.status_code == 400


def test_upload_rejects_oversize(client, monkeypatch):
    monkeypatch.setattr(tickets, "MAX_IMAGE_BYTES", 10)
    t = _make_ticket()
    resp = _upload(client, t["id"])  # PNG ist groesser als 10 Bytes
    assert resp.status_code == 400


def test_comment_image_limit(client, monkeypatch):
    monkeypatch.setattr(tickets, "MAX_IMAGES_PER_COMMENT", 1)
    t = _make_ticket()
    assert _upload(client, t["id"], kommentar_id="c1").status_code == 201
    assert _upload(client, t["id"], kommentar_id="c1").status_code == 400


def test_sniff_image_formats():
    assert tickets._sniff_image(PNG) == "image/png"
    assert tickets._sniff_image(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert tickets._sniff_image(b"GIF89a rest") == "image/gif"
    assert tickets._sniff_image(b"RIFF\x00\x00\x00\x00WEBPrest") == "image/webp"
    assert tickets._sniff_image(b"<svg></svg>") is None


def test_mitarbeiter_multipart_with_images(client):
    resp = client.post("/api/mitarbeiter/tickets", data={
        "user": "Max", "message": "Bildschirm flackert",
        "bilder": [(io.BytesIO(PNG), "eins.png"), (io.BytesIO(PNG), "zwei.png")],
    }, content_type="multipart/form-data")
    assert resp.status_code == 201
    ticket_id = resp.get_json()["id"]

    with core._data_lock:
        ticket = next(t for t in db.get_tickets() if t["id"] == ticket_id)
    assert len(ticket["bilder"]) == 2
    img = client.get(f"/api/bilder/{ticket['bilder'][0]}")
    assert img.status_code == 200


def test_mitarbeiter_multipart_rejects_too_many_images(client, monkeypatch):
    monkeypatch.setattr(tickets, "MAX_IMAGES_PER_REPORT", 1)
    resp = client.post("/api/mitarbeiter/tickets", data={
        "user": "Max", "message": "Zu viele Bilder",
        "bilder": [(io.BytesIO(PNG), "1.png"), (io.BytesIO(PNG), "2.png")],
    }, content_type="multipart/form-data")
    assert resp.status_code == 400


def test_mitarbeiter_json_still_works(client):
    resp = client.post("/api/mitarbeiter/tickets",
                       json={"user": "Max", "message": "Ohne Bild"})
    assert resp.status_code == 201


def _patch_comments(client, ticket_id, comments):
    return client.patch(f"/api/tickets/{ticket_id}",
                        json={"kommentare": comments})


def test_comment_image_survives_delete_attempt(client):
    """Append-only (v1.4.1): ein gespeicherter Kommentar kann per PATCH nicht
    entfernt werden, sein Bild bleibt also erhalten."""
    t = _make_ticket()
    up = _upload(client, t["id"], kommentar_id="c-bild")
    att_id = up.get_json()["id"]

    resp = _patch_comments(client, t["id"],
                           [{"id": "c-bild", "text": "", "bilder": [att_id]}])
    assert resp.status_code == 200
    saved = resp.get_json()["kommentare"]
    assert saved[0]["bilder"] == [att_id]  # bildonly-Kommentar bleibt

    resp = _patch_comments(client, t["id"], [])  # Loeschversuch -> no-op
    assert resp.status_code == 200
    assert any(c["id"] == "c-bild" for c in resp.get_json()["kommentare"])
    assert client.get(f"/api/bilder/{att_id}").status_code == 200


def test_removing_image_ref_is_noop_on_saved_comment(client):
    """Append-only: das Editieren eines gespeicherten Kommentars (hier: Bild-Ref
    entfernen) ist wirkungslos; das Bild bleibt."""
    t = _make_ticket()
    att_id = _upload(client, t["id"], kommentar_id="c2").get_json()["id"]
    _patch_comments(client, t["id"],
                    [{"id": "c2", "text": "mit bild", "bilder": [att_id]}])
    _patch_comments(client, t["id"],
                    [{"id": "c2", "text": "mit bild", "bilder": []}])
    assert client.get(f"/api/bilder/{att_id}").status_code == 200


def test_unknown_image_refs_are_dropped(client):
    t = _make_ticket()
    resp = _patch_comments(client, t["id"],
                           [{"id": "c3", "text": "x", "bilder": ["fremd"]}])
    assert resp.get_json()["kommentare"][0]["bilder"] == []


def test_ticket_delete_removes_attachments(client):
    t = _make_ticket()
    att_id = _upload(client, t["id"]).get_json()["id"]
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "erledigt"})
    assert client.delete(f"/api/tickets/{t['id']}").status_code == 204
    assert client.get(f"/api/bilder/{att_id}").status_code == 404


PDF = b"%PDF-1.4\n%minimal\n"


def test_mitarbeiter_multipart_accepts_pdf(client):
    resp = client.post("/api/mitarbeiter/tickets", data={
        "message": "Rechnung als PDF",
        "bilder": [(io.BytesIO(PDF), "rechnung.pdf")],
    }, content_type="multipart/form-data")
    assert resp.status_code == 201
    ticket_id = resp.get_json()["id"]
    with core._data_lock:
        ticket = next(t for t in db.get_tickets() if t["id"] == ticket_id)
    doc = client.get(f"/api/bilder/{ticket['bilder'][0]}")
    assert doc.data == PDF
    assert doc.mimetype == "application/pdf"


def test_comment_upload_still_rejects_pdf(client):
    t = _make_ticket()
    assert _upload(client, t["id"], data=PDF, name="x.pdf").status_code == 400


# --- Bildreferenzen je Kommentar (R14) und Kommentarlimit (R13) ---

def test_bild_eines_internen_kommentars_nicht_im_externen(client):
    """R14: Ein externer Kommentar darf nur seine eigenen Bilder tragen, auch
    wenn ein Aufruf die ID eines Bildes aus einem internen Kommentar nennt."""
    t = _make_ticket()
    intern_bild = _upload(client, t["id"], kommentar_id="intern1").get_json()["id"]
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "intern1", "text": "intern", "bilder": [intern_bild], "extern": False}]})
    eigen_bild = _upload(client, t["id"], kommentar_id="extern1").get_json()["id"]
    r = client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "intern1", "text": "intern", "bilder": [intern_bild], "extern": False},
        {"id": "extern1", "text": "für den Melder", "bilder": [intern_bild, eigen_bild],
         "extern": True}]})
    by_id = {c["id"]: c for c in r.get_json()["kommentare"]}
    assert by_id["intern1"]["bilder"] == [intern_bild]
    assert by_id["extern1"]["bilder"] == [eigen_bild]


def test_kommentarlimit_gilt_nach_dem_zusammenfuehren(client):
    """R13: Eine Teilliste kann die gespeicherten Kommentare nicht über das
    Limit heben."""
    t = _make_ticket()
    voll = [{"id": f"k{i}", "text": f"Kommentar {i}", "bilder": [], "extern": False}
            for i in range(tickets.MAX_COMMENTS)]
    assert client.patch(f"/api/tickets/{t['id']}",
                        json={"kommentare": voll}).status_code == 200
    r = client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "neu", "text": "einer zu viel", "bilder": [], "extern": False}]})
    assert r.status_code == 400
    with core._data_lock:
        gespeichert = next(x for x in db.get_tickets() if x["id"] == t["id"])
    assert len(gespeichert["kommentare"]) == tickets.MAX_COMMENTS


# --- Beschädigte Dateien (R15) ---

def test_beschaedigte_dateien_werden_nur_als_bild_ausgeliefert(client):
    """R15: Geprüft werden Größe und Dateisignatur, nicht der Inhalt. Eine
    Datei mit gültiger Signatur und kaputtem Rest wird angenommen, aber nur
    mit dem erkannten Bildtyp und nosniff ausgeliefert. Der Browser zeigt
    sie als (kaputtes) Bild, führt nichts aus."""
    t = _make_ticket()
    kaputt = b"\x89PNG\r\n\x1a\n<script>alert(1)</script>" + b"\x00" * 20
    att = _upload(client, t["id"], data=kaputt, name="kaputt.html").get_json()["id"]
    img = client.get(f"/api/bilder/{att}")
    assert img.mimetype == "image/png"
    assert img.headers["X-Content-Type-Options"] == "nosniff"
    assert img.headers["Content-Disposition"].startswith("inline")


def test_html_mit_bildendung_wird_abgelehnt(client):
    t = _make_ticket()
    r = _upload(client, t["id"], data=b"<html><script>alert(1)</script></html>",
                name="bild.png")
    assert r.status_code == 400


# --- Entfernte Entwurfsbilder (R16) ---

def test_entferntes_entwurfsbild_macht_platz_fuer_ein_neues(client):
    t = _make_ticket()
    ids = [_upload(client, t["id"], kommentar_id="box1").get_json()["id"] for _ in range(3)]
    assert _upload(client, t["id"], kommentar_id="box1").status_code == 400
    assert client.delete(f"/api/tickets/{t['id']}/bilder/{ids[0]}").status_code == 200
    assert db.get_attachment(ids[0]) is None
    assert _upload(client, t["id"], kommentar_id="box1").status_code == 201


def test_bild_eines_gesendeten_kommentars_bleibt(client):
    t = _make_ticket()
    att = _upload(client, t["id"], kommentar_id="box2").get_json()["id"]
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "box2", "text": "gesendet", "bilder": [att], "extern": False}]})
    assert client.delete(f"/api/tickets/{t['id']}/bilder/{att}").status_code == 409
    meldung = _upload(client, t["id"]).get_json()["id"]       # ohne Kommentar-Box
    assert client.delete(f"/api/tickets/{t['id']}/bilder/{meldung}").status_code == 404
    assert db.get_attachment(att) is not None and db.get_attachment(meldung) is not None
