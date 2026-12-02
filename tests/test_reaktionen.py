"""Tests for emoji reactions on comments: team route and reporter route, one
reaction per account and comment, and who may react to what."""
import pytest

import core
import db
import tickets as tickets_mod

P = "X-MS-CLIENT-PRINCIPAL-NAME"
TEAM = {P: "team@aucom.com"}
MELDER = {P: "erika.beispiel@aucom.com"}
FREMD = {P: "fremd@aucom.com"}


def _own(client):
    """Dev mode: ticket of the local user with one internal and one external
    comment. Returns the ticket id."""
    with core.app.test_request_context():
        t = tickets_mod.add_ticket("lokal", "Mein Anliegen", source="mitarbeiter",
                                   reporter_upn="lokal")
    _set_comments(t["id"])
    return t["id"]


def _set_comments(ticket_id):
    with core._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == ticket_id)
        me["kommentare"] = [
            {"id": "intern", "text": "nur Team", "bilder": [], "zeit": "z",
             "autor": "team@aucom.com", "extern": False},
            {"id": "extern", "text": "für den Melder", "bilder": [], "zeit": "z",
             "autor": "team@aucom.com", "extern": True}]
        db.save_tickets(tickets)


def _stored(ticket_id, comment_id):
    t = next(x for x in db.get_tickets() if x["id"] == ticket_id)
    return next(c for c in t["kommentare"] if c["id"] == comment_id).get("reaktionen", {})


def _team(client, ticket_id, comment_id, reaktion, headers=None):
    return client.post(f"/api/tickets/{ticket_id}/kommentare/{comment_id}/reaktion",
                       json={"reaktion": reaktion}, headers=headers or {})


def _melder(client, ticket_id, comment_id, reaktion, headers=None):
    return client.post(f"/api/meine/tickets/{ticket_id}/kommentare/{comment_id}/reaktion",
                       json={"reaktion": reaktion}, headers=headers or {})


# --- Setzen, wechseln, zuruecknehmen ---

@pytest.mark.parametrize("reaktion", ["daumen_hoch", "daumen_runter", "lachen",
                                      "weinen", "herz"])
def test_team_reagiert_auf_einen_kommentar(client, reaktion):
    tid = _own(client)
    r = _team(client, tid, "intern", reaktion)
    assert r.status_code == 200
    assert r.get_json() == {reaktion: {"anzahl": 1, "mine": True, "namen": ["lokal"]}}
    assert _stored(tid, "intern") == {reaktion: ["lokal"]}


def test_dieselbe_reaktion_noch_einmal_nimmt_sie_zurueck(client):
    tid = _own(client)
    _team(client, tid, "extern", "herz")
    r = _team(client, tid, "extern", "herz")
    assert r.status_code == 200 and r.get_json() == {}
    assert _stored(tid, "extern") == {}


def test_eine_andere_reaktion_ersetzt_die_bisherige(client):
    tid = _own(client)
    _team(client, tid, "extern", "daumen_hoch")
    r = _team(client, tid, "extern", "lachen")
    assert list(r.get_json()) == ["lachen"]
    assert _stored(tid, "extern") == {"lachen": ["lokal"]}


def test_unbekannte_reaktion_und_unbekannter_kommentar(client):
    tid = _own(client)
    assert _team(client, tid, "extern", "feuer").status_code == 400
    assert client.post(f"/api/tickets/{tid}/kommentare/extern/reaktion",
                       json=["herz"]).status_code == 400
    assert _team(client, tid, "gibtsnicht", "herz").status_code == 404
    assert _team(client, "gibtsnicht", "extern", "herz").status_code == 404
    assert _stored(tid, "extern") == {}


# --- Wer darf worauf reagieren ---

def _reported(client):
    """Prod mode: ticket reported by MELDER with the two comments."""
    r = client.post("/api/mitarbeiter/tickets", headers=MELDER,
                    json={"message": "Mein Anliegen"})
    assert r.status_code == 201
    tid = r.get_json()["id"]
    _set_comments(tid)
    return tid


@pytest.fixture()
def prod(prod_mode):
    prod_mode(team=["team@aucom.com"], admins=["admin@aucom.com"])


