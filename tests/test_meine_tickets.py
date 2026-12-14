"""Tests fuer die Melder-Selfservice-Ansicht (/api/meine/*)."""
import io

import tickets as tickets_mod
import notify
import auth
import core
import db

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


def _own(client, message="Mein Anliegen"):
    """Ticket, das im Dev-Modus dem 'Melder' (reporter_name()=='lokal') gehoert."""
    with core.app.test_request_context():
        return tickets_mod.add_ticket("lokal", message, source="mitarbeiter",
                                      reporter_upn="lokal")


def _foreign():
    with core.app.test_request_context():
        return tickets_mod.add_ticket("Fremd", "Fremdes Ticket")


def _set(ticket_id, **fields):
    with core._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == ticket_id)
        me.update(fields)
        db.save_tickets(tickets)


# --- Projektion / Liste ---

def test_meine_zeigt_nur_eigene(client):
    mine = _own(client)
    other = _foreign()
    ids = {t["id"] for t in client.get("/api/meine/tickets").get_json()}
    assert mine["id"] in ids
    assert other["id"] not in ids


def test_projektion_ohne_interne_felder(client):
    t = _own(client)
    _set(t["id"], prioritaet="Hoch", deadline="2026-01-01",
         schritte=[{"id": "s", "text": "geheim", "done": False}])
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    for verboten in ("prioritaet", "deadline", "schritte", "ruecksprache",
                     "keywords"):
        assert verboten not in hit


def test_projektion_nur_externe_und_eigene_kommentare(client):
    t = _own(client)
    _set(t["id"], kommentare=[
        {"id": "i", "text": "intern", "bilder": [], "zeit": "z",
         "autor": "Team", "extern": False},
        {"id": "e", "text": "extern", "bilder": [], "zeit": "z",
         "autor": "Team", "extern": True},
        {"id": "o", "text": "meiner", "bilder": [], "zeit": "z",
         "autor": "lokal", "extern": False}])
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    texte = {c["text"] for c in hit["kommentare"]}
    assert texte == {"extern", "meiner"}
    assert "intern" not in texte


def test_projektion_markiert_eigene_kommentare(client):
    t = _own(client)
    _set(t["id"], kommentare=[
        {"id": "e", "text": "vom Team", "bilder": [], "zeit": "z",
         "autor": "Team", "extern": True},
        {"id": "o", "text": "von mir", "bilder": [], "zeit": "z",
         "autor": "lokal", "extern": True}])
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    by_text = {c["text"]: c for c in hit["kommentare"]}
    assert by_text["von mir"]["mine"] is True
    assert by_text["vom Team"]["mine"] is False


def test_meine_seite_laedt(client):
    r = client.get("/mytickets")
    assert r.status_code == 200
    assert "Meine Tickets" in r.get_data(as_text=True)


# --- Bild-Endpoint ---

