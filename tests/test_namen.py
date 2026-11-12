"""Jede Seite mit dem Ticket-Pop-up reicht den angemeldeten Nutzer unter dem
Namen weiter, den die Bearbeiter-Liste kennt (I2). Sonst scheitert
"Uebernehmen" im Pop-up mit 400."""
import re

import pytest

P = "X-MS-CLIENT-PRINCIPAL-NAME"
UPN = "moritz.fleuter@aucom.com"


@pytest.mark.parametrize("page", ["/dashboard", "/archiv", "/protokoll", "/benutzer"])
def test_uebernehmen_funktioniert_von_jeder_seite(client, prod_mode, page):
    prod_mode(admins=[UPN], derive_assignees=True)
    h = {P: UPN}
    r = client.post("/api/tickets", json={"user": "Max", "message": "Namenstest"},
                    headers=h)
    assert r.status_code == 201
    html = client.get(page, headers=h).get_data(as_text=True)
    name = re.search(r'data-current-user="([^"]*)"', html).group(1)
    r = client.patch(f"/api/tickets/{r.get_json()['id']}",
                     json={"bearbeiter": name}, headers=h)
    assert r.status_code == 200, name
    assert r.get_json()["bearbeiter"] == "Moritz Fleuter"