def test_melder_und_team_reagieren_auf_denselben_kommentar(client, prod):
    tid = _reported(client)
    assert _melder(client, tid, "extern", "daumen_hoch", MELDER).status_code == 200
    r = _team(client, tid, "extern", "daumen_hoch", TEAM)
    assert r.get_json() == {"daumen_hoch": {"anzahl": 2, "mine": True,
                                            "namen": ["Erika", "Team"]}}
    # Each side gets its own 'mine'; the other reaction stays when one leaves.
    r = _melder(client, tid, "extern", "daumen_hoch", MELDER)
    assert r.get_json() == {"daumen_hoch": {"anzahl": 1, "mine": False, "namen": ["Team"]}}


def test_melder_reagiert_nicht_auf_interne_kommentare(client, prod):
    tid = _reported(client)
    assert _melder(client, tid, "intern", "herz", MELDER).status_code == 404
    assert _stored(tid, "intern") == {}


def test_fremde_reagieren_nicht(client, prod):
    tid = _reported(client)
    assert _melder(client, tid, "extern", "herz", FREMD).status_code == 404
    assert _team(client, tid, "extern", "herz", MELDER).status_code == 403
    assert _melder(client, tid, "extern", "herz").status_code == 401
    assert _stored(tid, "extern") == {}


# --- Anzeige ---

def test_melder_sieht_reaktionen_ohne_konten(client, prod):
    tid = _reported(client)
    _team(client, tid, "extern", "herz", TEAM)
    _team(client, tid, "intern", "lachen", TEAM)
    mine = next(t for t in client.get("/api/meine/tickets", headers=MELDER).get_json()
                if t["id"] == tid)
    assert [c["id"] for c in mine["kommentare"]] == ["extern"]
    assert mine["kommentare"][0]["reaktionen"] == {
        "herz": {"anzahl": 1, "mine": False, "namen": ["Team"]}}
    assert "team@aucom.com" not in str(mine["kommentare"][0]["reaktionen"])


def test_dashboard_liste_und_speichern_liefern_die_anzeigeform(client):
    tid = _own(client)
    _team(client, tid, "extern", "weinen")
    grouped = client.get("/api/tickets").get_json()
    ticket = next(t for day in grouped.values() for t in day if t["id"] == tid)
    by_id = {c["id"]: c for c in ticket["kommentare"]}
    assert by_id["extern"]["reaktionen"] == {
        "weinen": {"anzahl": 1, "mine": True, "namen": ["lokal"]}}
    assert by_id["intern"]["reaktionen"] == {}
    r = client.patch(f"/api/tickets/{tid}", json={"prioritaet": "Hoch"})
    saved = {c["id"]: c for c in r.get_json()["kommentare"]}
    assert saved["extern"]["reaktionen"] == by_id["extern"]["reaktionen"]


def test_reaktionen_ueberstehen_neue_kommentare(client):
    tid = _own(client)
    _team(client, tid, "extern", "herz")
    old = next(x for x in db.get_tickets() if x["id"] == tid)["kommentare"]
    r = client.patch(f"/api/tickets/{tid}", json={"kommentare": old + [
        {"id": "neu-1", "text": "noch einer", "extern": True}]})
    assert r.status_code == 200
    assert client.post(f"/api/meine/tickets/{tid}/kommentar",
                       json={"text": "Danke"}).status_code == 201
    assert _stored(tid, "extern") == {"herz": ["lokal"]}


def test_seiten_bieten_die_reaktionen_an(client):
    js = client.get("/static/js/common.js").get_data(as_text=True)
    assert "function reactionsHtml" in js
    for key in tickets_mod.REACTIONS:
        assert key in js
    for page in ("/dashboard", "/mytickets"):
        assert "function reactTo" in client.get(page).get_data(as_text=True)


# --- Eine Reaktion aus dem Team quittiert die Rueckmeldung des Melders ---

def _wartet(client, tid):
    board = client.get("/api/tickets", headers=TEAM).get_json()
    return next(t for day in board.values() for t in day if t["id"] == tid)["melder_wartet"]


def test_team_reaktion_auf_melder_kommentar_beendet_das_warten(client, prod):
    tid = _reported(client)
    r = client.post(f"/api/meine/tickets/{tid}/kommentar", headers=MELDER,
                    json={"text": "Danke, passt"})
    assert r.status_code == 201
    cid = next(x for x in db.get_tickets() if x["id"] == tid)["kommentare"][-1]["id"]
    assert _melder(client, tid, cid, "herz", MELDER).status_code == 200
    assert _wartet(client, tid) is True  # own reaction does not count
    assert _team(client, tid, cid, "daumen_hoch", TEAM).status_code == 200
    assert _wartet(client, tid) is False
    _team(client, tid, cid, "daumen_hoch", TEAM)  # taken back
    assert _wartet(client, tid) is True
