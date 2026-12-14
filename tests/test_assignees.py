"""Assignees derived from the role UPN lists (TEAM_USERS + ADMIN_USERS)
instead of a hardcoded name list."""
import auth
import core
import notify


def test_upn_titlecase_full_name_from_local_part():
    assert auth._upn_titlecase("moritz.fleuter@aucom.com") == "Moritz Fleuter"


def test_upn_titlecase_single_segment_local_part():
    assert auth._upn_titlecase("backup@aucom.com") == "Backup"


def test_upn_titlecase_passes_through_non_upn():
    assert auth._upn_titlecase("lokal") == "lokal"
    assert auth._upn_titlecase("") == ""


def test_derive_assignees_full_names_sorted_and_upn_map():
    names, upn_by_name = auth._derive_assignees(
        {"moritz.fleuter@aucom.com", "jonathan.huerkamp@aucom.com"},
        auth._ASSIGNEE_FALLBACK)
    assert names == ["Jonathan Huerkamp", "Moritz Fleuter"]
    assert upn_by_name["moritz fleuter"] == "moritz.fleuter@aucom.com"
    assert upn_by_name["jonathan huerkamp"] == "jonathan.huerkamp@aucom.com"


def test_derive_assignees_falls_back_when_roles_empty():
    names, upn_by_name = auth._derive_assignees(set(), auth._ASSIGNEE_FALLBACK)
    assert names == auth._ASSIGNEE_FALLBACK
    assert upn_by_name == {}

# --- R24: two accounts with the same name part in two domains ---

GLEICH = ("max.muster@aucom.com", "max.muster@aucom.de")
P = "X-MS-CLIENT-PRINCIPAL-NAME"


def test_gleichnamige_konten_bekommen_eindeutige_namen():
    names, upn_by_name = auth._derive_assignees(set(GLEICH), auth._ASSIGNEE_FALLBACK)
    assert len(set(names)) == 2
    assert sorted(upn_by_name.values()) == sorted(GLEICH)
    assert all(n.startswith("Max Muster") for n in names)


def _gleich(prod_mode):
    prod_mode(team=list(GLEICH), derive_assignees=True)
    return {upn: next(n for n in auth.ASSIGNEES if auth.ASSIGNEE_UPN_BY_NAME[n.casefold()] == upn)
            for upn in GLEICH}


def test_jeder_sieht_sich_unter_dem_eigenen_namen(client, prod_mode):
    name = _gleich(prod_mode)
    for upn in GLEICH:
        with core.app.test_request_context(headers={P: upn}):
            assert auth.assignee_name() == name[upn]


def test_zuweisung_und_filter_trennen_die_konten(client, prod_mode):
    name = _gleich(prod_mode)
    com, de = (_as(upn) for upn in GLEICH)
    t = client.post("/api/tickets", json={"user": "x", "message": "R24"}, headers=com).get_json()
    r = client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": name[GLEICH[1]]}, headers=com)
    assert r.status_code == 200
    summary = client.get("/api/tickets/summary?bucket=offen", headers=de).get_json()
    assert summary["by_bearbeiter"].get(name[GLEICH[1]]) == 1
    assert summary["by_bearbeiter"].get(name[GLEICH[0]], 0) == 0


def test_teams_erwaehnung_trifft_das_richtige_konto(prod_mode):
    name = _gleich(prod_mode)
    for upn in GLEICH:
        assert notify._assignee_upn(name[upn]) == upn


def _as(upn):
    return {P: upn}

def test_ohne_anmeldung_kein_fremder_name(client):
    # Dev mode: no UPN, so no name from the list may be picked by accident.
    with core.app.test_request_context():
        assert auth.assignee_name() == auth._upn_titlecase(auth.current_user() or '')
