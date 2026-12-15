"""Jede Seite wird einmal gerendert: im Dev-Modus und im Prod-Modus je Rolle.

Faengt Template-Fehler (Jinja-Syntax, fehlende Variablen) ab, die sonst erst
in Produktion auffallen, und haelt die Rollenmatrix der Seiten fest. Ein
neues Template gehoert hier in PAGES.
"""
import pytest
import core

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
ROLES = {"anon": None, "melder": "melder@aucom.com",
         "leitung": "leitung@aucom.com", "personal": "personal@aucom.com",
         "team": "team@aucom.com", "admin": "admin@aucom.com"}

_ALLE = {"anon", "melder", "leitung", "personal", "team", "admin"}
_ANGEMELDET = _ALLE - {"anon"}
_TEAM = {"team", "admin"}

# Seite -> Rollen, die sie sehen. Alle anderen werden umgeleitet (302).
PAGES = {
    "/": _ALLE,
    "/mitarbeiter": _ANGEMELDET,
    "/mytickets": _ANGEMELDET,
    "/onboarding/neu": {"leitung"} | _TEAM,
    "/dashboard": _TEAM,
    "/archiv": _TEAM,
    "/langzeitarchiv": _TEAM,
    "/wissen": _TEAM,
    "/aufgaben": _TEAM,
    "/protokoll": _TEAM,
    "/onboarding": _TEAM,
    "/offboarding": {"personal"} | _TEAM,
    "/offboarding/neu": {"personal"} | _TEAM,
    "/benutzer": {"admin"},
    "/onboarding/formular": {"admin"},
    "/onboarding/vorlage": {"admin"},
    "/offboarding/vorlage": {"personal", "admin"},
}


@pytest.mark.parametrize("path", PAGES)
def test_seite_rendert_im_dev_modus(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert b"</html>" in resp.data


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("path", PAGES)
def test_seite_im_prod_modus_je_rolle(client, prod_mode, path, role):
    prod_mode(admins=[ROLES["admin"]], team=[ROLES["team"]],
              heads=[ROLES["leitung"]], hr=[ROLES["personal"]])
    upn = ROLES[role]
    resp = client.get(path, headers={PRINCIPAL: upn} if upn else {})
    if role in PAGES[path]:
        assert resp.status_code == 200
        assert b"</html>" in resp.data
    else:
        assert resp.status_code == 302


# Button der Startseite -> Rollen, die ihn sehen.
BUTTONS = {
    'href="/onboarding': {"leitung", "admin"},
    'href="/offboarding"': {"personal", "team", "admin"},
    'href="/dashboard"': _TEAM,
}


@pytest.mark.parametrize("role", ROLES)
def test_buttons_der_startseite_je_rolle(client, prod_mode, role):
    prod_mode(admins=[ROLES["admin"]], team=[ROLES["team"]],
              heads=[ROLES["leitung"]], hr=[ROLES["personal"]])
    upn = ROLES[role]
    html = client.get("/", headers={PRINCIPAL: upn} if upn else {}).get_data(as_text=True)
    html = html.split('id="mainContent"', 1)[1]  # the choices, not the sidebar
    for link, rollen in BUTTONS.items():
        assert (link in html) == (role in rollen), link


def test_jede_seitenroute_steht_in_pages():
    """Neue Seiten duerfen nicht ungetestet bleiben: jede GET-Route ohne
    /api/-Praefix und ohne Parameter muss in PAGES stehen (ausser dem alten
    Redirect /gast)."""
    routes = {r.rule for r in core.app.url_map.iter_rules()
              if "GET" in r.methods and not r.rule.startswith(("/api/", "/static"))
              and "<" not in r.rule}
    assert routes - {"/gast", "/meine"} == set(PAGES)


@pytest.mark.parametrize("path", PAGES)
def test_version_steht_nur_auf_der_startseite(client, path):
    import version
    html = client.get(path).get_data(as_text=True)
    assert (f"Version {version.__version__}" in html) == (path == "/")


# Links der linken Leiste (templates/seite.html) -> Rollen, die sie sehen.
LEISTE = {
    'class="btn-nav">Tickets': _TEAM,
    'href="/offboarding" class="btn-nav"': {"personal"} | _TEAM,
    'href="/mytickets" class="btn-nav"': {"melder", "leitung", "personal"},
    'href="/benutzer"': {"admin"},
}


@pytest.mark.parametrize("role", ["melder", "personal", "team", "admin"])
def test_leiste_zeigt_nur_erlaubte_seiten(client, prod_mode, role):
    prod_mode(admins=[ROLES["admin"]], team=[ROLES["team"]],
              heads=[ROLES["leitung"]], hr=[ROLES["personal"]])
    html = client.get("/mytickets", headers={PRINCIPAL: ROLES[role]}).get_data(as_text=True)
    assert "IdentityMark_AMC_Light.png" in html
    for link, rollen in LEISTE.items():
        assert (link in html) == (role in rollen), link