def test_meine_bilder_eigenes_ok_fremdes_404(client):
    mine = _own(client)
    _set(mine["id"], bilder=["att-mine"])
    db.insert_attachment({"id": "att-mine", "ticket_id": mine["id"],
                          "kommentar_id": None, "filename": "m.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    other = _foreign()
    _set(other["id"], bilder=["att-foreign"])
    db.insert_attachment({"id": "att-foreign", "ticket_id": other["id"],
                          "kommentar_id": None, "filename": "f.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    assert client.get("/api/meine/bilder/att-mine").status_code == 200
    assert client.get("/api/meine/bilder/att-foreign").status_code == 404


def test_meine_bilder_interner_kommentar_404(client):
    t = _own(client)
    _set(t["id"], kommentare=[{"id": "ic", "text": "intern", "bilder": ["att-int"],
                              "zeit": "z", "autor": "Team", "extern": False}])
    db.insert_attachment({"id": "att-int", "ticket_id": t["id"],
                          "kommentar_id": "ic", "filename": "i.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    assert client.get("/api/meine/bilder/att-int").status_code == 404


# --- Melder-Kommentar ---

def test_melder_kommentar_anhaengen(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar",
                    json={"text": "Gibt es Neuigkeiten?"})
    assert r.status_code == 201
    hit = next(x for x in client.get("/api/meine/tickets").get_json()
               if x["id"] == t["id"])
    neu = [c for c in hit["kommentare"] if c["text"] == "Gibt es Neuigkeiten?"]
    assert len(neu) == 1 and neu[0]["extern"] is True


def test_melder_kommentar_fremdes_ticket_404(client):
    other = _foreign()
    r = client.post(f"/api/meine/tickets/{other['id']}/kommentar",
                    json={"text": "hallo"})
    assert r.status_code == 404


def test_melder_kommentar_leer_400(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar", json={"text": "   "})
    assert r.status_code == 400


def test_melder_kommentar_zu_lang_400(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar",
                    json={"text": "x" * (tickets_mod.MAX_COMMENT_LEN + 1)})
    assert r.status_code == 400


# --- Teams-Benachrichtigung ---

def test_comment_payload_mentions_assignee(monkeypatch):
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", {"moritz": "moritz@x"})
    ticket = {"nr": 7, "bearbeiter": "Moritz", "mitbearbeiter": [],
              "fehler": "B", "nutzer": "lokal"}
    payload = notify._comment_teams_payload(ticket, "neue Info", None)
    entities = payload["attachments"][0]["content"].get("msteams", {}).get("entities", [])
    assert {e["mentioned"]["name"] for e in entities} == {"Moritz"}


def test_melder_karte_verlinkt_direkt_auf_das_ticket():
    ticket = {"id": "abc123", "nr": 7, "fehler": "B", "nutzer": "lokal"}
    card = notify._comment_teams_payload(
        ticket, "neue Info", "http://support.test/")["attachments"][0]["content"]
    assert card["actions"] == [{"type": "Action.OpenUrl", "title": "Im Dashboard öffnen",
                                "url": "http://support.test/dashboard?ticket=abc123"}]


def test_melder_karte_hat_ueberschrift_ueber_der_nachricht():
    ticket = {"nr": 7, "fehler": "B", "nutzer": "lokal"}
    body = notify._comment_teams_payload(
        ticket, "neue Info", None)["attachments"][0]["content"]["body"]
    assert [b["text"] for b in body if b["type"] == "TextBlock"][-2:] == ["Nachricht", "neue Info"]


def test_alte_meine_url_leitet_um(client):
    r = client.get("/meine")
    assert r.status_code == 301 and r.headers["Location"].endswith("/mytickets")


def test_dashboard_und_archiv_oeffnen_das_verlinkte_ticket(client):
    # The link lands on the dashboard; an archived ticket is passed on to /archiv.
    for page in ("/dashboard", "/archiv"):
        r = client.get(page + "?ticket=abc123")
        assert r.status_code == 200
        assert "openLinkedTicket" in r.get_data(as_text=True)


# --- Besitz ueber das Konto (UPN), nicht ueber den Anzeigenamen (I1) ---

P = "X-MS-CLIENT-PRINCIPAL-NAME"


def _hdr(upn, name=None):
    import base64
    import json
    h = {P: upn}
    if name:
        claims = {"claims": [{"typ": "name", "val": name}]}
        h["X-MS-CLIENT-PRINCIPAL"] = base64.b64encode(
            json.dumps(claims).encode()).decode()
    return h


def _report(client, headers, **extra):
    r = client.post("/api/mitarbeiter/tickets", headers=headers,
                    json={"message": "Mein Anliegen", **extra})
    assert r.status_code == 201
    return r.get_json()["id"]


def _mine(client, headers=None):
    return {t["id"]: t for t in
            client.get("/api/meine/tickets", headers=headers or {}).get_json()}


def test_namensvetter_sieht_fremdes_ticket_nicht(client, prod_mode):
    prod_mode()
    a = _hdr("max.mustermann@aucom.com", "Max Mustermann")
    b = _hdr("max.mustermann2@aucom.com", "Max Mustermann")
    tid = _report(client, a)
    assert tid in _mine(client, a)
    assert tid not in _mine(client, b)
    r = client.post(f"/api/meine/tickets/{tid}/kommentar",
                    json={"text": "fremd"}, headers=b)
    assert r.status_code == 404


def test_eigenes_ticket_bleibt_sichtbar_wenn_der_anzeigename_wechselt(client, prod_mode):
    prod_mode()
    tid = _report(client, _hdr("eva.beispiel@aucom.com"))  # ohne Claims-Header
    spaeter = _hdr("Eva.Beispiel@aucom.com", "Eva Beispiel-Neu")
    assert tid in _mine(client, spaeter)


def test_altbestand_ohne_upn_erscheint_nicht_unter_meine(client, prod_mode):
    prod_mode()
    with core.app.test_request_context():
        t = tickets_mod.add_ticket("Max Mustermann", "Altes Ticket ohne UPN",
                                   source="mitarbeiter")
    assert t["id"] not in _mine(client, _hdr("max.mustermann@aucom.com", "Max Mustermann"))


def test_vom_team_angelegtes_ticket_erscheint_nicht_unter_meine(client, prod_mode):
    prod_mode()
    with core.app.test_request_context():
        t = tickets_mod.add_ticket("Max Mustermann", "Vom Team erfasst")
    assert t["id"] not in _mine(client, _hdr("max.mustermann@aucom.com", "Max Mustermann"))


# --- Loesung fuer den Melder erst bei "Erledigt" (W11) ---

def test_melder_sieht_loesung_erst_bei_erledigt(client):
    t = _own(client)
    _set(t["id"], loesung="Entwurf: evtl. Geraet tauschen")
    assert _mine(client)[t["id"]]["loesung"] == ""
    _set(t["id"], status="Erledigt")
    assert _mine(client)[t["id"]]["loesung"] == "Entwurf: evtl. Geraet tauschen"


# --- Melder weist keinen Bearbeiter zu (I6) ---

def test_melder_kann_keinen_bearbeiter_setzen(client):
    tid = _report(client, None, bearbeiter=auth.ASSIGNEES[0])
    ticket = next(t for t in db.get_tickets() if t["id"] == tid)
    assert ticket["bearbeiter"] == ""


def test_meldeformular_hat_keine_bearbeiter_auswahl(client):
    assert b'id="bearbeiter"' not in client.get("/mitarbeiter").data


# --- Dialog Melder <-> IT: Kennzeichen im Dashboard und Benachrichtigungen ---

def _board(client):
    return {t["id"]: t for day in client.get("/api/tickets").get_json().values()
            for t in day}


def _team_comment(client, ticket_id, cid, extern):
    r = client.patch(f"/api/tickets/{ticket_id}", json={
        "kommentare": [{"id": cid, "text": "Antwort", "extern": extern}]})
    assert r.status_code == 200


def _ask(client, ticket_id):
    r = client.post(f"/api/meine/tickets/{ticket_id}/kommentar",
                    json={"text": "Gibt es Neuigkeiten?"})
    assert r.status_code == 201


def test_melder_kommentar_markiert_ticket_als_wartend(client):
    t = _own(client)
    assert _board(client)[t["id"]]["melder_wartet"] is False
    _ask(client, t["id"])
    assert _board(client)[t["id"]]["melder_wartet"] is True


def test_nur_eine_sichtbare_antwort_beendet_das_warten(client):
    t = _own(client)
    _ask(client, t["id"])
    _team_comment(client, t["id"], "intern-1", extern=False)
    assert _board(client)[t["id"]]["melder_wartet"] is True
    _team_comment(client, t["id"], "extern-1", extern=True)
    assert _board(client)[t["id"]]["melder_wartet"] is False


def test_quittieren_beendet_das_warten_bis_zur_naechsten_rueckmeldung(client):
    t = _own(client)
    _ask(client, t["id"])
    assert client.post(f"/api/tickets/{t['id']}/quittieren").status_code == 200
    assert _board(client)[t["id"]]["melder_wartet"] is False
    assert any(e["aktion"] == "Rückmeldung quittiert" and e.get("ticket_id") == t["id"]
               for e in db.get_audit())
    _ask(client, t["id"])
    assert _board(client)[t["id"]]["melder_wartet"] is True


def test_quittieren_unbekanntes_ticket(client):
    assert client.post("/api/tickets/gibtsnicht/quittieren").status_code == 404


def test_quittieren_nur_fuers_team(client, prod_mode):
    prod_mode(team=["team@aucom.com"])
    t = _own(client)
    r = client.post(f"/api/tickets/{t['id']}/quittieren", headers=_hdr("melder@aucom.com"))
    assert r.status_code == 403


def test_sichtbare_antwort_benachrichtigt_melder_per_direktnachricht(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_reporter", lambda ticket, anlass: calls.append(anlass))
    t = _own(client)
    _team_comment(client, t["id"], "intern-1", extern=False)
    assert calls == []
    _team_comment(client, t["id"], "extern-1", extern=True)
    assert calls == ["antwort"]


# --- Kommentar des Melders auf ein erledigtes Ticket oeffnet es wieder ---

def _close(client, ticket_id, status="Erledigt"):
    r = client.patch(f"/api/tickets/{ticket_id}",
                     json={"status": status, "loesung": "Neu gestartet"})
    assert r.status_code == 200


def test_melder_kommentar_oeffnet_erledigtes_ticket_wieder(client):
    t = _own(client)
    _close(client, t["id"])
    assert t["id"] not in _board(client)
    _ask(client, t["id"])
    karte = _board(client)[t["id"]]
    assert karte["status"] == "Offen"
    assert karte["geloest_am"] is None
    assert karte["melder_wartet"] is True
    assert karte["loesung"] == "Neu gestartet"  # bleibt als Entwurf fuer das Team


def test_wiederoeffnen_durch_den_melder_steht_im_protokoll(client):
    t = _own(client)
    _close(client, t["id"])
    _ask(client, t["id"])
    assert any(e["aktion"] == "Melder-Kommentar" and e.get("ticket_id") == t["id"]
               and "wieder geöffnet" in e["details"] for e in db.get_audit())


def test_melder_kommentar_oeffnet_nicht_loesbares_ticket_nicht(client):
    t = _own(client)
    _close(client, t["id"], status="Nicht lösbar")
    _ask(client, t["id"])
    assert t["id"] not in _board(client)


def test_bestaetigung_verweist_auf_meine_tickets(client):
    assert b'href="/mytickets"' in client.get("/mitarbeiter").data


# --- Interne Kommentare bleiben im Team ---

def _report_with_own_internal_comment(client, upn):
    """Ticket reported by `upn` carrying an internal comment (with image) by
    the same account - possible only for someone who is or was in the team -
    and an external one from the team. Returns (ticket id, headers)."""
    headers = _hdr(upn)
    tid = _report(client, headers)
    _set(tid, kommentare=[
        {"id": "own-int", "text": "nur fürs Team", "bilder": [f"att-{tid}"],
         "zeit": "z", "autor": upn, "extern": False},
        {"id": "ext", "text": "für den Melder", "bilder": [], "zeit": "z",
         "autor": "team@aucom.com", "extern": True}])
    db.insert_attachment({"id": f"att-{tid}", "ticket_id": tid,
                          "kommentar_id": "own-int", "filename": "i.png",
                          "mime": "image/png", "size": 3,
                          "zeit": "2026-01-01T10:00:00", "data": PNG})
    return tid, headers


def test_interner_kommentar_erreicht_niemanden_ausserhalb_des_teams(client, prod_mode):
    """Not even the author sees an internal comment under 'Meine Tickets'
    while they are not (or no longer) in the team."""
    prod_mode(team=["team@aucom.com"], admins=["admin@aucom.com"])
    tid, headers = _report_with_own_internal_comment(client, "ehemals.team@aucom.com")
    texte = [c["text"] for c in _mine(client, headers)[tid]["kommentare"]]
    assert texte == ["für den Melder"]
    assert client.get(f"/api/meine/bilder/att-{tid}", headers=headers).status_code == 404


def test_teammitglied_sieht_eigenen_internen_kommentar_als_intern(client, prod_mode):
    """Team member or admin who reported the ticket themselves: the own
    internal comment stays visible and is flagged, so the page can mark it."""
    prod_mode(team=["team@aucom.com"], admins=["admin@aucom.com"])
    for upn in ("team@aucom.com", "admin@aucom.com"):
        tid, headers = _report_with_own_internal_comment(client, upn)
        by_text = {c["text"]: c for c in _mine(client, headers)[tid]["kommentare"]}
        assert by_text["nur fürs Team"]["extern"] is False
        assert by_text["für den Melder"]["extern"] is True
        assert client.get(f"/api/meine/bilder/att-{tid}", headers=headers).status_code == 200


def test_meine_seite_markiert_interne_kommentare(client):
    html = client.get("/mytickets").get_data(as_text=True)
    assert "c.extern" in html and "nur für das IT-Team sichtbar" in html


# --- Screenshots am Melder-Kommentar ---

def _comment_with_images(client, ticket_id, text="Sieht so aus", n=1,
                         name="shot.png", data=PNG):
    return client.post(f"/api/meine/tickets/{ticket_id}/kommentar", data={
        "text": text, "bilder": [(io.BytesIO(data), name) for _ in range(n)],
    }, content_type="multipart/form-data")


def _comments(ticket_id):
    return next(t for t in db.get_tickets() if t["id"] == ticket_id)["kommentare"]


def test_melder_kommentar_mit_screenshots(client):
    t = _own(client)
    assert _comment_with_images(client, t["id"], n=2).status_code == 201
    c = _comments(t["id"])[-1]
    assert c["text"] == "Sieht so aus" and c["extern"] is True and c["melder"] is True
    assert len(c["bilder"]) == 2
    meta = {a["id"]: a for a in db.get_attachments_meta(t["id"])}
    assert all(meta[b]["kommentar_id"] == c["id"] for b in c["bilder"])
    # Reporter and team both see and open them.
    assert _mine(client)[t["id"]]["kommentare"][-1]["bilder"] == c["bilder"]
    assert client.get(f"/api/meine/bilder/{c['bilder'][0]}").status_code == 200
    assert client.get(f"/api/bilder/{c['bilder'][0]}").status_code == 200


def test_melder_kommentar_nur_mit_screenshot(client):
    t = _own(client)
    assert _comment_with_images(client, t["id"], text="").status_code == 201
    c = _comments(t["id"])[-1]
    assert c["text"] == "" and len(c["bilder"]) == 1


def test_leerer_melder_kommentar_ohne_bild_bleibt_abgelehnt(client):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar", data={"text": "  "},
                    content_type="multipart/form-data")
    assert r.status_code == 400
    assert _comments(t["id"]) == []


def test_melder_kommentar_lehnt_zu_viele_und_falsche_dateien_ab(client):
    t = _own(client)
    zu_viele = tickets_mod.MAX_IMAGES_PER_COMMENT + 1
    assert _comment_with_images(client, t["id"], n=zu_viele).status_code == 400
    assert _comment_with_images(client, t["id"], data=b"kein Bild").status_code == 400
    # PDFs belong to the report form only.
    assert _comment_with_images(client, t["id"], name="doc.pdf",
                                data=b"%PDF-1.7 Inhalt").status_code == 400
    assert _comments(t["id"]) == []
    assert db.get_attachments_meta(t["id"]) == []


def test_fremdes_ticket_nimmt_keinen_screenshot_an(client):
    other = _foreign()
    assert _comment_with_images(client, other["id"]).status_code == 404
    assert db.get_attachments_meta(other["id"]) == []


def test_team_speichern_laesst_screenshot_des_melders_stehen(client):
    t = _own(client)
    _comment_with_images(client, t["id"])
    before = _comments(t["id"])
    r = client.patch(f"/api/tickets/{t['id']}", json={"kommentare": before + [
        {"id": "antwort-1", "text": "Danke, sehe es", "extern": True}]})
    assert r.status_code == 200
    after = _comments(t["id"])
    assert len(after) == 2 and after[0]["bilder"] == before[0]["bilder"]


def test_teams_karte_nennt_die_angehaengten_bilder(client, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "notify_teams_comment",
                        lambda ticket, text, bilder=0: calls.append((text, bilder)))
    t = _own(client)
    _comment_with_images(client, t["id"], n=2)
    client.post(f"/api/meine/tickets/{t['id']}/kommentar", json={"text": "ohne Bild"})
    assert calls == [("Sieht so aus", 2), ("ohne Bild", 0)]

    def facts(bilder):
        body = notify._comment_teams_payload(
            {"nr": 7, "fehler": "B", "nutzer": "lokal"}, "", None,
            bilder=bilder)["attachments"][0]["content"]["body"]
        return next(b for b in body if b["type"] == "FactSet")["facts"]
    assert {"title": "Anhänge", "value": "2 Bild(er)"} in facts(2)
    assert "Anhänge" not in [f["title"] for f in facts(0)]


def test_meine_seite_hat_die_bildauswahl(client):
    html = client.get("/mytickets").get_data(as_text=True)
    assert 'id="commentFiles"' in html and "Strg+V" in html


# --- Falsche JSON-Datentypen (R12) ---

import pytest


@pytest.mark.parametrize("body", [{"message": 123}, {"message": "ok", "fehler": ["x"]},
                                  {"message": "ok", "typ": 1}, {"message": {"a": 1}}])
def test_ticket_anlegen_mit_falschem_typ_gibt_400(client, body):
    assert client.post("/api/tickets", json=body).status_code == 400
    assert client.post("/api/mitarbeiter/tickets", json=body).status_code == 400


@pytest.mark.parametrize("body", [["kein", "objekt"], {"text": 5}, {"text": ["x"]}])
def test_melder_kommentar_mit_falschem_typ_gibt_400(client, body):
    t = _own(client)
    r = client.post(f"/api/meine/tickets/{t['id']}/kommentar", json=body)
    assert r.status_code == 400
    assert r.get_json()["error"]
